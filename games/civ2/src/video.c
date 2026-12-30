/* The Win16 guest owns cutscene timing, seeking and UI.
 * avifil32 supplies AVI streams. Decode Indeo video with a private FFmpeg
 * pipe and translate its BGR pixels into the guest's 8-bit WinG surface. */
#include "shim.h"
#include <vfw.h>

enum { FILES = 4, STREAMS = 8 };
typedef struct {
    PAVIFILE avi;
    char path[512];
} Movie;
typedef struct {
    PAVISTREAM avi;
    AVISTREAMINFOA info;
    char path[512];
    LONG selected, decoded;
    uint64_t audio_bytes;
    HANDLE pipe, process;
    HWAVEOUT audio;
    WAVEHDR pcm;
    int started;
    unsigned char *pixels;
    unsigned width, height;
} Track;
static Movie movies[FILES];
static Track tracks[STREAMS];
static int latest;
static char decoder[MAX_PATH];

static int enabled(void) {
    if (getenv("WINPORT_TEST") && !getenv("WINPORT_MOVIES")) return 0;
    if (decoder[0]) return 1;
    const char *path = getenv("WINPORT_FFMPEG");
    if (path && *path) {
        if (strlen(path) >= sizeof decoder || GetFileAttributesA(path) == INVALID_FILE_ATTRIBUTES) return 0;
        strcpy(decoder, path);
    } else {
        const char *dirs = getenv("PATH");
        DWORD n = dirs && *dirs ? SearchPathA(dirs, "ffmpeg.exe", NULL, MAX_PATH, decoder, NULL) : 0;
        if (!n || n >= MAX_PATH) { decoder[0] = 0; return 0; }
    }
    return 1;
}

/* The intro queries the PCM sample size but supplies no destination
 * buffer. Play its original non-interleaved track only when the game is
 * not consuming it. One bounded buffer keeps seeks and cancellation simple. */
static void end_pcm(Track *t) {
    if (!t->audio) return;
    waveOutReset(t->audio);
    waveOutUnprepareHeader(t->audio, &t->pcm, sizeof t->pcm);
    waveOutClose(t->audio);
    free(t->pcm.lpData);
    t->audio = NULL;
    memset(&t->pcm, 0, sizeof t->pcm);
}

static void start_pcm(Track *t) {
    for (int i = 0; i < STREAMS; i++) {
        Track *s = &tracks[i];
        if (!s->avi || s->info.fccType != streamtypeAUDIO || strcmp(t->path, s->path)) continue;
        if (s->audio_bytes) return;
        WAVEFORMATEX fmt = {0};
        LONG size = sizeof fmt, first = AVIStreamTimeToSample(s->avi, AVIStreamSampleToTime(t->avi, t->selected));
        LONG after = AVIStreamEnd(s->avi);
        if (first < 0 || after <= first ||
            AVIStreamReadFormat(s->avi, first, &fmt, &size) || size < 16 ||
            fmt.wFormatTag != WAVE_FORMAT_PCM || !fmt.nBlockAlign || !fmt.nSamplesPerSec ||
            fmt.nBlockAlign != fmt.nChannels * (fmt.wBitsPerSample / 8) ||
            fmt.nAvgBytesPerSec != fmt.nSamplesPerSec * fmt.nBlockAlign ||
            after - first > (32 << 20) / fmt.nBlockAlign) return;
        LONG need = (after - first) * fmt.nBlockAlign, got = 0, samples = 0;
        char *data = malloc(need);
        if (!data) return;
        HRESULT result = AVIStreamRead(s->avi, first, after - first, data, need, &got, &samples);
        if (result || got <= 0 || got != need) { free(data); return; }
        fprintf(stderr, "[video] pcm samples=%ld bytes=%ld rate=%lu\n", samples, got, fmt.nSamplesPerSec);
        if (getenv("WINPORT_TEST") || getenv("PCRECOMP_MUTE")) { free(data); return; }
        HWAVEOUT device;
        if (waveOutOpen(&device, WAVE_MAPPER, &fmt, 0, 0, CALLBACK_NULL)) { free(data); return; }
        t->pcm.lpData = data;
        t->pcm.dwBufferLength = got;
        t->audio = device;
        if (waveOutPrepareHeader(device, &t->pcm, sizeof t->pcm) ||
            waveOutWrite(device, &t->pcm, sizeof t->pcm)) end_pcm(t);
        return;
    }
}

static void stop(Track *t) {
    end_pcm(t);
    t->started = 0;
    if (t->pipe) CloseHandle(t->pipe);
    if (t->process) {
        if (WaitForSingleObject(t->process, 250) == WAIT_TIMEOUT) {
            TerminateProcess(t->process, 0);
            WaitForSingleObject(t->process, 1000);
        }
        CloseHandle(t->process);
    }
    t->pipe = t->process = NULL;
    free(t->pixels);
    t->pixels = NULL;
    t->decoded = -1;
}

