#include "runtime_api.h"
#include "recomp_game.h"
#include <windows.h>
#ifndef _WIN32
#include "desktop/desktop.h"
#endif

static void start(CPU *cpu) {
    (void)cpu;
    /* A modal popup precedes the first ShowWindow of the main frame. */
    _putenv("RECOMP_DESKTOP=1");
    char dir[MAX_PATH];
    DWORD n = GetModuleFileNameA(NULL, dir, sizeof dir);
    char *slash = (n && n < sizeof dir) ? strrchr(dir, 92) : NULL;
    if (!slash) exit(2);
    *slash = 0;
    if (!SetCurrentDirectoryA(dir)) exit(2);
#ifndef _WIN32
    desktop_configure("Civilization II", 640, 480, "CP936");
    extern uint32_t recomp_guest_color(uint32_t);
    desktop_set_palette(recomp_guest_color);
#endif
    _putenv("RECOMP_DISPATCH_STRICT=1");
    if (getenv("WINPORT_TEST")) {
#ifdef _WIN32
        char key[64];
        snprintf(key, sizeof key, "WinPort-%lu", (unsigned long)GetCurrentProcessId());
        HDESK desk = CreateDesktopExA(key, NULL, NULL, 0, GENERIC_ALL, NULL, 8192, NULL);
        if (!desk || !SetThreadDesktop(desk)) {
            fprintf(stderr, "Cannot isolate desktop (%lu)\n", GetLastError());
            exit(2);
        }
#endif
        /* The new input queue can inherit a held modifier from the launching desktop. */
        BYTE keys[256] = {0};
        if (!SetKeyboardState(keys)) exit(38);
    }
}

void WING_WINGCREATEDC(CPU *);
void WING_WINGRECOMMENDDIBFORMAT(CPU *);
void WING_WINGCREATEBITMAP(CPU *);
void WING_WINGGETDIBPOINTER(CPU *);
void WING_WINGGETDIBCOLORTABLE(CPU *);
void WING_WINGSETDIBCOLORTABLE(CPU *);
void WING_WINGSTRETCHBLT(CPU *);
void WING_WINGBITBLT(CPU *);

/* These two GDI objects aren't supported by this host. Return NULL and
 * consume the original WinG far frame including its PASCAL arguments. */
static void half_palette(CPU *cpu) { cpu->ax = 0; cpu->sp += 4; }
static void half_brush(CPU *cpu) { cpu->ax = 0; cpu->sp += 12; }

static const struct { const char *name; void (*call)(CPU *); } wing[] = {
    {"WinGCreateDC", WING_WINGCREATEDC},
    {"WinGRecommendDIBFormat", WING_WINGRECOMMENDDIBFORMAT},
    {"WinGCreateBitmap", WING_WINGCREATEBITMAP},
    {"WinGGetDIBPointer", WING_WINGGETDIBPOINTER},
    {"WinGGetDIBColorTable", WING_WINGGETDIBCOLORTABLE},
    {"WinGSetDIBColorTable", WING_WINGSETDIBCOLORTABLE},
    {"WinGCreateHalftonePalette", half_palette},
    {"WinGCreateHalftoneBrush", half_brush},
    {"WinGStretchBlt", WING_WINGSTRETCHBLT},
    {"WinGBitBlt", WING_WINGBITBLT},
};

static void call_wing(CPU *cpu, uint16_t index) {
    wing[index].call(cpu);
}

/* The guest CPU is a 486-class processor, independent of the build host.
 * CPUID16 ordinal 1 has no stack arguments. */
static void processor(CPU *cpu, uint16_t unused) {
    (void)unused;
    cpu->ax = 4;
    cpu->dx = 0;
    cpu->sp += 4;
}

static int resolve(uint16_t handle, const char *name, int ordinal, uint16_t *seg, uint16_t *off) {
    (void)handle;
    (void)ordinal;
    if (!name) return 0;
    if (!_stricmp(name, "wincpuid")) {
        uint32_t p = recomp_host_thunk(processor, 0);
        *seg = (uint16_t)(p >> 16);
        *off = (uint16_t)p;
        return p != 0;
    }
    for (unsigned i = 0; i < sizeof wing / sizeof *wing; i++) {
        if (_stricmp(name, wing[i].name)) continue;
        uint32_t p = recomp_host_thunk(call_wing, (uint16_t)i);
        *seg = (uint16_t)(p >> 16);
        *off = (uint16_t)p;
        return p != 0;
    }
    return 0;
}

const RecompGame recomp_game = {
    .title = "Civ2",
    .guest_dir = "C:\\CIV2",
    .ini_fallbacks = { "CIV.INI", "CIV2.INI", "WIN.INI" },
    .real_windows = 1,
    .custom_controls = 1,  /* Borland derives its own Edit, ListBox and ComboBox. */
    .real_clock = 1,
    .create_message = 1,
    .destroy_message = 1,
    .resource_tags = 2,
    .wing_screen_palette = 1,
    .static_colors = 1,
    .proc_address = resolve,
    .start = start,
};
