#include <SDL_ttf.h>
#include <fontconfig/fontconfig.h>
#include <iconv.h>
#include "internal.h"

typedef struct Object {
    int kind, stock;
    COLORREF color;
    LOGFONTA font;
    BITMAP bitmap;
    uint32_t colors[256];
    int bottom;
    struct Object *next;
} Object;
enum { BRUSH, PEN, FONT, BITMAP_OBJ, PALETTE };
typedef struct {
    HWND owner;
    Object *obj[5];
    COLORREF fg, bg;
    int mode, align;
    POINT pos;
} Context;
static Object stocks[24], *objects;
static int count;

static Object *object(int kind) {
    Object *o = calloc(1, sizeof *o);
    if (!o) return NULL;
    o->kind = kind;
    o->next = objects;
    objects = o;
    ++count;
    return o;
}
int desktop_objects(void) { return count; }
HGDIOBJ GetStockObject(int i) {
    if ((unsigned)i >= 24) return NULL;
    Object *o = &stocks[i];
    if (!o->stock) {
        o->kind = i <= 5 ? BRUSH : i <= 8 ? PEN : i == DEFAULT_PALETTE ? PALETTE : FONT;
        o->color = i == WHITE_BRUSH || i == WHITE_PEN ? 0xffffff : 0;
        if (i == LTGRAY_BRUSH) o->color = 0xc0c0c0;
        if (i == GRAY_BRUSH) o->color = 0x808080;
        if (i == DKGRAY_BRUSH) o->color = 0x404040;
        o->font.lfHeight = 14;
        o->stock = 1;
    }
    return (HGDIOBJ)o;
}
BOOL DeleteObject(HGDIOBJ obj) {
    Object **p = &objects;
    while (*p && (HGDIOBJ)*p != obj)
        p = &(*p)->next;
    if (!*p) return FALSE;
    Object *o = *p;
    *p = o->next;
    free(o->bitmap.bmBits);
    free(o);
    --count;
    return TRUE;
}
HDC GetDC(HWND h) {
    Context *d = calloc(1, sizeof *d);
    if (!d) return NULL;
    d->owner = h;
    d->obj[FONT] = (Object *)GetStockObject(SYSTEM_FONT);
    d->obj[BRUSH] = (Object *)GetStockObject(WHITE_BRUSH);
    d->obj[PEN] = (Object *)GetStockObject(BLACK_PEN);
    d->obj[PALETTE] = (Object *)GetStockObject(DEFAULT_PALETTE);
    d->bg = 0xffffff;
    d->mode = OPAQUE;
    return (HDC)d;
}
HWND WindowFromDC(HDC dc) { return dc ? ((Context *)dc)->owner : NULL; }
INT ReleaseDC(HWND h, HDC dc) {
    free(dc);
    return 1;
}
BOOL DeleteDC(HDC dc) {
    free(dc);
    return TRUE;
}
HDC CreateCompatibleDC(HDC src) { return GetDC(NULL); }
HDC CreateDCA(const char *driver, const char *name, const char *out, const DEVMODEA *mode) {
    return GetDC(NULL);
}
HGDIOBJ SelectObject(HDC dc, HGDIOBJ h) {
    Context *d = (Context *)dc;
    Object *o = (Object *)h;
    if (!d || !o) return NULL;
    Object *old = d->obj[o->kind];
    d->obj[o->kind] = o;
    return (HGDIOBJ)old;
}
HPALETTE SelectPalette(HDC dc, HPALETTE p, BOOL background) { return (HPALETTE)SelectObject(dc, (HGDIOBJ)p); }
UINT RealizePalette(HDC dc) { return 0; }
HPALETTE CreatePalette(const LOGPALETTE *p) {
    Object *o = object(PALETTE);
    if (!o) return NULL;
    for (int i = 0; i < min(p->palNumEntries, 256); ++i) {
        PALETTEENTRY c = p->palPalEntry[i];
        o->colors[i] = (c.peRed << 16) | (c.peGreen << 8) | c.peBlue;
    }
    return (HPALETTE)o;
}
HBRUSH CreateSolidBrush(COLORREF c) {
    Object *o = object(BRUSH);
    if (o) o->color = c;
    return (HBRUSH)o;
}
HBRUSH GetSysColorBrush(int i) { return GetStockObject(i == COLOR_WINDOWTEXT ? BLACK_BRUSH : WHITE_BRUSH); }
HPEN CreatePen(int style, int width, COLORREF c) {
    Object *o = object(PEN);
    if (o) o->color = c;
    return (HPEN)o;
}
COLORREF SetTextColor(HDC dc, COLORREF c) {
    Context *d = (Context *)dc;
    COLORREF old = d->fg;
    d->fg = c;
    return old;
}
COLORREF SetBkColor(HDC dc, COLORREF c) {
    Context *d = (Context *)dc;
    COLORREF old = d->bg;
    d->bg = c;
    return old;
}
INT SetBkMode(HDC dc, int mode) {
    Context *d = (Context *)dc;
    int old = d->mode;
    d->mode = mode;
    return old;
}
UINT SetTextAlign(HDC dc, UINT a) {
    Context *d = (Context *)dc;
    UINT old = d->align;
    d->align = a;
    return old;
}
UINT GetTextAlign(HDC dc) { return ((Context *)dc)->align; }
INT SetStretchBltMode(HDC dc, int mode) { return COLORONCOLOR; }
INT SetMapMode(HDC dc, int mode) { return MM_TEXT; }
BOOL SetWindowExtEx(HDC dc, int x, int y, SIZE *s) { return FALSE; }
BOOL SetViewportExtEx(HDC dc, int x, int y, SIZE *s) { return FALSE; }
BOOL DPtoLP(HDC dc, POINT *p, int n) { return TRUE; }
BOOL GdiFlush(void) { return TRUE; }

