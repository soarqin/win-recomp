#include "internal.h"
#include <time.h>

enum { WINDOWS = 1024, CLASSES = 128, QUEUE = 2048 };
typedef struct {
    HWND id, parent, owner;
    WNDPROC proc;
    DWORD style, ex;
    int x, y, w, h, control, dying, dirty, selected, count, limit, first;
    int combo, list, dropped, drop_height;
    char cls[80], title[512];
    char **items;
    Surface surface;
    RECT invalid;
    HMENU menu;
    HANDLE prop;
    int scroll[2], low[2], high[2];
} Window;

static Window nodes[WINDOWS];
static HWND order[WINDOWS], focus, active, capture, frame;
static int used, changed, test;
static unsigned generation;
static WNDCLASSA classes[CLASSES];
static int class_count;
static POINT cursor;
static BYTE keys[256];
static Surface screen;
static MSG queue[QUEUE];
static int pending;
static struct Timer {
    HWND window;
    UINT_PTR id;
    DWORD due, period;
    TIMERPROC proc;
} clocks[128];

static Window *lookup(HWND h) {
    Window *w = &nodes[(uintptr_t)h % WINDOWS];
    return h && w->id == h ? w : NULL;
}
static int border(Window *w) { return !!(w->style & WS_BORDER) && (w->style & WS_CAPTION) != WS_CAPTION; }

static void resize(Window *w) {
    int x = max(1, w->w - 2 * border(w)), y = max(1, w->h - 2 * border(w));
    Surface *s = &w->surface;
    if (x == s->width && y == s->height) return;
    uint32_t *pixels = calloc((size_t)x * y, 4);
    if (!pixels) abort();
    free(s->pixels);
    *s = (Surface){x, y, x, pixels};
    InvalidateRect(w->id, NULL, FALSE);
}

void desktop_dirty(void) { changed = 1; }
void desktop_refresh(void) { desktop_dirty(); }

BOOL IsWindow(HWND h) { return lookup(h) != NULL; }
BOOL IsWindowEnabled(HWND h) {
    Window *w = lookup(h);
    return w && !(w->style & WS_DISABLED);
}
BOOL IsWindowVisible(HWND h) {
    for (Window *w = lookup(h); w; w = lookup(w->parent)) {
        if (!(w->style & WS_VISIBLE)) return FALSE;
        if (!w->parent) return TRUE;
    }
    return FALSE;
}
HWND GetParent(HWND h) {
    Window *w = lookup(h);
    return w ? (w->parent ? w->parent : w->owner) : NULL;
}
BOOL IsChild(HWND h, HWND c) {
    Window *w = lookup(c);
    while (w && w->parent) {
        if (w->parent == h) return TRUE;
        w = lookup(w->parent);
    }
    return FALSE;
}
HWND GetAncestor(HWND h, UINT which) {
    Window *w = lookup(h);
    if (!w) return NULL;
    if (which == GA_PARENT) return w->parent;
    while (w->parent || (which == GA_ROOTOWNER && w->owner)) {
        w = lookup(w->parent ? w->parent : w->owner);
        if (!w) return NULL;
    }
    return w->id;
}
static int index_of(HWND h) {
    for (int i = 0; i < used; ++i)
        if (order[i] == h) return i;
    return -1;
}
static void raise_after(HWND h, HWND after) {
    int from = index_of(h), to = after == HWND_BOTTOM ? 0 : index_of(after);
    if (from < 0 || after == h) return;
    if (to < 0)
        to = used - 1;
    else if (from < to && after != HWND_BOTTOM)
        --to;
    if (to < from) memmove(order + to + 1, order + to, (from - to) * sizeof(HWND));
    if (to > from) memmove(order + from, order + from + 1, (to - from) * sizeof(HWND));
    order[to] = h;
    changed = 1;
}
HWND GetTopWindow(HWND parent) {
    for (int i = used - 1; i >= 0; --i)
        if (lookup(order[i])->parent == parent) return order[i];
    return NULL;
}
HWND GetWindow(HWND h, UINT what) {
    Window *w = lookup(h);
    if (!w) return NULL;
    if (what == GW_OWNER) return w->owner;
    if (what == GW_CHILD) return GetTopWindow(h);
    if (what == GW_ENABLEDPOPUP) {
        for (int i = used - 1; i >= 0; --i)
            if (lookup(order[i])->owner == h && IsWindowVisible(order[i]) && IsWindowEnabled(order[i]))
                return order[i];
        return h;
    }
    int step = what == GW_HWNDPREV || what == GW_HWNDLAST ? 1 : -1;
    int start = what == GW_HWNDFIRST ? used - 1 : what == GW_HWNDLAST ? 0 : index_of(h) + step;
    for (int i = start; i >= 0 && i < used; i += step)
        if (lookup(order[i])->parent == w->parent) return order[i];
    return NULL;
}

