#include "shim.h"

/* Only the startup/shutdown and exception-vector services are imported by
 * this Borland runtime. The x87 instructions themselves run in the lift. */
static uint32_t fp_handler;
void WIN87EM___FPMATH(CPU *cpu) {
    switch (cpu->bx) {
    case 0: case 1: case 2:
        fpu_init(cpu);
        fp_handler = 0;
        cpu->ax = 0;
        break;
    case 3:
        fp_handler = (uint32_t)cpu->dx << 16 | cpu->ax;
        break;
    default:
        fprintf(stderr, "[unsupported] win87em service %u\n", cpu->bx);
        cpu->ax = 0xffff;
    }
    cpu->sp += 4;
}

void KEYBOARD_OEMTOANSI(CPU *cpu) {
    char buf[1024];
    int ok = string16(cpu, arg(cpu, 4), buf, sizeof buf);
    size_t n = ok ? strlen(buf) + 1 : 0;
    char *dst = ok ? guest(cpu, arg(cpu, 0), n) : NULL;
    finish(cpu, 8, dst && OemToCharBuffA(buf, dst, (DWORD)n));
}

static void change_case(CPU *cpu, int upper) {
    uint32_t p = arg(cpu, 0);
    if (!(p >> 16)) {
        char b[2] = {(char)p, 0};
        if (upper) CharUpperBuffA(b, 1); else CharLowerBuffA(b, 1);
        p = (unsigned char)b[0];
    } else {
        char buf[1024];
        if (string16(cpu, p, buf, sizeof buf)) {
            size_t n = strlen(buf);
            char *dst = guest(cpu, p, n + 1);
            if (dst && upper) CharUpperBuffA(dst, (DWORD)n);
            else if (dst) CharLowerBuffA(dst, (DWORD)n);
        }
    }
    finish(cpu, 4, p);
}
void USER_ANSIUPPER(CPU *cpu) { change_case(cpu, 1); }
void USER_ANSILOWER(CPU *cpu) { change_case(cpu, 0); }
void KERNEL_ISBADHUGEREADPTR(CPU *cpu) { finish(cpu, 8, !guest(cpu, arg(cpu, 4), arg(cpu, 0))); }

static uint16_t locks[65536];
void KERNEL_GLOBALPAGELOCK(CPU *cpu) {
    uint16_t sel = word(cpu, 0);
    finish(cpu, 2, cpu->sel_base[sel] == RECOMP_GUARD_BASE ? 0 : ++locks[sel]);
}
void KERNEL_GLOBALPAGEUNLOCK(CPU *cpu) {
    uint16_t sel = word(cpu, 0);
    finish(cpu, 2, locks[sel] ? --locks[sel] : 0);
}

/* Expose the installation and optical media only. A private directory
 * supplied by the player can provide the data track at guest drive D. */
int civ_drive_type(unsigned id) {
    if (id == 2) return 3;
    if (id == 3 && getenv("WINPORT_CD")) {
        DWORD attr = GetFileAttributesA(getenv("WINPORT_CD"));
        return (attr != INVALID_FILE_ATTRIBUTES && (attr & FILE_ATTRIBUTE_DIRECTORY)) ? 4 : 0;
    }
    if (id >= 26 || getenv("WINPORT_TEST") || !(GetLogicalDrives() & (1u << id))) return 0;
    char root[] = "D:\\";
    root[0] = 'A' + id;
    return GetDriveTypeA(root) == DRIVE_CDROM ? 4 : 0;
}

int civ_disc_path(const char *name, char *dest, int size) {
    if (!*name || _strnicmp(name + 1, ":\\CIV2\\", 7) ||
        strstr(name, "..") || strpbrk(name + 8, ":/")) return 0;
    unsigned id = (name[0] & ~32u) - 'A';
    if (civ_drive_type(id) != 4) return 0;
    if (id != 3 || !getenv("WINPORT_CD")) return snprintf(dest, size, "%s", name) < size;
    /* Accept the CD root, or a copy of its CIV2 folder. */
    const char *base = getenv("WINPORT_CD");
    char sub[MAX_PATH];
    int n = snprintf(sub, sizeof sub, "%s\\CIV2", base);
    if (n < 0 || n >= sizeof sub) return 0;
    DWORD attr = GetFileAttributesA(sub);
    if (attr != INVALID_FILE_ATTRIBUTES && (attr & FILE_ATTRIBUTE_DIRECTORY)) base = sub;
    n = snprintf(dest, size, "%s\\%s", base, name + 8);
    return n > 0 && n < size;
}

void KERNEL_GETDRIVETYPE(CPU *cpu) {
    finish(cpu, 2, civ_drive_type(word(cpu, 0)));
}