static int start(Track *t) {
    char cmd[1536];
    if (!enabled() || strchr(t->path, '"') || !t->width || !t->height ||
        t->width > 2048 || t->height > 2048) return 0;
    snprintf(cmd, sizeof cmd, "\"%s\" -nostdin -loglevel error -threads 1 "
             "-protocol_whitelist file,pipe -f avi -i \"%s\" -an -sn -pix_fmt bgr24 -f rawvideo pipe:1",
             decoder, t->path);
    SECURITY_ATTRIBUTES attr = {sizeof attr, NULL, TRUE};
    HANDLE write;
    if (!CreatePipe(&t->pipe, &write, &attr, 0)) return 0;
    SetHandleInformation(t->pipe, HANDLE_FLAG_INHERIT, 0);
    HANDLE null = CreateFileA("NUL", GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                             &attr, OPEN_EXISTING, 0, NULL);
    STARTUPINFOA si = {sizeof si};
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdOutput = write;
    si.hStdError = si.hStdInput = null;
    PROCESS_INFORMATION pi;
    BOOL ok = CreateProcessA(decoder, cmd, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi);
    CloseHandle(write);
    if (null != INVALID_HANDLE_VALUE) CloseHandle(null);
    if (!ok) { stop(t); return 0; }
    CloseHandle(pi.hThread);
    t->process = pi.hProcess;
    t->pixels = malloc(t->width * t->height * 3);
    t->decoded = -1;
    if (!t->pixels) { stop(t); return 0; }
    return 1;
}

static int frame(Track *t) {
    if (t->decoded > t->selected) stop(t);
    if (!t->process && !start(t)) return 0;
    while (t->decoded < t->selected) {
        DWORD size = t->width * t->height * 3, pos = 0;
        ULONGLONG until = GetTickCount64() + 5000;
        while (pos < size) {
            DWORD n;
            if (!PeekNamedPipe(t->pipe, NULL, 0, NULL, &n, NULL) || GetTickCount64() > until) return 0;
            if (!n) { Sleep(1); continue; }
            if (n > size - pos) n = size - pos;
            if (!ReadFile(t->pipe, t->pixels + pos, n, &n, NULL) || !n) return 0;
            pos += n;
        }
        ++t->decoded;
    }
    if (!t->started) {
        t->started = 1;
        start_pcm(t);
    }
    return 1;
}

static Track *track(unsigned id) {
    return id && id <= STREAMS && tracks[id-1].avi ? &tracks[id-1] : NULL;
}

static void put32(CPU *cpu, uint32_t p, uint32_t value) {
    void *dst = guest(cpu, p, 4);
    if (dst) memcpy(dst, &value, 4);
}

static HRESULT attach(CPU *cpu, uint32_t dst, PAVISTREAM avi, const char *path) {
    for (int i = 0; i < STREAMS; ++i) {
        Track *t = &tracks[i];
        if (t->avi) continue;
        if (!guest(cpu, dst, 4) || AVIStreamInfoA(avi, &t->info, sizeof t->info)) break;
        t->avi = avi;
        t->selected = 0;
        t->decoded = -1;
        strcpy(t->path, path);
        if (t->info.fccType == streamtypeVIDEO) latest = i + 1;
        put32(cpu, dst, i + 1);
        fprintf(stderr, "[video] stream %d type=%08lx frames=%lu rate=%lu/%lu\n",
                i + 1, t->info.fccType, t->info.dwLength, t->info.dwRate, t->info.dwScale);
        return 0;
    }
    AVIStreamRelease(avi);
    return AVIERR_MEMORY;
}

void AVIFILE_AVIFILEINIT(CPU *cpu) { AVIFileInit(); cpu->sp += 4; }
void AVIFILE_AVIFILEEXIT(CPU *cpu) { AVIFileExit(); cpu->sp += 4; }

void AVIFILE_AVIFILEOPEN(CPU *cpu) {
    HRESULT hr = AVIERR_FILEOPEN;
    char path[512] = "";
    uint32_t out = arg(cpu, 10);
    if (enabled() && guest(cpu, out, 4) && local_media(cpu, arg(cpu, 6), path, sizeof path)) {
        for (int i = 0; i < FILES; i++) {
            if (movies[i].avi) continue;
            hr = AVIFileOpenA(&movies[i].avi, path, OF_READ | OF_SHARE_DENY_WRITE, NULL);
            if (!hr) {
                strcpy(movies[i].path, path);
                put32(cpu, out, i + 1);
            }
            break;
        }
        fprintf(stderr, "[video] open %s result=%08lx\n", path, hr);
    }
    finish(cpu, 14, hr);
}

