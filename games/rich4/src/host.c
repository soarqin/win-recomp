#include "host.h"

u32 g_eax, g_ecx, g_edx, g_esp, g_ebx, g_esi, g_edi, g_ebp, g_cur_func;
u32 g_fs_base, g_gs_base, g_icall_trace[ICALL_TRACE_SIZE], g_icall_from[ICALL_TRACE_SIZE];
u32 g_icall_trace_idx, g_icall_count;
double g_st[8];
int g_fp_top, testing;
uint16_t g_fpu_cw = 0x27f;
uint16_t g_seg_cs = 0x1b, g_seg_ds = 0x23, g_seg_es = 0x23, g_seg_ss = 0x23, g_seg_fs = 0x3b, g_seg_gs;
ptrdiff_t g_mem_base;
static recomp_ehframe_t *frames;
static u32 import_va;
static HANDLE files[128];
static DWORD last_error;
static const char module[] = "C:\\RICH4\\rich4.exe";
static const char *api_name(u32 id) {
    switch (id) {
#define IMPORT(symbol, va, name) case va: return name;
#include "imports.h"
#undef IMPORT
    default: return "unknown";
    }
}

_Noreturn void fail(const char *reason, u32 detail) {
    fprintf(stderr, "[abort] %s %08X in %08X (esp %08X, tick %u)\n", reason, detail, g_cur_func, g_esp, tick);
    exit(42);
}

static void guest_trap(u32 code, u32 va) {
    fprintf(stderr, "[trap] %08X at %08X\n", code, va);
    fail("guest trap", va);
}

static LONG WINAPI crash(EXCEPTION_POINTERS *ex) {
    EXCEPTION_RECORD *e = ex->ExceptionRecord;
    fprintf(stderr, "[CRASH] %08lx in %08X access %llx esp %08X tick %u\n",
            e->ExceptionCode, g_cur_func, e->ExceptionInformation[1] - g_mem_base, g_esp, tick);
    return EXCEPTION_EXECUTE_HANDLER;
}

void recomp_eh_push(recomp_ehframe_t *f) { f->prev = frames; frames = f; }
void recomp_eh_pop(recomp_ehframe_t *f) {
    if (frames != f) fail("exception frame", f->func);
    frames = f->prev;
}

recomp_func_t recomp_lookup_manual(u32 va) { return NULL; }
recomp_func_t recomp_lookup(u32 va) {
    u32 lo = 0, hi = recomp_dispatch_count;
    while (lo < hi) {
        u32 mid = (lo + hi) / 2;
        if (recomp_dispatch_table[mid].address < va) lo = mid + 1;
        else hi = mid;
    }
    return lo < recomp_dispatch_count && recomp_dispatch_table[lo].address == va
        ? recomp_dispatch_table[lo].func : NULL;
}

u32 callback(u32 target, const u32 *args, int count) {
    recomp_func_t fn = recomp_lookup(target);
    if (!fn) fail("callback", target);
    u32 saved = g_cur_func, sp = g_esp;
    for (int i = count; i > 0; --i) { g_esp -= 4; MEM32(g_esp) = args[i-1]; }
    g_esp -= 4;
    MEM32(g_esp) = RECOMP_RETADDR;
    fn();
    if (sp != g_esp) fail("unbalanced callback stack", target);
    g_cur_func = saved;
    return g_eax;
}

enum { HEAP_START = 0x2000000, PAGE = 4096, PAGES = 0x40000 };
static u32 used[PAGES];

u32 alloc_guest(u32 bytes) {
    if (bytes > PAGES * PAGE) return 0;
    u32 n = bytes ? (bytes + PAGE - 1) / PAGE : 1;
    for (u32 i = 0; i + n <= PAGES;) {
        u32 j = i;
        while (j < i + n && !used[j]) ++j;
        if (j == i + n) {
            u32 base = HEAP_START + i * PAGE;
            if (!VirtualAlloc(PTR(base), n * PAGE, MEM_COMMIT, PAGE_READWRITE)) return 0;
            used[i] = n;
            return base;
        }
        i = j + used[j];
    }
    return 0;
}

static u32 capacity(u32 va) {
    u32 off = va - HEAP_START;
    return off % PAGE || off / PAGE >= PAGES ? 0 : used[off / PAGE] * PAGE;
}

int free_guest(u32 va) {
    u32 size = capacity(va);
    if (!size || !VirtualFree(PTR(va), size, MEM_DECOMMIT)) return 0;
    used[(va - HEAP_START) / PAGE] = 0;
    return 1;
}


