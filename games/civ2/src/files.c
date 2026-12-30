/* Civ2's Win16 OPENFILENAME is 72 bytes. Guest paths remain under C:\CIV2.
 * Never pass a 16:16 address or a guest HWND to the native dialog. */
#include "runtime_api.h"
#include "recomp_game.h"
#include <windows.h>
#include <commdlg.h>

/* Scenario saves retain their resource directory. Paths may descend through
 * ordinary folders under SCENARIO, never junctions or parent references. */
static int valid_path(char *base, int save) {
    if (!*base || strpbrk(base, "/:") || strstr(base, "..")) return 0;
    if (!strchr(base, '\\')) return 1;
    if (_strnicmp(base, "SCENARIO\\", 9)) return 0;
    for (char *p = base; *p; p++) {
        if (p[0] == '\\' && (!p[1] || p[1] == '\\' || p[1] == '.')) return 0;
    }
    const char *ext = strrchr(base, '.');
    return ext && ((!save && !_stricmp(ext, ".scn")) || !_stricmp(ext, ".sav"));
}

extern HWND recomp_real_hwnd(uint16_t);
extern const char *recomp_installed_dir(const char *);
static char scenario[MAX_PATH], requested[MAX_PATH], target[MAX_PATH];

/* Map one validated common-dialog selection, never an arbitrary DOS path. */
int civ_save_path(const char *dos, char *out, size_t size) {
    if (!strchr(dos, '\\') || !strchr(strchr(dos, '\\') + 1, '\\')) return 0;
    if (!requested[0] || _stricmp(dos, requested)) return 0;
    requested[0] = 0;
    if (strlen(target) >= size) return -1;
    strcpy(out, target);
    return 1;
}

/* The original common dialog changes the current directory. Keep that
 * behaviour local to read-only scenario resources, with a base-game fallback. */
int civ_scenario_file(const char *file, char *path, int cap) {
    if (!scenario[0] || !file || !*file) return 0;
    const char *name = file;
    for (const char *p = file; *p; ++p) if (*p == '/' || *p == '\\') name = p + 1;
    const char *ext = strrchr(name, '.');
    if (!ext || strpbrk(name, ":") || strstr(name, "..")) return 0;
    int sound = !_stricmp(ext, ".wav");
    if (!sound && _stricmp(ext, ".txt") && _stricmp(ext, ".gif") && _stricmp(ext, ".bmp")) return 0;
    int n = snprintf(path, cap, "%s%s%s", scenario, sound ? "SOUND\\" : "", name);
    if (n <= 0 || n >= cap) return 0;
    DWORD attr = GetFileAttributesA(path);
    if (attr == INVALID_FILE_ATTRIBUTES || (attr & (FILE_ATTRIBUTE_REPARSE_POINT | FILE_ATTRIBUTE_DIRECTORY)))
        return 0;
    if (getenv("WINPORT_TEST")) fprintf(stderr, "[scenario] %s\n", name);
    return 1;
}

static DWORD dialog_error;
char replay_open[128], replay_save[128];

