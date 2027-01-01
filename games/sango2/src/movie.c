#include "host.h"

enum { FRAME_BYTES = 320 * 240 * 2, FPS = 15, LOCK = 0x73000000, UNLOCK = 0x73000004 };
typedef struct {
    const char *name;
    u32 frames, samples;
} Clip;
static const Clip clips[] = {
    {"START", 1417, 2082975}, {"END", 1012, 1487625}, {"GAMEOVER", 122, 179332}
};

typedef struct { HANDLE process, pipe; } Decoder;
static struct {
    const Clip *clip;
    u32 owner, surface, pixels, frame;
    ULONGLONG start;
    Decoder video;
    WAVEHDR pcm;
    HWAVEOUT audio;
} movie;

static void stop(Decoder *d, int complete) {
    if (!d->process) return;
    DWORD result = WaitForSingleObject(d->process, complete ? 5000 : 0), code;
    if (result != WAIT_OBJECT_0) {
        TerminateProcess(d->process, 1);
        WaitForSingleObject(d->process, 1000);
    }
    CloseHandle(d->pipe);
    BOOL ok = GetExitCodeProcess(d->process, &code);
    CloseHandle(d->process);
    *d = (Decoder){0};
    if (complete && (!ok || code || result != WAIT_OBJECT_0)) fail("movie decoder", result);
}

static int start(Decoder *d, const Clip *clip, const wchar_t *options) {
    wchar_t exe[32768], cmd[512];
    DWORD len = GetEnvironmentVariableW(L"WINPORT_FFMPEG", exe, ARRAYSIZE(exe));
    if (!len) {
        const wchar_t *path = _wgetenv(L"PATH");
        if (path && *path) len = SearchPathW(path, L"ffmpeg.exe", NULL, ARRAYSIZE(exe), exe, NULL);
    }
    if (len < 4 || len >= ARRAYSIZE(exe) || exe[1] != ':' || (exe[2] != '\\' && exe[2] != '/'))
        return 0;
    swprintf(cmd, ARRAYSIZE(cmd), L"ffmpeg -nostdin -v error -protocol_whitelist file,pipe "
             L"-f avi -i \"Movie\\%hs\" %ls pipe:1", clip->name, options);
    SECURITY_ATTRIBUTES sa = {sizeof sa, NULL, TRUE};
    HANDLE writer;
    if (!CreatePipe(&d->pipe, &writer, &sa, 0)) return 0;
    STARTUPINFOW si = {.cb = sizeof si, .dwFlags = STARTF_USESTDHANDLES, .hStdOutput = writer,
                       .hStdError = GetStdHandle(STD_ERROR_HANDLE)};
    PROCESS_INFORMATION pi;
    BOOL ok = SetHandleInformation(d->pipe, HANDLE_FLAG_INHERIT, 0) &&
        CreateProcessW(exe, cmd, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi);
    CloseHandle(writer);
    if (!ok) { CloseHandle(d->pipe); d->pipe = NULL; return 0; }
    CloseHandle(pi.hThread);
    d->process = pi.hProcess;
    return 1;
}

static int receive(Decoder *d, char *out, DWORD size) {
    DWORD at = 0, n;
    while (at < size && ReadFile(d->pipe, out + at, size - at, &n, NULL) && n) at += n;
    return at == size;
}

static void finish(void) {
    if (!movie.clip) return;
    if (movie.audio) {
        waveOutReset(movie.audio);
        waveOutUnprepareHeader(movie.audio, &movie.pcm, sizeof movie.pcm);
        waveOutClose(movie.audio);
    }
    free(movie.pcm.lpData);
    stop(&movie.video, movie.frame == movie.clip->frames);
    if (movie.surface) free_guest(movie.surface);
    if (movie.pixels) free_guest(movie.pixels);
    if (testing) fprintf(stderr, "[movie] %s closed %u/%u at %u\n",
                         movie.clip->name, movie.frame, movie.clip->frames, tick);
    memset(&movie, 0, sizeof movie);
}