u32 object(u32 methods, u32 bytes) {
    u32 obj = alloc_guest(bytes);
    if (!obj) fail("object allocation", bytes);
    MEM32(obj) = methods;
    for (int i = 0; i < 40; i++) MEM32(methods + 4*i) = methods + 4*i;
    return obj;
}

const char *local_path(const char *path) {
    if (!_strnicmp(path, "C:", 2)) path += 2;
    if (*path == '\\') path++;
    if (!_strnicmp(path, "RICH4\\", 6)) path += 6;
    if (!*path || strpbrk(path, ":/\\\"") || strstr(path, "..")) fail("non-local resource", 0);
    return path;
}

static int writable(const char *name) {
    return !_stricmp(name, "RICH4.CFG") || (strlen(name) == 9 && !_strnicmp(name, "SAVE", 4)
        && name[4] >= '0' && name[4] <= '5' && !_stricmp(name+5, ".DAT"));
}

static u32 open_file(u32 *a) {
    if (STR(a[1])[0] && STR(a[1])[1] == ':' && _strnicmp(STR(a[1]), "C:", 2)) {
        last_error = ERROR_INVALID_DRIVE;
        return UINT32_MAX;
    }
    const char *path = local_path(STR(a[1]));
    int write = (a[2] & ~GENERIC_READ) || a[5] != OPEN_EXISTING;
    if (write && !writable(path)) fail(path, a[2]);
    u32 i = 4;
    while (i < ARRAYSIZE(files) && files[i]) i++;
    if (i == ARRAYSIZE(files)) fail("file handles", i);
    HANDLE f = CreateFileA(path, a[2], a[3], NULL, a[5],
                           FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OPEN_REPARSE_POINT, NULL);
    last_error = GetLastError();
    if (testing) fprintf(stderr, "[file] %u %s %s %s\n", tick, write ? "write" : "read", path,
                         f == INVALID_HANDLE_VALUE ? "missing" : "ok");
    if (f == INVALID_HANDLE_VALUE) return UINT32_MAX;
    files[i] = f;
    return i;
}

static HANDLE file(u32 id) {
    if (id >= ARRAYSIZE(files) || !files[id]) fail("bad handle", id);
    return files[id];
}

static void time_now(SYSTEMTIME *st, int local) {
    if (testing) {
        FILETIME ft;
        ULARGE_INTEGER t = {.QuadPart = 134116128000000000ULL + tick * 200000ULL};
        ft.dwLowDateTime = t.LowPart;
        ft.dwHighDateTime = t.HighPart;
        FileTimeToSystemTime(&ft, st);
    } else if (local) GetLocalTime(st);
    else GetSystemTime(st);
}

