#define COBJMACROS
#include "host.h"
#include <objbase.h>
#include <dsound.h>

static IDirectSound *device;
static IDirectSoundBuffer *voices[256];

typedef struct {
    u32 vtable, data, size, until, looping, voice;
    WAVEFORMATEX fmt;
} Sound;

static void release_audio(void) {
    for (int i=1; i<ARRAYSIZE(voices); i++) {
        if (voices[i]) IDirectSoundBuffer_Release(voices[i]);
        voices[i]=NULL;
    }
    if (device) IDirectSound_Release(device);
    device=NULL;
}

static IDirectSoundBuffer *voice(Sound *s) {
    if (s->voice >= ARRAYSIZE(voices)) fail("audio buffer",s->voice);
    return voices[s->voice];
}

static void upload(Sound *s) {
    if (!device || !s->size || s->fmt.wFormatTag != WAVE_FORMAT_PCM) return;
    u32 slot=1;
    while (slot<ARRAYSIZE(voices) && voices[slot]) ++slot;
    if (slot==ARRAYSIZE(voices)) fail("sound channels",slot);
    DSBUFFERDESC desc={.dwSize=sizeof desc,.dwFlags=DSBCAPS_CTRLVOLUME|DSBCAPS_CTRLPAN|DSBCAPS_CTRLFREQUENCY,
        .dwBufferBytes=s->size,.lpwfxFormat=&s->fmt};
    if (FAILED(IDirectSound_CreateSoundBuffer(device,&desc,&voices[slot],NULL))) return;
    s->voice=slot;
    void *data;
    DWORD len;
    if (SUCCEEDED(IDirectSoundBuffer_Lock(voice(s),0,s->size,&data,&len,NULL,NULL,0))) {
        memcpy(data,PTR(s->data),min(len,s->size));
        IDirectSoundBuffer_Unlock(voice(s),data,len,NULL,0);
    }
}

void media_shutdown(void) {
    release_audio();
    if (!testing) mciSendStringA("close rich4mid",NULL,0,NULL);
}