static Object *bitmap(int w, int h, int depth) {
    if (w <= 0 || w > 8192 || !h || h < -8192 || h > 8192 ||
        (depth != 1 && depth != 4 && depth != 8 && depth != 16 && depth != 24 && depth != 32))
        return NULL;
    Object *o = object(BITMAP_OBJ);
    if (!o) return NULL;
    int pitch = ((w * depth + 31) / 32) * 4;
    o->bottom = h > 0;
    o->bitmap = (BITMAP){0, w, abs(h), pitch, 1, depth, calloc(abs(h), pitch)};
    if (!o->bitmap.bmBits) {
        DeleteObject((HGDIOBJ)o);
        return NULL;
    }
    return o;
}
HBITMAP CreateDIBSection(HDC dc, const BITMAPINFO *b, UINT use, void **bits, HANDLE file, DWORD offset) {
    const BITMAPINFOHEADER *h = &b->bmiHeader;
    Object *o = bitmap(h->biWidth, h->biHeight, h->biBitCount);
    if (!o) return NULL;
    *bits = o->bitmap.bmBits;
    if (h->biBitCount <= 8) {
        int n = h->biClrUsed ? min(h->biClrUsed, 256) : 1 << h->biBitCount;
        memcpy(o->colors, b->bmiColors, n * 4);
    }
    return (HBITMAP)o;
}
HBITMAP CreateBitmap(int w, int h, UINT planes, UINT depth, const void *src) {
    Object *o = bitmap(w, h, depth);
    if (o && src) {
        int stride = ((w * depth + 15) / 16) * 2;
        for (int i = 0; i < abs(h); ++i)
            memcpy((char *)o->bitmap.bmBits + i * o->bitmap.bmWidthBytes, (const char *)src + i * stride,
                   stride);
    }
    return (HBITMAP)o;
}
HBITMAP CreateCompatibleBitmap(HDC dc, int w, int h) { return (HBITMAP)bitmap(w, -h, 32); }
HBITMAP CreateDIBitmap(HDC dc, const BITMAPINFOHEADER *header, DWORD init, const void *src, const BITMAPINFO *b,
                       UINT use) {
    void *pixels = NULL;
    HBITMAP bm = CreateDIBSection(dc, b, use, &pixels, NULL, 0);
    if (bm && src && (init & CBM_INIT)) {
        BITMAP *d = &((Object *)bm)->bitmap;
        memcpy(pixels, src, (size_t)d->bmHeight * d->bmWidthBytes);
    }
    return bm;
}
INT GetObjectA(HGDIOBJ h, int n, void *out) {
    Object *o = (Object *)h;
    if (!o) return 0;
    int len = o->kind == FONT ? sizeof(LOGFONTA) : sizeof(BITMAP);
    if (!out) return len;
    if (n < len) return 0;
    memcpy(out, o->kind == FONT ? (void *)&o->font : (void *)&o->bitmap, len);
    return len;
}
void copy_surface(const Surface *from, Surface *to, int x, int y, RECT clip) {
    int left = max(max(x, 0), clip.left), right = min(min(to->width, x + from->width), clip.right);
    if (right <= left) return;
    for (int j = max(max(y, 0), clip.top); j < min(min(to->height, y + from->height), clip.bottom); ++j)
        memcpy(to->pixels + j * to->pitch + left, from->pixels + (j - y) * from->pitch + left - x,
               (right - left) * 4);
}