static void bridge(void) {
    u32 id = import_va, *a = PTR(g_esp);
    if (id == api_DirectDrawCreate || (id >= DD && id < DS) ||
        (id >= api_CreateFontA && id < api_BeginPaint) || id == api_DrawTextA)
        return draw_api(id, a);
    if (id == ACTIVE) RET(0, window || testing ? 1 : 0);
    if (id == api_DirectSoundCreate || (id >= api_auxGetDevCapsA && id < api_timeGetTime) || (id >= DS && id < ACTIVE))
        return media_api(id, a);
    if (id < api_CloseHandle || id >= api_timeGetTime) return window_api(id, a);
    static u32 tls[64], next_tls;
    switch (id) {
    case api_CreateEventA: {
        u32 i = 4;
        while (i < ARRAYSIZE(files) && files[i]) i++;
        if (i == ARRAYSIZE(files) || a[4]) fail("CRT event", i);
        files[i] = CreateEventW(NULL,a[2],a[3],NULL);
        RET(4, files[i] ? i : 0);
    }
    case api_SetEvent: RET(1, SetEvent(file(a[1])));
    case api_WaitForSingleObject: RET(2, WaitForSingleObject(file(a[1]),a[2]));
    case api_GetCommandLineW: RET(0, 0x11800);
    case api_GetEnvironmentStrings: RET(0, 0x12000);
    case api_GetModuleFileNameW: RET(3, MultiByteToWideChar(950, 0, module, -1, PTR(a[2]), a[3]) - 1);
    case api_SetLastError: last_error = a[1]; RET(1, 0);
    case api_GetCurrentThreadId: RET(0, 1);
    case api_GetCurrentProcessId: RET(0, testing ? 2 : GetCurrentProcessId());
    case api_GetCurrentThread: RET(0, -2);
    case api_GetCurrentDirectoryA: RET(2, snprintf(PTR(a[2]), a[1], "C:\\RICH4"));
    case api_GetDriveTypeA:
        RET(1, !_strnicmp(STR(a[1]), "C:", 2) ? DRIVE_FIXED : DRIVE_NO_ROOT_DIR);
    case api_GetTickCount: RET(0, clock_ms());
    case api_LoadLibraryA: RET(1, !_stricmp(STR(a[1]), "user32.dll") ? 2 : 0);
    case api_GetProcAddress: RET(2, a[1] == 2 && !strcmp(STR(a[2]), "GetActiveWindow") ? ACTIVE : 0);
    case api_TlsAlloc: RET(0, next_tls < ARRAYSIZE(tls) ? next_tls++ : TLS_OUT_OF_INDEXES);
    case api_TlsGetValue: last_error = a[1] < next_tls ? 0 : ERROR_INVALID_PARAMETER;
        RET(1, last_error ? 0 : tls[a[1]]);
    case api_TlsFree: case api_TlsSetValue:
        if (a[1] >= next_tls) fail("TLS index", a[1]);
        tls[a[1]] = id == api_TlsFree ? 0 : a[2];
        RET(id == api_TlsFree ? 1 : 2, TRUE);
    case api_InitializeCriticalSection: case api_DeleteCriticalSection:
    case api_EnterCriticalSection: case api_LeaveCriticalSection:
        RET(1, 0); /* The guest and all callbacks run on one thread. */
    case api_VirtualQuery: {
        u32 *out = PTR(a[2]);
        if (a[3] < 28) RET(3, 0);
        MEMORY_BASIC_INFORMATION info;
        if (!VirtualQuery(PTR(a[1]), &info, sizeof info)) RET(3, 0);
        out[0] = (uintptr_t)info.BaseAddress - g_mem_base;
        out[1] = a[1] >= 0x800000 && a[1] < HEAP_START ? 0x800000 : out[0];
        out[2] = PAGE_READWRITE; out[3] = info.RegionSize;
        out[4] = info.State; out[5] = info.Protect; out[6] = MEM_PRIVATE;
        RET(3, 28);
    }
    case api_GetFileSize: RET(2, GetFileSize(file(a[1]), PTR(a[2])));
    case api_DeleteFileA: {
        const char *path = local_path(STR(a[1]));
        if (!writable(path)) fail("delete", a[1]);
        BOOL ok = DeleteFileA(path);
        if (!ok) last_error = GetLastError();
        RET(1, ok);
    }
    case api_SetUnhandledExceptionFilter: {
        static u32 filter;
        u32 prev = filter;
        filter = a[1];
        RET(1, prev);
    }
    case api_GetVersion: RET(0, GetVersion());
    case api_GetModuleHandleA: RET(1, a[1] ? 0 : 0x400000);
    case api_GetModuleFileNameA: RET(3, snprintf(PTR(a[2]), a[3], "%s", module));
    case api_GetCommandLineA: RET(0, 0x11000);
    case api_GetStdHandle: last_error = ERROR_INVALID_HANDLE; RET(1, UINT32_MAX);
    case api_GetLastError: RET(0, last_error);
    case api_GetLocalTime: time_now(PTR(a[1]), 1); RET(1, 0);
    case api_GetACP: case api_GetOEMCP: RET(0, 950);
    case api_GetCPInfo: RET(2, GetCPInfo(a[1] <= 1 ? 950 : a[1], PTR(a[2])));
    case api_MultiByteToWideChar:
        RET(6, MultiByteToWideChar(a[1] <= 1 ? 950 : a[1], a[2], STR(a[3]), a[4], PTR(a[5]), a[6]));
    case api_WideCharToMultiByte:
        RET(8, WideCharToMultiByte(a[1] <= 1 ? 950 : a[1], a[2], PTR(a[3]), a[4], PTR(a[5]), a[6], STR(a[7]), PTR(a[8])));
    case api_VirtualAlloc:
        if (!a[1]) RET(4, alloc_guest(a[2]));
        if (a[1] < HEAP_START || (uint64_t)a[1] + a[2] > HEAP_START + PAGES * PAGE)
            fail("virtual memory range", a[1]);
        RET(4, VirtualAlloc(PTR(a[1]), a[2], MEM_COMMIT, PAGE_READWRITE) ? a[1] : 0);
    case api_VirtualFree:
        if (a[3] == MEM_RELEASE) RET(3, free_guest(a[1]));
        if (a[1] < HEAP_START || (uint64_t)a[1] + a[2] > HEAP_START + PAGES * PAGE)
            fail("virtual memory range", a[1]);
        RET(3, VirtualFree(PTR(a[1]), a[2], MEM_DECOMMIT));
    case api_GetFileAttributesA: {
        DWORD attr = GetFileAttributesA(local_path(STR(a[1])));
        last_error = GetLastError();
        RET(1, attr);
    }
    case api_CreateFileA: RET(7, open_file(a));
    case api_CloseHandle: {
        BOOL ok = CloseHandle(file(a[1]));
        files[a[1]] = NULL;
        RET(1, ok);
    }
    case api_GetFileType: RET(1, GetFileType(file(a[1])));
    case api_SetFilePointer: {
        DWORD pos = SetFilePointer(file(a[1]), a[2], PTR(a[3]), a[4]);
        last_error = GetLastError();
        RET(4, pos);
    }
    case api_ReadFile: case api_WriteFile: {
        BOOL ok = id == api_ReadFile
            ? ReadFile(file(a[1]), PTR(a[2]), a[3], PTR(a[4]), NULL)
            : WriteFile(file(a[1]), PTR(a[2]), a[3], PTR(a[4]), NULL);
        if (!ok) last_error = GetLastError();
        RET(5, ok);
    }
    case api_FlushFileBuffers: RET(1, FlushFileBuffers(file(a[1])));
    case api_ExitProcess:
        fprintf(stderr, "[exit] %u tick %u\n", a[1], tick);
        exit(a[1]);
    default: fail(api_name(id), id);
    }
}