LRESULT SendMessageA(HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    Window *w = lookup(h);
    return w ? w->proc(h, msg, wp, lp) : 0;
}
LRESULT CallWindowProcA(WNDPROC proc, HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    return proc ? proc(h, msg, wp, lp) : 0;
}
HWND GetActiveWindow(void) { return active; }
HWND GetFocus(void) { return focus; }
HWND SetActiveWindow(HWND h) {
    HWND old = active;
    if (old == h || (h && !lookup(h))) return old;
    active = h;
    if (h) raise_after(h, HWND_TOP);
    if (old) SendMessageA(old, WM_ACTIVATE, WA_INACTIVE, (LPARAM)h);
    if (h && h == active) SendMessageA(h, WM_ACTIVATE, WA_ACTIVE, (LPARAM)old);
    if (h && h == active && GetAncestor(focus, GA_ROOT) != h) SetFocus(h);
    return old;
}
HWND SetFocus(HWND h) {
    HWND old = focus;
    if (old == h || (h && !IsWindowEnabled(h))) return old;
    focus = h;
    if (old) SendMessageA(old, WM_KILLFOCUS, (WPARAM)h, 0);
    if (h && focus == h) {
        SetActiveWindow(GetAncestor(h, GA_ROOT));
        if (focus == h) SendMessageA(h, WM_SETFOCUS, (WPARAM)old, 0);
    }
    return old;
}
BOOL EnableWindow(HWND h, BOOL on) {
    Window *w = lookup(h);
    if (!w) return FALSE;
    int disabled = !IsWindowEnabled(h);
    if (on)
        w->style &= ~WS_DISABLED;
    else
        w->style |= WS_DISABLED;
    if (disabled == !!on) SendMessageA(h, WM_ENABLE, on, 0);
    return disabled;
}
BOOL GetClientRect(HWND h, RECT *r) {
    Window *w = lookup(h);
    if (!w) return FALSE;
    *r = (RECT){0, 0, w->w - 2 * border(w), w->h - 2 * border(w)};
    return TRUE;
}
static POINT origin(HWND h) {
    POINT p = {0};
    for (Window *w = lookup(h); w; w = lookup(w->parent)) {
        p.x += w->x + border(w);
        p.y += w->y + border(w);
    }
    return p;
}
BOOL GetWindowRect(HWND h, RECT *r) {
    Window *w = lookup(h);
    if (!w) return FALSE;
    POINT p = origin(w->parent);
    *r = (RECT){w->x + p.x, w->y + p.y, w->x + p.x + w->w, w->y + p.y + w->h};
    return TRUE;
}
INT MapWindowPoints(HWND a, HWND b, POINT *p, UINT n) {
    POINT f = origin(a), t = origin(b);
    for (unsigned i = 0; i < n; i++) {
        p[i].x += f.x - t.x;
        p[i].y += f.y - t.y;
    }
    return MAKELONG(f.x - t.x, f.y - t.y);
}
BOOL ClientToScreen(HWND h, POINT *p) {
    MapWindowPoints(h, NULL, p, 1);
    return IsWindow(h);
}
BOOL ScreenToClient(HWND h, POINT *p) {
    MapWindowPoints(NULL, h, p, 1);
    return IsWindow(h);
}
BOOL AdjustWindowRectEx(RECT *r, DWORD style, BOOL menu, DWORD ex) {
    if ((style & WS_BORDER) && (style & WS_CAPTION) != WS_CAPTION) InflateRect(r, 1, 1);
    return TRUE;
}
BOOL AdjustWindowRect(RECT *r, DWORD style, BOOL menu) { return AdjustWindowRectEx(r, style, menu, 0); }

BOOL SetWindowPos(HWND h, HWND after, int x, int y, int cx, int cy, UINT flags) {
    Window *w = lookup(h);
    if (!w) return FALSE;
    WINDOWPOS pos = {h, after, x, y, cx, cy, flags};
    if (!(flags & SWP_NOSENDCHANGING)) SendMessageA(h, WM_WINDOWPOSCHANGING, 0, (LPARAM)&pos);
    if (!lookup(h)) return FALSE;
    flags = pos.flags;
    if (!(flags & SWP_NOZORDER)) raise_after(h, pos.hwndInsertAfter);
    int moved = !(flags & SWP_NOMOVE) && (pos.x != w->x || pos.y != w->y);
    int sized = !(flags & SWP_NOSIZE) && (pos.cx != w->w || pos.cy != w->h);
    if (moved) {
        w->x = pos.x;
        w->y = pos.y;
    }
    if (sized && pos.cx <= 4096 && pos.cy <= 4096) {
        w->w = max(0, pos.cx);
        w->h = max(0, pos.cy);
        resize(w);
        SendMessageA(h, WM_SIZE, SIZE_RESTORED, MAKELPARAM(w->w - 2 * border(w), w->h - 2 * border(w)));
    }
    if (moved && lookup(h)) SendMessageA(h, WM_MOVE, 0, MAKELPARAM(w->x, w->y));
    if (flags & SWP_SHOWWINDOW) ShowWindow(h, flags & SWP_NOACTIVATE ? SW_SHOWNA : SW_SHOW);
    if (flags & SWP_HIDEWINDOW) ShowWindow(h, SW_HIDE);
    changed = 1;
    return TRUE;
}
BOOL MoveWindow(HWND h, int x, int y, int w, int ht, BOOL repaint) {
    return SetWindowPos(h, NULL, x, y, w, ht, SWP_NOACTIVATE | SWP_NOZORDER);
}
BOOL BringWindowToTop(HWND h) { return SetWindowPos(h, NULL, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE); }

static void deactivate(Window *w) {
    if (focus == w->id || IsChild(w->id, focus)) {
        HWND parent = w->parent;
        while (parent && !IsWindowVisible(parent))
            parent = GetParent(parent);
        SetFocus(parent);
    }
    if (active != w->id) return;
    HWND target = w->owner;
    if (!IsWindowVisible(target)) target = NULL;
    for (int i = used - 1; !target && i >= 0; --i) {
        Window *v = lookup(order[i]);
        if (!v->parent && v != w && IsWindowVisible(v->id) && !v->dying) target = v->id;
    }
    SetActiveWindow(target);
}
BOOL ShowWindow(HWND h, int cmd) {
    Window *w = lookup(h);
    if (!w) return FALSE;
    BOOL old = !!(w->style & WS_VISIBLE);
    if (cmd == SW_HIDE) {
        w->style &= ~WS_VISIBLE;
        deactivate(w);
    } else {
        w->style |= WS_VISIBLE;
        if (!old) InvalidateRect(h, NULL, FALSE);
        if (!w->parent && cmd != SW_SHOWNA && cmd != SW_SHOWNOACTIVATE) SetActiveWindow(h);
    }
    if (old != (cmd != SW_HIDE)) SendMessageA(h, WM_SHOWWINDOW, cmd != SW_HIDE, 0);
    if (!old && cmd != SW_HIDE && IsWindowVisible(h)) {
        InvalidateRect(h, NULL, FALSE);
        UpdateWindow(h);
    }
    changed = 1;
    return old;
}

static void clear_items(Window *w) {
    while (w->count)
        free(w->items[--w->count]);
    free(w->items);
    w->items = NULL;
    w->selected = -1;
}
BOOL DestroyWindow(HWND h) {
    Window *w = lookup(h);
    if (!w || w->dying) return FALSE;
    w->dying = 1;
    w->style &= ~WS_VISIBLE;
    if (capture == h) capture = NULL;
    deactivate(w);
    SendMessageA(h, WM_DESTROY, 0, 0);
    for (;;) {
        HWND child = NULL;
        for (int i = used - 1; i >= 0; --i) {
            Window *c = lookup(order[i]);
            if (!c->dying && (c->parent == h || c->owner == h)) {
                child = c->id;
                break;
            }
        }
        if (!child) break;
        DestroyWindow(child);
    }
    SendMessageA(h, WM_NCDESTROY, 0, 0);
    for (int i = 0; i < 128; ++i)
        if (clocks[i].window == h) clocks[i].id = 0;
    if (frame == h) frame = NULL;
    int i = index_of(h);
    memmove(order + i, order + i + 1, (--used - i) * sizeof(HWND));
    clear_items(w);
    free(w->surface.pixels);
    memset(w, 0, sizeof *w);
    changed = 1;
    return TRUE;
}

