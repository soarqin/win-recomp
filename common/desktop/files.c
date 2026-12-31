#include "compat.h"
#undef fopen
#include <ctype.h>
#include <dirent.h>
#include <fnmatch.h>
#include <fcntl.h>
#include <iconv.h>
#include "desktop.h"
#include <limits.h>
#include <sys/stat.h>
#include <time.h>

static int local_name(const char *name, char *dst, size_t cap) {
    const char *encoding = desktop_encoding();
    const char *first = name;
    while (*first && (unsigned char)*first < 128)
        ++first;
    if (!encoding || !*first) {
        if (strlen(name) >= cap) return 0;
        strcpy(dst, name);
        return 1;
    }
    /* The host directory is UTF-8. Convert only an invalid guest suffix. */
    iconv_t check = iconv_open("UTF-8", "UTF-8");
    if (check == (iconv_t)-1) return 0;
    char *in = (char *)name, *out = dst;
    size_t left = strlen(name), room = cap - 1;
    size_t result = iconv(check, &in, &left, &out, &room);
    iconv_close(check);
    if (result == (size_t)-1) {
        while (in > name && in[-1] != '/' && in[-1] != '\\')
            --in;
        size_t prefix = in - name;
        if (prefix >= cap) return 0;
        out = dst + prefix;
        left = strlen(in);
        room = cap - prefix - 1;
        iconv_t convert = iconv_open("UTF-8", encoding);
        if (convert == (iconv_t)-1) return 0;
        result = iconv(convert, &in, &left, &out, &room);
        iconv_close(convert);
        if (result == (size_t)-1) return 0;
    }
    *out = 0;
    return 1;
}

static int resolve(const char *name, char path[PATH_MAX], int create) {
    if (!name || !*name || strlen(name) >= PATH_MAX) return 0;
    char temp[PATH_MAX], *next;
    if (!local_name(name, temp, sizeof temp)) return 0;
    for (char *s = temp; *s; ++s)
        if (*s == '\\') *s = '/';
    strcpy(path, temp[0] == '/' ? "/" : ".");
    for (char *p = strtok_r(temp, "/", &next); p; p = strtok_r(NULL, "/", &next)) {
        if (!strcmp(p, ".")) continue;
        if (!strcmp(p, "..") || strchr(p, ':') || strlen(p) > NAME_MAX) return 0;
        size_t pos = strlen(path);
        if (pos + strlen(p) + 2 > PATH_MAX) return 0;
        char *leaf = path + pos + (pos != 1 || path[0] != '/');
        if (leaf > path + pos) path[pos] = '/';
        strcpy(leaf, p);
        struct stat info;
        if (lstat(path, &info)) {
            path[pos] = 0;
            DIR *dir = opendir(path);
            if (!dir) return 0;
            int matches = 0;
            for (struct dirent *e; (e = readdir(dir));) {
                if (!strcasecmp(e->d_name, p)) {
                    strcpy(leaf, e->d_name);
                    ++matches;
                }
            }
            closedir(dir);
            if (leaf > path + pos) path[pos] = '/';
            if (!matches && create && !*next) return 1;
            if (matches != 1 || lstat(path, &info)) return 0;
        }
        if (S_ISLNK(info.st_mode)) return 0;
    }
    return 1;
}

FILE *host_fopen(const char *name, const char *mode) {
    char path[PATH_MAX];
    return resolve(name, path, *mode != 'r') ? fopen(path, mode) : NULL;
}

DWORD GetFileAttributesA(const char *name) {
    char path[PATH_MAX];
    struct stat s;
    if (!resolve(name, path, 0) || lstat(path, &s)) return INVALID_FILE_ATTRIBUTES;
    return S_ISDIR(s.st_mode) ? FILE_ATTRIBUTE_DIRECTORY : FILE_ATTRIBUTE_NORMAL;
}

DWORD GetModuleFileNameA(HMODULE m, char *out, DWORD n) {
    ssize_t len = readlink("/proc/self/exe", out, n);
    if (len <= 0 || len >= n) return 0;
    out[len] = 0;
    char *last = strrchr(out, '/');
    if (last) *last = '\\';
    return len;
}