static u32 command(const char *cmd, char *reply, u32 size) {
    if (testing) fprintf(stderr,"[mci] %s\n",cmd);
    int mute = testing || getenv("WINPORT_NO_AUDIO");
    if (!strncmp(cmd,"open cdaudio!",13) || !strncmp(cmd,"open avivideo!",14))
        return MCIERR_DEVICE_NOT_INSTALLED;
    if (!strncmp(cmd,"open sequencer!",15)) {
        char name[64], open[128];
        if (sscanf(cmd+15,"%63s",name)!=1) return MCIERR_MISSING_PARAMETER;
        const char *path=local_path(name);
        if (strspn(path,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-.")!=strlen(path)
            || GetFileAttributesA(path)==INVALID_FILE_ATTRIBUTES) return MCIERR_FILE_NOT_FOUND;
        snprintf(open,sizeof open,"open \"%s\" type sequencer alias rich4mid",path);
        return mute ? 0 : mciSendStringA(open,NULL,0,NULL);
    }
    if (!strncmp(cmd,"play mid",8)) {
        unsigned from=0;
        char play[80];
        sscanf(cmd,"play mid from %u",&from);
        snprintf(play,sizeof play,"play rich4mid from %u notify",from);
        return mute ? 0 : mciSendStringA(play,NULL,0,window);
    }
    if (!strcmp(cmd,"status mid mode") || !strcmp(cmd,"status mid position")) {
        if (mute) return MCIERR_DEVICE_NOT_READY;
        return mciSendStringA(!strcmp(cmd,"status mid mode") ? "status rich4mid mode" :
            "status rich4mid position",reply,size,NULL);
    }
    if (!strncmp(cmd,"close mid",9)) return mute ? 0 : mciSendStringA("close rich4mid",NULL,0,NULL);
    if (!strncmp(cmd,"pause mid",9)) return mute ? 0 : mciSendStringA("pause rich4mid",NULL,0,NULL);
    if (!strncmp(cmd,"resume mid",10)) return mute ? 0 : mciSendStringA("resume rich4mid",NULL,0,NULL);
    return MCIERR_UNRECOGNIZED_COMMAND;
}

void media_api(u32 id, u32 *a) {
    Sound *s = PTR(a[1]);
    switch (id) {
    case api_mciSendStringA: RET(4,command(STR(a[1]),PTR(a[2]),a[3]));
    case api_mciGetDeviceIDA: RET(1,mciGetDeviceIDA(STR(a[1])));
    case api_midiOutGetDevCapsA: RET(3,midiOutGetDevCapsA(a[1],PTR(a[2]),a[3]));
    case api_midiOutGetVolume: MEM32(a[2])=UINT32_MAX; RET(2,0);
    case api_midiOutSetVolume: RET(2,MMSYSERR_NOTSUPPORTED);
    case api_auxGetNumDevs: RET(0,0);
    case api_DirectSoundCreate:
        if (!testing && !getenv("WINPORT_NO_AUDIO") && !device && SUCCEEDED(DirectSoundCreate(NULL,&device,NULL)))
            if (FAILED(IDirectSound_SetCooperativeLevel(device,window,DSSCL_NORMAL))) release_audio();
        MEM32(a[2])=object(DS,4);
        RET(3,0);
    case DS+0x18: RET(3,a[2]==1 ? 0 : E_INVALIDARG);
    case DS+0xc: {
        u32 *desc=PTR(a[2]);
        u32 obj=object(BUFFER,sizeof(Sound));
        s=PTR(obj);
        s->size=desc[2];
        if (desc[4]) memcpy(&s->fmt,PTR(desc[4]),16);
        if (s->size) s->data=alloc_guest(s->size);
        MEM32(a[3])=obj;
        RET(4,0);
    }
    case BUFFER+8:
        if (voice(s)) { IDirectSoundBuffer_Release(voice(s)); voices[s->voice]=NULL; }
        if (s->data) free_guest(s->data);
        free_guest(a[1]); RET(1,0);
    case DS+8: release_audio(); free_guest(a[1]); RET(1,0);
    case BUFFER+0x24:
        if (voice(s)) RET(2,IDirectSoundBuffer_GetStatus(voice(s),PTR(a[2])));
        MEM32(a[2])=s->looping || (s->until && (int)(s->until-clock_ms())>0); RET(2,0);
    case BUFFER+0x2c:
        if (a[2] || a[3]>s->size) fail("audio lock",a[3]);
        MEM32(a[4])=s->data; MEM32(a[5])=a[3];
        if (a[6]) MEM32(a[6])=0;
        if (a[7]) MEM32(a[7])=0;
        RET(8,0);
    case BUFFER+0x30:
        if (voice(s)) RET(4,IDirectSoundBuffer_Play(voice(s),0,0,a[4]));
        s->looping=a[4]&1;
        s->until=clock_ms()+(s->fmt.nAvgBytesPerSec ? 1000ull*s->size/s->fmt.nAvgBytesPerSec : 0);
        RET(4,0);
    case BUFFER+0x34:
        if (voice(s)) RET(2,IDirectSoundBuffer_SetCurrentPosition(voice(s),a[2]));
        RET(2,a[2] ? E_INVALIDARG : 0);
    case BUFFER+0x38: memcpy(&s->fmt,PTR(a[2]),16); RET(2,0);
    case BUFFER+0x3c: RET(2,voice(s) ? IDirectSoundBuffer_SetVolume(voice(s),a[2]) : DSERR_CONTROLUNAVAIL);
    case BUFFER+0x40: RET(2,voice(s) ? IDirectSoundBuffer_SetPan(voice(s),a[2]) : DSERR_CONTROLUNAVAIL);
    case BUFFER+0x44: RET(2,voice(s) ? IDirectSoundBuffer_SetFrequency(voice(s),a[2]) : DSERR_CONTROLUNAVAIL);
    case BUFFER+0x48:
        if (voice(s)) RET(1,IDirectSoundBuffer_Stop(voice(s)));
        s->looping=s->until=0; RET(1,0);
    case BUFFER+0x4c: upload(s); RET(5,0);
    default: fail("media method",id);
    }
}
