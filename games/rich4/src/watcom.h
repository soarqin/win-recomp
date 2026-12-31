#pragma once

/* Watcom's callbacks exchange a 108-byte FSAVE area. The pinned lift keeps a
 * contiguous stack of doubles, with ST(0) at index zero. */
static void rich4_fnsave(uint32_t addr) {
    if ((unsigned)g_fp_top > 8) abort();
    unsigned top = (8 - g_fp_top) & 7;
    uint16_t tags = 0xffff;
    memset((void *)ADDR(addr), 0, 108);
    MEM16(addr) = g_fpu_cw;
    MEM16(addr+4) = top << 11;
    for (int i=0; i<g_fp_top; i++) {
        int bit = ((top+i)&7)*2;
        int tag = g_st[i] == 0 ? 1 : isfinite(g_st[i]) ? 0 : 2;
        tags = (tags & ~(3 << bit)) | (tag << bit);
        fp_st80((uint8_t *)ADDR(addr+28+10*i), g_st[i]);
    }
    MEM16(addr+8) = tags;
    g_fpu_cw = 0x37f;
    g_fp_top = 0;
    memset(g_st, 0, sizeof g_st);
    memset(g_st_i64, 0, sizeof g_st_i64);
}

static void rich4_frstor(uint32_t addr) {
    unsigned top = (MEM16(addr+4) >> 11) & 7;
    unsigned tags = MEM16(addr+8);
    g_fpu_cw = MEM16(addr);
    g_fp_top = 0;
    memset(g_st_i64, 0, sizeof g_st_i64);
    for (int i=0; i<8; i++) {
        if (((tags >> (((top+i)&7)*2)) & 3) == 3) {
            g_st[i] = 0;
        } else {
            if (i != g_fp_top) abort();
            g_st[i] = fp_ld80((const uint8_t *)ADDR(addr+28+10*i));
            g_fp_top++;
        }
    }
}