ATOM RegisterClassA(const WNDCLASSA *wc) {
    if (class_count == CLASSES || !wc->lpfnWndProc || !wc->lpszClassName) return 0;
    classes[class_count] = *wc;
    classes[class_count].lpszClassName = strdup(wc->lpszClassName);
    return ++class_count;
}
static LRESULT control_proc(HWND, UINT, WPARAM, LPARAM);
BOOL GetClassInfoA(HINSTANCE inst, const char *name, WNDCLASSA *out) {
    for (int i = 0; i < class_count; ++i)
        if (!strcasecmp(name, classes[i].lpszClassName)) {
            *out = classes[i];
            return TRUE;
        }
    if (!strcasecmp(name, "EDIT") || !strcasecmp(name, "LISTBOX") || !strcasecmp(name, "COMBOBOX")) {
        *out = (WNDCLASSA){.lpfnWndProc = control_proc, .lpszClassName = name};
        return TRUE;
    }
    return FALSE;
}
HWND CreateWindowExA(DWORD ex, const char *cls, const char *title, DWORD style, int x, int y, int width,
                     int height, HWND parent, HMENU menu, HINSTANCE inst, void *param) {
    WNDCLASSA wc;
    if (!cls || IS_INTRESOURCE(cls) || !GetClassInfoA(inst, cls, &wc) || width > 4096 || height > 4096 ||
        used >= WINDOWS - 1)
        return NULL;
    unsigned i = 1;
    while (nodes[i].id)
        ++i;
    HWND h = (HWND)(uintptr_t)(++generation * WINDOWS + i);
    Window *w = &nodes[i];
    *w = (Window){.id = h,
                  .proc = wc.lpfnWndProc,
                  .style = style,
                  .ex = ex,
                  .x = x == CW_USEDEFAULT ? 0 : x,
                  .y = y == CW_USEDEFAULT ? 0 : y,
                  .w = max(0, width),
                  .h = max(0, height),
                  .limit = sizeof w->title - 1,
                  .selected = -1};
    if (style & WS_CHILD) {
        w->parent = parent;
        w->control = (int)(uintptr_t)menu;
    } else {
        w->owner = parent;
        w->menu = menu;
    }
    snprintf(w->cls, sizeof w->cls, "%s", cls);
    snprintf(w->title, sizeof w->title, "%s", title ? title : "");
    w->combo = strcasestr(cls, "combobox") != NULL;
    w->list = strcasestr(cls, "listbox") != NULL;
    if (w->combo) {
        w->drop_height = w->h;
        w->h = 22;
    }
    if (!frame && (style & WS_CAPTION) == WS_CAPTION) frame = h;
    order[used++] = h;
    resize(w);
    return h;
}
INT GetClassNameA(HWND h, char *out, INT n) {
    Window *w = lookup(h);
    if (!w || n <= 0) return 0;
    snprintf(out, n, "%s", w->cls);
    return strlen(out);
}
LONG_PTR GetWindowLongPtrA(HWND h, int key) {
    Window *w = lookup(h);
    if (!w) return 0;
    switch (key) {
    case GWLP_WNDPROC:
        return (LONG_PTR)w->proc;
    case GWLP_HWNDPARENT:
        return (LONG_PTR)GetParent(h);
    case GWLP_ID:
        return w->control;
    case GWL_STYLE:
        return w->style;
    case GWL_EXSTYLE:
        return w->ex;
    default:
        return 0;
    }
}
LONG_PTR SetWindowLongPtrA(HWND h, int key, LONG_PTR value) {
    Window *w = lookup(h);
    LONG_PTR old = GetWindowLongPtrA(h, key);
    if (w) switch (key) {
        case GWLP_WNDPROC:
            w->proc = (WNDPROC)value;
            break;
        case GWLP_HWNDPARENT:
            if ((HWND)value != h) w->owner = (HWND)value;
            break;
        case GWLP_ID:
            w->control = value;
            break;
        case GWL_STYLE:
            w->style = value;
            break;
        case GWL_EXSTYLE:
            w->ex = value;
            break;
        }
    return old;
}
LONG GetWindowLongA(HWND h, int key) { return GetWindowLongPtrA(h, key); }
LONG SetWindowLongA(HWND h, int key, LONG v) { return SetWindowLongPtrA(h, key, v); }
HWND SetParent(HWND h, HWND p) {
    Window *w = lookup(h);
    if (!w || p == h || IsChild(h, p)) return NULL;
    HWND old = w->parent;
    w->parent = p;
    return old;
}
INT GetDlgCtrlID(HWND h) { return GetWindowLongPtrA(h, GWLP_ID); }
HANDLE GetPropA(HWND h, const char *s) {
    Window *w = lookup(h);
    return w ? w->prop : NULL;
}
BOOL SetPropA(HWND h, const char *s, HANDLE p) {
    Window *w = lookup(h);
    if (w) w->prop = p;
    return !!w;
}
HANDLE RemovePropA(HWND h, const char *s) {
    HANDLE p = GetPropA(h, s);
    SetPropA(h, s, NULL);
    return p;
}

BOOL InvalidateRect(HWND h, const RECT *r, BOOL erase) {
    Window *w = lookup(h);
    if (!w) return FALSE;
    RECT rc;
    GetClientRect(h, &rc);
    if (r && !IntersectRect(&rc, &rc, r)) return TRUE;
    if (w->dirty) UnionRect(&rc, &rc, &w->invalid);
    w->invalid = rc;
    w->dirty = changed = 1;
    return TRUE;
}
BOOL ValidateRect(HWND h, const RECT *r) {
    Window *w = lookup(h);
    if (w) w->dirty = 0;
    return !!w;
}
BOOL UpdateWindow(HWND h) {
    Window *w = lookup(h);
    if (!w) return FALSE;
    if (w->dirty && IsWindowVisible(h)) {
        w->dirty = 0;
        SendMessageA(h, WM_PAINT, 0, 0);
    }
    return TRUE;
}
HDC BeginPaint(HWND h, PAINTSTRUCT *p) {
    Window *w = lookup(h);
    if (!w) return NULL;
    *p = (PAINTSTRUCT){.hdc = GetDC(h), .rcPaint = w->invalid};
    w->dirty = 0;
    return p->hdc;
}
BOOL EndPaint(HWND h, const PAINTSTRUCT *p) { return ReleaseDC(h, p->hdc); }
Surface *window_surface(HWND h) {
    Window *w = lookup(h ? h : frame);
    return w ? &w->surface : &screen;
}

