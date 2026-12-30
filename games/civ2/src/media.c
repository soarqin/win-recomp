/* Read-only Win16 MMIO marshaling. Keep native handles outside guest memory.
 * MMCKINFO contains five 32-bit fields and has the same layout on both sides. */
#include "shim.h"

enum { STREAMS = 16, BLOCK = 8192 };
typedef struct {
    HMMIO file;
    uint16_t buffer;
} Reader;
static Reader readers[STREAMS];

static Reader *reader(unsigned handle) {
    return handle && handle <= STREAMS && readers[handle - 1].file ? &readers[handle - 1] : NULL;
}

void MMSYSTEM_MMIOOPEN(CPU *cpu) {
    char path[512];
    if (local_media(cpu, arg(cpu, 8), path, sizeof path)) {
        for (int i = 0; i < STREAMS; i++) {
            if (readers[i].file) continue;
            readers[i].file = mmioOpenA(path, NULL, MMIO_READ | MMIO_DENYWRITE);
            if (readers[i].file) {
                fprintf(stderr, "[audio] open %s\n", path);
                finish(cpu, 12, i + 1);
                return;
            }
            break;
        }
    }
    finish(cpu, 12, 0);
}

void MMSYSTEM_MMIOCLOSE(CPU *cpu) {
    Reader *r = reader(word(cpu, 2));
    MMRESULT ret = r ? mmioClose(r->file, 0) : MMSYSERR_INVALHANDLE;
    if (r) r->file = NULL;
    finish(cpu, 4, ret);
}

void MMSYSTEM_MMIODESCEND(CPU *cpu) {
    Reader *r = reader(word(cpu, 10));
    MMCKINFO *target = guest(cpu, arg(cpu, 6), sizeof(MMCKINFO));
    MMCKINFO *parent = guest(cpu, arg(cpu, 2), sizeof(MMCKINFO));
    MMCKINFO chunk, container;
    if (parent) memcpy(&container, parent, sizeof container);
    if (target) memcpy(&chunk, target, sizeof chunk);
    MMRESULT ret = r && target ? mmioDescend(r->file, &chunk, parent ? &container : NULL,
                                             word(cpu, 0)) : MMSYSERR_INVALPARAM;
    if (!ret) memcpy(target, &chunk, sizeof chunk);
    finish(cpu, 12, ret);
}

void MMSYSTEM_MMIOASCEND(CPU *cpu) {
    Reader *r = reader(word(cpu, 6));
    MMCKINFO chunk;
    void *target = guest(cpu, arg(cpu, 2), sizeof chunk);
    if (target) memcpy(&chunk, target, sizeof chunk);
    chunk.dwFlags = 0;
    finish(cpu, 8, r && target ? mmioAscend(r->file, &chunk, 0) : MMSYSERR_INVALPARAM);
}

void MMSYSTEM_MMIOREAD(CPU *cpu) {
    Reader *r = reader(word(cpu, 8));
    LONG size = (LONG)arg(cpu, 0);
    char *buf = guest(cpu, arg(cpu, 4), size);
    finish(cpu, 10, r && buf ? mmioRead(r->file, buf, size) : -1);
}

void MMSYSTEM_MMIOSEEK(CPU *cpu) {
    Reader *r = reader(word(cpu, 6));
    finish(cpu, 8, r ? mmioSeek(r->file, (LONG)arg(cpu, 2), word(cpu, 0)) : -1);
}

static void buffer_info(CPU *cpu, int advance) {
    unsigned h = word(cpu, 6);
    Reader *r = reader(h);
    uint32_t ptr = arg(cpu, 2);
    uint8_t *info = guest(cpu, ptr, 66);
    if (!r || !info) { finish(cpu, 8, MMSYSERR_INVALPARAM); return; }
    if (!r->buffer) r->buffer = cpu_alloc_selector(cpu, BLOCK);
    uint32_t data = (uint32_t)r->buffer << 16;
    char *buf = guest(cpu, data, BLOCK);
    LONG at = mmioSeek(r->file, 0, SEEK_CUR);
    LONG count = !buf || at < 0 ? -1 : advance ? mmioRead(r->file, buf, BLOCK) : 0;
    if (count < 0) { finish(cpu, 8, MMIOERR_CANNOTREAD); return; }
    memset(info, 0, 66);
    uint16_t seg = ptr >> 16, off = (uint16_t)ptr;
    mem_write32(cpu, seg, off, MMIO_ALLOCBUF);
    mem_write32(cpu, seg, off + 16, BLOCK);
    mem_write32(cpu, seg, off + 20, data);
    mem_write32(cpu, seg, off + 24, data);
    mem_write32(cpu, seg, off + 28, data + count);
    mem_write32(cpu, seg, off + 32, data + BLOCK);
    mem_write32(cpu, seg, off + 36, at);
    mem_write32(cpu, seg, off + 40, at + count);
    mem_write16(cpu, seg, off + 64, h);
    finish(cpu, 8, 0);
}
void MMSYSTEM_MMIOGETINFO(CPU *cpu) { buffer_info(cpu, 0); }
void MMSYSTEM_MMIOADVANCE(CPU *cpu) { buffer_info(cpu, 1); }

void MMSYSTEM_MCIGETDEVICEID(CPU *cpu) {
    char name[128];
    finish(cpu, 4, string16(cpu, arg(cpu, 0), name, sizeof name) ? mciGetDeviceIDA(name) : 0);
}
static uint32_t driver_data[65536];
void MMSYSTEM_MCIGETDRIVERDATA(CPU *cpu) { finish(cpu, 2, driver_data[word(cpu, 0)]); }
void MMSYSTEM_MCISETDRIVERDATA(CPU *cpu) {
    driver_data[word(cpu, 4)] = arg(cpu, 0);
    finish(cpu, 6, 1);
}
