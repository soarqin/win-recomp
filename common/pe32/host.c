#include "host.h"

u32 g_eax, g_ecx, g_edx, g_esp, g_ebx, g_esi, g_edi, g_ebp, g_cur_func;
u32 g_fs_base, g_gs_base, g_icall_trace[ICALL_TRACE_SIZE], g_icall_from[ICALL_TRACE_SIZE];
u32 g_icall_trace_idx, g_icall_count;
double g_st[8];
int g_fp_top, testing;
uint16_t g_fpu_cw = 0x27f;
uint16_t g_seg_cs = 0x1b, g_seg_ds = 0x23, g_seg_es = 0x23, g_seg_fs = 0x3b, g_seg_gs, g_seg_ss = 0x23;
ptrdiff_t g_mem_base;
static recomp_ehframe_t *frames;
static u32 import_va;
static HANDLE files[128];
static HANDLE search = INVALID_HANDLE_VALUE;
static DWORD last_error;
static const char module[] = "C:\\GAME\\" GAME_EXE;
static const char command[] = "C:\\GAME\\" GAME_EXE GAME_ARGS;
const char *api_name(u32 id) {
    switch (id) {
#define IMPORT(symbol, va) case va: return #symbol;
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

#ifndef GAME_MANUAL_DISPATCH
recomp_func_t recomp_lookup_manual(u32 va) { return NULL; }
#endif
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

static const char *local_path(const char *path) {
    if (!_strnicmp(path, "C:\\GAME\\", 8)) path += 8;
    else if (!_strnicmp(path, "C:\\", 3)) path += 3;
    if (!*path || *path == '\\' || *path == '/' || strpbrk(path, ":\"") || strstr(path, ".."))
        fail("non-local resource", 0);
    return path;
}

static u32 open_file(const char *name, u32 mode, int create) {
    if (name[0] && name[1] == ':' && (name[0] | 32) != 'c') {
        last_error = ERROR_INVALID_DRIVE;
        return UINT32_MAX;
    }
    const char *path = local_path(name);
    int write = create || (mode & 3);
    if (write && !game_writable(path)) fail(path, mode);
    u32 i = 4;
    while (i < ARRAYSIZE(files) && files[i]) i++;
    if (i == ARRAYSIZE(files)) fail("file handles", i);
    HANDLE f = CreateFileA(path, GENERIC_READ | (write ? GENERIC_WRITE : 0), FILE_SHARE_READ,
                           NULL, create ? CREATE_ALWAYS : OPEN_EXISTING,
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

static void bridge(void) {
    u32 id = import_va, *a = PTR(g_esp);
    if (id >= AUDIO_BASE && id < AUDIO_BASE+512) return sound_api(id, a);
    if (id >= DD_BASE && id < AUDIO_BASE) return draw_api(id, a);
    switch (id) {
    case api_SetUnhandledExceptionFilter: {
        static u32 filter;
        u32 prev = filter;
        filter = a[1];
        RET(1, prev);
    }
    case api_GetVersion: RET(0, GetVersion());
    case api_GetVersionExA: RET(1, GetVersionExA(PTR(a[1])));
    case api_GetModuleHandleA: RET(1, a[1] ? 0 : 0x400000);
    case api_GetModuleFileNameA: RET(3, snprintf(PTR(a[2]), a[3], "%s", module));
    case api_GetCommandLineA: RET(0, 0x11000);
    case api_GetStartupInfoA: memset(PTR(a[1]), 0, 68); MEM32(a[1]) = 68; RET(1, 0);
    case api_GetEnvironmentStringsW: RET(0, 0x12000);
    case api_FreeEnvironmentStringsW: RET(1, TRUE);
    case api_GetStdHandle: last_error = ERROR_INVALID_HANDLE; RET(1, UINT32_MAX);
    case api_SetHandleCount: RET(1, min(a[1], ARRAYSIZE(files)));
    case api_GetLastError: RET(0, last_error);
    case api_GetACP: case api_GetOEMCP: RET(0, GAME_CP);
    case api_GetCPInfo: RET(2, GetCPInfo(a[1] <= 1 ? GAME_CP : a[1], PTR(a[2])));
    case api_MultiByteToWideChar:
        RET(6, MultiByteToWideChar(a[1] <= 1 ? GAME_CP : a[1], a[2], STR(a[3]), a[4], PTR(a[5]), a[6]));
    case api_WideCharToMultiByte:
        RET(8, WideCharToMultiByte(a[1] <= 1 ? GAME_CP : a[1], a[2], PTR(a[3]), a[4], PTR(a[5]), a[6], STR(a[7]), PTR(a[8])));
    case api_GetStringTypeW: RET(4, GetStringTypeW(a[1], PTR(a[2]), a[3], PTR(a[4])));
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
    case api_HeapSize: RET(3, capacity(a[3]) ? capacity(a[3]) : UINT32_MAX);
    case api_GetTickCount: RET(0, clock_ms());
    case api_OutputDebugStringA:
        if (testing) fprintf(stderr, "[debug] %s\n", STR(a[1]));
        RET(1, 0);
    case api_OpenEventA: last_error = ERROR_FILE_NOT_FOUND; RET(3, 0);
    case api_GetProcAddress: case api_LoadLibraryA:
        last_error = id == api_GetProcAddress ? ERROR_PROC_NOT_FOUND : ERROR_MOD_NOT_FOUND;
        RET(id == api_GetProcAddress ? 2 : 1, 0);
    case api_GetDriveTypeA:
        RET(1, !a[1] || !_strnicmp(STR(a[1]), "C:", 2) ? DRIVE_FIXED : DRIVE_NO_ROOT_DIR);
    case api_GetCurrentDirectoryA: RET(2, snprintf(PTR(a[2]), a[1], "C:\\GAME"));
    case api_GetWindowsDirectoryA: case api_GetSystemDirectoryA:
        RET(2, snprintf(PTR(a[1]), a[2], "C:\\GAME"));
    case api_GetTempPathA: RET(2, snprintf(PTR(a[2]), a[1], "C:\\GAME\\"));
    case api_SetCurrentDirectoryA: RET(1, !_stricmp(STR(a[1]), "C:\\GAME") || !strcmp(STR(a[1]), "."));
    case api_CreateDirectoryA:
        if (_stricmp(local_path(STR(a[1])), "SAVES")) fail("directory", a[1]);
        RET(2, CreateDirectoryW(L"SAVES", NULL));
    case api_DeleteFileA: {
        const char *p = local_path(STR(a[1]));
        if (!game_writable(p)) fail("delete", a[1]);
        RET(1, DeleteFileA(p));
    }
    case api__lopen: case api__lcreat: RET(2, open_file(STR(a[1]), a[2], id == api__lcreat));
    case api_FindFirstFileA:
        if (search != INVALID_HANDLE_VALUE) FindClose(search);
        search = FindFirstFileA(local_path(STR(a[1])), PTR(a[2]));
        last_error = GetLastError();
        RET(2, search == INVALID_HANDLE_VALUE ? UINT32_MAX : ARRAYSIZE(files));
    case api_FindNextFileA: RET(2, a[1] == ARRAYSIZE(files) && FindNextFileA(search, PTR(a[2])));
    case api_CloseHandle: case api__lclose: {
        if (a[1] == ARRAYSIZE(files)) {
            BOOL ok = FindClose(search);
            search = INVALID_HANDLE_VALUE;
            RET(1, ok);
        }
        BOOL ok = CloseHandle(file(a[1]));
        files[a[1]] = NULL;
        RET(1, id == api_CloseHandle ? ok : ok ? 0 : UINT32_MAX);
    }
    case api_GetFileType: RET(1, GetFileType(file(a[1])));
    case api_SetFilePointer: RET(4, SetFilePointer(file(a[1]), a[2], PTR(a[3]), a[4]));
    case api__llseek: RET(3, SetFilePointer(file(a[1]), a[2], NULL, a[3]));
    case api__lread: case api__lwrite: {
        DWORD n = 0;
        BOOL ok = id == api__lread ? ReadFile(file(a[1]), PTR(a[2]), a[3], &n, NULL)
                                    : WriteFile(file(a[1]), PTR(a[2]), a[3], &n, NULL);
        RET(3, ok ? n : UINT32_MAX);
    }
    case api_FlushFileBuffers: RET(1, FlushFileBuffers(file(a[1])));
    case api_ExitProcess:
        fprintf(stderr, "[exit] %u tick %u\n", a[1], tick);
        exit(a[1]);
    case api_DirectDrawCreate: return draw_api(id, a);
    case api_DSOUND_1: case api_timeSetEvent: case api_timeKillEvent: return sound_api(id, a);
    case api_auxGetNumDevs: case api_waveOutGetNumDevs: RET(0, 0);
    case api_mciSendCommandA: RET(4, MCIERR_DEVICE_NOT_INSTALLED);
    default: return window_api(id, a);
    }
}

recomp_func_t recomp_lookup_import(u32 va) {
    import_va = va;
    return bridge;
}

extern void winport_entry(void);
static void guest_interrupt(u32 code, u32 va) {
    fprintf(stderr, "[interrupt] %08X at %08X\n", code, va);
    fail("guest interrupt", va);
}

int main(int argc, char **argv) {
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    SetUnhandledExceptionFilter(crash);
    recomp_trap_hook = guest_interrupt;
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
    if (!f || fread(PTR(IMAGE_BASE), 1, IMAGE_SIZE, f) != IMAGE_SIZE || fgetc(f) != EOF)
        fail("mem_image.bin size", 0);
    fclose(f);
    if (GetFileAttributesW(L"game") != INVALID_FILE_ATTRIBUTES && !SetCurrentDirectoryW(L"game"))
        fail("game directory", GetLastError());
    DWORD attr = GetFileAttributesW(GAME_ARCHIVE);
    if (attr == INVALID_FILE_ATTRIBUTES || (attr & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT)))
        fail("missing local archive", 0);
    g_fs_base = 0x10000;
    MEM32(g_fs_base) = UINT32_MAX;
    MEM32(g_fs_base + 4) = g_esp = HEAP_START - 4;
    MEM32(g_fs_base + 8) = 0x800000;
    MEM32(g_fs_base + 0x18) = g_fs_base;
    memcpy(PTR(0x11000), command, sizeof command);
    setvbuf(stderr, NULL, _IONBF, 0);
    winport_entry();
    return g_eax;
}
