#define COBJMACROS
#include "host.h"
#include <objbase.h>
#include <dsound.h>

enum { DEVICE = AUDIO_BASE, BUFFER = DEVICE + 256 };
typedef struct {
    u32 va, data, capacity, first, second;
    IDirectSoundBuffer *native;
    void *p, *q;
    DWORD n, m;
} Buffer;
static IDirectSound *device;
static Buffer buffers[256];
static u32 timer, period, next, user;

static u32 object(u32 type) {
    u32 va = alloc_guest(128);
    if (!va) fail("DirectSound object", type);
    MEM32(va) = va + 4;
    for (u32 i = 0; i < 24; ++i) MEM32(va + 4*(i+1)) = type + i;
    return va;
}

static void dispose(Buffer *b) {
    if (!b->va) return;
    if (b->native) IDirectSoundBuffer_Release(b->native);
    if (b->data) free_guest(b->data);
    free_guest(b->va);
    *b = (Buffer){0};
}

static void shutdown_audio(void) {
    for (unsigned i = 0; i < ARRAYSIZE(buffers); ++i) dispose(&buffers[i]);
    if (device) IDirectSound_Release(device);
    device = NULL;
}

void audio_poll(void) {
    if (!timer || (int)(clock_ms() - next) < 0) return;
    next += period;
    u32 target = timer;
    timer = 0;
    callback(target, (u32[]){1,0,user,0,0}, 5);
    timer = target;
}

void sound_api(u32 id, u32 *a) {
    if (id == api_timeSetEvent) {
        if (timer || !a[1] || !recomp_lookup(a[3]) || a[5] != TIME_PERIODIC) fail("audio timer", a[3]);
        timer = a[3]; period = a[1]; user = a[4]; next = clock_ms() + period;
        RET(5, 1);
    }
    if (id == api_timeKillEvent) { timer = 0; RET(1, TIMERR_NOERROR); }
    if (id == api_DSOUND_1) {
        MEM32(a[2]) = 0;
        if (getenv("WINPORT_NO_AUDIO")) RET(3, DSERR_NODRIVER);
        HRESULT hr = DirectSoundCreate(NULL, &device, NULL);
        if (FAILED(hr)) RET(3, hr);
        atexit(shutdown_audio);
        MEM32(a[2]) = object(DEVICE);
        RET(3, S_OK);
    }
    if (!device) fail("no sound device", id);
    if (id == DEVICE+2) { shutdown_audio(); free_guest(a[1]); RET(1, 0); }
    if (id == DEVICE+6) RET(3, IDirectSound_SetCooperativeLevel(device, window ? window : GetDesktopWindow(), DSSCL_NORMAL));
    if (id == DEVICE+3) {
        u32 *desc = PTR(a[2]);
        if (desc[0] != 20 && desc[0] != 36) fail("sound descriptor", desc[0]);
        DSBUFFERDESC d = {.dwSize = sizeof d, .dwFlags = desc[1], .dwBufferBytes = desc[2],
                          .lpwfxFormat = PTR(desc[4])};
        MEM32(a[3]) = 0;
        for (unsigned i = 0; i < ARRAYSIZE(buffers); ++i) {
            Buffer *b = &buffers[i];
            if (b->va) continue;
            if (!(d.dwFlags & DSBCAPS_PRIMARYBUFFER)) d.dwFlags |= DSBCAPS_CTRLVOLUME;
            HRESULT hr = IDirectSound_CreateSoundBuffer(device, &d, &b->native, NULL);
            if (FAILED(hr)) RET(4, hr);
            b->va = object(BUFFER);
            b->capacity = d.dwBufferBytes;
            if (b->capacity && !(b->data = alloc_guest(b->capacity))) fail("sound memory", b->capacity);
            MEM32(a[3]) = b->va;
            if (testing) fprintf(stderr, "[sound] buffer %u\n", b->capacity);
            RET(4, S_OK);
        }
        RET(4, DSERR_ALLOCATED);
    }
    Buffer *b = NULL;
    for (unsigned i = 0; i < ARRAYSIZE(buffers); ++i)
        if (buffers[i].va == a[1] && a[1]) { b = &buffers[i]; break; }
    if (!b) fail("sound buffer", a[1]);
    IDirectSoundBuffer *s = b->native;
    switch (id) {
    case BUFFER+2: dispose(b); RET(1, 0);
    case BUFFER+4: RET(3, IDirectSoundBuffer_GetCurrentPosition(s, PTR(a[2]), PTR(a[3])));
    case BUFFER+6: RET(2, IDirectSoundBuffer_GetVolume(s, PTR(a[2])));
    case BUFFER+9: RET(2, IDirectSoundBuffer_GetStatus(s, PTR(a[2])));
    case BUFFER+11: {
        HRESULT hr = IDirectSoundBuffer_Lock(s, a[2], a[3], &b->p, &b->n, &b->q, &b->m, a[8]);
        if (FAILED(hr)) RET(8, hr);
        if (b->n > b->capacity || b->m > b->capacity-b->n) fail("sound lock", b->n);
        MEM32(a[4]) = b->first = b->data;
        MEM32(a[5]) = b->n;
        b->second = b->m ? b->data + b->n : 0;
        if (a[6]) MEM32(a[6]) = b->second;
        if (a[7]) MEM32(a[7]) = b->m;
        RET(8, hr);
    }
    case BUFFER+12:
        if (testing && b->capacity) {
            if (FAILED(IDirectSoundBuffer_SetVolume(s, DSBVOLUME_MIN))) fail("mute", a[1]);
            fprintf(stderr, "[sound] play %u\n", b->capacity);
        }
        RET(4, IDirectSoundBuffer_Play(s, a[2], a[3], a[4]));
    case BUFFER+13: RET(2, IDirectSoundBuffer_SetCurrentPosition(s, a[2]));
    case BUFFER+14: RET(2, IDirectSoundBuffer_SetFormat(s, PTR(a[2])));
    case BUFFER+15: RET(2, IDirectSoundBuffer_SetVolume(s, testing ? DSBVOLUME_MIN : (LONG)a[2]));
    case BUFFER+16: RET(2, IDirectSoundBuffer_SetPan(s, a[2]));
    case BUFFER+17: RET(2, IDirectSoundBuffer_SetFrequency(s, a[2]));
    case BUFFER+18: RET(1, IDirectSoundBuffer_Stop(s));
    case BUFFER+19: {
        if (!b->p || a[2] != b->first || a[3] > b->n || a[5] > b->m ||
            (a[5] && a[4] != b->second)) fail("sound unlock", a[1]);
        memcpy(b->p, PTR(a[2]), a[3]);
        if (a[5]) memcpy(b->q, PTR(a[4]), a[5]);
        HRESULT hr = IDirectSoundBuffer_Unlock(s, b->p, a[3], b->q, a[5]);
        b->p = b->q = NULL;
        RET(5, hr);
    }
    case BUFFER+20: RET(1, IDirectSoundBuffer_Restore(s));
    default: fail("DirectSound method", id);
    }
}