BOOL PostMessageA(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    if ((h && !lookup(h)) || pending == QUEUE) return FALSE;
    if (m == WM_MOUSEMOVE && pending && queue[pending - 1].message == m && queue[pending - 1].hwnd == h)
        --pending;
    queue[pending++] = (MSG){h, m, wp, lp, GetTickCount(), cursor};
    return TRUE;
}
void PostQuitMessage(int code) { PostMessageA(NULL, WM_QUIT, code, 0); }
DWORD GetTickCount(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000u + t.tv_nsec / 1000000;
}
void Sleep(DWORD ms) { usleep((useconds_t)ms * 1000); }
UINT_PTR SetTimer(HWND h, UINT_PTR id, UINT period, TIMERPROC proc) {
    static UINT_PTR next = 0x1000;
    if (!id) id = ++next;
    struct Timer *empty = NULL;
    for (int i = 0; i < 128; ++i) {
        struct Timer *t = &clocks[i];
        if (!t->id && !empty) empty = t;
        if (t->id == id && t->window == h) {
            empty = t;
            break;
        }
    }
    if (!empty) return 0;
    *empty = (struct Timer){h, id, GetTickCount() + period, max(period, 1), proc};
    return id;
}
BOOL KillTimer(HWND h, UINT_PTR id) {
    for (int i = 0; i < 128; ++i)
        if (clocks[i].window == h && clocks[i].id == id) {
            clocks[i].id = 0;
            return TRUE;
        }
    return FALSE;
}
static int accepts(HWND filter, UINT lo, UINT hi, HWND h, UINT m) {
    return (!filter || (filter == (HWND)-1 ? !h : filter == h || IsChild(filter, h))) &&
           ((!lo && !hi) || (lo <= m && m <= hi));
}
static void display(void);
static int palette_changed;
void desktop_palette_changed(void) { palette_changed = 1; }
BOOL PeekMessageA(MSG *out, HWND filter, UINT lo, UINT hi, UINT flags) {
    if (palette_changed && IsWindowVisible(frame)) {
        palette_changed = 0;
        InvalidateRect(frame, NULL, FALSE);
        UpdateWindow(frame);
    }
    static DWORD last;
    DWORD now = GetTickCount();
    if (!test && now != last) {
        last = now;
        desktop_audio_poll();
        desktop_pump();
        if (changed) display();
    }
    for (int i = 0; i < pending; ++i) {
        MSG m = queue[i];
        int stale = m.hwnd && !lookup(m.hwnd);
        if (!stale && !accepts(filter, lo, hi, m.hwnd, m.message)) continue;
        if (stale || (flags & PM_REMOVE)) memmove(queue + i, queue + i + 1, (--pending - i) * sizeof(MSG));
        if (stale) {
            --i;
            continue;
        }
        *out = m;
        return TRUE;
    }
    if ((!lo && !hi) || (lo <= WM_PAINT && WM_PAINT <= hi)) {
        for (int i = 0; i < used; ++i) {
            Window *w = lookup(order[i]);
            if (w->dirty && IsWindowVisible(w->id) && accepts(filter, lo, hi, w->id, WM_PAINT)) {
                *out = (MSG){w->id, WM_PAINT, 0, 0, now, cursor};
                if (flags & PM_REMOVE) w->dirty = 0;
                return TRUE;
            }
        }
    }
    for (int i = 0; i < 128; ++i) {
        struct Timer *t = &clocks[i];
        if (t->id && (int32_t)(now - t->due) >= 0 && accepts(filter, lo, hi, t->window, WM_TIMER)) {
            *out = (MSG){t->window, WM_TIMER, t->id, (LPARAM)t->proc, now, cursor};
            if (flags & PM_REMOVE) t->due = now + t->period;
            return TRUE;
        }
    }
    if (!test && !lo && !hi) Sleep(1);
    return FALSE;
}
BOOL GetMessageA(MSG *m, HWND h, UINT lo, UINT hi) {
    while (!PeekMessageA(m, h, lo, hi, PM_REMOVE))
        Sleep(1);
    return m->message != WM_QUIT;
}
BOOL TranslateMessage(const MSG *m) {
    if (m->message != WM_KEYDOWN) return FALSE;
    unsigned ch = m->wParam;
    if (ch >= 'A' && ch <= 'Z') {
        if (keys[VK_CONTROL])
            ch -= 'A' - 1;
        else if (!keys[VK_SHIFT])
            ch += 32;
    } else if (!(ch >= '0' && ch <= '9') && ch != VK_SPACE && ch != VK_RETURN && ch != VK_ESCAPE &&
               ch != VK_TAB && ch != VK_BACK)
        return FALSE;
    return PostMessageA(m->hwnd, WM_CHAR, ch, m->lParam);
}
LRESULT DispatchMessageA(const MSG *m) {
    if (!m->hwnd && m->message == WM_TIMER && m->lParam) {
        for (int i = 0; i < 128; ++i)
            if (clocks[i].id == m->wParam && (LPARAM)clocks[i].proc == m->lParam) {
                clocks[i].proc(NULL, WM_TIMER, m->wParam, m->time);
                break;
            }
        return 0;
    }
    return SendMessageA(m->hwnd, m->message, m->wParam, m->lParam);
}
LRESULT DefWindowProcA(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    Window *w = lookup(h);
    if (!w) return 0;
    switch (m) {
    case WM_NCCREATE:
        return 1;
    case WM_CLOSE:
        DestroyWindow(h);
        break;
    case WM_PAINT:
        ValidateRect(h, NULL);
        break;
    case WM_NCHITTEST:
        return HTCLIENT;
    case WM_SETTEXT:
        return SetWindowTextA(h, (const char *)lp);
    case WM_GETTEXT:
        return GetWindowTextA(h, (char *)lp, wp);
    case WM_GETTEXTLENGTH:
        return strlen(w->title);
    case WM_SYSCOMMAND:
        if ((wp & 0xfff0) == SC_CLOSE) PostMessageA(h, WM_CLOSE, 0, 0);
        break;
    }
    return 0;
}
BOOL SetWindowTextA(HWND h, const char *text) {
    Window *w = lookup(h);
    if (!w) return FALSE;
    snprintf(w->title, sizeof w->title, "%s", text ? text : "");
    return InvalidateRect(h, NULL, FALSE);
}
INT GetWindowTextA(HWND h, char *out, INT n) {
    Window *w = lookup(h);
    if (!w || n < 1) return 0;
    snprintf(out, n, "%s", w->title);
    return strlen(out);
}
INT GetWindowTextLengthA(HWND h) {
    Window *w = lookup(h);
    return w ? strlen(w->title) : 0;
}
static void dropdown(Window *w, int open) {
    w->dropped = open;
    w->h = open ? max(22, w->drop_height) : 22;
    if (open) {
        raise_after(w->id, HWND_TOP);
        SetCapture(w->id);
    } else if (capture == w->id)
        ReleaseCapture();
    resize(w);
}
static void select_choice(Window *w, int i) {
    if (i < 0 || i >= w->count) return;
    w->selected = i;
    InvalidateRect(w->id, NULL, FALSE);
    SendMessageA(w->parent, WM_COMMAND, MAKEWPARAM(w->control, w->combo ? CBN_SELCHANGE : LBN_SELCHANGE),
                 (LPARAM)w->id);
}
static LRESULT control_proc(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    Window *w = lookup(h);
    if (!w) return 0;
    int i = (int)wp;
    switch (m) {
    case EM_LIMITTEXT:
        w->limit = min(wp, sizeof w->title - 1);
        return 0;
    case EM_SETSEL:
        w->selected = lp != wp;
        return 0;
    case WM_KEYDOWN:
        if (w->combo && (wp == VK_ESCAPE || wp == VK_RETURN))
            dropdown(w, 0);
        else if ((w->combo || w->list) && (wp == VK_DOWN || wp == VK_UP))
            select_choice(w, w->selected + (wp == VK_DOWN ? 1 : -1));
        return 0;
    case WM_CHAR: {
        if (w->combo || w->list) return 0;
        if (w->selected > 0) w->title[0] = 0;
        w->selected = 0;
        int n = strlen(w->title);
        if (wp == VK_BACK && n)
            w->title[n - 1] = 0;
        else if (wp >= 32 && wp < 256 && n < w->limit) {
            w->title[n] = wp;
            w->title[n + 1] = 0;
        }
        return InvalidateRect(h, NULL, FALSE);
    }
    case CB_SHOWDROPDOWN:
        dropdown(w, !!wp);
        return TRUE;
    case CB_GETDROPPEDSTATE:
        return w->dropped;
    case CB_GETCURSEL:
    case LB_GETCURSEL:
        return w->selected;
    case CB_GETCOUNT:
    case LB_GETCOUNT:
        return w->count;
    case CB_SETCURSEL:
    case LB_SETCURSEL:
        w->selected = i >= 0 && i < w->count ? i : -1;
        InvalidateRect(h, NULL, FALSE);
        return w->selected;
    case CB_RESETCONTENT:
    case LB_RESETCONTENT:
        clear_items(w);
        return 0;
    case CB_INSERTSTRING:
    case LB_INSERTSTRING:
    case CB_ADDSTRING:
    case LB_ADDSTRING: {
        if (!lp || w->count >= 4096) return -1;
        char **items = realloc(w->items, (w->count + 1) * sizeof(char *));
        if (!items) return -1;
        w->items = items;
        if (m == CB_ADDSTRING || m == LB_ADDSTRING || i < 0 || i > w->count) i = w->count;
        memmove(items + i + 1, items + i, (w->count - i) * sizeof(char *));
        items[i] = strdup((const char *)lp);
        ++w->count;
        return i;
    }
    case LB_DELETESTRING:
    case CB_DELETESTRING:
        if (i < 0 || i >= w->count) return -1;
        free(w->items[i]);
        memmove(w->items + i, w->items + i + 1, (--w->count - i) * sizeof(char *));
        return w->count;
    case WM_LBUTTONDOWN: {
        SetFocus(h);
        if (!lookup(h)) return 0;
        int x = (short)LOWORD(lp), y = (short)HIWORD(lp);
        if (w->combo && !w->dropped) {
            dropdown(w, 1);
            return 0;
        }
        int pick = x >= 0 && x < w->w && y >= (w->combo ? 22 : 0) && y < w->h;
        if (w->combo) dropdown(w, 0);
        if ((w->list || w->combo) && pick) select_choice(w, w->first + (y - (w->combo ? 22 : 0)) / 18);
        return 0;
    }
    case WM_SETFOCUS:
    case WM_KILLFOCUS:
        if (m == WM_KILLFOCUS && w->dropped) dropdown(w, 0);
        InvalidateRect(h, NULL, FALSE);
        return 0;
    case WM_PAINT: {
        Surface *s = &w->surface;
        int select = !w->list && !w->combo && h == focus && w->selected > 0;
        for (int k = 0; k < s->width * s->height; ++k)
            s->pixels[k] = select ? 0x17447c : 0xffffff;
        int start = w->combo ? 22 : 0;
        if (!w->list)
            draw_label(s, 2, 2,
                       w->combo && w->selected >= 0 && w->selected < w->count ? w->items[w->selected]
                                                                              : w->title,
                       select ? 0xffffff : 0, 14);
        if (w->combo) draw_label(s, s->width - 14, 1, "v", 0x333333, 13);
        if (w->list || w->dropped) {
            int rows = max(1, (s->height - start) / 18);
            w->first = max(0, min(w->first, w->selected));
            if (w->selected >= w->first + rows) w->first = w->selected - rows + 1;
            for (int row = 0; row < rows && row + w->first < w->count; ++row) {
                int y = start + row * 18, pos = row + w->first;
                if (pos == w->selected)
                    for (int k = y * s->pitch; k < min(y + 18, s->height) * s->pitch; ++k)
                        s->pixels[k] = 0x17447c;
                draw_label(s, 2, y + 1, w->items[pos], pos == w->selected ? 0xffffff : 0, 14);
            }
        }
        changed = 1;
        return 0;
    }
    default:
        return DefWindowProcA(h, m, wp, lp);
    }
}

