/* Negative selectors of the original CRT x87 division dispatch. Verification only. */
#include "host.h"
#include <setjmp.h>

static jmp_buf caught;
static u32 arm;
static void on_interrupt(u32 code, u32 pc) {
    if (code != EXCEPTION_ACCESS_VIOLATION || pc != arm + 3 || g_cur_func != arm ||
        MEM16(pc) != 0x06cd) fail("unexpected division interrupt", pc);
    longjmp(caught, 1);
}

void verify_event(const char *event) {
    if (strcmp(event, "check-division-arms")) fail("unknown event", tick);
    static const u32 expected[] = {
        0x4766aa, 0x4766b5, 0x4766ee, 0x476709, 0x47677e, 0x47679d, 0x476822, 0x476841,
        0x4768c6, 0x4768e5, 0x47696a, 0x476989, 0x476a0e, 0x476a2d, 0x476ab2, 0x476ad1
    };
    static const BYTE caller[] = {0x83,0xec,0x2c,0x83,0xe0,0x3f,0xff,0x24,0x85,0x2e,0x58,0x4a,0};
    if (!testing || !getenv("WINPORT_SPECIAL") || memcmp(PTR(0x476697), caller, sizeof caller))
        fail("division table caller", 0x476697);
    void (*previous)(u32, u32) = recomp_trap_hook;
    u32 sp = g_esp, proc = g_cur_func, old = g_eax, ret = MEM32(sp);
    u32 k = g_flag_k, a = g_flag_a, b = g_flag_b, cf = g_flag_cf;
    u32 regs[] = {g_ecx, g_edx, g_ebx, g_ebp, g_esi, g_edi};
    BYTE saved[44];
    memcpy(saved, PTR(sp - sizeof saved), sizeof saved);
    recomp_trap_hook = on_interrupt;
    for (u32 i = 0; i < ARRAYSIZE(expected); i++) {
        u32 selector = (i / 2) * 8 + (i % 2) * 2 + 1;
        arm = MEM32(0x4a582e + selector * 4);
        if (arm != expected[i] || MEM32(arm) != 0xcd2cc483 || MEM8(arm + 4) != 6)
            fail("division table entry", arm);
        recomp_func_t fn = recomp_lookup(arm);
        if (!fn) fail("missing division entry", arm);
        g_esp = sp - 44;
        g_eax = selector;
        memset(PTR(g_esp), 0xa5, 44);
        if (!setjmp(caught)) {
            fn();
            fail("division selector returned", selector);
        }
        if (g_esp != sp || MEM32(sp) != ret || g_eax != selector ||
            memcmp(regs, (u32[]){g_ecx, g_edx, g_ebx, g_ebp, g_esi, g_edi}, sizeof regs) ||
            g_flag_k != FK_ADD || g_flag_a != sp - 44 || g_flag_b != 44 || g_flag_cf)
            fail("division context", arm);
        for (u32 j = sp - 44; j < sp; j++)
            if (MEM8(j) != 0xa5) fail("division scratch write", j);
        fprintf(stderr, "[special] enter %08X selector %u handled INT 6 at %08X\n", arm, selector, arm+3);
    }
    memcpy(PTR(sp - sizeof saved), saved, sizeof saved);
    recomp_trap_hook = previous;
    g_cur_func = proc;
    g_eax = old;
    g_flag_k = k; g_flag_a = a; g_flag_b = b; g_flag_cf = cf;
}
