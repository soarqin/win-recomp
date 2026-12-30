/* The host's diagnostic table holds 8192 pointers. Large NE lifts have
 * many more entries. Only the verification build replaces the hit sink. */
#define recomp_fn_hit host_fn_hit
#include "main.c"
#undef recomp_fn_hit

void recomp_fn_hit(const char *label) {
    static unsigned char seen[RECOMP_NUM_SEG + 1][65536 / 8];
    if (g_watch_ds) host_fn_hit(label);
    if (!g_fncount) return;
    /* The inventory is emitted as segNNN_HHHH by the pinned lifter. */
    char *tail;
    unsigned seg = (unsigned)strtoul(label + 3, &tail, 10);
    if (!seg || seg > RECOMP_NUM_SEG || *tail != '_') exit(41);
    unsigned off = (unsigned)strtoul(tail + 1, &tail, 16);
    if (*tail || off > 65535) exit(41);
    unsigned char *byte = &seen[seg][off / 8];
    unsigned bit = 1u << (off % 8);
    if (*byte & bit) return;
    *byte |= bit;
    for (int i = 0; i < RECOMP_NUM_MODULES; i++) {
        const RecompModule *m = &RECOMP_MODULES[i];
        if (m->first_seg <= seg && seg <= m->last_seg) {
            fprintf(stderr, "[hit] %s %03u:%04X\n", m->name, seg - m->first_seg + 1, off);
            return;
        }
    }
    exit(42);
}
