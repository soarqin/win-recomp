#include "host.h"

int game_writable(const char *name) {
    if (strlen(name) == 17 && !_strnicmp(name, "SAVES\\SANGO", 11) &&
        strspn(name + 11, "0123456789") == 2 && !_stricmp(name + 13, ".SAV"))
        return !(GetFileAttributesW(L"SAVES") & FILE_ATTRIBUTE_REPARSE_POINT);
    if (!_stricmp(name, "ODINSAN.DAT")) return 1;
    return (strlen(name) == 12 && !_strnicmp(name, "PAK", 3) &&
            strspn(name + 3, "0123456789") == 5 && !_stricmp(name + 8, ".TMP"));
}

void game_api(u32 id, u32 *a) {
    if (id == api_wsprintfA && !strcmp(STR(a[2]), "music\\%02d.wav"))
        RET(0, snprintf(PTR(a[1]), 128, "music\\%02d.wav", (int)a[3]));
    fail(api_name(id), id);
}
