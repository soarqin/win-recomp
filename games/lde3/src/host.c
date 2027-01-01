#include "host.h"
#include <commctrl.h>

int testing;
static void probe_cpu(void) {
    if (MEM32(g_ebp - 8) != g_ebp - 12 || MEM32(g_ebp - 12) != 0x00c3a20f) exit(12);
    CPUID_impl(g_eax, g_ebx, g_ecx, g_edx);
    g_esp += 4;
}

recomp_func_t recomp_lookup_manual(uint32_t va) {
    if (g_cur_func != 0x5090d0) return NULL;
    if (va < 0x10000 || IsBadReadPtr((void *)va, 4) || MEM32(va) != 0x00c3a20f) exit(12);
    return probe_cpu;
}

static HMODULE WINAPI local_GetModuleHandleA(LPCSTR name) {
    return !name || !_stricmp(name, "lde3.exe") ? (HMODULE)IMAGE_BASE : GetModuleHandleA(name);
}

static DWORD WINAPI local_GetModuleFileNameA(HMODULE module, LPSTR dest, DWORD len) {
    if (module && (uintptr_t)module != IMAGE_BASE) return GetModuleFileNameA(module, dest, len);
    return GetFullPathNameA("mem_image.bin", len, dest, NULL);
}

static HMODULE WINAPI local_LoadLibraryA(LPCSTR name) {
    if (testing) fprintf(stderr, "[module] %s\n", name);
    if (!_stricmp(name, "COMCTL32.DLL") || !_stricmp(name, "USER32.DLL") ||
        !_stricmp(name, "KERNEL32.DLL") || !_stricmp(name, "GDI32.DLL"))
        return LoadLibraryExA(name, NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    SetLastError(ERROR_MOD_NOT_FOUND);
    return NULL;
}

static BOOL WINAPI local_ShellExecuteExA(void *info) {
    if (testing) fprintf(stderr, "[shell] disabled\n");
    SetLastError(ERROR_ACCESS_DISABLED_BY_POLICY);
    return FALSE;
}

static UINT WINAPI local_WinExec(LPCSTR cmd, UINT show) { return ERROR_ACCESS_DENIED; }

static void *WINAPI local_InternetOpenA(LPCSTR agent, DWORD type, LPCSTR proxy, LPCSTR except, DWORD flags) {
    if (testing) fprintf(stderr, "[internet] disabled\n");
    SetLastError(ERROR_NETWORK_UNREACHABLE);
    return NULL;
}

static UINT_PTR WINAPI local_socket(int family, int type, int protocol) {
    if (testing) fprintf(stderr, "[socket] disabled\n");
    SetLastError(10050);
    return (UINT_PTR)-1;
}

static void *WINAPI local_gethostbyname(const char *name) {
    SetLastError(11001);
    return NULL;
}

static int startup_error(const char *message) {
    if (testing) fprintf(stderr, "[startup] %s\n", message);
    else MessageBoxA(NULL, message, "LDE3", MB_ICONERROR | MB_OK);
    return 2;
}

static DWORD WINAPI run(void *arg) {
    InitCommonControls();
    native32_init();
    native32_set_command_line("lde3.exe");
    if (GetACP() != 936) native32_set_codepage(936);
    if (!native32_map("mem_image.bin", IMAGE_BASE)) return startup_error("Cannot map mem_image.bin");
    if (!storage_init()) return startup_error("Check the local lde3.cfg, lde3.ini and saves directory.");
    REDIRECT(GetModuleHandleA);
    REDIRECT(GetModuleFileNameA);
    REDIRECT(LoadLibraryA);
    REDIRECT(ShellExecuteExA);
    REDIRECT(WinExec);
    REDIRECT(InternetOpenA);
    REDIRECT(socket);
    REDIRECT(gethostbyname);
    if (testing) replay_setup();
    if (native32_bind(IMAGE_BASE, NULL, 0)) return 3;
    native32_local_unwind2();
    native32_call_guest(0x585b90, 0, NULL);
    return g_eax;
}

int WINAPI WinMain(HINSTANCE h, HINSTANCE prev, LPSTR cmd, int show) {
    char path[MAX_PATH];
    DWORD n = GetModuleFileNameA(NULL, path, sizeof path);
    if (!n || n >= sizeof path || !strrchr(path, '\\')) return 1;
    *strrchr(path, '\\') = 0;
    if (!SetCurrentDirectoryA(path) || !SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32)) return 1;
    testing = getenv("WINPORT_TEST") && !strcmp(cmd, "--replay input.txt");
    if (testing) {
        int status = native32_headless();
        if (status != -1) return status;
        if (!getenv("NATIVE32_HEADLESS")) return 4;
    }
    const char *required[] = {"mem_image.bin", "res\\Bg\\s_backg0.bmh", "scenario\\System"};
    for (int i = 0; i < ARRAYSIZE(required); ++i) {
        DWORD attr = GetFileAttributesA(required[i]);
        if (attr == INVALID_FILE_ATTRIBUTES || (attr & FILE_ATTRIBUTE_REPARSE_POINT) ||
            !!(attr & FILE_ATTRIBUTE_DIRECTORY) != (i == 2)) {
            char message[128];
            snprintf(message, sizeof message, "Missing or invalid local resource: %s", required[i]);
            return startup_error(message);
        }
    }
    if (!native32_hold_image("mem_image.bin", IMAGE_BASE)) return startup_error("Cannot reserve the LDE3 image");
    HANDLE worker = CreateThread(NULL, 32u << 20, run, NULL, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL);
    DWORD status = 1;
    if (!worker) return startup_error("Cannot start LDE3");
    if (WaitForSingleObject(worker, testing ? 105000 : INFINITE) != WAIT_OBJECT_0) {
        fprintf(stderr, "[watchdog] LDE3 did not exit\n");
        return 9;
    }
    GetExitCodeThread(worker, &status);
    return status;
}
