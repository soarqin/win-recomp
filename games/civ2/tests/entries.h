/* Verification only. Expose named and reviewed entries, never an arbitrary
 * selector, jump address or memory write supplied by the replay script. */
static int civ2_special(CPU *cpu, const char *event) {
    if (strcmp(event, "ship-preview")) return 0;
    /* CIV2-local 035 calls 057:005A with the negative player number on
     * the automatic display path. The ordinary F12 view passes +5 instead.
     * The DLLs occupy selectors 1..7. recomp_call_guest builds the far
     * frame and restores the interrupted CPU and Borland exception chains. */
    uint16_t owner = (uint16_t)-5;
    uint16_t sp = cpu->sp, bp = cpu->bp, ds = cpu->ds, ss = cpu->ss;
    fprintf(stderr, "[special] enter CIV2 057:005A owner=-5\n");
    uint16_t result = recomp_call_guest(7 + 57, 0x005a, &owner, 1);
    if (result != 1 || cpu->sp != sp || cpu->bp != bp || cpu->ds != ds || cpu->ss != ss) {
        fprintf(stderr, "[abort] ship preview failed or lost interrupted context\n");
        exit(45);
    }
    fprintf(stderr, "[special] return CIV2 057:005A ax=%04X\n", result);
    return 1;
}