static int prepare(const Clip *clip) {
    Decoder sound = {0};
    movie.clip = clip;
    movie.owner = g_ecx;
    if (!start(&sound, clip, L"-map 0:a:0 -c:a copy -f s16le")) return 0;
    movie.pcm.dwBufferLength = clip->samples * 2;
    movie.pcm.lpData = malloc(movie.pcm.dwBufferLength);
    int ok = movie.pcm.lpData && receive(&sound, movie.pcm.lpData, movie.pcm.dwBufferLength);
    stop(&sound, ok);
    if (!ok || !start(&movie.video, clip, L"-map 0:v:0 -pix_fmt rgb565le -f rawvideo")) return 0;
    movie.surface = alloc_guest(160);
    movie.pixels = alloc_guest(FRAME_BYTES);
    if (!movie.surface || !movie.pixels) return 0;
    MEM32(movie.surface) = movie.surface + 4;
    MEM32(movie.surface + 4 + 25*4) = LOCK;
    MEM32(movie.surface + 4 + 32*4) = UNLOCK;
    if (testing) fprintf(stderr, "[movie] %s open %u PCM %u %08X\n", clip->name, tick,
                         clip->samples, replay_hash(movie.pcm.lpData, movie.pcm.dwBufferLength));
    return 1;
}

static void open_clip(void) {
    u32 *a = PTR(g_esp);
    const char *name = STR(a[3]);
    if (movie.clip || MEM32(g_ecx) != 0x47efb0 || a[4]) fail("movie arguments", g_ecx);
    static int registered;
    if (!registered) { atexit(finish); registered = 1; }
    for (unsigned i = 0; i < ARRAYSIZE(clips); i++) {
        char expected[32];
        snprintf(expected, sizeof expected, "MOVIE\\%s.", clips[i].name);
        if (_stricmp(name, expected) && (_strnicmp(name, "C:\\", 3) || _stricmp(name+3, expected))) continue;
        if (prepare(&clips[i])) RET(4, 1);
        finish();
        if (testing) fail("movie unavailable", i);
        MessageBoxW(window, L"Movie unavailable. Check the Movie folder and WINPORT_FFMPEG.", GAME_TITLE, MB_ICONWARNING);
        RET(4, 0);
    }
    fail("unexpected movie", a[3]);
}

static void begin_audio(void) {
    if (testing || getenv("WINPORT_NO_AUDIO")) return;
    WAVEFORMATEX format = {WAVE_FORMAT_PCM, 1, 22050, 44100, 2, 16, 0};
    if (waveOutOpen(&movie.audio, WAVE_MAPPER, &format, 0, 0, CALLBACK_NULL)) return;
    if (waveOutPrepareHeader(movie.audio, &movie.pcm, sizeof movie.pcm) ||
        waveOutWrite(movie.audio, &movie.pcm, sizeof movie.pcm)) {
        waveOutUnprepareHeader(movie.audio, &movie.pcm, sizeof movie.pcm);
        waveOutClose(movie.audio);
        movie.audio = NULL;
    }
}

static void next_frame(void) {
    if (!movie.clip || movie.owner != g_ecx) fail("movie owner", g_ecx);
    u32 out = MEM32(g_esp+4);
    MEM32(out) = 0;
    if (!testing && movie.frame) {
        ULONGLONG due = movie.start + (uint64_t)movie.frame * 1000 / FPS;
        ULONGLONG now = GetTickCount64();
        if (due > now) Sleep((DWORD)(due-now));
    }
    if (movie.frame == movie.clip->frames) RET(1, 0);
    if (!receive(&movie.video, PTR(movie.pixels), FRAME_BYTES)) {
        if (testing) fail("short video", movie.frame);
        RET(1, 0);
    }
    if (!movie.frame++) { begin_audio(); movie.start = GetTickCount64(); }
    MEM32(out) = movie.surface;
    RET(1, 1);
}

static void close_clip(void) {
    if (movie.clip && movie.owner != g_ecx) fail("movie release", g_ecx);
    finish();
#ifdef SANGO2_MOVIE_CHECK
    void check_ending_movies(void);
    check_ending_movies();
#endif
    RET(0, 0);
}

static void lock_frame(void) {
    u32 *a = PTR(g_esp), *desc = PTR(a[3]);
    if (!movie.clip || a[1] != movie.surface || a[2] || desc[0] != 108) fail("movie lock", a[1]);
    desc[1] = 0x180e; desc[2] = 240; desc[3] = 320; desc[4] = 640; desc[9] = movie.pixels;
    RET(5, S_OK);
}

static void unlock_frame(void) {
    if (!movie.clip || MEM32(g_esp+4) != movie.surface) fail("movie unlock", 0);
    RET(2, S_OK);
}

/* The original DirectShow object uses thiscall, the two surface methods use stdcall. */
recomp_func_t recomp_lookup_manual(u32 va) {
    switch (va) {
    case 0x47c8fa: return open_clip;
    case 0x47cf5a: return next_frame;
    case 0x47c99a: return close_clip;
    case LOCK: return lock_frame;
    case UNLOCK: return unlock_frame;
    default: return NULL;
    }
}