BOOL GetKeyboardState(BYTE *dst) {
    memcpy(dst, keys, 256);
    return TRUE;
}
BOOL SetKeyboardState(BYTE *src) {
    memcpy(keys, src, 256);
    return TRUE;
}
SHORT GetKeyState(int k) { return k >= 0 && k < 256 && keys[k] & 128 ? -32768 : 0; }
SHORT GetAsyncKeyState(int k) { return GetKeyState(k); }
BOOL GetCursorPos(POINT *p) {
    *p = cursor;
    return TRUE;
}
HWND SetCapture(HWND h) {
    HWND old = capture;
    capture = h;
    return old;
}
BOOL ReleaseCapture(void) {
    capture = NULL;
    return TRUE;
}
HCURSOR LoadCursorA(HINSTANCE inst, const char *name) { return (HCURSOR)IDC_ARROW; }
HCURSOR SetCursor(HCURSOR c) {
    static HCURSOR cur;
    HCURSOR old = cur;
    cur = c;
    return old;
}
UINT MapVirtualKeyA(UINT k, UINT mode) { return k == VK_RETURN ? 28 : k == VK_ESCAPE ? 1 : k; }

BOOL OffsetRect(RECT *r, int x, int y) {
    r->left += x;
    r->right += x;
    r->top += y;
    r->bottom += y;
    return TRUE;
}
BOOL InflateRect(RECT *r, int x, int y) {
    r->left -= x;
    r->right += x;
    r->top -= y;
    r->bottom += y;
    return TRUE;
}
BOOL PtInRect(const RECT *r, POINT p) {
    return p.x >= r->left && p.x < r->right && p.y >= r->top && p.y < r->bottom;
}
BOOL IntersectRect(RECT *r, const RECT *a, const RECT *b) {
    *r = (RECT){max(a->left, b->left), max(a->top, b->top), min(a->right, b->right), min(a->bottom, b->bottom)};
    if (r->right > r->left && r->bottom > r->top) return TRUE;
    *r = (RECT){0};
    return FALSE;
}
BOOL UnionRect(RECT *r, const RECT *a, const RECT *b) {
    if (a->left >= a->right || a->top >= a->bottom)
        *r = *b;
    else if (b->left >= b->right || b->top >= b->bottom)
        *r = *a;
    else
        *r = (RECT){min(a->left, b->left), min(a->top, b->top), max(a->right, b->right),
                    max(a->bottom, b->bottom)};
    return r->left < r->right && r->top < r->bottom;
}

