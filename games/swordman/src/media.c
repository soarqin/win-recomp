#include "host.h"

typedef struct {
    u32 addr, size, rate, type, end;
    WAVEHDR header;
    HWAVEOUT out;
} Sample;
static Sample samples[13];
static struct { int used, active, loop, open; } streams[5];
static u32 prefs[64], pending;
static const u32 movie = 0x20000, buffer = 0x21000, screen = 0x22000;
typedef struct { HANDLE pipe, process; } Decoder;
static Decoder video, sound;
static HWAVEOUT audio;
static WAVEHDR chunks[6];
static char pcm[6][11760];
static u32 chunk;
static u32 fps, start;
static int paused, muted;
static BITMAPINFO info = {.bmiHeader = {40, 320, -200, 1, 16, BI_RGB}};

static wchar_t exe[32768];

void init_decoder(void) {
    muted = testing || getenv("WINPORT_NO_AUDIO") != NULL;
    DWORD len = GetEnvironmentVariableW(L"WINPORT_FFMPEG", exe, ARRAYSIZE(exe));
    if (!len) {
        const wchar_t *path = _wgetenv(L"PATH");
        if (path && *path) len = SearchPathW(path, L"ffmpeg.exe", NULL, ARRAYSIZE(exe), exe, NULL);
    }
    if (len < 4 || len >= ARRAYSIZE(exe) || exe[1] != ':' || (exe[2] != '\\' && exe[2] != '/') ||
        GetFileAttributesW(exe) == INVALID_FILE_ATTRIBUTES) {
        if (!testing) MessageBoxW(NULL, L"Set WINPORT_FFMPEG to the full path of ffmpeg.exe.", L"Swordman", MB_ICONERROR);
        fail("FFmpeg required", 0);
    }
}

static void launch(Decoder *stream, const char *path, const wchar_t *format) {
    wchar_t cmd[1024];
    swprintf(cmd, ARRAYSIZE(cmd), L"ffmpeg -nostdin -v error -i \"%hs\" %ls pipe:1", path, format);
    SECURITY_ATTRIBUTES sa = {sizeof sa, NULL, TRUE};
    HANDLE write_end;
    if (!CreatePipe(&stream->pipe, &write_end, &sa, 0)) fail("decoder pipe", GetLastError());
    SetHandleInformation(stream->pipe, HANDLE_FLAG_INHERIT, 0);
    STARTUPINFOW si = {.cb = sizeof si, .dwFlags = STARTF_USESTDHANDLES, .hStdOutput = write_end,
                       .hStdError = GetStdHandle(STD_ERROR_HANDLE)};
    PROCESS_INFORMATION pi;
    BOOL launched = CreateProcessW(exe, cmd, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi);
    CloseHandle(write_end);
    if (!launched) fail("FFmpeg launch", GetLastError());
    stream->process = pi.hProcess;
    CloseHandle(pi.hThread);
}

static void stop(Decoder *stream) {
    if (!stream->process) return;
    if (WaitForSingleObject(stream->process, 0) != WAIT_OBJECT_0) {
        TerminateProcess(stream->process, 0);
        WaitForSingleObject(stream->process, 1000);
    }
    CloseHandle(stream->pipe);
    CloseHandle(stream->process);
    *stream = (Decoder){0};
}

static void close_movie(void) {
    stop(&video);
    stop(&sound);
    if (audio) {
        waveOutReset(audio);
        for (int i = 0; i < ARRAYSIZE(chunks); i++)
            waveOutUnprepareHeader(audio, &chunks[i], sizeof chunks[i]);
        waveOutClose(audio);
        audio = NULL;
    }
}

static DWORD receive(Decoder *stream, char *out, DWORD size) {
    DWORD at = 0, n;
    while (at < size && ReadFile(stream->pipe, out + at, size - at, &n, NULL) && n) at += n;
    return at;
}

static void queue_audio(void) {
    if (!audio || !sound.pipe) return;
    unsigned i = chunk % ARRAYSIZE(chunks);
    WAVEHDR *hdr = &chunks[i];
    if (hdr->dwFlags & WHDR_INQUEUE) return;
    waveOutUnprepareHeader(audio, hdr, sizeof *hdr);
    DWORD size = receive(&sound, pcm[i], 176400 / fps);
    if (!size) { stop(&sound); return; }
    *hdr = (WAVEHDR){.lpData = pcm[i], .dwBufferLength = size};
    if (waveOutPrepareHeader(audio, hdr, sizeof *hdr) || waveOutWrite(audio, hdr, sizeof *hdr))
        fail("movie audio", chunk);
    ++chunk;
}

