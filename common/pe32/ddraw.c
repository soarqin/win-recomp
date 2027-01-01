#include "host.h"

enum { DRAW = DD_BASE, SURFACE = DRAW + 256, PALETTE = SURFACE + 256, CLIPPER = PALETTE + 256 };
static u32 width = 640, height = 480, depth = 16, colors[256], front, back;
typedef struct { u32 methods, refs, bits, attached; } Object;

static u32 object(u32 type) {
    u32 va = alloc_guest(sizeof(Object) + 40 * 4);
    if (!va) fail("COM allocation", type);
    Object *o = PTR(va);
    o->refs = 1;
    o->methods = va + sizeof(Object);
    for (u32 i = 0; i < 40; ++i) MEM32(o->methods + 4*i) = type + i;
    if (type == SURFACE) {
        o->bits = alloc_guest(width * height * (depth / 8));
        if (!o->bits) fail("surface", va);
    }
    return va;
}

static u32 release(u32 va) {
    Object *o = PTR(va);
    if (--o->refs) return o->refs;
    if (o->attached) release(o->attached);
    if (va == front) front = 0;
    if (va == back) back = 0;
    if (o->bits) free_guest(o->bits);
    free_guest(va);
    return 0;
}

static void palette(u32 start, u32 count, const PALETTEENTRY *entries) {
    if (start > 256 || count > 256-start) fail("palette range", start);
    for (u32 i = 0; i < count; ++i)
        colors[start+i] = entries[i].peRed << 16 | entries[i].peGreen << 8 | entries[i].peBlue;
}

static void format(u32 *d) {
    d[0] = 32; d[1] = depth == 8 ? 0x60 : 0x40; d[2] = 0; d[3] = depth;
    d[4] = depth == 8 ? 0 : 0xf800; d[5] = depth == 8 ? 0 : 0x7e0; d[6] = depth == 8 ? 0 : 31;
    d[7] = 0;
}

void draw_api(u32 id, u32 *a) {
    if (id == api_DirectDrawCreate) { MEM32(a[2]) = object(DRAW); RET(3, S_OK); }
    Object *o = PTR(a[1]);
    if (!o || MEM32(o->methods + 4*(id & 255)) != id) fail("DirectDraw object", id);
    switch (id & 255) {
    case 1: RET(1, ++o->refs);
    case 2: RET(1, release(a[1]));
    }
    switch (id) {
    case DRAW + 20: RET(3, S_OK);
    case DRAW + 21:
        if (!a[2] || !a[3] || a[2] > 800 || a[3] > 600) {
            if (testing) fprintf(stderr, "[mode] unsupported %u x %u\n", a[2], a[3]);
            RET(4, 0x88760078u);
        }
        width = a[2]; height = a[3]; depth = a[4];
        if (!width || width > 800 || !height || height > 600 || (depth != 8 && depth != 16))
            fail("display format", depth);
        if (testing) fprintf(stderr, "[screen] %ux%ux%u\n", width, height, depth);
        RET(4, S_OK);
    case DRAW + 19: RET(1, S_OK);
    case DRAW + 4: MEM32(a[3]) = object(CLIPPER); RET(4, S_OK);
    case DRAW + 5:
        palette(0, 256, PTR(a[3]));
        MEM32(a[4]) = object(PALETTE); RET(5, S_OK);
    case DRAW + 6: {
        u32 *desc = PTR(a[2]);
        u32 va = object(SURFACE);
        if (desc[26] & 0x200) {
            front = va;
            if ((desc[1] & 0x20) && desc[5] == 1)
                ((Object *)PTR(va))->attached = back = object(SURFACE);
        } else back = va;
        MEM32(a[3]) = va;
        RET(4, S_OK);
    }
    case SURFACE + 12:
        if (!o->attached) RET(3, 0x887600ff);
        MEM32(a[3]) = o->attached;
        ++((Object *)PTR(o->attached))->refs;
        RET(3, S_OK);
    case SURFACE + 21: format(PTR(a[2])); RET(2, S_OK);
    case SURFACE + 25: case SURFACE + 22: {
        if (id == SURFACE + 25 && a[2]) fail("partial surface lock", a[2]);
        u32 *d = PTR(id == SURFACE + 25 ? a[3] : a[2]);
        if (d[0] != 108) fail("surface descriptor", d[0]);
        d[1] = 0x180e; d[2] = height; d[3] = width; d[4] = width * (depth / 8); d[9] = o->bits;
        format(d+18);
        RET(id == SURFACE + 25 ? 5 : 2, S_OK);
    }
    case SURFACE + 32:
        if (a[1] == front) present(PTR(o->bits), width, height, depth, colors);
        RET(2, S_OK);
    case SURFACE + 27: case SURFACE + 24: RET(1, S_OK);
    case SURFACE + 28: case SURFACE + 31: RET(2, S_OK);
    case SURFACE + 11: case SURFACE + 5: {
        u32 source = id == SURFACE + 11 ? back : a[3];
        if (a[1] != front || !source || source != back) fail("surface transfer", source);
        Object *s = PTR(source);
        if (id == SURFACE + 11) {
            u32 tmp = o->bits; o->bits = s->bits; s->bits = tmp;
        } else memcpy(PTR(o->bits), PTR(s->bits), width * height * (depth / 8));
        present(PTR(o->bits), width, height, depth, colors);
        RET(id == SURFACE + 11 ? 3 : 6, S_OK);
    }
    case PALETTE + 6: palette(a[3], a[4], PTR(a[5])); RET(5, S_OK);
    case CLIPPER + 8: RET(3, S_OK);
    default: fail("DirectDraw method", id);
    }
}
