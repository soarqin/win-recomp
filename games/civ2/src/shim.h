#pragma once
#include "runtime_api.h"
#include <windows.h>
#include <mmsystem.h>

extern int civ_scenario_file(const char *, char *, int);
extern int civ_disc_path(const char *, char *, int);
extern HWND recomp_real_hwnd(uint16_t);
extern const char *recomp_installed_dir(const char *);
extern int recomp_map_guest_path(const char *, char *, int);

static inline uint16_t word(CPU *cpu, unsigned delta) {
    return mem_read16(cpu, cpu->ss, cpu->sp + 4 + delta);
}
static inline uint32_t arg(CPU *cpu, unsigned delta) {
    return word(cpu, delta) | ((uint32_t)word(cpu, delta + 2) << 16);
}
static inline void finish(CPU *cpu, unsigned bytes, uint32_t result) {
    cpu->ax = (uint16_t)result;
    cpu->dx = (uint16_t)(result >> 16);
    cpu->sp += 4 + bytes;
}
static inline void *guest(CPU *cpu, uint32_t ptr, size_t size) {
    uint32_t base = cpu->sel_base[ptr >> 16], addr = base + (uint16_t)ptr;
    if (!ptr || base == RECOMP_GUARD_BASE || addr < base || addr > cpu->mem_size ||
        size > cpu->mem_size - addr) return NULL;
    return cpu->mem + addr;
}
static inline int string16(CPU *cpu, uint32_t p, char *dst, unsigned capacity) {
    if (!p || !capacity) return 0;
    for (unsigned i = 0; i < capacity; i++) {
        const char *ch = guest(cpu, p + i, 1);
        if (!ch) break;
        if (!(dst[i] = *ch)) return 1;
    }
    dst[0] = '\0';
    return 0;
}
static inline int local_media(CPU *cpu, uint32_t p, char *dst, size_t size) {
    char src[256];
    if (!string16(cpu, p, src, sizeof src) || strstr(src, "..")) return 0;
    return civ_disc_path(src, dst, (int)size) || civ_scenario_file(src, dst, (int)size) ||
           (strlen(src) < 240 && recomp_map_guest_path(src, dst, (int)size));
}