static u32 open_movie(const char *path) {
    u32 h[11];
    FILE *f = fopen(path, "rb");
    if (!f) return 0;
    int ok = fread(h, sizeof h, 1, f);
    fclose(f);
    if (!ok || memcmp(h, "BIK", 3) || !h[2] || h[5] != 320 || h[6] != 200 ||
        (h[7] != 15 && h[7] != 30) || h[8] != 1) return 0;
    close_movie();
    if (strlen(path) >= MAX_PATH || strspn(path, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.\\-") != strlen(path))
        fail("movie path", 0);
    launch(&video, path, L"-an -pix_fmt rgb555le -f rawvideo");
    fps = h[7];
    if (!muted && h[10]) {
        WAVEFORMATEX format = {WAVE_FORMAT_PCM, 2, 44100, 176400, 4, 16, 0};
        if (!waveOutOpen(&audio, WAVE_MAPPER, &format, 0, 0, CALLBACK_NULL))
            launch(&sound, path, L"-vn -ac 2 -ar 44100 -f s16le");
    }
    chunk = 0;
    start = tick;
    paused = 0;
    MEM32(movie) = h[5]; MEM32(movie+4) = h[6];
    MEM32(movie+16) = h[2]; MEM32(movie+20) = 1;
    fprintf(stderr, "[movie] %u %s %u frames\n", tick, path, h[2]);
    return movie;
}

static void decode_frame(void) {
    for (;;) {
        if (receive(&video, PTR(screen), 128000) != 128000)
            fail("short Bink frame", MEM32(movie+20));
        if (!chunk) queue_audio();
        queue_audio();
        if (fps <= 25 || MEM32(movie+20) >= MEM32(movie+16) ||
            MEM32(movie+20) * 25 > (tick - start) * fps) break;
        MEM32(movie+20)++;
    }
}

static void release(Sample *s) {
    if (s->out) {
        waveOutReset(s->out);
        waveOutUnprepareHeader(s->out, &s->header, sizeof s->header);
        waveOutClose(s->out);
    }
    free_guest(s->addr);
    *s = (Sample){0};
}

static void play(Sample *s) {
    WORD channels = 1 + ((s->type >> 1) & 1), bits = (s->type & 1) ? 16 : 8;
    WORD stride = channels * bits / 8;
    WAVEFORMATEX fmt = {WAVE_FORMAT_PCM, channels, s->rate, stride * s->rate, stride, bits, 0};
    if (!s->rate) fail("sample rate", 0);
    s->end = tick + (s->size * 25ULL + fmt.nAvgBytesPerSec - 1) / fmt.nAvgBytesPerSec;
    if (muted || waveOutOpen(&s->out, WAVE_MAPPER, &fmt, 0, 0, CALLBACK_NULL)) return;
    s->header.lpData = PTR(s->addr);
    s->header.dwBufferLength = s->size;
    if (!waveOutPrepareHeader(s->out, &s->header, sizeof s->header))
        waveOutWrite(s->out, &s->header, sizeof s->header);
}

static int command(const char *verb, int i, const char *suffix) {
    char cmd[512];
    snprintf(cmd, sizeof cmd, "%s sword%d %s", verb, i, suffix);
    return !mciSendStringA(cmd, NULL, 0, NULL);
}

static void close_stream(int i) {
    if (streams[i].open) command("close", i, "");
    memset(&streams[i], 0, sizeof streams[i]);
}

void media_shutdown(void) {
    close_movie();
    for (int i = 1; i <= 4; i++) close_stream(i);
    for (int i = 1; i <= 12; i++) if (samples[i].addr) release(&samples[i]);
}

void media_api(u32 id, u32 *a) {
    u32 i = a[1];
    switch (id) {
    case api_BinkSetSoundSystem: RET(2, i == api_BinkOpenMiles);
    case api_BinkOpen: RET(2, open_movie(local_path(STR(i))));
    case api_BinkBufferOpen:
        MEM32(buffer) = 320; MEM32(buffer+4) = 200; MEM32(buffer+16) = 2;
        MEM32(buffer+20) = screen; MEM32(buffer+24) = 640;
        RET(4, buffer);
    case api_BinkBufferSetOffset: RET(3, !a[2] && !a[3]);
    case api_BinkDoFrame: decode_frame(); RET(1, 0);
    case api_BinkBufferLock: case api_BinkBufferUnlock: RET(1, i == buffer);
    case api_BinkCopyToBuffer:
        if (a[2] != screen || a[3] != 640) fail("Bink destination", a[2]);
        RET(7, 0);
    case api_BinkGetRects: RET(2, 0);
    case api_BinkBufferBlit: present(PTR(screen), &info); RET(3, 0);
    case api_BinkNextFrame: MEM32(movie+20)++; RET(1, 0);
    case api_BinkWait: RET(1, paused || (tick - start) * fps < (MEM32(movie+20) - 1) * 25);
    case api_BinkPause: {
        static u32 since;
        if (!paused && a[2]) {
            since = tick;
            if (audio) waveOutPause(audio);
        } else if (paused && !a[2]) {
            start += tick - since;
            if (audio) waveOutRestart(audio);
        }
        paused = !!a[2];
        RET(2, paused);
    }
    case api_BinkClose: close_movie(); RET(1, 0);
    case api_BinkBufferClose: RET(1, 0);
    case api_AIL_startup: RET(0, 1);
    case api_AIL_shutdown: media_shutdown(); RET(0, 0);
    case api_AIL_set_preference: {
        if (i >= ARRAYSIZE(prefs)) fail("Miles preference", i);
        u32 prev = prefs[i];
        prefs[i] = a[2];
        RET(2, prev);
    }
    case api_AIL_get_preference:
        if (i >= ARRAYSIZE(prefs)) fail("Miles preference", i);
        RET(1, prefs[i]);
    case api_AIL_waveOutOpen: MEM32(i) = 1; RET(4, 0);
    case api_AIL_digital_configuration: strcpy(PTR(a[4]), "WaveOut"); RET(4, 0);
    case api_AIL_waveOutClose: media_shutdown(); RET(1, 0);
    case api_AIL_mem_alloc_lock: pending = alloc_guest(i); RET(1, pending);
    case api_AIL_allocate_sample_handle:
        for (int k = 1; k <= 12; k++) if (!samples[k].addr) {
            samples[k].addr = pending;
            pending = 0;
            RET(1, k);
        }
        free_guest(pending); pending = 0; RET(1, 0);
    case api_AIL_open_stream: {
        const char *path = local_path(STR(a[2]));
        if (GetFileAttributesA(path) == INVALID_FILE_ATTRIBUTES) RET(3, 0);
        if (testing) fprintf(stderr, "[music] %u %s\n", tick, path);
        for (int k = 1; k <= 4; k++) if (!streams[k].used) {
            char cmd[400];
            snprintf(cmd, sizeof cmd, "open \"%s\" type mpegvideo alias sword%d", path, k);
            streams[k].open = !muted && !mciSendStringA(cmd, NULL, 0, NULL);
            streams[k].used = 1;
            RET(3, k);
        }
        RET(3, 0);
    }
    }
    if ((id >= api_AIL_pause_stream && id <= api_AIL_set_stream_volume) || id == api_AIL_close_stream) {
        if (!i || i > 4 || !streams[i].used) fail("Miles stream", i);
        switch (id) {
        case api_AIL_close_stream: close_stream(i); RET(1, 0);
        case api_AIL_set_stream_loop_count: streams[i].loop = !a[2]; RET(2, 0);
        case api_AIL_start_stream:
            if (streams[i].open) command("play", i, streams[i].loop ? "from 0 repeat" : "from 0");
            streams[i].active = 1; RET(1, 0);
        case api_AIL_stream_status: RET(1, streams[i].active ? 4 : 2);
        case api_AIL_pause_stream:
            if (streams[i].open) command(a[2] ? "pause" : "resume", i, "");
            streams[i].active = !a[2]; RET(2, 0);
        case api_AIL_set_stream_volume: {
            char vol[48];
            snprintf(vol, sizeof vol, "volume to %u", min(a[2], 127u) * 1000 / 127);
            if (streams[i].open) command("setaudio", i, vol);
            RET(2, 0);
        }
        }
    }
    if (!i || i > 12) fail("Miles sample", i);
    Sample *s = &samples[i];
    switch (id) {
    case api_AIL_init_sample: s->type = 0; s->rate = 11025; RET(1, 0);
    case api_AIL_set_sample_address:
        if (s->addr != a[2]) fail("sample memory", a[2]);
        s->size = a[3]; RET(3, 0);
    case api_AIL_set_sample_type: s->type = a[2]; RET(3, 0);
    case api_AIL_set_sample_playback_rate: s->rate = a[2]; RET(2, 0);
    case api_AIL_start_sample: play(s); RET(1, 0);
    case api_AIL_sample_status: RET(1, tick < s->end ? 4 : 2);
    case api_AIL_release_sample_handle: release(s); RET(1, 0);
    default: fail("unsupported media import", id);
    }
}
