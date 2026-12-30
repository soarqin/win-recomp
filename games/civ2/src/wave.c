/* One PCM playback device. Native headers and host callback pointers must
 * never enter the Win16 address space. Reap buffers on the guest thread. */
#include "shim.h"

enum { DEVICE = 1, SLOTS = 32 };
typedef struct {
    uint32_t far_header;
    WAVEHDR host;
    uint64_t end;
} Block;
static Block queue[SLOTS];
static HWAVEOUT output;
static HWND owner;
static WAVEFORMATEX format;
static int opened, quiet;
static uint64_t submitted, consumed;

static void notify(UINT msg, uint32_t ptr) {
    if (owner && IsWindow(owner)) PostMessageA(owner, msg, DEVICE, (LPARAM)ptr);
}

void civ_wave_poll(CPU *cpu) {
    if (!opened) return;
    if (quiet && consumed < submitted) {
        consumed += format.nBlockAlign * 64;
        if (consumed > submitted) consumed = submitted;
    }
    for (int i = 0; i < SLOTS; i++) {
        Block *b = &queue[i];
        if (!b->far_header) continue;
        if (quiet ? b->end > consumed : !(b->host.dwFlags & WHDR_DONE)) continue;
        if (!quiet && waveOutUnprepareHeader(output, &b->host, sizeof b->host)) continue;
        uint32_t ptr = b->far_header;
        uint16_t seg = ptr >> 16, off = (uint16_t)ptr;
        uint32_t flags = mem_read32(cpu, seg, off + 16);
        mem_write32(cpu, seg, off + 16, (flags | WHDR_DONE) & ~WHDR_INQUEUE);
        free(b->host.lpData);
        memset(b, 0, sizeof *b);
        notify(MM_WOM_DONE, ptr);
    }
}

void MMSYSTEM_WAVEOUTOPEN(CPU *cpu) {
    if (getenv("WINPORT_NO_AUDIO")) {
        fprintf(stderr, "[audio] no output device\n");
        finish(cpu, 22, MMSYSERR_NODRIVER);
        return;
    }
    WAVEFORMATEX fmt = {0};
    void *src = guest(cpu, arg(cpu, 12), 16);
    void *dst = guest(cpu, arg(cpu, 18), 2);
    DWORD flags = arg(cpu, 0);
    if (src) memcpy(&fmt, src, 16);
    if (getenv("WINPORT_TRACE")) fprintf(stderr, "[format] type=%u rate=%lu bps=%lu align=%u bits=%u flags=%lx\n",
        fmt.wFormatTag,fmt.nSamplesPerSec,fmt.nAvgBytesPerSec,fmt.nBlockAlign,fmt.wBitsPerSample,flags);
    if (!src || fmt.wFormatTag != WAVE_FORMAT_PCM || !fmt.nBlockAlign || !fmt.nSamplesPerSec ||
        fmt.nAvgBytesPerSec != fmt.nSamplesPerSec * fmt.nBlockAlign) {
        finish(cpu, 22, WAVERR_BADFORMAT); return;
    }
    if (flags & WAVE_FORMAT_QUERY) { finish(cpu, 22, 0); return; }
    if (!dst || opened) { finish(cpu, 22, MMSYSERR_ALLOCATED); return; }
    quiet = getenv("WINPORT_TEST") || getenv("PCRECOMP_MUTE");
    MMRESULT err = quiet ? 0 : waveOutOpen(&output, WAVE_MAPPER, &fmt, 0, 0, CALLBACK_NULL);
    fprintf(stderr, "[audio] waveOutOpen %lu Hz %u-bit %uch mode=%s result=%u\n",
            fmt.nSamplesPerSec, fmt.wBitsPerSample, fmt.nChannels, quiet ? "test" : "device", err);
    if (!err) {
        owner = (flags & CALLBACK_TYPEMASK) == CALLBACK_WINDOW ? recomp_real_hwnd(word(cpu, 8)) : NULL;
        opened = 1;
        submitted = consumed = 0;
        format = fmt;
        uint16_t handle = DEVICE;
        memcpy(dst, &handle, 2);
        notify(MM_WOM_OPEN, 0);
    }
    finish(cpu, 22, err);
}

void MMSYSTEM_WAVEOUTGETNUMDEVS(CPU *cpu) {
    if (getenv("WINPORT_NO_AUDIO")) { finish(cpu, 0, 0); return; }
    finish(cpu, 0, getenv("WINPORT_TEST") || getenv("PCRECOMP_MUTE") ? 1 : waveOutGetNumDevs());
}

void MMSYSTEM_WAVEOUTGETDEVCAPS(CPU *cpu) {
    WAVEOUTCAPSA caps = {0};
    int n = word(cpu, 0);
    void *dst = guest(cpu, arg(cpu, 2), n);
    unsigned err = 0;
    if (getenv("WINPORT_TEST") || getenv("PCRECOMP_MUTE")) {
        strcpy(caps.szPname, "Win16 PCM");
        caps.dwFormats = WAVE_FORMAT_2M08 | WAVE_FORMAT_2S08;
        caps.wChannels = 2;
    } else err = waveOutGetDevCapsA(word(cpu, 6), &caps, sizeof caps);
    if (!dst) err = MMSYSERR_INVALPARAM;
    if (!err) memcpy(dst, &caps, n < sizeof caps ? n : sizeof caps);
    finish(cpu, 8, err);
}