typedef struct {
    unsigned char *data;
    int w, h, stride, depth;
    const uint32_t *palette;
} Pixels;
static Pixels target(Context *d) {
    Object *o = d->obj[BITMAP_OBJ];
    if (!o) {
        Surface *s = window_surface(d->owner);
        return (Pixels){(unsigned char *)s->pixels, s->width, s->height, s->pitch * 4, 32, NULL};
    }
    BITMAP *b = &o->bitmap;
    int stride = b->bmWidthBytes;
    unsigned char *p = b->bmBits;
    if (o->bottom) {
        p += stride * (b->bmHeight - 1);
        stride = -stride;
    }
    return (Pixels){p, b->bmWidth, b->bmHeight, stride, b->bmBitsPixel, o->colors};
}
static uint32_t (*resolve_color)(uint32_t);
void desktop_set_palette(uint32_t (*resolve)(uint32_t)) { resolve_color = resolve; }
static uint32_t rgb(Context *d, COLORREF c) {
    if (resolve_color && (c >> 24) == 1) c = resolve_color(c);
    if ((c >> 24) == 1) return d->obj[PALETTE]->colors[c & 255];
    return (GetRValue(c) << 16) | (GetGValue(c) << 8) | GetBValue(c);
}
static uint32_t ink(Context *d, Pixels dest, COLORREF c) {
    if (dest.depth != 8) return rgb(d, c);
    if ((c >> 24) == 1) return c & 255;
    int best = 0, dist = INT_MAX;
    uint32_t color = rgb(d, c);
    for (int i = 0; i < 256; ++i) {
        uint32_t q = dest.palette[i];
        int r = (int)(q & 255) - (int)(color & 255), g = (int)((q >> 8) & 255) - (int)((color >> 8) & 255);
        int b = (int)((q >> 16) & 255) - (int)((color >> 16) & 255);
        int diff = r * r + g * g + b * b;
        if (diff < dist) {
            best = i;
            dist = diff;
        }
    }
    return best;
}
static void pixel(Pixels p, int x, int y, uint32_t c) {
    if ((unsigned)x >= p.w || (unsigned)y >= p.h) return;
    unsigned char *line = p.data + y * p.stride;
    if (p.depth == 1) {
        unsigned char bit = 128 >> (x & 7);
        if (c)
            line[x / 8] |= bit;
        else
            line[x / 8] &= ~bit;
    } else if (p.depth == 32)
        ((uint32_t *)line)[x] = c;
    else if (p.depth == 8)
        line[x] = c;
}
static uint32_t read_pixel(Pixels p, int x, int y) {
    unsigned char *line = p.data + y * p.stride;
    if (p.depth == 32) return ((uint32_t *)line)[x];
    if (p.depth == 8) return p.palette[line[x]] & 0xffffff;
    if (p.depth == 4) return p.palette[(line[x / 2] >> (x & 1 ? 0 : 4)) & 15] & 0xffffff;
    if (p.depth == 1) return p.palette[(line[x / 8] >> (7 - x % 8)) & 1];
    if (p.depth == 16) {
        unsigned c = ((uint16_t *)line)[x];
        return ((c & 0x7c00) << 9) | ((c & 0x03e0) << 6) | ((c & 31) << 3);
    }
    return line[3 * x] | (line[3 * x + 1] << 8) | (line[3 * x + 2] << 16);
}
static void blit(Pixels dst, int x, int y, int w, int h, Pixels src, int sx, int sy, int sw, int sh) {
    for (int j = max(0, -y); j < min(h, dst.h - y); ++j) {
        int v = sy + (int64_t)j * sh / h;
        if ((unsigned)v >= src.h) continue;
        for (int i = max(0, -x); i < min(w, dst.w - x); ++i) {
            int u = sx + (int64_t)i * sw / w;
            if ((unsigned)u >= src.w) continue;
            pixel(dst, x + i, y + j,
                  dst.depth == 8 && src.depth == 8 ? src.data[v * src.stride + u] : read_pixel(src, u, v));
        }
    }
    desktop_dirty();
}
INT StretchDIBits(HDC dc, int x, int y, int w, int h, int sx, int sy, int sw, int sh, const void *bits,
                  const BITMAPINFO *bi, UINT usage, DWORD rop) {
    const BITMAPINFOHEADER *b = &bi->bmiHeader;
    if (!bits || b->biWidth <= 0 || b->biWidth > 32768 || b->biHeight < -32768 || b->biHeight > 32768 ||
        (b->biBitCount != 8 && b->biBitCount != 32 && b->biBitCount != 16 && b->biBitCount != 24))
        return 0;
    Pixels src = {(unsigned char *)bits, b->biWidth,
                  abs(b->biHeight),      ((b->biWidth * b->biBitCount + 31) / 32) * 4,
                  b->biBitCount,         (const uint32_t *)bi->bmiColors};
    if (b->biHeight > 0) {
        src.data += src.stride * (src.h - 1);
        src.stride = -src.stride;
    }
    sy = src.h - sy - sh;
    blit(target((Context *)dc), x, y, w, h, src, sx, sy, sw, sh);
    return h;
}
BOOL BitBlt(HDC dst, int x, int y, int w, int h, HDC src, int sx, int sy, DWORD rop) {
    Context *s = (Context *)src;
    Pixels from = target(s), to = target((Context *)dst);
    if (to.depth == 1 || from.depth == 1 || rop == SRCAND || rop == SRCINVERT) {
        Context *d = (Context *)dst;
        for (int j = 0; j < h; ++j)
            for (int i = 0; i < w; ++i) {
                if ((unsigned)(sx + i) >= from.w || (unsigned)(sy + j) >= from.h || (unsigned)(x + i) >= to.w ||
                    (unsigned)(y + j) >= to.h)
                    continue;
                uint32_t v = read_pixel(from, sx + i, sy + j);
                if (to.depth == 1) v = v == rgb(s, s->bg);
                if (from.depth == 1) {
                    int bit = from.data[(sy + j) * from.stride + (sx + i) / 8] & (128 >> ((sx + i) & 7));
                    v = rgb(d, bit ? d->bg : d->fg);
                }
                if (rop == SRCAND) v &= read_pixel(to, x + i, y + j);
                if (rop == SRCINVERT) v ^= read_pixel(to, x + i, y + j);
                pixel(to, x + i, y + j, v);
            }
        desktop_dirty();
    } else
        blit(to, x, y, w, h, from, sx, sy, w, h);
    if (s->owner && to.depth == 32 && to.stride > 0) {
        Surface out = {to.w, to.h, to.stride / 4, (uint32_t *)to.data};
        compose_children(s->owner, &out, x - sx, y - sy, (RECT){x, y, x + w, y + h});
    }
    return TRUE;
}
INT FillRect(HDC dc, const RECT *r, HBRUSH brush) {
    Context *d = (Context *)dc;
    Pixels p = target(d);
    if (IS_INTRESOURCE(brush)) return 0;
    unsigned c = ink(d, p, ((Object *)brush)->color);
    for (int j = max(0, r->top); j < min(p.h, r->bottom); ++j)
        for (int i = max(0, r->left); i < min(p.w, r->right); ++i)
            pixel(p, i, j, c);
    desktop_dirty();
    return 1;
}
int FrameRect(HDC dc, const RECT *r, HBRUSH brush) {
    RECT b = *r;
    b.bottom = b.top + 1;
    FillRect(dc, &b, brush);
    b = *r;
    b.top = b.bottom - 1;
    FillRect(dc, &b, brush);
    b = *r;
    b.left = b.right - 1;
    FillRect(dc, &b, brush);
    b = *r;
    b.right = b.left + 1;
    return FillRect(dc, &b, brush);
}
BOOL MoveToEx(HDC dc, int x, int y, POINT *old) {
    Context *d = (Context *)dc;
    if (old) *old = d->pos;
    d->pos = (POINT){x, y};
    return TRUE;
}
BOOL LineTo(HDC dc, int x, int y) {
    Context *d = (Context *)dc;
    Pixels p = target(d);
    unsigned c = ink(d, p, d->obj[PEN]->color);
    int dx = x - d->pos.x, dy = y - d->pos.y, n = max(abs(dx), abs(dy));
    for (int i = 0; i < n; ++i)
        pixel(p, d->pos.x + (int64_t)dx * i / n, d->pos.y + (int64_t)dy * i / n, c);
    d->pos = (POINT){x, y};
    desktop_dirty();
    return TRUE;
}