void AVIFILE_AVIFILERELEASE(CPU *cpu) {
    unsigned id = arg(cpu, 0);
    if (id && id <= FILES && movies[id - 1].avi) {
        AVIFileRelease(movies[id - 1].avi);
        movies[id - 1].avi = NULL;
    }
    finish(cpu, 4, 0);
}

void AVIFILE_AVIFILEGETSTREAM(CPU *cpu) {
    unsigned id = arg(cpu, 12);
    HRESULT hr = AVIERR_BADHANDLE;
    PAVISTREAM stream = NULL;
    if (id && id <= FILES && movies[id-1].avi) {
        Movie *m = &movies[id - 1];
        hr = AVIFileGetStream(m->avi, &stream, arg(cpu, 4), arg(cpu, 0));
        if (!hr) hr = attach(cpu, arg(cpu, 8), stream, m->path);
    }
    finish(cpu, 16, hr);
}

void AVIFILE_AVISTREAMOPENFROMFILE(CPU *cpu) {
    char path[512];
    PAVISTREAM stream = NULL;
    HRESULT hr = AVIERR_FILEOPEN;
    if (enabled() && local_media(cpu, arg(cpu, 14), path, sizeof path)) {
        hr = AVIStreamOpenFromFileA(&stream, path, arg(cpu, 10), arg(cpu, 6), OF_READ, NULL);
        if (!hr) hr = attach(cpu, arg(cpu, 18), stream, path);
    }
    finish(cpu, 22, hr);
}

void AVIFILE_AVISTREAMRELEASE(CPU *cpu) {
    Track *t = track(arg(cpu, 0));
    if (t) {
        stop(t);
        if (t->info.fccType == streamtypeAUDIO)
            fprintf(stderr, "[video] guest audio bytes=%llu\n", (unsigned long long)t->audio_bytes);
        AVIStreamRelease(t->avi);
        memset(t, 0, sizeof *t);
    }
    finish(cpu, 4, 0);
}

void AVIFILE_AVISTREAMINFO(CPU *cpu) {
    Track *t = track(arg(cpu, 8));
    uint8_t *dst = guest(cpu, arg(cpu, 4), 132);
    if (!t || !dst || arg(cpu, 0) < 132) { finish(cpu, 12, AVIERR_BADPARAM); return; }
    /* The Win16 RECT is four signed words. */
    RECT r = t->info.rcFrame;
    int16_t rect[4] = {(int16_t)r.left, (int16_t)r.top, (int16_t)r.right, (int16_t)r.bottom};
    memcpy(dst, &t->info, 52);
    memcpy(dst + 52, rect, 8);
    memcpy(dst + 60, &t->info.dwEditCount, 72);
    finish(cpu, 12, 0);
}

void AVIFILE_AVISTREAMREADFORMAT(CPU *cpu) {
    Track *t = track(arg(cpu, 12));
    LONG size = mem_read32(cpu, word(cpu, 2), word(cpu, 0));
    void *dst = guest(cpu, arg(cpu, 4), (uint32_t)size);
    HRESULT hr = t ? AVIStreamReadFormat(t->avi, arg(cpu, 8), dst, &size) : AVIERR_BADHANDLE;
    put32(cpu, arg(cpu, 0), size);
    if (t && t->info.fccType == streamtypeVIDEO && dst && size >= 40 && !hr) {
        BITMAPINFOHEADER h;
        memcpy(&h, dst, 40);
        t->width = h.biWidth;
        t->height = abs(h.biHeight);
        latest = (int)(t - tracks + 1);
    }
    finish(cpu, 16, hr);
}

void AVIFILE_AVISTREAMREAD(CPU *cpu) {
    Track *t = track(arg(cpu, 24));
    LONG bytes = 0, samples = 0, at = arg(cpu, 20), size = arg(cpu, 8);
    void *buf = guest(cpu, arg(cpu, 12), (uint32_t)size);
    HRESULT hr = t ? AVIStreamRead(t->avi, at, arg(cpu, 16), buf, size, &bytes, &samples) : AVIERR_BADHANDLE;
    if (!hr && t->info.fccType == streamtypeVIDEO) t->selected = at;
    if (t && t->info.fccType == streamtypeAUDIO && !hr && buf && bytes > 0) {
        t->audio_bytes += bytes;
        for (int i = 0; i < STREAMS; ++i)
            if (tracks[i].audio && !strcmp(tracks[i].path, t->path)) end_pcm(&tracks[i]);
    }
    if (t && t->info.fccType == streamtypeAUDIO && (at == 0 || hr))
        fprintf(stderr, "[video] audio sample=%ld read=%ld bytes=%ld result=%08lx\n", at, samples, bytes, hr);
    put32(cpu, arg(cpu, 4), bytes);
    put32(cpu, arg(cpu, 0), samples);
    finish(cpu, 28, hr);
}

