/* A portable host for the arithmetic PE fixture. No Windows services. */
#include "recomp_types.h"

uint32_t g_eax, g_ecx, g_edx, g_esp, g_ebx, g_esi, g_edi, g_ebp, g_cur_func;
ptrdiff_t g_mem_base;
extern void winport_entry(void);

int main(void) {
    uint32_t stack[2] = {0, 11};
    g_mem_base = (ptrdiff_t)(uintptr_t)stack - 0x1000;
    g_esp = 0x1000;
    if (recomp_dispatch_count != 1 || recomp_dispatch_table[0].address != 0x401000) return 1;
    winport_entry();
    if (g_eax != 80 || g_esp != 0x1004) return 2;
    puts("PE32 entry, register result and return stack passed");
    return 0;
}
