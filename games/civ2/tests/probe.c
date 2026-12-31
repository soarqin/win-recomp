/* Link the player's segment objects, but never enter a callee or a host API. */
#include "segments.h"
#include <setjmp.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

const char *g_fn_ring[RECOMP_FN_RING_SIZE];
unsigned g_fn_ring_pos;
int g_fncount = 1, g_watch_ds;
uint16_t g_wsel;
static CPU cpu;
static jmp_buf boundary;
static const char *first, *target;
static char address[40];
static uint32_t bases[65536];

static void stop(const char *name) {
    target = name;
    longjmp(boundary, 1);
}

void recomp_fn_hit(const char *name) {
    if (first) stop(name);
    first = name;
}

void dispatch_far(CPU *c, uint16_t seg, uint16_t off) {
    snprintf(address, sizeof address, "seg%03u_%04X", seg, off);
    stop(address);
}

void dispatch_near(CPU *c, uint16_t seg, uint16_t off) { dispatch_far(c, seg, off); }
void int_handler(CPU *c, int n) {
    snprintf(address, sizeof address, "int%02X", n);
    stop(address);
}
void dos_int21(CPU *c) { int_handler(c, 0x21); }
void bios_int10(CPU *c) { int_handler(c, 0x10); }
void bios_int16(CPU *c) { int_handler(c, 0x16); }
void recomp_div0(const char *why) { stop("fault"); }
void recomp_unreachable(const char *seg, unsigned off) { stop("unreachable"); }
void recomp_sel_write(uint16_t s, uint16_t off, uint16_t value) { stop("watch"); }

#define IMPORT(name) void name(CPU *c) { stop(#name); }
#include "imports.inc"

#ifdef _WIN32
__declspec(dllexport)
#endif
const char *probe(uint32_t *regs, uint8_t *memory, double *fp) {
    if (!bases[1])
        for (unsigned i = 0; i < 65536; ++i) bases[i] = i * 16;
    memset(&cpu, 0, sizeof cpu);
    cpu.sel_base = bases;
    cpu.mem = memory;
    cpu.mem_size = 0x110000;
    cpu.fpu_control = 0x37f;
    memcpy(cpu.st, fp, sizeof cpu.st);
    _Static_assert(offsetof(CPU, cs) == 8 * sizeof(uint32_t), "Unexpected Win16 registers");
    memcpy(&cpu, regs, offsetof(CPU, cs));
    cpu.cs = regs[8]; cpu.ds = regs[9]; cpu.es = regs[10]; cpu.ss = regs[11];
    cpu.fs = regs[12]; cpu.gs = regs[13]; cpu.flags = regs[14]; cpu.ip = regs[15];
    first = NULL;
    target = "return";
    if (!setjmp(boundary) && !recomp_dispatch_lookup(&cpu, cpu.cs, cpu.ip)) return "missing";
    char expected[24];
    snprintf(expected, sizeof expected, "seg%03u_%04X", regs[8], regs[15]);
    if (!first || strcmp(first, expected)) return "wrong-entry";
    memcpy(regs, &cpu, offsetof(CPU, cs));
    regs[8] = cpu.cs; regs[9] = cpu.ds; regs[10] = cpu.es; regs[11] = cpu.ss;
    regs[12] = cpu.fs; regs[13] = cpu.gs; regs[14] = cpu.flags;
    memcpy(fp, cpu.st, sizeof cpu.st);
    regs[16] = cpu.fpu_control;
    regs[17] = cpu.fpu_status | (cpu.fpu_top << 11);
    return target;
}