static int select_file(CPU *cpu, int save) {
    uint16_t off = mem_read16(cpu, cpu->ss, cpu->sp + 4);
    uint16_t seg = mem_read16(cpu, cpu->ss, cpu->sp + 6);
    dialog_error = 0;
    requested[0] = 0;
    if (!seg || mem_read32(cpu, seg, off) != 72) return 0;
    uint32_t dst = mem_read32(cpu, seg, off + 24);
    uint32_t cap = mem_read32(cpu, seg, off + 28);
    if (!(dst >> 16) || !cap) return 0;

    char folder[MAX_PATH], path[MAX_PATH] = "", guest[256];
    DWORD n = GetFullPathNameA(recomp_installed_dir("."), sizeof folder, folder, NULL);
    if (!n || n >= sizeof folder - 1) return 0;
    if (getenv("WINPORT_TEST")) {
        char *choice = save ? replay_save : replay_open;
        for (char *p = choice; *p; ++p) if (*p == '/') *p = '\\';
        if (!valid_path(choice, save)) return 0;
        if (snprintf(path, sizeof path, "%s\\%s", folder, choice) >= sizeof path) return 0;
        choice[0] = 0;
        DWORD attr = GetFileAttributesA(path);
        if (save ? attr != INVALID_FILE_ATTRIBUTES :
            (attr == INVALID_FILE_ATTRIBUTES || (attr & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT))))
            return 0;
    } else {
        OPENFILENAMEA ofn = {0};
        ofn.lStructSize = sizeof ofn;
        ofn.hwndOwner = recomp_real_hwnd(mem_read16(cpu, seg, off + 4));
        ofn.lpstrFilter = "Civilization II\0*.sav;*.scn;*.mp\0All files\0*.*\0";
        ofn.lpstrFile = path;
        ofn.nMaxFile = sizeof path;
        ofn.lpstrInitialDir = save && scenario[0] ? scenario : folder;
        ofn.lpstrDefExt = "sav";
        ofn.Flags = OFN_NOCHANGEDIR | OFN_PATHMUSTEXIST | OFN_HIDEREADONLY |
                    (save ? OFN_OVERWRITEPROMPT : OFN_FILEMUSTEXIST);
        if (!(save ? GetSaveFileNameA(&ofn) : GetOpenFileNameA(&ofn))) {
            dialog_error = CommDlgExtendedError();
            return 0;
        }
    }
    char *leaf = path + n + 1;
    if (_strnicmp(folder, path, n) || path[n] != '\\' || !valid_path(leaf, save)) return 0;
    for (char *q = leaf; ; q++) {
        if (*q && *q != '\\') continue;
        char ch = *q;
        *q = 0;
        DWORD attr = GetFileAttributesA(path);
        *q = ch;
        if (attr == INVALID_FILE_ATTRIBUTES ? (ch || !save) : (attr & FILE_ATTRIBUTE_REPARSE_POINT))
            return 0;
        if (!ch) break;
    }
    if (save && (!strrchr(leaf, '.') || _stricmp(strrchr(leaf, '.'), ".sav"))) return 0;
    int len = snprintf(guest, sizeof guest, "%s\\%s", recomp_game.guest_dir, leaf);
    if (len <= 0 || len >= sizeof guest || len >= cap || (uint16_t)dst + len >= 65536) return 0;
    for (int i = 0; i <= len; ++i) mem_write8(cpu, dst >> 16, dst + i, guest[i]);
    mem_write16(cpu, seg, off + 52, (uint16_t)(strrchr(guest, '\\') + 1 - guest));
    const char *dot = strrchr(guest, '.');
    mem_write16(cpu, seg, off + 54, dot ? (uint16_t)(dot + 1 - guest) : 0);
    if (save) {
        strcpy(requested, guest);
        strcpy(target, path);
    } else {
        scenario[0] = 0;
        if (strchr(leaf, '\\')) {
            size_t len = strrchr(path, '\\') + 1 - path;
            memcpy(scenario, path, len);
            scenario[len] = 0;
        }
    }
    fprintf(stderr, "[dialog] %s %s\n", save ? "save" : "open", leaf);
    return 1;
}

void COMMDLG_GETOPENFILENAME(CPU *cpu) { cpu->ax = (uint16_t)select_file(cpu, 0); cpu->sp += 8; }
void COMMDLG_GETSAVEFILENAME(CPU *cpu) { cpu->ax = (uint16_t)select_file(cpu, 1); cpu->sp += 8; }
void COMMDLG_COMMDLGEXTENDEDERROR(CPU *cpu) {
    cpu->ax = (uint16_t)dialog_error;
    cpu->dx = (uint16_t)(dialog_error >> 16);
    cpu->sp += 4;
}

extern int civ_io(CPU *);
int recomp_game_int21(CPU *cpu) { return civ_io(cpu); }
