#include "host.h"

static char root[MAX_PATH], profile[MAX_PATH];
static const char *const hives[] = {
    "[hkey_classes_root]", "[hkey_current_user]", "[hkey_local_machine]", "[hkey_users]"
};

static int settings(void) {
    const char *cfg = "lde3.cfg";
    FILE *f = fopen(cfg, "wx");
    if (f) {
        for (int i = 0; i < 4; i++) fprintf(f, "%s\n", hives[i]);
        fputs("[hkey_local_machine\\software\\artdink\\lde3]\n"
              "\"InstallPath\"=\".\\\\lde3.exe\"\n\"Ami\"=dword:00000001\n", f);
        if (fclose(f)) return 0;
    }
    f = fopen(cfg, "r");
    if (!f) return 0;
    char line[4096];
    int found = 0;
    while (fgets(line, sizeof line, f)) {
        line[strcspn(line, "\r\n")] = 0;
        for (int i = 0; i < 4; i++)
            if (!_stricmp(line, hives[i])) found |= 1 << i;
    }
    fclose(f);
    return found == 15 && native32_registry(cfg) >= 4;
}

static int under(const char *name, const char *dir) {
    size_t n = strlen(dir);
    return !_strnicmp(name, dir, n) && (!name[n] || name[n] == '\\');
}

static int local(const char *name, char *out, int write) {
    char abs[MAX_PATH];
    DWORD n = name ? GetFullPathNameA(name, MAX_PATH, abs, NULL) : 0;
    if (!n || n >= MAX_PATH || !under(abs, root)) goto deny;
    const char *rel = abs + strlen(root);
    if (*rel) rel++;
    if (strchr(rel, ':')) goto deny;
    const char *prefix = "";
    if (under(rel, "usr")) { prefix = "saves"; rel += 3; }
    else if (!strchr(rel, '\\') && (!_stricmp(rel, "lde3s.le3") ||
             !_stricmp(rel, "lde3s.bak") || !_stricmp(rel, "lde3s.bk2"))) prefix = "saves\\";
    else if (write && !under(rel, "saves") && _stricmp(rel, "lde3.ini") &&
             !under(rel, "web\\Temp") && !under(rel, "web\\Ending\\Output")) goto deny;
    if (snprintf(out, MAX_PATH, "%s%s", prefix, rel) >= MAX_PATH) goto deny;
    for (char *p = out;; p = CharNextA(p)) {
        if (*p && *p != '\\') continue;
        char c = *p;
        *p = 0;
        DWORD attr = GetFileAttributesA(out);
        *p = c;
        if (attr != INVALID_FILE_ATTRIBUTES && (attr & FILE_ATTRIBUTE_REPARSE_POINT)) goto deny;
        if (!c) break;
    }
    return 1;
deny:
    if (testing) fprintf(stderr, "[denied] %s\n", name ? name : "(null)");
    SetLastError(ERROR_ACCESS_DENIED);
    return 0;
}

static HANDLE WINAPI local_CreateFileA(LPCSTR name, DWORD access, DWORD share, LPSECURITY_ATTRIBUTES sa,
                                       DWORD how, DWORD attrs, HANDLE tpl) {
    int write = how != OPEN_EXISTING || (access & ~GENERIC_READ) || (attrs & FILE_FLAG_DELETE_ON_CLOSE);
    char path[MAX_PATH];
    if (!local(name, path, write)) return INVALID_HANDLE_VALUE;
    HANDLE f = CreateFileA(path, access, share, sa, how, attrs | FILE_FLAG_OPEN_REPARSE_POINT, tpl);
    if (testing) {
        DWORD err = GetLastError();
        fprintf(stderr, "[file] %s %s %s\n", write ? "write" : "read", path, f == INVALID_HANDLE_VALUE ? "missing" : "ok");
        SetLastError(err);
    }
    return f;
}

static BOOL WINAPI local_MoveFileA(LPCSTR a, LPCSTR b) {
    char from[MAX_PATH], to[MAX_PATH];
    return local(a, from, 1) && local(b, to, 1) && MoveFileA(from, to);
}

