#include "host.h"

u32 g_eax, g_ecx, g_edx, g_esp, g_ebx, g_esi, g_edi, g_ebp, g_cur_func;
u32 g_fs_base, g_gs_base, g_icall_trace[ICALL_TRACE_SIZE], g_icall_from[ICALL_TRACE_SIZE];
u32 g_icall_trace_idx, g_icall_count;
double g_st[8];
int g_fp_top, testing;
uint16_t g_fpu_cw = 0x27f;
ptrdiff_t g_mem_base;
static recomp_ehframe_t *frames;
static u32 import_va;
static HANDLE files[128];
static DWORD last_error;
static const char module[] = "C:\\SWORDMAN\\Sm_win2.exe";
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

static u32 resize_guest(u32 va, u32 size) {
    u32 old = capacity(va);
    if (!old || old >= size) return old ? va : 0;
    u32 result = alloc_guest(size);
    if (result) {
        memcpy(PTR(result), PTR(va), old);
        free_guest(va);
    }
    return result;
}

const char *local_path(const char *path) {
    const char prefix[] = "C:\\SWORDMAN\\";
    if (!_strnicmp(path, prefix, sizeof prefix - 1)) path += sizeof prefix - 1;
    if (!*path) return ".";
    if (*path == '\\' || strpbrk(path, ":/\"") || strstr(path, "..")) fail("non-local resource", 0);
    return path;
}

static int writable(const char *name) {
    return !_stricmp(name, "SWORDMAN.LOG") || !_stricmp(name, "GAMEDATA.GCF") ||
        (strlen(name) == 8 && !_strnicmp(name, "GD", 2) && name[2] == '0' &&
         name[3] >= '0' && name[3] <= '4' && !_stricmp(name + 4, ".GSF"));
}

static u32 open_file(u32 *a) {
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
        ULARGE_INTEGER t = {.QuadPart = 134116128000000000ULL + tick * 400000ULL};
        ft.dwLowDateTime = t.LowPart;
        ft.dwHighDateTime = t.HighPart;
        FileTimeToSystemTime(&ft, st);
    } else if (local) GetLocalTime(st);
    else GetSystemTime(st);
}

static void bridge(void) {
    u32 id = import_va, *a = PTR(g_esp);
    if (id >= api_BinkBufferCheckWinPos) return media_api(id, a);
    if (id >= api_EndPaint || id == api_StretchDIBits || id == api_GetStockObject)
        return window_api(id, a);
    switch (id) {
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
    case api_GetStartupInfoA: memset(PTR(a[1]), 0, 68); MEM32(a[1]) = 68; RET(1, 0);
    case api_GetEnvironmentStringsW: RET(0, 0x12000);
    case api_FreeEnvironmentStringsW: RET(1, TRUE);
    case api_GetStdHandle: last_error = ERROR_INVALID_HANDLE; RET(1, UINT32_MAX);
    case api_SetHandleCount: RET(1, min(a[1], ARRAYSIZE(files)));
    case api_GetLastError: RET(0, last_error);
    case api_GetLocalTime: case api_GetSystemTime:
        time_now(PTR(a[1]), id == api_GetLocalTime); RET(1, 0);
    case api_GetTimeZoneInformation:
        if (testing) { memset(PTR(a[1]), 0, sizeof(TIME_ZONE_INFORMATION)); RET(1, TIME_ZONE_ID_UNKNOWN); }
        RET(1, GetTimeZoneInformation(PTR(a[1])));
    case api_GetACP: case api_GetOEMCP: RET(0, 950);
    case api_GetCPInfo: RET(2, GetCPInfo(a[1] <= 1 ? 950 : a[1], PTR(a[2])));
    case api_MultiByteToWideChar:
        RET(6, MultiByteToWideChar(a[1] <= 1 ? 950 : a[1], a[2], STR(a[3]), a[4], PTR(a[5]), a[6]));
    case api_WideCharToMultiByte:
        RET(8, WideCharToMultiByte(a[1] <= 1 ? 950 : a[1], a[2], PTR(a[3]), a[4], PTR(a[5]), a[6], STR(a[7]), PTR(a[8])));
    case api_GetStringTypeW: RET(4, GetStringTypeW(a[1], PTR(a[2]), a[3], PTR(a[4])));
    case api_CompareStringW: RET(6, CompareStringW(a[1], a[2], PTR(a[3]), a[4], PTR(a[5]), a[6]));
    case api_LCMapStringW: RET(6, LCMapStringW(a[1], a[2], PTR(a[3]), a[4], PTR(a[5]), a[6]));
    case api_HeapCreate: RET(3, HEAP_START);
    case api_HeapDestroy: RET(1, a[1] == HEAP_START);
    case api_HeapAlloc: RET(3, alloc_guest(a[3]));
    case api_HeapReAlloc: RET(4, resize_guest(a[3], a[4]));
    case api_HeapFree: RET(3, free_guest(a[3]));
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
    case api_GlobalAlloc: RET(2, alloc_guest(a[2]));
    case api_GlobalHandle: case api_GlobalLock: RET(1, capacity(a[1]) ? a[1] : 0);
    case api_GlobalUnlock: last_error = ERROR_SUCCESS; RET(1, 0);
    case api_GlobalFree: RET(1, free_guest(a[1]) ? 0 : a[1]);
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
    case api_SetEndOfFile: RET(1, SetEndOfFile(file(a[1])));
    case api_ExitProcess:
        fprintf(stderr, "[exit] %u tick %u\n", a[1], tick);
        exit(a[1]);
    default: fail(api_name(id), id);
    }
}

recomp_func_t recomp_lookup_import(u32 va) {
    if (va < api_DirectDrawCreate || va > api_AIL_release_sample_handle)
        fail("unresolved call", va);
    import_va = va;
    return bridge;
}

extern void winport_entry(void);
int main(int argc, char **argv) {
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    SetUnhandledExceptionFilter(crash);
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
    if (!f || fread(PTR(0x400000), 1, 0x192000, f) != 0x192000 || fgetc(f) != EOF)
        fail("mem_image.bin size", 0);
    fclose(f);
    if (GetFileAttributesW(L"game") != INVALID_FILE_ATTRIBUTES && !SetCurrentDirectoryW(L"game"))
        fail("game directory", GetLastError());
    if (GetFileAttributesW(L"Misc") == INVALID_FILE_ATTRIBUTES) fail("missing game data", 0);
    init_decoder();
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
