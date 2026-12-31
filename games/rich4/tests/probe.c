/* Standalone verifier. Only linked against the private lifted chunks, never the player. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <io.h>
#include <fcntl.h>
#include <setjmp.h>
#include "recomp_types.h"
#undef RECOMP_TRACE
#include "table.c"

typedef uint32_t u32;
u32 g_eax, g_ecx, g_edx, g_ebx, g_esp, g_ebp, g_esi, g_edi, g_cur_func;
u32 g_fs_base, g_gs_base, g_icall_trace[ICALL_TRACE_SIZE], g_icall_from[ICALL_TRACE_SIZE];
u32 g_icall_trace_idx, g_icall_count;
double g_st[8];
int g_fp_top;
uint16_t g_fpu_cw, g_seg_cs, g_seg_ds, g_seg_es, g_seg_fs, g_seg_gs, g_seg_ss;
ptrdiff_t g_mem_base;
static jmp_buf boundary;
static u32 entry, owner, target, returned;
static recomp_ehframe_t *frames;

void recomp_eh_push(recomp_ehframe_t *f) { f->prev = frames; frames = f; }
void recomp_eh_pop(recomp_ehframe_t *f) {
    if (frames != f) abort();
    frames = f->prev;
}

void recomp_trace_enter(u32 va) {
    if (entry) {
        target = g_alias_entry ? g_alias_entry : va;
        longjmp(boundary, 1);
    }
    owner = va;
    entry = g_alias_entry ? g_alias_entry : va;
}

static void interrupt(u32 code, u32 va) {
    if (code != 0xc0000005 || MEM16(va) != 0x06cd) abort();
    target = va;
    returned = 2;
    longjmp(boundary, 1);
}
static void transfer(void) { longjmp(boundary, 1); }
recomp_func_t recomp_lookup_manual(u32 va) { return NULL; }
recomp_func_t recomp_lookup(u32 va) { target = va; return transfer; }
recomp_func_t recomp_lookup_import(u32 va) { return recomp_lookup(va); }

enum { LOW = 0x10000, LIMIT = 0x600000, PAGE = 4096, BASE = 0x400000, IMAGE_SIZE = 0xa6000 };
static unsigned char initial[LIMIT];
static unsigned char *mem;
static void *pages[LIMIT / PAGE];

static void run(u32 index) {
    entry = target = g_alias_entry = returned = 0;
    frames = NULL;
    if (!setjmp(boundary)) {
        recomp_dispatch_table[index].func();
        returned = 1;
    }
    if (entry != recomp_dispatch_table[index].address) abort();
}

static void read_exact(void *p, size_t n) {
    if (fread(p, 1, n, stdin) != n) abort();
}

int main(int argc, char **argv) {
    recomp_trap_hook = interrupt;
    SetErrorMode(SEM_NOGPFAULTERRORBOX | SEM_FAILCRITICALERRORS);
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
    if (argc != 2) return 2;
    FILE *f = fopen(argv[1], "rb");
    if (!f || fread(initial + BASE, 1, IMAGE_SIZE, f) != IMAGE_SIZE || fgetc(f) != EOF) return 3;
    fclose(f);
    mem = VirtualAlloc(NULL, 1ull << 32, MEM_RESERVE | MEM_WRITE_WATCH, PAGE_NOACCESS);
    if (!mem || !VirtualAlloc(mem + LOW, LIMIT - LOW, MEM_COMMIT, PAGE_READWRITE)) return 4;
    g_mem_base = (ptrdiff_t)mem;
    memcpy(mem + LOW, initial + LOW, LIMIT - LOW);

    if (ResetWriteWatch(mem + LOW, LIMIT - LOW)) return 8;
    u32 index;
    while (fread(&index, sizeof index, 1, stdin)) {
        u32 in[11];
        read_exact(in, sizeof in);
        if (index >= recomp_dispatch_count || in[9] > 7 || in[10] > 4096) return 5;
        g_eax = in[0]; g_ecx = in[1]; g_edx = in[2]; g_ebx = in[3];
        g_esp = in[4]; g_ebp = in[5]; g_esi = in[6]; g_edi = in[7];
        g_flag_k = FK_EFLAGS; g_flag_a = in[8]; g_flag_b = 0; g_flag_cf = in[8] & 1;
        g_fp_top = in[9]; g_fpu_cw = 0x27f;
        memset(g_st, 0, sizeof g_st);
        memset(g_st_i64, 0, sizeof g_st_i64);
        for (int i = 0; i < g_fp_top; i++) g_st[i] = 1.0;
        g_seg_ds = g_seg_es = g_seg_ss = 0x10;
        g_seg_fs = 0xb;
        g_seg_gs = g_seg_cs = 0;
        g_fs_base = LOW;
        for (u32 i = 0; i < in[10]; i++) {
            u32 addr;
            read_exact(&addr, 4);
            if (addr < LOW || addr > LIMIT - 4 || (addr >= BASE - 3 && addr < 0x463000)) return 6;
            read_exact(mem + addr, 4);
        }
        run(index);
        ULONG_PTR n = ARRAYSIZE(pages);
        DWORD IMAGE_SIZE;
        if (GetWriteWatch(0, mem + LOW, LIMIT - LOW, pages, &n, &IMAGE_SIZE) || IMAGE_SIZE != PAGE) return 7;
        u32 out[] = {entry, owner, returned, target, g_eax, g_ecx, g_edx, g_ebx, g_esp, g_ebp, g_esi, g_edi,
            recomp_eflags(g_flag_k, g_flag_a, g_flag_b, g_flag_cf, 1), g_fp_top, g_fpu_cw, (u32)n};
        fwrite(out, sizeof out, 1, stdout);
        fwrite(g_st, sizeof g_st, 1, stdout);
        for (ULONG_PTR i = 0; i < n; i++) {
            u32 addr = (u32)((unsigned char *)pages[i] - mem);
            fwrite(&addr, 4, 1, stdout);
            fwrite(pages[i], PAGE, 1, stdout);
            memcpy(pages[i], initial + addr, PAGE);
        }
        if (ResetWriteWatch(mem + LOW, LIMIT - LOW)) return 8;
        fflush(stdout);
    }
    return 0;
}
