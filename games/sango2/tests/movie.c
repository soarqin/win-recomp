#include "host.h"
#include "recomp_funcs.h"

/* Both ending callers push 0, then a fixed path, call the same cdecl player and pop eight bytes. */
void check_ending_movies(void) {
    static int checked;
    if (checked || !testing || !getenv("WINPORT_SPECIAL")) return;
    checked = 1;
    const u32 names[] = {0x48de6c, 0x48de78};
    u32 sp = g_esp, proc = g_cur_func, cx = g_ecx, dx = g_edx;
    u32 bp = g_ebp, bx = g_ebx, si = g_esi, di = g_edi;
    for (int i = 0; i < 2; ++i) {
        fprintf(stderr, "[special] enter 004308F8 %s\n", STR(names[i]));
        g_esp -= 12;
        MEM32(g_esp) = RECOMP_RETADDR;
        MEM32(g_esp + 4) = names[i];
        MEM32(g_esp + 8) = 0;
        sub_004308F8();
        g_esp += 8;
        if (sp != g_esp || bp != g_ebp || bx != g_ebx || si != g_esi || di != g_edi)
            fail("movie calling convention", names[i]);
    }
    g_cur_func = proc;
    g_ecx = cx;
    g_edx = dx;
}
