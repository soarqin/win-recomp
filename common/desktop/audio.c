#include <SDL.h>
#include "internal.h"

static SDL_AudioDeviceID device;
static WAVEFORMATEX format;
static uint64_t written;
static struct Pending {
    WAVEHDR *header;
    uint64_t end;
} pending[64];
void desktop_audio_poll(void) {
    if (!device) return;
    uint64_t played = written - SDL_GetQueuedAudioSize(device);
    for (size_t i = 0; i < sizeof pending / sizeof *pending; ++i) {
        if (!pending[i].header || pending[i].end > played) continue;
        pending[i].header->dwFlags |= WHDR_DONE;
        pending[i].header = NULL;
    }
}
UINT waveOutGetNumDevs(void) { return SDL_WasInit(SDL_INIT_AUDIO) || SDL_InitSubSystem(SDL_INIT_AUDIO) == 0; }
MMRESULT waveOutGetDevCapsA(UINT_PTR id, WAVEOUTCAPSA *out, UINT n) {
    WAVEOUTCAPSA caps = {.wChannels = 2, .dwFormats = WAVE_FORMAT_2M08 | WAVE_FORMAT_2S08};
    strcpy(caps.szPname, "SDL PCM");
    memcpy(out, &caps, min(n, sizeof caps));
    return 0;
}
MMRESULT waveOutOpen(HWAVEOUT *out, UINT id, const WAVEFORMATEX *f, DWORD_PTR cb, DWORD_PTR data, DWORD flags) {
    if (!f || f->wFormatTag != WAVE_FORMAT_PCM || (f->wBitsPerSample != 8 && f->wBitsPerSample != 16) ||
        !f->nChannels || f->nChannels > 2)
        return WAVERR_BADFORMAT;
    if (device) return MMSYSERR_ALLOCATED;
    if (!waveOutGetNumDevs()) return MMSYSERR_NODRIVER;
    SDL_AudioSpec spec = {.freq = f->nSamplesPerSec,
                          .channels = f->nChannels,
                          .samples = 512,
                          .format = f->wBitsPerSample == 8 ? AUDIO_U8 : AUDIO_S16LSB};
    device = SDL_OpenAudioDevice(NULL, 0, &spec, NULL, 0);
    if (!device) return MMSYSERR_NODRIVER;
    memcpy(&format, f, 16);
    written = 0;
    *out = (HWAVEOUT)(uintptr_t)device;
    SDL_PauseAudioDevice(device, 0);
    return 0;
}
MMRESULT waveOutPrepareHeader(HWAVEOUT h, WAVEHDR *b, UINT n) {
    b->dwFlags |= WHDR_PREPARED;
    return 0;
}
MMRESULT waveOutUnprepareHeader(HWAVEOUT h, WAVEHDR *b, UINT n) {
    b->dwFlags &= ~WHDR_PREPARED;
    return 0;
}
MMRESULT waveOutWrite(HWAVEOUT h, WAVEHDR *b, UINT n) {
    struct Pending *slot = NULL;
    for (size_t i = 0; i < sizeof pending / sizeof *pending; ++i)
        if (!pending[i].header) {
            slot = &pending[i];
            break;
        }
    if (!slot || !device) return MMSYSERR_NOMEM;
    if (SDL_QueueAudio(device, b->lpData, b->dwBufferLength) < 0) return MMSYSERR_ERROR;
    written += b->dwBufferLength;
    b->dwFlags &= ~WHDR_DONE;
    *slot = (struct Pending){b, written};
    return 0;
}
MMRESULT waveOutReset(HWAVEOUT h) {
    SDL_ClearQueuedAudio(device);
    desktop_audio_poll();
    written = 0;
    return 0;
}
MMRESULT waveOutClose(HWAVEOUT h) {
    SDL_CloseAudioDevice(device);
    device = 0;
    return 0;
}
MMRESULT waveOutGetPosition(HWAVEOUT h, MMTIME *out, UINT n) {
    uint64_t played = written - SDL_GetQueuedAudioSize(device);
    if (out->wType == TIME_SAMPLES)
        out->u.sample = played / format.nBlockAlign;
    else if (out->wType == TIME_MS)
        out->u.ms = played * 1000 / format.nAvgBytesPerSec;
    else {
        out->wType = TIME_BYTES;
        out->u.cb = played;
    }
    return 0;
}
MMRESULT waveOutGetErrorTextA(MMRESULT code, char *s, UINT n) {
    snprintf(s, n, "Audio error %u", code);
    return 0;
}
DWORD timeGetTime(void) { return GetTickCount(); }
UINT midiOutGetNumDevs(void) { return 0; }
MCIDEVICEID mciGetDeviceIDA(const char *s) { return 0; }
MCIERROR mciSendCommandA(MCIDEVICEID id, UINT msg, DWORD_PTR flags, DWORD_PTR arg) {
    return MCIERR_INVALID_DEVICE_ID;
}
BOOL PlaySoundA(const char *s, HMODULE module, DWORD flags) { return FALSE; }

HMMIO mmioOpenA(char *name, MMIOINFO *info, DWORD flags) { return (HMMIO)host_fopen(name, "rb"); }
MMRESULT mmioClose(HMMIO h, UINT flags) { return fclose((FILE *)h) ? MMIOERR_CANNOTCLOSE : 0; }
LONG mmioSeek(HMMIO h, LONG offset, int origin) {
    return fseek((FILE *)h, offset, origin) ? -1 : ftell((FILE *)h);
}
LONG mmioRead(HMMIO h, char *dst, LONG n) { return n < 0 ? -1 : (LONG)fread(dst, 1, n, (FILE *)h); }
MMRESULT mmioAscend(HMMIO h, MMCKINFO *chunk, UINT flags) {
    uint64_t next = (uint64_t)chunk->dwDataOffset + chunk->cksize + (chunk->cksize & 1);
    return next > INT32_MAX || mmioSeek(h, next, SEEK_SET) < 0 ? MMIOERR_CANNOTSEEK : 0;
}
MMRESULT mmioDescend(HMMIO h, MMCKINFO *chunk, const MMCKINFO *parent, UINT flags) {
    FILE *f = (FILE *)h;
    long pos = ftell(f);
    if (pos < 0 || fseek(f, 0, SEEK_END)) return MMIOERR_CANNOTSEEK;
    long limit = ftell(f);
    if (parent) limit = min(limit, (int64_t)parent->dwDataOffset + parent->cksize);
    if (fseek(f, pos, SEEK_SET)) return MMIOERR_CANNOTSEEK;
    while ((pos = ftell(f)) >= 0 && pos + 8 <= limit) {
        MMCKINFO c = {0};
        if (fread(&c, 1, 8, f) != 8 || pos + 8 + c.cksize > limit) break;
        c.dwDataOffset = pos + 8;
        if ((c.ckid == FOURCC_RIFF || c.ckid == FOURCC_LIST) &&
            (c.cksize < 4 || fread(&c.fccType, 1, 4, f) != 4))
            break;
        if (!(flags & (MMIO_FINDCHUNK | MMIO_FINDRIFF | MMIO_FINDLIST)) ||
            ((flags & MMIO_FINDCHUNK) && c.ckid == chunk->ckid) ||
            ((flags & (MMIO_FINDRIFF | MMIO_FINDLIST)) && c.fccType == chunk->fccType &&
             c.ckid == ((flags & MMIO_FINDRIFF) ? FOURCC_RIFF : FOURCC_LIST))) {
            *chunk = c;
            return 0;
        }
        if (mmioAscend(h, &c, 0)) break;
    }
    return MMIOERR_CHUNKNOTFOUND;
}