static TTF_Font *font_for(int height) {
    static TTF_Font *cache[97];
    static char path[PATH_MAX];
    height = max(6, min(96, height));
    if (!*path) {
        if (TTF_Init() < 0) {
            fprintf(stderr, "TTF: %s\n", TTF_GetError());
            exit(2);
        }
        const char *file = getenv("WINPORT_FONT");
        if (file)
            snprintf(path, sizeof path, "%s", file);
        else {
            FcPattern *p = FcNameParse((const FcChar8 *)"sans:lang=zh-cn");
            FcConfigSubstitute(NULL, p, FcMatchPattern);
            FcDefaultSubstitute(p);
            FcResult result;
            FcPattern *match = FcFontMatch(NULL, p, &result);
            FcChar8 *name = NULL;
            if (match && FcPatternGetString(match, FC_FILE, 0, &name) == FcResultMatch)
                snprintf(path, sizeof path, "%s", name);
            if (match) FcPatternDestroy(match);
            FcPatternDestroy(p);
        }
    }
    if (!cache[height]) {
        cache[height] = TTF_OpenFont(path, height);
        if (!cache[height]) {
            fprintf(stderr, "Cannot open font %s: %s\n", path, TTF_GetError());
            exit(2);
        }
        TTF_SetFontHinting(cache[height], TTF_HINTING_MONO);
    }
    return cache[height];
}
static int size_of(Context *d) {
    int n = abs(d->obj[FONT]->font.lfHeight);
    return n ? min(n, 96) : 14;
}
static char *decode(const char *s, int n) {
    if (n < 0) n = strlen(s);
    size_t room = 4 * (size_t)n + 1, left = n;
    char *str = calloc(1, room), *out = str, *in = (char *)s;
    iconv_t cv = iconv_open("UTF-8", desktop_encoding());
    if (!str || cv == (iconv_t)-1) abort();
    while (left && iconv(cv, &in, &left, &out, &room) == (size_t)-1) {
        if (errno == E2BIG) break;
        ++in;
        --left;
    }
    iconv_close(cv);
    return str;
}
static int text(Pixels p, int x, int y, const char *s, int n, int height, uint32_t fg, int paint) {
    if (!s || !*s || !n) return 0;
    TTF_Font *font = font_for(height);
    char *utf = decode(s, n);
    int w = 0, h = 0;
    if (*utf && !TTF_SizeUTF8(font, utf, &w, &h) && paint) {
        SDL_Surface *mask = TTF_RenderUTF8_Solid(font, utf, (SDL_Color){255, 255, 255, 255});
        if (mask) {
            y -= (mask->h - height) / 2;
            for (int j = 0; j < mask->h; ++j) {
                uint8_t *row = (uint8_t *)mask->pixels + j * mask->pitch;
                for (int i = 0; i < mask->w; ++i)
                    if (row[i]) pixel(p, x + i, y + j, fg);
            }
            SDL_FreeSurface(mask);
        }
    }
    free(utf);
    return w;
}
void draw_label(Surface *s, int x, int y, const char *str, uint32_t c, int h) {
    Pixels p = {(unsigned char *)s->pixels, s->width, s->height, s->pitch * 4, 32, NULL};
    text(p, x, y, str, -1, h, c, 1);
}
int label_width(const char *s, int h) { return text((Pixels){0}, 0, 0, s, -1, h, 0, 0); }
HFONT CreateFontIndirectA(const LOGFONTA *f) {
    Object *o = object(FONT);
    if (o) o->font = *f;
    return (HFONT)o;
}
BOOL GetTextMetricsA(HDC dc, TEXTMETRICA *tm) {
    Context *d = (Context *)dc;
    LOGFONTA *lf = &d->obj[FONT]->font;
    int em = size_of(d), h = em, external = 0, ascent = h * 4 / 5, average = (h + 1) / 2;
    if (lf->lfHeight < 0) {
        h += max(1, (em + 2) / 6);
        external = em >= 12;
        /* Match Windows logical cells independently of the CJK fallback rasterizer. */
        if (!strcasecmp(lf->lfFaceName, "Times New Roman")) {
            static const struct {
                int em, height, ascent, average;
            } cells[] = {{10, 12, 10, 4}, {12, 15, 12, 5}, {14, 16, 13, 6},
                         {16, 19, 15, 6}, {18, 20, 16, 7}, {24, 27, 21, 10}};
            for (int i = 0; i < sizeof cells / sizeof *cells; ++i)
                if (em == cells[i].em) {
                    int bold = lf->lfWeight >= FW_BOLD;
                    h = cells[i].height + bold * ((em == 14) - (em == 24));
                    ascent = cells[i].ascent + bold * (em == 14);
                    average = cells[i].average + bold * (em == 16 || em == 18);
                }
        }
    }
    *tm = (TEXTMETRICA){.tmHeight = h,
                        .tmAscent = ascent,
                        .tmDescent = h - ascent,
                        .tmAveCharWidth = average,
                        .tmExternalLeading = external,
                        .tmInternalLeading = h - em,
                        .tmMaxCharWidth = h,
                        .tmWeight = lf->lfWeight,
                        .tmFirstChar = 32,
                        .tmLastChar = 255,
                        .tmDefaultChar = '?',
                        .tmBreakChar = 32,
                        .tmDigitizedAspectX = 96,
                        .tmDigitizedAspectY = 96,
                        .tmCharSet = d->obj[FONT]->font.lfCharSet};
    return TRUE;
}
BOOL GetTextExtentPoint32A(HDC dc, const char *s, int n, SIZE *sz) {
    Context *d = (Context *)dc;
    int h = size_of(d);
    TEXTMETRICA tm;
    GetTextMetricsA(dc, &tm);
    LOGFONTA *lf = &d->obj[FONT]->font;
    if (lf->lfHeight == -16 && !strcasecmp(lf->lfFaceName, "Times New Roman") &&
        !strcmp(desktop_encoding(), "CP936")) {
        /* Non-antialiased GDI advances in a 16 px em, ASCII 32..126 and CJK fallback. */
        static const unsigned char widths[2][95] = {
            {4, 5,  5,  8, 8, 13, 12, 3,  5,  5,  8,  9,  4,  6, 4, 4,  8,  8, 8, 8,  8, 8,  8,  8,
             8, 8,  3,  4, 9, 9,  9,  7,  15, 11, 10, 11, 11, 9, 9, 11, 11, 5, 6, 12, 9, 14, 12, 12,
             9, 12, 10, 9, 9, 11, 11, 15, 11, 11, 9,  5,  4,  5, 8, 8,  5,  7, 8, 7,  8, 7,  4,  7,
             7, 3,  4,  8, 3, 11, 7,  8,  8,  8,  5,  6,  4,  7, 7, 11, 7,  7, 6, 7,  3, 8,  9},
            {4, 5,  9,  8, 8,  16, 13, 4,  5,  5,  8,  9,  4,  5,  4, 4,  8,  8, 8, 8,  8,  8,  8,  8,
             8, 8,  5,  5, 9,  9,  9,  8,  15, 11, 11, 11, 12, 10, 9, 12, 12, 6, 8, 12, 10, 16, 12, 12,
             9, 12, 12, 9, 10, 11, 11, 15, 11, 10, 9,  5,  4,  5,  9, 8,  5,  8, 8, 7,  8,  8,  5,  8,
             8, 4,  4,  9, 4,  12, 8,  8,  8,  8,  6,  7,  5,  8,  8, 10, 8,  8, 6, 6,  3,  6,  8}};
        int bold = lf->lfWeight >= FW_BOLD, width = 0;
        if (n < 0) n = strlen(s);
        for (int i = 0; i < n && s[i]; ++i) {
            unsigned char c = s[i];
            if (c >= 0x81 && c <= 0xfe && i + 1 < n) {
                int pair = (c << 8) | (unsigned char)s[++i];
                switch (pair) {
                case 0xa1a4:
                case 0xa1ae:
                case 0xa1af:
                    width += 5;
                    break;
                case 0xa1b0:
                case 0xa1b1:
                    width += bold ? 8 : 6;
                    break;
                case 0xa1aa:
                case 0xa1ad:
                    width += 16;
                    break;
                default:
                    width += 16 + bold;
                    break;
                }
            } else if (c >= 32 && c <= 126)
                width += widths[bold][c - 32];
        }
        *sz = (SIZE){width, tm.tmHeight};
    } else
        *sz = (SIZE){text((Pixels){0}, 0, 0, s, n, h, 0, 0), tm.tmHeight};
    return TRUE;
}
BOOL TextOutA(HDC dc, int x, int y, const char *s, int n) {
    Context *d = (Context *)dc;
    Pixels p = target(d);
    SIZE sz;
    GetTextExtentPoint32A(dc, s, n, &sz);
    if ((d->align & TA_CENTER) == TA_CENTER)
        x -= sz.cx / 2;
    else if (d->align & TA_RIGHT)
        x -= sz.cx;
    if ((d->align & TA_BASELINE) == TA_BASELINE)
        y -= sz.cy * 4 / 5;
    else if (d->align & TA_BOTTOM)
        y -= sz.cy;
    if (d->mode == OPAQUE) {
        unsigned c = ink(d, p, d->bg);
        for (int j = 0; j < sz.cy; ++j)
            for (int i = 0; i < sz.cx; ++i)
                pixel(p, x + i, y + j, c);
    }
    int em = size_of(d);
    text(p, x, y + (sz.cy - em) / 2, s, n, em, ink(d, p, d->fg), 1);
    desktop_dirty();
    return TRUE;
}
int DrawTextA(HDC dc, const char *s, int n, RECT *r, UINT fmt) {
    SIZE sz;
    GetTextExtentPoint32A(dc, s, n, &sz);
    if (fmt & DT_CALCRECT) {
        r->right = r->left + sz.cx;
        r->bottom = r->top + sz.cy;
    } else {
        int x = r->left, y = r->top;
        if (fmt & DT_CENTER) x += (r->right - x - sz.cx) / 2;
        if (fmt & DT_RIGHT) x = r->right - sz.cx;
        if (fmt & DT_VCENTER) y += (r->bottom - y - sz.cy) / 2;
        TextOutA(dc, x, y, s, n);
    }
    return sz.cy;
}
INT EnumFontFamiliesExA(HDC dc, LOGFONTA *lf, FONTENUMPROCA cb, LPARAM param, DWORD flags) {
    TEXTMETRICA tm;
    GetTextMetricsA(dc, &tm);
    ENUMLOGFONTEXA entry = {.elfLogFont = *lf};
    if (!entry.elfLogFont.lfFaceName[0]) strcpy(entry.elfLogFont.lfFaceName, "Sans");
    return cb(&entry.elfLogFont, &tm, TRUETYPE_FONTTYPE, param);
}
INT AddFontResourceExA(const char *file, DWORD flags, void *data) { return 0; }
BOOL RemoveFontResourceExA(const char *file, DWORD flags, void *data) { return FALSE; }
