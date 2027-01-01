#include "host.h"

int game_writable(const char *name) {
    if (strlen(name) == 17 && !_strnicmp(name, "SAVES\\SANGO", 11) &&
        strspn(name + 11, "0123456789") == 2 && !_stricmp(name + 13, ".SAV"))
        return !(GetFileAttributesW(L"SAVES") & FILE_ATTRIBUTE_REPARSE_POINT);
    return (strlen(name) == 12 && !_strnicmp(name, "PAK", 3) &&
            strspn(name + 3, "0123456789") == 5 && !_stricmp(name + 8, ".TMP"));
}

void game_api(u32 id, u32 *a) {
    switch (id) {
    case api_CoInitialize: RET(1, S_OK);
    case api_CoUninitialize: RET(0, 0);
    case api_RegOpenKeyExA: RET(5, ERROR_FILE_NOT_FOUND);
    case api_RegCreateKeyExA: RET(9, ERROR_ACCESS_DENIED);
    case api_InitializeCriticalSection: case api_DeleteCriticalSection:
    case api_EnterCriticalSection: case api_LeaveCriticalSection:
        RET(1, 0); /* All guest calls run on a single thread. */
    case api_InterlockedExchange: {
        u32 prev = MEM32(a[1]);
        MEM32(a[1]) = a[2];
        RET(2, prev);
    }
    case api_SetRect: RET(5, SetRect(PTR(a[1]), a[2], a[3], a[4], a[5]));
    case api_timeGetTime: RET(0, clock_ms());
    default: fail(api_name(id), id);
    }
}