void AVIFILE_AVISTREAMLENGTH(CPU *cpu) {
    Track *t = track(arg(cpu, 0));
    finish(cpu, 4, t ? AVIStreamLength(t->avi) : -1);
}
void AVIFILE_AVISTREAMSTART(CPU *cpu) {
    Track *t = track(arg(cpu, 0));
    finish(cpu, 4, t ? AVIStreamStart(t->avi) : -1);
}
void AVIFILE_AVISTREAMFINDSAMPLE(CPU *cpu) {
    Track *t = track(arg(cpu, 8));
    finish(cpu, 12, t ? AVIStreamFindSample(t->avi, arg(cpu, 4), arg(cpu, 0)) : -1);
}
void AVIFILE_AVISTREAMTIMETOSAMPLE(CPU *cpu) {
    Track *t = track(arg(cpu, 4));
    finish(cpu, 8, t ? AVIStreamTimeToSample(t->avi, arg(cpu, 0)) : -1);
}
void AVIFILE_AVISTREAMSAMPLETOTIME(CPU *cpu) {
    Track *t = track(arg(cpu, 4));
    finish(cpu, 8, t ? AVIStreamSampleToTime(t->avi, arg(cpu, 0)) : -1);
}

void MSVIDEO_ICLOCATE(CPU *cpu) {
    Track *t = track(latest);
    finish(cpu, 18, t && t->width && t->height ? latest : 0);
}

void MSVIDEO_ICCLOSE(CPU *cpu) {
    Track *t = track(word(cpu, 0));
    if (t) stop(t);
    finish(cpu, 2, 0);
}

void MSVIDEO_ICSENDMESSAGE(CPU *cpu) {
    unsigned message = word(cpu, 8);
    Track *t = track(word(cpu, 10));
    int result = 0;
    if (!t) result = ICERR_BADHANDLE;
    else if (message == 0x401e) {
        /* A stable 6x6x6 colour cube leaves the reserved system entries
         * at both ends of the WinG palette unchanged. */
        uint8_t *out = guest(cpu, arg(cpu, 0), 40 + 1024);
        if (!out) result = ICERR_BADPARAM;
        else {
            for (int i = 0; i < 216; i++) {
                uint8_t *q = out + 40 + (i + 10) * 4;
                q[0] = i % 6 * 51;
                q[1] = i / 6 % 6 * 51;
                q[2] = i / 36 * 51;
                q[3] = 0;
            }
        }
    } else if (message == 0x403f) stop(t);
    else if (message != 0x401d && message != 0x5001) result = ICERR_UNSUPPORTED;
    finish(cpu, 12, result);
}

/* _ICMessage is a C variadic function. Its caller removes all 42 bytes.
 * The payload after the first three words is a packed ICDECOMPRESSEX. */
void MSVIDEO__ICMESSAGE(CPU *cpu) {
    Track *t = track(word(cpu, 0));
    unsigned message = word(cpu, 2);
    int result = ICERR_BADPARAM;
    if (t && word(cpu, 4) == 36) {
        if (message == 0x403c || message == 0x403d) result = 0;
        if (message == 0x403e) {
            BITMAPINFOHEADER h;
            void *bmi = guest(cpu, arg(cpu, 18), sizeof h);
            if (bmi) {
                memcpy(&h, bmi, sizeof h);
                unsigned w = h.biWidth, n = h.biHeight < 0 ? 0u - (unsigned)h.biHeight : (unsigned)h.biHeight;
                unsigned stride = (w + 3) & ~3u;
                uint8_t *dst = guest(cpu, arg(cpu, 22), (size_t)stride * n);
                if (dst && w && n && w <= 2048 && n <= 2048 && h.biBitCount == 8 && frame(t)) {
                    for (unsigned y = 0; y < n; y++) {
                        uint8_t *row = dst + (h.biHeight < 0 ? y : n - 1 - y) * stride;
                        uint8_t *src = t->pixels + (y * t->height / n) * t->width * 3;
                        for (unsigned x = 0; x < w; x++) {
                            const uint8_t *rgb = src + (x * t->width / w) * 3;
                            row[x] = (uint8_t)(10 + (rgb[0]+25)/51 + 6*((rgb[1]+25)/51) +
                                               36*((rgb[2]+25)/51));
                        }
                    }
                    if (t->decoded < 3 || !(t->decoded % 100)) {
                        unsigned long sum = 0;
                        for (unsigned j = 0; j < stride * n; j++) sum += dst[j];
                        fprintf(stderr, "[video] frame=%ld %ux%u sum=%lu\n", t->decoded, w, n, sum);
                    }
                    result = 0;
                }
            }
        }
    }
    if (result) fprintf(stderr, "[video] decode failure %04x track=%u\n", message, word(cpu, 0));
    finish(cpu, 0, result);
}
