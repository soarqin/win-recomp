#include "desktop.h"
#define USER_SELECTPALETTE host_select_palette
#include "win16_impl.c"
#undef USER_SELECTPALETTE

void USER_SELECTPALETTE(CPU *cpu) {
    uint8_t previous[256 * 4];
    memcpy(previous, recomp_screen_palette(), sizeof previous);
    host_select_palette(cpu);
    if (memcmp(previous, recomp_screen_palette(), sizeof previous)) desktop_palette_changed();
}
