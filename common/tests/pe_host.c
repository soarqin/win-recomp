/* A portable host for the arithmetic PE fixture. No Windows services. */
#include "recomp_types.h"

uint32_t g_eax, g_ecx, g_edx, g_esp, g_ebx, g_esi, g_edi, g_ebp, g_cur_func;
uint32_t g_icall_trace[ICALL_TRACE_SIZE], g_icall_from[ICALL_TRACE_SIZE], g_icall_trace_idx, g_icall_count;
ptrdiff_t g_mem_base;
extern void winport_entry(void);

/* An alias must stay inside the owner's local switch. No other calls are legal. */
recomp_func_t recomp_lookup(uint32_t va) { abort(); }
recomp_func_t recomp_lookup_manual(uint32_t va) { abort(); }
recomp_func_t recomp_lookup_import(uint32_t va) { abort(); }

int main(void) {
    uint32_t stack[2] = {0, 11};
    g_mem_base = (ptrdiff_t)(uintptr_t)stack - 0x1000;
    if (recomp_dispatch_count != 2 || recomp_dispatch_table[0].address != 0x401000 ||
        recomp_dispatch_table[1].address != 0x401004) return 1;
    /* Enter at IMUL twice, skipping the stack load. Trace the alias only once. */
    for (int i = 0; i < 2; ++i) {
        g_esp = 0x1000;
        g_eax = 5;
        recomp_dispatch_table[1].func();
        if (g_eax != 38 || g_esp != 0x1004 || g_alias_entry) return 2;
    }
    g_esp = 0x1000;
    winport_entry();
    if (g_eax != 80 || g_esp != 0x1004) return 3;
    puts("PE32 alias, entry, register result and return stack passed");
    return 0;
}
