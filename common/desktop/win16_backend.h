/* Keep PALETTEINDEX values in brushes until the target DC draws with them. */
#include "desktop.h"
#define recomp_guest_color logical_color
#include "win32_backend.c"
#undef recomp_guest_color
uint32_t logical_color(uint32_t color) { return color; }
