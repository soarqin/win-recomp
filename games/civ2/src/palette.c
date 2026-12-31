/* Host integration for clocks, scenario resources and save IO. */
#include <windows.h>
#include <stdio.h>
static const char *base_directory(void) {
    static char folder[MAX_PATH];
    if (!folder[0]) {
        DWORD n = GetCurrentDirectoryA(sizeof folder, folder);
        if (!n || n >= sizeof folder) exit(2);
    }
    return folder;
}
#undef RECOMP_DATA_DIR
#define RECOMP_DATA_DIR base_directory()
/* Freeze the BIOS and DOS date/time sampled for world creation in tests.
 * The game's random number generator and real player clock are unchanged. */
static void local_time(SYSTEMTIME *value) {
    if (getenv("WINPORT_TEST")) {
        *value = (SYSTEMTIME){1996, 5, 3, 1, 12, 0, 0, 0};
    } else {
        GetLocalTime(value);
    }
}
#define GetLocalTime local_time
/* Keep the pinned host's 16 ms replay clock without accelerating interactive
 * animation and AVI playback. USER and MMSYSTEM both call recomp_tick_ms. */
static DWORD game_ticks(void) {
    static DWORD ms;
    return getenv("WINPORT_TEST") && !getenv("WINPORT_REALTIME") ? (ms += 16) : GetTickCount();
}
#define GetTickCount game_ticks
#define USER_GETSYSTEMMETRICS virtual_metrics
#define KERNEL_OPENFILE host_open_file
extern int civ_scenario_file(const char *, char *, int);
static FILE *resource_file(const char *file, const char *mode) {
    char path[MAX_PATH];
    if (!strcmp(mode, "rb") && civ_scenario_file(file, path, sizeof path)) return fopen(path, mode);
    return fopen(file, mode);
}
#undef fopen
#define fopen resource_file
#ifdef RECOMP_PORTABLE_DESKTOP
#include "desktop/win16_gdi.h"
#else
#include "win16_impl.c"
#endif
#undef fopen
#ifdef RECOMP_PORTABLE_DESKTOP
#define fopen host_fopen
#endif
#undef USER_GETSYSTEMMETRICS
#undef KERNEL_OPENFILE

/* The original selects a larger menu on modern desktops. Limit the native
 * metrics probe to reference captures. No change to the system display. */
void USER_GETSYSTEMMETRICS(CPU *cpu) {
    uint16_t id = a16(cpu, 0);
    if (getenv("WINPORT_TEST") && getenv("WINPORT_REFERENCE") &&
        (id == SM_CXSCREEN || id == SM_CYSCREEN || id == SM_CXFULLSCREEN || id == SM_CYFULLSCREEN)) {
        cpu->ax = (uint16_t)GetSystemMetrics(id);
        ret(cpu, 2);
        return;
    }
    virtual_metrics(cpu);
}

extern int civ_disc_path(const char *, char *, int);
void KERNEL_OPENFILE(CPU *cpu) {
    char name[192], path[MAX_PATH];
    read_asciiz(cpu, a16(cpu, 8), a16(cpu, 6), name, sizeof name);
    if (!(a16(cpu, 0) & OF_EXIST) || !civ_disc_path(name, path, sizeof path)) {
        host_open_file(cpu);
        return;
    }
    DWORD attr = GetFileAttributesA(path);
    cpu->ax = (attr != INVALID_FILE_ATTRIBUTES && !(attr & FILE_ATTRIBUTE_DIRECTORY)) ? 1 : 0xffff;
    fprintf(stderr, "[disc] probe %s result=%04x\n", name, cpu->ax);
    ret(cpu, 10);
}
#undef GetLocalTime
#undef GetTickCount

/* The Borland run time uses INT 21h, not _lwrite, to create and update a
 * saved game. Use the host's file table so its seek and close still work. */
extern int civ_save_path(const char *, char *, size_t);
int civ_io(CPU *cpu) {
    static FILE *writer;
    if (cpu->ah == 0x3c) {
        char name[260], path[512];
        read_asciiz(cpu, cpu->ds, cpu->dx, name, sizeof name);
        const char *leaf = strrchr(name, '\\');
        leaf = leaf ? leaf + 1 : name;
        fprintf(stderr, "[create] %s\n", name);
        const char *ext = strrchr(leaf, '.');
        int allowed = !strpbrk(leaf, "/:") && ext &&
                      (!_stricmp(ext, ".sav") || !_stricmp(leaf, "HALLFAME.DAT"));
        int choice = allowed ? civ_save_path(name, path, sizeof path) : -1;
        if (choice == 0 && strchr(name, '\\') && _strnicmp(name, "C:\\CIV2\\", 8)) choice = -1;
        if (choice == 0 && strlen(name) > 8 && strchr(name + 8, '\\')) choice = -1;
        if (allowed && (choice > 0 || (choice == 0 &&
                snprintf(path, sizeof path, "%s/%s", DATA_DIR, leaf) < sizeof path))) {
            DWORD attr = GetFileAttributesA(path);
            if (attr == INVALID_FILE_ATTRIBUTES || !(attr & FILE_ATTRIBUTE_REPARSE_POINT)) {
                FILE *f = fopen(path, "w+b");
                if (f && (cpu->ax = lfile_add(f)) != 0xffff) {
                    writer = f;
                    cpu->flags &= ~FLAG_CF;
                    return 1;
                }
            }
        }
        cpu->ax = 5;
        cpu->flags |= FLAG_CF;
        return 1;
    }
    if (writer && lfile(cpu->bx) == writer) {
        if (cpu->ah == 0x3e) writer = NULL;
        if (cpu->ah == 0x40) {
            unsigned i = 0;
            while (i < cpu->cx && fputc(mem_read8(cpu, cpu->ds, cpu->dx + i), writer) != EOF) i++;
            cpu->ax = (uint16_t)i;
            cpu->flags &= ~FLAG_CF;
            return 1;
        }
    }
    return 0;
}

/* Each growing 8-bit WinG bitmap otherwise leaves a slightly smaller, unusable
 * block in the Win16 free list on every mouse move. */
int civ_resize_space(CPU *cpu, unsigned bytes) {
    if (!bytes || bytes > 3 * 1024 * 1024) return 0;
    for (int i = 0; i < fl_n; ++i)
        if (fl_size[i] >= bytes) return 1;
    if (fl_n == MAX_FREE || cpu->heap_next >= cpu->heap_end) return 0;
    unsigned capacity = 512 * 1024;
    while (capacity < bytes) capacity *= 2;
    if (capacity > 3 * 1024 * 1024) capacity = 3 * 1024 * 1024;
    if (cpu->heap_end - cpu->heap_next < capacity + 2 * 1024 * 1024) return 0;
    uint16_t sel = galloc(cpu, capacity);
    if (!sel) return 0;
    gfree(cpu, sel);
    return 1;
}