typedef struct {
    UINT flags;
    UINT_PTR id;
    char text[160];
} Item;
typedef struct {
    int count;
    Item *items;
} Menu;
static HMENU opened;
static int menu_x, highlight;
enum { MENU_HEIGHT = 22, MENU_WIDTH = 214 };

HMENU CreateMenu(void) { return (HMENU)calloc(1, sizeof(Menu)); }
HMENU CreatePopupMenu(void) { return CreateMenu(); }
static int position(Menu *m, UINT item, UINT flags) {
    if (!m) return -1;
    if (flags & MF_BYPOSITION) return item < m->count ? (int)item : -1;
    for (int i = 0; i < m->count; ++i)
        if (m->items[i].id == item) return i;
    return -1;
}
static void set_item(Item *it, UINT flags, UINT_PTR id, const char *text) {
    *it = (Item){.flags = flags, .id = id};
    if (!(flags & (MF_BITMAP | MF_OWNERDRAW)) && !IS_INTRESOURCE(text)) {
        char *out = it->text;
        for (; *text && out < it->text + sizeof it->text - 1; ++text)
            if (*text != '&') *out++ = *text == '\t' ? ' ' : *text;
    }
    changed = 1;
}
BOOL InsertMenuA(HMENU handle, UINT item, UINT flags, UINT_PTR id, const char *text) {
    Menu *m = (Menu *)handle;
    if (!m || m->count >= 1024) return FALSE;
    int i = position(m, item, flags);
    if (i < 0) i = m->count;
    Item *p = realloc(m->items, sizeof(Item) * (m->count + 1));
    if (!p) return FALSE;
    m->items = p;
    memmove(p + i + 1, p + i, (m->count - i) * sizeof(Item));
    ++m->count;
    set_item(p + i, flags, id, text);
    return TRUE;
}
BOOL AppendMenuA(HMENU m, UINT flags, UINT_PTR id, const char *text) {
    return InsertMenuA(m, -1, flags | MF_BYPOSITION, id, text);
}
BOOL ModifyMenuA(HMENU h, UINT item, UINT flags, UINT_PTR id, const char *text) {
    Menu *m = (Menu *)h;
    int i = position(m, item, flags);
    if (i < 0) return FALSE;
    set_item(m->items + i, flags, id, text);
    return TRUE;
}
BOOL RemoveMenu(HMENU h, UINT item, UINT flags) {
    Menu *m = (Menu *)h;
    int i = position(m, item, flags);
    if (i < 0) return FALSE;
    memmove(m->items + i, m->items + i + 1, (--m->count - i) * sizeof(Item));
    return TRUE;
}
BOOL DeleteMenu(HMENU h, UINT item, UINT flags) { return RemoveMenu(h, item, flags); }
BOOL DestroyMenu(HMENU h) {
    Menu *m = (Menu *)h;
    if (!m) return FALSE;
    for (int i = 0; i < used; ++i)
        if (lookup(order[i])->menu == h) lookup(order[i])->menu = NULL;
    if (opened == h) opened = NULL;
    free(m->items);
    free(m);
    return TRUE;
}
INT GetMenuItemCount(HMENU m) { return m ? ((Menu *)m)->count : -1; }
HMENU GetSubMenu(HMENU h, int i) {
    Menu *m = (Menu *)h;
    return m && i >= 0 && i < m->count && (m->items[i].flags & MF_POPUP) ? (HMENU)m->items[i].id : NULL;
}
UINT GetMenuItemID(HMENU h, int i) {
    Menu *m = (Menu *)h;
    return m && i >= 0 && i < m->count && !GetSubMenu(h, i) ? m->items[i].id : -1;
}
UINT GetMenuState(HMENU h, UINT item, UINT flags) {
    Menu *m = (Menu *)h;
    int i = position(m, item, flags);
    return i < 0 ? -1 : m->items[i].flags;
}
static UINT menu_state(HMENU h, UINT item, UINT flags, UINT mask) {
    Menu *m = (Menu *)h;
    int i = position(m, item, flags);
    if (i < 0) return -1;
    UINT old = m->items[i].flags;
    m->items[i].flags = (old & ~mask) | (flags & mask);
    changed = 1;
    return old & mask;
}
DWORD CheckMenuItem(HMENU m, UINT i, UINT f) { return menu_state(m, i, f, MF_CHECKED); }
BOOL EnableMenuItem(HMENU m, UINT i, UINT f) { return menu_state(m, i, f, MF_GRAYED | MF_DISABLED); }
HMENU GetMenu(HWND h) {
    Window *w = lookup(h);
    return w ? w->menu : NULL;
}
BOOL SetMenu(HWND h, HMENU menu) {
    Window *w = lookup(h);
    if (w) w->menu = menu;
    changed = 1;
    return !!w;
}
BOOL DrawMenuBar(HWND h) {
    changed = 1;
    return IsWindow(h);
}
HMENU GetSystemMenu(HWND h, BOOL reset) { return NULL; }
BOOL TrackPopupMenu(HMENU menu, UINT flags, INT x, INT y, INT reserved, HWND h, const RECT *r) {
    opened = menu;
    menu_x = x;
    highlight = -1;
    changed = 1;
    return TRUE;
}