BOOL SetCurrentDirectoryA(const char *dir) { return !chdir(dir); }
DWORD GetCurrentDirectoryA(DWORD n, char *out) { return getcwd(out, n) ? strlen(out) : 0; }
DWORD GetFullPathNameA(const char *in, DWORD n, char *out, char **part) {
    char cwd[PATH_MAX], buf[PATH_MAX];
    if (!in || !getcwd(cwd, sizeof cwd)) return 0;
    int len = snprintf(buf, sizeof buf, "%s%s%s", *in == '/' ? "" : cwd, *in == '/' ? "" : "/", in);
    if (len < 0 || len >= sizeof buf) return 0;
    for (char *p = buf; *p; ++p)
        if (*p == '\\') *p = '/';
    if (len >= n) return len + 1;
    strcpy(out, buf);
    if (part) *part = strrchr(out, '/') + 1;
    return len;
}

static char *trim(char *p) {
    while (isspace((unsigned char)*p))
        p++;
    size_t n = strlen(p);
    while (n && isspace((unsigned char)p[n - 1]))
        p[--n] = 0;
    return p;
}

INT GetPrivateProfileStringA(const char *section, const char *key, const char *fallback, char *dst, UINT size,
                             const char *file) {
    if (!size) return 0;
    snprintf(dst, size, "%s", fallback ? fallback : "");
    FILE *f = host_fopen(file, "rb");
    if (!f) return strlen(dst);
    char line[4096];
    int active = 0;
    while (section && key && fgets(line, sizeof line, f)) {
        char *p = trim(line), *end;
        if (*p == '[' && (end = strchr(p, ']'))) {
            *end = 0;
            active = !strcasecmp(p + 1, section);
        } else if (active && (end = strchr(p, '='))) {
            *end = 0;
            if (!strcasecmp(trim(p), key)) {
                snprintf(dst, size, "%s", trim(end + 1));
                break;
            }
        }
    }
    fclose(f);
    return strlen(dst);
}

UINT GetPrivateProfileIntA(const char *app, const char *key, INT def, const char *file) {
    char text[64];
    return GetPrivateProfileStringA(app, key, "", text, sizeof text, file) ? strtol(text, NULL, 0) : def;
}

BOOL WritePrivateProfileStringA(const char *section, const char *key, const char *value, const char *file) {
    char path[PATH_MAX], temp[PATH_MAX];
    if (!section || !key || !resolve(file, path, 1) ||
        snprintf(temp, sizeof temp, "%s.XXXXXX", path) >= sizeof temp)
        return FALSE;
    FILE *in = fopen(path, "rb");
    if (!in && errno != ENOENT) return FALSE;
    int fd = mkstemp(temp);
    FILE *out = fd >= 0 ? fdopen(fd, "w") : NULL;
    if (!out) {
        if (in) fclose(in);
        if (fd >= 0) {
            close(fd);
            unlink(temp);
        }
        return FALSE;
    }
    int active = 0, found = 0;
    char *line = NULL;
    size_t cap = 0;
    while (in && getline(&line, &cap, in) >= 0) {
        char *copy = strdup(line), *p = trim(copy), *end;
        int skip = 0;
        if (*p == '[' && (end = strchr(p, ']'))) {
            *end = 0;
            active = !strcasecmp(p + 1, section);
            if (active) {
                fprintf(out, "[%s]\r\n", section);
                if (value && !found) fprintf(out, "%s=%s\r\n", key, value);
                found = skip = 1;
            }
        } else if (active && (end = strchr(p, '='))) {
            *end = 0;
            skip = !strcasecmp(trim(p), key);
        }
        if (!skip) fputs(line, out);
        free(copy);
    }
    free(line);
    if (!found && value) fprintf(out, "\r\n[%s]\r\n%s=%s\r\n", section, key, value);
    int failed = (in && ferror(in)) || ferror(out);
    if (in) fclose(in);
    if (fclose(out) || failed || rename(temp, path)) {
        unlink(temp);
        return FALSE;
    }
    return TRUE;
}

