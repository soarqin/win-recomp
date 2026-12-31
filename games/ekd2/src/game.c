#include "runtime_api.h"
#include "recomp_game.h"
#include <windows.h>

static void start(CPU *cpu) {
    char dir[MAX_PATH];
    DWORD n = GetModuleFileNameA(NULL, dir, sizeof dir);
    char *slash = n && n < sizeof dir ? strrchr(dir, '\\') : NULL;
    if (!slash) exit(2);
    *slash = 0;
    if (!SetCurrentDirectoryA(dir)) exit(2);
    _putenv("RECOMP_DISPATCH_STRICT=1");
    _putenv("RECOMP_DESKTOP=1");
    if (getenv("WINPORT_TEST")) {
        _putenv("RECOMP_CURSOR=0,0");
        _putenv("RECOMP_FILE=ROUND.E2S");
        _putenv("PCRECOMP_MUTE=1");
        char key[64];
        snprintf(key, sizeof key, "Ekd2-%lu", (unsigned long)GetCurrentProcessId());
        HDESK desk = CreateDesktopA(key, NULL, NULL, 0, GENERIC_ALL, NULL);
        BYTE keys[256] = {0};
        if (!desk || !SetThreadDesktop(desk) || !SetKeyboardState(keys)) exit(2);
    }
}

const RecompGame recomp_game = {
    .title = "EKD2",
    .guest_dir = "C:\\EKD2",
    .real_windows = 1,
    .real_clock = 1,
    .create_message = 1,
    .destroy_message = 1,
    .start = start,
};

extern int ekd2_dos(CPU *);
int recomp_game_int21(CPU *cpu) { return ekd2_dos(cpu); }