void compose_children(HWND h, Surface *dst, int x, int y, RECT clip) {
    for (int i = 0; i < used; ++i) {
        Window *w = lookup(order[i]);
        if (w->parent != h || !(w->style & WS_VISIBLE)) continue;
        int left = x + w->x + border(w), top = y + w->y + border(w);
        RECT r = {left, top, left + w->surface.width, top + w->surface.height};
        if (!IntersectRect(&r, &r, &clip)) continue;
        copy_surface(&w->surface, dst, left, top, r);
        compose_children(w->id, dst, left, top, r);
    }
}
static void box(int x, int y, int w, int height, uint32_t color) {
    for (int j = max(y, 0); j < min(y + height, screen.height); ++j)
        for (int i = max(x, 0); i < min(x + w, screen.width); ++i)
            screen.pixels[j * screen.pitch + i] = color;
}
static int menu_bar(int mx) {
    Menu *bar = (Menu *)GetMenu(frame);
    if (!bar || !IsWindowVisible(frame)) return -1;
    int x = 0;
    if (mx < 0) box(0, 0, screen.width, MENU_HEIGHT, 0xe8e8e8);
    for (int i = 0; i < bar->count; ++i) {
        Item *item = bar->items + i;
        int width = label_width(item->text, 13) + 12;
        if (mx >= x && mx < x + width) {
            menu_x = min(x, screen.width - MENU_WIDTH);
            return i;
        }
        if (mx < 0) draw_label(&screen, x + 6, 3, item->text, 0x131313, 13);
        x += width;
    }
    return -1;
}
static void display(void) {
    if (!screen.pixels) return;
    memset(screen.pixels, 0, screen.height * screen.pitch * 4);
    POINT o = origin(frame);
    RECT clip = {0, MENU_HEIGHT, screen.width, screen.height};
    compose_children(NULL, &screen, -o.x, MENU_HEIGHT - o.y, clip);
    menu_bar(-1);
    Menu *m = (Menu *)opened;
    if (m)
        for (int i = 0; i < m->count; ++i) {
            Item *item = m->items + i;
            int y = (i + 1) * MENU_HEIGHT;
            box(menu_x, y, MENU_WIDTH, MENU_HEIGHT, i == highlight ? 0x2a5483 : 0xeeeeee);
            if (item->flags & MF_SEPARATOR)
                box(menu_x + 5, y + 10, MENU_WIDTH - 10, 1, 0x888888);
            else {
                int color = item->flags & (MF_DISABLED | MF_GRAYED) ? 0x999999
                            : i == highlight                        ? 0xffffff
                                                                    : 0x111111;
                if (item->flags & MF_CHECKED) draw_label(&screen, menu_x + 3, y + 2, "*", color, 14);
                draw_label(&screen, menu_x + 16, y + 2, item->text, color, 14);
            }
        }
    desktop_present(&screen);
    changed = 0;
}
static HWND hit(HWND parent, POINT p) {
    for (int i = used - 1; i >= 0; --i) {
        Window *w = lookup(order[i]);
        RECT r;
        if (w->parent != parent || !IsWindowVisible(w->id) || !IsWindowEnabled(w->id)) continue;
        if (GetWindowRect(w->id, &r) && PtInRect(&r, p)) return hit(w->id, p);
    }
    return parent;
}
HWND ChildWindowFromPointEx(HWND h, POINT p, UINT flags) {
    ClientToScreen(h, &p);
    HWND c = hit(h, p);
    while (c && c != h && GetParent(c) != h)
        c = GetParent(c);
    return c;
}
HWND WindowFromPoint(POINT p) { return hit(NULL, p); }
static struct {
    HWND h;
    int code, x, y, w, height;
    POINT start;
} drag;
void desktop_pointer(unsigned msg, int x, int y) {
    POINT o = origin(frame);
    cursor = (POINT){x + o.x, y + o.y - MENU_HEIGHT};
    if (msg == WM_LBUTTONDOWN || msg == WM_LBUTTONUP) keys[VK_LBUTTON] = msg == WM_LBUTTONDOWN ? 128 : 0;
    if (msg == WM_RBUTTONDOWN || msg == WM_RBUTTONUP) keys[VK_RBUTTON] = msg == WM_RBUTTONDOWN ? 128 : 0;
    if (drag.h) {
        int k = drag.code, dx = cursor.x - drag.start.x, dy = cursor.y - drag.start.y;
        int left = k == HTLEFT || k == HTTOPLEFT || k == HTBOTTOMLEFT;
        int right = k == HTRIGHT || k == HTTOPRIGHT || k == HTBOTTOMRIGHT;
        int top = k == HTTOP || k == HTTOPLEFT || k == HTTOPRIGHT;
        int bottom = k == HTBOTTOM || k == HTBOTTOMLEFT || k == HTBOTTOMRIGHT;
        SetWindowPos(drag.h, NULL, drag.x + (left || k == HTCAPTION ? dx : 0),
                     drag.y + (top || k == HTCAPTION ? dy : 0), drag.w + (right - left) * dx,
                     drag.height + (bottom - top) * dy, SWP_NOZORDER | SWP_NOACTIVATE);
        if (msg == WM_LBUTTONUP) drag.h = NULL;
        return;
    }
    if (!capture && (y < MENU_HEIGHT || opened)) {
        changed = 1;
        int i = y < MENU_HEIGHT ? menu_bar(x) : -1;
        if (i >= 0 && (opened || msg == WM_LBUTTONDOWN)) {
            opened = GetSubMenu(GetMenu(frame), i);
            highlight = -1;
        } else if (opened) {
            highlight = x >= menu_x && x < menu_x + MENU_WIDTH ? y / MENU_HEIGHT - 1 : -1;
            if (msg == WM_LBUTTONDOWN) {
                UINT flags = GetMenuState(opened, highlight, MF_BYPOSITION);
                if (!(flags & (MF_DISABLED | MF_GRAYED | MF_SEPARATOR)))
                    PostMessageA(frame, WM_COMMAND, GetMenuItemID(opened, highlight), 0);
                opened = NULL;
            }
        }
        return;
    }
    HWND h = capture ? capture : WindowFromPoint(cursor);
    if (!h) return;
    if (msg == WM_LBUTTONDOWN && !capture) {
        HWND root = GetAncestor(h, GA_ROOT);
        if (root == frame && GetWindow(frame, GW_ENABLEDPOPUP) != frame) return;
        SetActiveWindow(root);
        int k = SendMessageA(h, WM_NCHITTEST, 0, MAKELPARAM(cursor.x, cursor.y));
        Window *w = lookup(h);
        if (!w) return;
        if (w->parent) BringWindowToTop(h);
        if (!lookup(h)) return;
        if (k == HTCAPTION || (k >= HTLEFT && k <= HTBOTTOMRIGHT)) {
            drag = (typeof(drag)){h, k, w->x, w->y, w->w, w->h, cursor};
            return;
        }
    }
    POINT p = cursor;
    ScreenToClient(h, &p);
    PostMessageA(h, msg, (keys[VK_LBUTTON] ? MK_LBUTTON : 0) | (keys[VK_RBUTTON] ? MK_RBUTTON : 0),
                 MAKELPARAM(p.x, p.y));
}
void desktop_key(unsigned k, int down) {
    if (k >= 256) return;
    keys[k] = down ? 128 : 0;
    if (opened && k == VK_ESCAPE) {
        opened = NULL;
        changed = 1;
        return;
    }
    if (focus)
        PostMessageA(focus, down ? WM_KEYDOWN : WM_KEYUP, k,
                     1 | (MapVirtualKeyA(k, 0) << 16) | (down ? 0 : 0xc0000000u));
}
void desktop_blur(void) {
    memset(keys, 0, sizeof keys);
    capture = drag.h = NULL;
    opened = NULL;
}
void desktop_close(void) { PostMessageA(frame ? frame : active, WM_CLOSE, 0, 0); }
void desktop_init(int width, int height, int testing) {
    test = testing;
    screen = (Surface){width, height + MENU_HEIGHT, width, calloc((size_t)width * (height + MENU_HEIGHT), 4)};
    if (!screen.pixels) abort();
}