void MMSYSTEM_WAVEOUTGETERRORTEXT(CPU *cpu) {
    int n = word(cpu, 0);
    char *dst = guest(cpu, arg(cpu, 2), n);
    finish(cpu, 8, dst ? waveOutGetErrorTextA(word(cpu, 6), dst, n) : MMSYSERR_INVALPARAM);
}

static void prepare(CPU *cpu, int enable) {
    uint32_t ptr = arg(cpu, 2);
    uint16_t seg = ptr >> 16, off = (uint16_t)ptr;
    if (!opened || !guest(cpu, ptr, 32) || word(cpu, 0) < 32) {
        finish(cpu, 8, MMSYSERR_INVALPARAM); return;
    }
    uint32_t flags = mem_read32(cpu, seg, off + 16);
    if (flags & WHDR_INQUEUE) { finish(cpu, 8, WAVERR_STILLPLAYING); return; }
    mem_write32(cpu, seg, off + 16, enable ? flags | WHDR_PREPARED : flags & ~WHDR_PREPARED);
    finish(cpu, 8, 0);
}
void MMSYSTEM_WAVEOUTPREPAREHEADER(CPU *cpu) { prepare(cpu, 1); }
void MMSYSTEM_WAVEOUTUNPREPAREHEADER(CPU *cpu) { prepare(cpu, 0); }

void MMSYSTEM_WAVEOUTWRITE(CPU *cpu) {
    uint32_t ptr = arg(cpu, 2);
    uint16_t seg = ptr >> 16, off = (uint16_t)ptr;
    if (!opened || !guest(cpu, ptr, 32) || word(cpu, 0) < 32) {
        finish(cpu, 8, MMSYSERR_INVALPARAM); return;
    }
    uint32_t flags = mem_read32(cpu, seg, off + 16);
    uint32_t size = mem_read32(cpu, seg, off + 4);
    void *pcm = guest(cpu, mem_read32(cpu, seg, off), size);
    if (!(flags & WHDR_PREPARED)) { finish(cpu, 8, WAVERR_UNPREPARED); return; }
    if (!pcm || !size || size > (1u << 22)) { finish(cpu, 8, MMSYSERR_INVALPARAM); return; }
    Block *b = NULL;
    for (int i = 0; i < SLOTS; i++) {
        if (queue[i].far_header == ptr) { finish(cpu, 8, WAVERR_STILLPLAYING); return; }
        if (!b && !queue[i].far_header) b = &queue[i];
    }
    if (!b) { finish(cpu, 8, MMSYSERR_NOMEM); return; }
    b->host.lpData = malloc(size);
    if (!b->host.lpData) { finish(cpu, 8, MMSYSERR_NOMEM); return; }
    memcpy(b->host.lpData, pcm, size);
    b->host.dwBufferLength = size;
    MMRESULT err = 0;
    if (!quiet) {
        err = waveOutPrepareHeader(output, &b->host, sizeof b->host);
        if (!err) err = waveOutWrite(output, &b->host, sizeof b->host);
        if (err) {
            waveOutUnprepareHeader(output, &b->host, sizeof b->host);
            free(b->host.lpData);
            memset(b, 0, sizeof *b);
            finish(cpu, 8, err); return;
        }
    }
    b->far_header = ptr;
    b->end = submitted += size;
    mem_write32(cpu, seg, off + 16, (flags | WHDR_INQUEUE) & ~WHDR_DONE);
    if (getenv("WINPORT_TEST")) {
        unsigned active = 0;
        for (uint32_t i = 0; i < size; i++) active += ((unsigned char *)pcm)[i] != 128;
        if (active) fprintf(stderr, "[audio] queued %u bytes, %u active\n", size, active);
    }
    finish(cpu, 8, 0);
}

void MMSYSTEM_WAVEOUTGETPOSITION(CPU *cpu) {
    uint32_t ptr = arg(cpu, 2);
    uint16_t seg = ptr >> 16, off = (uint16_t)ptr;
    if (!opened || !guest(cpu, ptr, 8)) { finish(cpu, 8, MMSYSERR_INVALPARAM); return; }
    MMTIME t = {0};
    t.wType = mem_read16(cpu, seg, off);
    MMRESULT err = 0;
    if (!quiet) err = waveOutGetPosition(output, &t, sizeof t);
    else if (t.wType == TIME_SAMPLES) t.u.sample = consumed / format.nBlockAlign;
    else if (t.wType == TIME_MS) t.u.ms = consumed * 1000 / format.nAvgBytesPerSec;
    else { t.wType = TIME_BYTES; t.u.cb = (DWORD)consumed; }
    mem_write16(cpu, seg, off, (uint16_t)t.wType);
    mem_write32(cpu, seg, off + 2, t.u.cb);
    finish(cpu, 8, err);
}

void MMSYSTEM_WAVEOUTRESET(CPU *cpu) {
    MMRESULT err = !opened ? MMSYSERR_INVALHANDLE : quiet ? 0 : waveOutReset(output);
    if (!err) {
        consumed = submitted;
        civ_wave_poll(cpu);
        submitted = consumed = 0;
    }
    finish(cpu, 2, err);
}

void MMSYSTEM_WAVEOUTCLOSE(CPU *cpu) {
    civ_wave_poll(cpu);
    MMRESULT err = !opened ? MMSYSERR_INVALHANDLE : quiet ? 0 : waveOutClose(output);
    if (!err) {
        consumed = submitted;
        civ_wave_poll(cpu);
        opened = 0;
        notify(MM_WOM_CLOSE, 0);
    }
    finish(cpu, 2, err);
}
