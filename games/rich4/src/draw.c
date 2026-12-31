#include "host.h"
#include <ddraw.h>

uint16_t *screen;

typedef struct {
    u32 vtable, pixels;
    int w, h, stride;
} Surface;
static HDC dc;
static HBITMAP bitmap;
static void *bits;
static Surface *active;
static HGDIOBJ handles[256];

static u32 handle(HGDIOBJ obj) {
    if (!obj || obj == HGDI_ERROR) return 0;
    for (int i=1; i<ARRAYSIZE(handles); i++) if (handles[i] == obj) return i;
    for (int i=1; i<ARRAYSIZE(handles); i++) if (!handles[i]) { handles[i] = obj; return i; }
    fail("GDI objects", 0);
}

static void format(u32 *p) {
    memset(p, 0, 32);
    p[0] = 32; p[1] = 0x40; p[3] = 16;
    p[4] = 0x7c00; p[5] = 0x3e0; p[6] = 31;
}

static u32 surface(u32 desc) {
    u32 *d = PTR(desc), va = object(SURFACE, sizeof(Surface));
    Surface *s = PTR(va);
    int primary = (d[26] & 0x200) != 0;
    s->w = primary ? WIDTH : d[3];
    s->h = primary ? HEIGHT : d[2];
    if (s->w <= 0 || s->w > 4096 || s->h <= 0 || s->h > 4096) fail("surface dimensions", va);
    s->stride = (s->w * 2 + 3) & ~3;
    s->pixels = alloc_guest(s->stride * s->h);
    if (!s->pixels) fail("surface memory", va);
    if (primary) screen = PTR(s->pixels);
    return va;
}

static HRESULT blit(Surface *dest, int x, int y, Surface *src, RECT *r) {
    RECT all = {0, 0, src->w, src->h};
    if (!r) r = &all;
    if (x < 0 || y < 0 || r->left < 0 || r->top < 0 || r->right > src->w || r->bottom > src->h ||
        r->right <= r->left || r->bottom <= r->top) return DDERR_INVALIDRECT;
    int w = r->right - r->left, h = r->bottom - r->top;
    if (x > dest->w-w || y > dest->h-h) return DDERR_INVALIDRECT;
    for (int i=0; i<h; i++)
        memmove(PTR(dest->pixels + (y+i)*dest->stride + x*2),
                PTR(src->pixels + (r->top+i)*src->stride + r->left*2), w*2);
    return DD_OK;
}

static int unicode(wchar_t *w, u32 str, int len) {
    return MultiByteToWideChar(950, 0, STR(str), len, w, 2048);
}

void draw_api(u32 id, u32 *a) {
    Surface *s = PTR(a[1]);
    wchar_t text[2048];
    switch (id) {
    case api_DirectDrawCreate: MEM32(a[2]) = object(DD, 4); RET(3, 0);
    case DD+0x58: RET(3, a[2] == 1 || a[2] == 4 ? 0 : E_INVALIDARG);
    case DD+0x50: RET(3, a[2] == 1 ? 0 : E_INVALIDARG);
    case DD+0x54: RET(4, a[2]==WIDTH && a[3]==HEIGHT && a[4]==16 ? 0 : E_INVALIDARG);
    case DD+0x18: MEM32(a[3]) = surface(a[2]); RET(4, 0);
    case DD+0x4c: RET(1, 0);
    case SURFACE+8:
        if (screen == PTR(s->pixels)) screen = NULL;
        free_guest(s->pixels);
    case DD+8: free_guest(a[1]); RET(1, 0);
    case SURFACE+0x6c: RET(1, 0);
    case SURFACE+0x54: format(PTR(a[2])); RET(2, 0);
    case SURFACE+0x64: {
        u32 *d = PTR(a[3]);
        RECT *r = PTR(a[2]);
        if (r && (r->left < 0 || r->top < 0 || r->right > s->w || r->bottom > s->h))
            fail("lock bounds", a[1]);
        d[1] = 0x180e; d[2] = s->h; d[3] = s->w; d[4] = s->stride;
        d[9] = s->pixels + (r ? r->top*s->stride + r->left*2 : 0);
        format(d+18);
        RET(5, 0);
    }
    case SURFACE+0x80: RET(2, 0);
    case SURFACE+0x1c: RET(6, blit(s, a[2], a[3], PTR(a[4]), PTR(a[5])));
    case SURFACE+0x44: {
        if (active) fail("nested surface DC", a[1]);
        BITMAPINFO info = {.bmiHeader = {40,s->w,-s->h,1,16,BI_RGB}};
        dc = CreateCompatibleDC(NULL);
        bitmap = CreateDIBSection(dc, &info, DIB_RGB_COLORS, &bits, NULL, 0);
        if (!dc || !bitmap || !SelectObject(dc, bitmap)) fail("surface DC", GetLastError());
        memcpy(bits, PTR(s->pixels), s->stride*s->h);
        active = s;
        MEM32(a[2]) = 1;
        RET(2, 0);
    }
    case SURFACE+0x68:
        if (active != s) fail("release DC", a[1]);
        GdiFlush();
        memcpy(PTR(s->pixels), bits, s->stride*s->h);
        DeleteDC(dc); DeleteObject(bitmap);
        dc = NULL; active = NULL;
        RET(2, 0);
    case api_GetStockObject: RET(1, handle(GetStockObject(a[1])));
    case api_CreateSolidBrush: RET(1, handle(CreateSolidBrush(a[1])));
    case api_CreatePen: RET(3, handle(CreatePen(a[1],a[2],a[3])));
    case api_CreateFontA:
        if (!a[14] || !unicode(text,a[14],-1)) text[0] = 0;
        RET(14, handle(CreateFontW(a[1],a[2],a[3],a[4],a[5],a[6],a[7],a[8],CHINESEBIG5_CHARSET,
            a[10],a[11],NONANTIALIASED_QUALITY,a[13],text)));
    case api_DeleteObject: {
        if (a[1] >= ARRAYSIZE(handles)) fail("object", a[1]);
        BOOL ok = DeleteObject(handles[a[1]]);
        if (ok) handles[a[1]]=NULL;
        RET(1,ok);
    }
    case api_SelectObject:
        if (a[2] >= ARRAYSIZE(handles)) fail("select", a[2]);
        RET(2,handle(SelectObject(dc,handles[a[2]])));
    case api_SetBkMode: RET(2,SetBkMode(dc,a[2]));
    case api_SetTextCharacterExtra: RET(2,SetTextCharacterExtra(dc,a[2]));
    case api_SetTextColor: RET(2,SetTextColor(dc,a[2]));
    case api_TextOutA: RET(5,TextOutW(dc,a[2],a[3],text,unicode(text,a[4],a[5])));
    case api_DrawTextA: {
        int n = unicode(text,a[2],a[3]);
        RET(5,DrawTextW(dc,text,a[3]==UINT32_MAX ? -1 : n,PTR(a[4]),a[5]));
    }
    case api_MoveToEx: RET(4,MoveToEx(dc,a[2],a[3],PTR(a[4])));
    case api_LineTo: RET(3,LineTo(dc,a[2],a[3]));
    case api_Ellipse: RET(5,Ellipse(dc,a[2],a[3],a[4],a[5]));
    case api_Pie: RET(9,Pie(dc,a[2],a[3],a[4],a[5],a[6],a[7],a[8],a[9]));
    case api_FloodFill: RET(4,FloodFill(dc,a[2],a[3],a[4]));
    default: fail("drawing method", id);
    }
}
