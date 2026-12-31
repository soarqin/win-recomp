#include <windows.h>
static DWORD ticks(void) {
    static DWORD ms;
    return getenv("WINPORT_TEST") ? (ms += 16) : GetTickCount();
}
#define GetTickCount ticks
#define USER_MESSAGEBOX host_message
#define MMSYSTEM_SNDPLAYSOUND host_sound
#define WING_WINGSETDIBCOLORTABLE host_set_colors
#include "win16_impl.c"
#undef GetTickCount

#undef MMSYSTEM_SNDPLAYSOUND
void MMSYSTEM_SNDPLAYSOUND(CPU *cpu) {
    uint16_t s = a16(cpu, 4), o = a16(cpu, 2);
    if (s && !(a16(cpu, 0) & SND_MEMORY) && mem_read8(cpu, s, o + 1) == ':') {
        mem_write16(cpu, cpu->ss, cpu->sp + 6, o + 2);
        if (getenv("WINPORT_TEST")) {
            char file[64], path[MAX_PATH];
            read_asciiz(cpu, s, o + 2, file, sizeof file);
            if (!map_guest_path(file, path, sizeof path) || GetFileAttributesA(path) == INVALID_FILE_ATTRIBUTES)
                exit(43);
            fprintf(stderr, "[wave] %s\n", file);
        }
    }
    host_sound(cpu);
}

static int local_file(CPU *cpu, int create) {
    char name[192], path[MAX_PATH];
    read_asciiz(cpu, cpu->ds, cpu->dx, name, sizeof name);
    const char *leaf = name;
    if (isalpha((unsigned char)leaf[0]) && leaf[1] == ':') leaf += 2;
    if (!_strnicmp(leaf, "\\EKD2\\", 6)) leaf += 6;
    const char *ext = strrchr(leaf, '.');
    int save = ext && (!_stricmp(ext, ".e2s") || !_stricmp(leaf, "msave.e2"));
    int writing = create || ((cpu->al & 3) && save);
    if (getenv("WINPORT_TEST")) fprintf(stderr, "[file] %s %s mode=%d\n", create ? "create" : "open", name, create ? 0 : cpu->al);
    if (!*leaf || strpbrk(leaf, ":/\\") || strstr(leaf, "..") || (writing && !save) ||
            snprintf(path, sizeof path, "%s/%s", DATA_DIR, leaf) >= sizeof path) return 5;
    DWORD a = GetFileAttributesA(path);
    if (a != INVALID_FILE_ATTRIBUTES && (a & (FILE_ATTRIBUTE_REPARSE_POINT | FILE_ATTRIBUTE_DIRECTORY))) return 5;
    FILE *f = fopen(path, create ? "w+b" : writing ? "r+b" : "rb");
    if (!f) return 2;
    cpu->ax = lfile_add(f);
    return cpu->ax == 0xffff ? 4 : 0;
}

int ekd2_dos(CPU *cpu) {
    static uint32_t handler[256];
    int error = 0;
    switch (cpu->ah) {
    case 0x19: cpu->al = 2; break;
    case 0x25: handler[cpu->al] = MAKELONG(cpu->dx, cpu->ds); break;
    case 0x35:
        cpu->bx = LOWORD(handler[cpu->al]);
        cpu->es = HIWORD(handler[cpu->al]);
        break;
    case 0x3c: case 0x3d:
        error = local_file(cpu, cpu->ah == 0x3c);
        break;
    case 0x40: {
        FILE *f = lfile(cpu->bx);
        if (!f) { error = 6; break; }
        uint16_t i = 0;
        while (i < cpu->cx && fputc(mem_read8(cpu, cpu->ds, cpu->dx + i), f) != EOF) ++i;
        cpu->ax = i;
        if (i != cpu->cx || fflush(f)) error = 5;
        break;
    }
    case 0x44:
        if (cpu->al != 8) return 0;
        cpu->ax = 1;
        break;
    case 0x48:
        if (cpu->bx != 0xffff) return 0;
        cpu->bx = min(0xffffu, (cpu->heap_end - cpu->heap_next) / 16);
        error = 8;
        break;
    default: return 0;
    }
    if (error) {
        cpu->flags |= FLAG_CF;
        cpu->ax = error;
    } else cpu->flags &= ~FLAG_CF;
    return 1;
}


#undef WING_WINGSETDIBCOLORTABLE
extern HWND g_main_hwnd_of(void);

void WING_WINGSETDIBCOLORTABLE(CPU *cpu) {
    host_set_colors(cpu);
    HWND h = g_main_hwnd_of();
    if (!h || !g_present_live || g_wing_cur < 0 || !cpu->ax) return;
    memcpy(g_present_pal, g_wing[g_wing_cur].pal, sizeof g_present_pal);
    HDC dc = GetDC(h);
    if (dc) {
        recomp_present_paint(dc);
        ReleaseDC(h, dc);
    }
}