typedef struct {
    DIR *dir;
    struct dirent **entries;
    int count, pos;
    char pattern[NAME_MAX + 1];
} Search;
static int by_name(const struct dirent **a, const struct dirent **b) {
    int cmp = strcasecmp((*a)->d_name, (*b)->d_name);
    return cmp ? cmp : strcmp((*a)->d_name, (*b)->d_name);
}
BOOL FindNextFileA(HANDLE handle, WIN32_FIND_DATAA *out) {
    Search *s = (Search *)handle;
    while (s->pos < s->count) {
        struct dirent *e = s->entries[s->pos++];
        struct stat st;
        if (*e->d_name == '.' || fnmatch(s->pattern, e->d_name, FNM_CASEFOLD) ||
            fstatat(dirfd(s->dir), e->d_name, &st, AT_SYMLINK_NOFOLLOW) || S_ISLNK(st.st_mode))
            continue;
        memset(out, 0, sizeof *out);
        strcpy(out->cFileName, e->d_name);
        out->dwFileAttributes = S_ISDIR(st.st_mode) ? FILE_ATTRIBUTE_DIRECTORY : FILE_ATTRIBUTE_NORMAL;
        out->nFileSizeLow = st.st_size;
        uint64_t ticks = (st.st_mtime + 11644473600LL) * 10000000;
        memcpy(&out->ftLastWriteTime, &ticks, sizeof ticks);
        return TRUE;
    }
    return FALSE;
}
BOOL FindClose(HANDLE h) {
    Search *s = (Search *)h;
    for (int i = 0; i < s->count; ++i)
        free(s->entries[i]);
    free(s->entries);
    closedir(s->dir);
    free(s);
    return TRUE;
}
HANDLE FindFirstFileA(const char *name, WIN32_FIND_DATAA *out) {
    char dir[PATH_MAX], path[PATH_MAX];
    if (strlen(name) >= sizeof dir) return INVALID_HANDLE_VALUE;
    strcpy(dir, name);
    for (char *p = dir; *p; ++p)
        if (*p == '\\') *p = '/';
    char *mask = strrchr(dir, '/');
    if (mask)
        *mask++ = 0;
    else
        mask = dir;
    if (strlen(mask) > NAME_MAX || !resolve(mask == dir ? "." : dir, path, 0)) return INVALID_HANDLE_VALUE;
    Search *s = calloc(1, sizeof *s);
    if (!s || !(s->dir = opendir(path))) {
        free(s);
        return INVALID_HANDLE_VALUE;
    }
    /* Games can select a resource by its position in the DOS directory search. */
    s->count = scandir(path, &s->entries, NULL, by_name);
    strcpy(s->pattern, !strcmp(mask, "*.*") ? "*" : mask);
    if (FindNextFileA((HANDLE)s, out)) return (HANDLE)s;
    FindClose((HANDLE)s);
    return INVALID_HANDLE_VALUE;
}

void GetLocalTime(SYSTEMTIME *out) {
    time_t now = time(NULL);
    struct tm t;
    localtime_r(&now, &t);
    *out = (SYSTEMTIME){1900 + t.tm_year, 1 + t.tm_mon, t.tm_wday, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec};
}
BOOL FileTimeToLocalFileTime(const FILETIME *ft, FILETIME *local) {
    *local = *ft;
    return TRUE;
}
BOOL FileTimeToDosDateTime(const FILETIME *ft, WORD *date, WORD *time) {
    uint64_t ticks;
    memcpy(&ticks, ft, sizeof ticks);
    time_t stamp = ticks / 10000000 - 11644473600LL;
    struct tm t;
    if (!localtime_r(&stamp, &t) || t.tm_year < 80 || t.tm_year > 207) return FALSE;
    *date = ((t.tm_year - 80) << 9) | ((1 + t.tm_mon) << 5) | t.tm_mday;
    *time = (t.tm_hour << 11) | (t.tm_min << 5) | t.tm_sec / 2;
    return TRUE;
}
DWORD GetLogicalDrives(void) { return 4; }
UINT GetDriveTypeA(const char *path) { return DRIVE_FIXED; }
BOOL OemToCharBuffA(const char *s, char *dst, DWORD n) {
    memmove(dst, s, n);
    return TRUE;
}
DWORD CharUpperBuffA(char *p, DWORD n) {
    for (DWORD i = 0; i < n; ++i)
        if ((unsigned char)p[i] >= 128)
            ++i;
        else
            p[i] = toupper(p[i]);
    return n;
}
DWORD CharLowerBuffA(char *p, DWORD n) {
    for (DWORD i = 0; i < n; ++i)
        if ((unsigned char)p[i] >= 128)
            ++i;
        else
            p[i] = tolower(p[i]);
    return n;
}