static BOOL WINAPI local_DeleteFileA(LPCSTR name) {
    char path[MAX_PATH];
    return local(name, path, 1) && DeleteFileA(path);
}

static BOOL WINAPI local_CreateDirectoryA(LPCSTR name, LPSECURITY_ATTRIBUTES sa) {
    char path[MAX_PATH];
    return local(name, path, 1) && CreateDirectoryA(path, sa);
}

static BOOL WINAPI local_RemoveDirectoryA(LPCSTR name) {
    char path[MAX_PATH];
    return local(name, path, 1) && RemoveDirectoryA(path);
}

static DWORD WINAPI local_GetFileAttributesA(LPCSTR name) {
    char path[MAX_PATH];
    return local(name, path, 0) ? GetFileAttributesA(path) : INVALID_FILE_ATTRIBUTES;
}

static HANDLE WINAPI local_FindFirstFileA(LPCSTR name, WIN32_FIND_DATAA *data) {
    char path[MAX_PATH];
    if (!local(name, path, 0)) return INVALID_HANDLE_VALUE;
    HANDLE h = FindFirstFileA(path, data);
    /* CFileStatus binds a world to both timestamps. A copy keeps only mtime. */
    if (h != INVALID_HANDLE_VALUE && under(path, "saves") && strrchr(data->cFileName, '.') &&
        !_stricmp(strrchr(data->cFileName, '.'), ".le3"))
        data->ftCreationTime = data->ftLastWriteTime;
    if (testing && (under(path, "saves") || !_stricmp(path, "mem_image.bin")))
        fprintf(stderr, "[stat] %s %lu\n", path, h == INVALID_HANDLE_VALUE ? 0 : data->nFileSizeLow);
    return h;
}

static HFILE WINAPI local_OpenFile(LPCSTR name, OFSTRUCT *of, UINT style) {
    char path[MAX_PATH];
    if ((style & OF_REOPEN) || !local(name, path, style & (OF_CREATE|OF_WRITE|OF_READWRITE|OF_DELETE))) return HFILE_ERROR;
    return OpenFile(path, of, style);
}

static BOOL WINAPI local_SetCurrentDirectoryA(LPCSTR name) {
    char path[MAX_PATH];
    return local(name, path, 0) && !*path;
}

static DWORD WINAPI local_GetPrivateProfileStringA(LPCSTR sec, LPCSTR key, LPCSTR def, LPSTR out, DWORD n, LPCSTR file) {
    return GetPrivateProfileStringA(sec, key, def, out, n, profile);
}

static UINT WINAPI local_GetPrivateProfileIntA(LPCSTR sec, LPCSTR key, INT def, LPCSTR file) {
    return GetPrivateProfileIntA(sec, key, def, profile);
}

static BOOL WINAPI local_WritePrivateProfileStringA(LPCSTR sec, LPCSTR key, LPCSTR val, LPCSTR file) {
    return WritePrivateProfileStringA(sec, key, val, profile);
}

int storage_init(void) {
    DWORD n = GetCurrentDirectoryA(MAX_PATH, root);
    char path[MAX_PATH];
    if (!n || n >= MAX_PATH - 20 || !local("saves", path, 1) ||
        (!CreateDirectoryA(path, NULL) && GetLastError() != ERROR_ALREADY_EXISTS) ||
        !(GetFileAttributesA(path) & FILE_ATTRIBUTE_DIRECTORY) || !local("lde3.ini", path, 1) ||
        !local("lde3.cfg", path, 0) || !settings()) return 0;
    snprintf(profile, sizeof profile, "%s\\lde3.ini", root);
    REDIRECT(CreateFileA);
    REDIRECT(MoveFileA);
    REDIRECT(DeleteFileA);
    REDIRECT(CreateDirectoryA);
    REDIRECT(RemoveDirectoryA);
    REDIRECT(GetFileAttributesA);
    REDIRECT(FindFirstFileA);
    REDIRECT(OpenFile);
    REDIRECT(SetCurrentDirectoryA);
    REDIRECT(GetPrivateProfileStringA);
    REDIRECT(GetPrivateProfileIntA);
    REDIRECT(WritePrivateProfileStringA);
    return 1;
}