recomp_func_t recomp_lookup_import(u32 va) {
    if ((va < api_CreateFontA || va > api_DirectDrawCreate) && (va < DD || va > ACTIVE))
        fail("unresolved call", va);
    import_va = va;
    return bridge;
}

extern void winport_entry(void);
int main(int argc, char **argv) {
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    SetUnhandledExceptionFilter(crash);
    recomp_trap_hook = guest_trap;
    testing = argc == 3 && !strcmp(argv[1], "--replay");
    if (testing && !replay_init(NULL, argv[2], NULL)) fail("empty replay", 0);
    wchar_t path[32768];
    DWORD len = GetModuleFileNameW(NULL, path, ARRAYSIZE(path));
    if (!len || len >= ARRAYSIZE(path) || !wcsrchr(path, L'\\')) fail("executable path", len);
    *wcsrchr(path, L'\\') = 0;
    if (!SetCurrentDirectoryW(path)) fail("working directory", GetLastError());
    g_mem_base = (ptrdiff_t)VirtualAlloc(NULL, 1ULL << 32, MEM_RESERVE, PAGE_NOACCESS);
    if (!g_mem_base || !VirtualAlloc(PTR(0x10000), HEAP_START - 0x10000, MEM_COMMIT, PAGE_READWRITE))
        fail("guest address space", GetLastError());
    FILE *f = fopen("mem_image.bin", "rb");
    if (!f || fread(PTR(0x400000), 1, 0xa6000, f) != 0xa6000 || fgetc(f) != EOF)
        fail("mem_image.bin size", 0);
    fclose(f);
    if (GetFileAttributesW(L"game") != INVALID_FILE_ATTRIBUTES && !SetCurrentDirectoryW(L"game"))
        fail("game directory", GetLastError());
    if (GetFileAttributesW(L"DATA.MKF") == INVALID_FILE_ATTRIBUTES) {
        if (!testing) MessageBoxW(NULL, L"Place the original Rich4 data in the game folder next to Rich4Port.exe.", L"Rich4", MB_ICONERROR);
        fail("missing game data", 0);
    }
    MultiByteToWideChar(950, 0, module, -1, PTR(0x11800), 256);
    g_fs_base = 0x10000;
    MEM32(g_fs_base) = UINT32_MAX;
    MEM32(g_fs_base + 4) = g_esp = HEAP_START - 4;
    MEM32(g_fs_base + 8) = 0x800000;
    MEM32(g_fs_base + 0x18) = g_fs_base;
    memcpy(PTR(0x11000), module, sizeof module);
    atexit(media_shutdown);
    winport_entry();
    return g_eax;
}