DWORD GetGuiResources(HANDLE h, DWORD which) { return which == GR_USEROBJECTS ? used : desktop_objects(); }
INT GetSystemMetrics(int k) {
    switch (k) {
    case SM_CXSCREEN:
    case SM_CXFULLSCREEN:
        return screen.width;
    case SM_CYSCREEN:
    case SM_CYFULLSCREEN:
        return screen.height - MENU_HEIGHT;
    case SM_CXBORDER:
    case SM_CYBORDER:
        return 1;
    case SM_CYMENU:
        return MENU_HEIGHT;
    default:
        return 0;
    }
}
HWND GetDesktopWindow(void) { return NULL; }
BOOL IsIconic(HWND h) { return FALSE; }
BOOL IsZoomed(HWND h) { return FALSE; }
BOOL EnumWindows(WNDENUMPROC cb, LPARAM lp) {
    for (int i = used - 1; i >= 0; --i)
        if (!lookup(order[i])->parent && !cb(order[i], lp)) return FALSE;
    return TRUE;
}
DWORD GetWindowThreadProcessId(HWND h, DWORD *pid) {
    if (pid) *pid = getpid();
    return 1;
}
HMODULE GetModuleHandleA(const char *s) { return (HMODULE)1; }
UINT RegisterWindowMessageA(const char *s) {
    static unsigned next = 0xc000;
    return next++;
}
int lstrcmpiA(const char *a, const char *b) { return strcasecmp(a, b); }
char *lstrcpynA(char *dst, const char *src, int n) {
    if (n > 0) snprintf(dst, n, "%s", src);
    return dst;
}
BOOL SetScrollRange(HWND h, int bar, int lo, int hi, BOOL repaint) {
    Window *w = lookup(h);
    if (!w || (unsigned)bar > 1) return FALSE;
    w->low[bar] = lo;
    w->high[bar] = hi;
    return TRUE;
}
BOOL GetScrollRange(HWND h, int bar, int *lo, int *hi) {
    Window *w = lookup(h);
    if (!w || (unsigned)bar > 1) return FALSE;
    *lo = w->low[bar];
    *hi = w->high[bar];
    return TRUE;
}
int GetScrollPos(HWND h, int bar) {
    Window *w = lookup(h);
    return w && (unsigned)bar <= 1 ? w->scroll[bar] : 0;
}
int SetScrollPos(HWND h, int bar, int p, BOOL redraw) {
    int old = GetScrollPos(h, bar);
    if (lookup(h) && (unsigned)bar <= 1) lookup(h)->scroll[bar] = p;
    return old;
}
BOOL ShowScrollBar(HWND h, int bar, BOOL on) { return FALSE; }
BOOL ScrollWindow(HWND h, int x, int y, const RECT *r, const RECT *clip) {
    return InvalidateRect(h, clip, FALSE);
}
BOOL CreateCaret(HWND h, HBITMAP b, int x, int y) { return FALSE; }
BOOL SetCaretPos(int x, int y) { return FALSE; }
BOOL ShowCaret(HWND h) { return FALSE; }
BOOL DestroyCaret(void) { return FALSE; }
