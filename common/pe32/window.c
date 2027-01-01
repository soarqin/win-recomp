#include "host.h"
#include <windowsx.h>

HWND window;
static u32 queue[512][4], head, tail, wndproc, style, cursor;
static u32 pixels[800 * 600], width = 640, height = 480;
static BITMAPINFO dib;
static BYTE held[256];
static int closing, defer_release;
#ifdef GAME_SKIP_ON_CLOSE
static int skip_requested;
#endif
u32 tick;

u32 clock_ms(void) {
    static u32 elapsed;
    return testing ? 10000 + (elapsed += 10) : GetTickCount();
}

static void post(u32 msg, u32 wp, u32 lp) {
    if (tail != head && msg == WM_MOUSEMOVE && queue[(tail-1) % ARRAYSIZE(queue)][1] == msg) --tail;
    if (tail - head >= ARRAYSIZE(queue)) fail("message overflow", msg);
    u32 *q = queue[tail++ % ARRAYSIZE(queue)];
    q[0] = 1; q[1] = msg; q[2] = wp; q[3] = lp;
}

static void key(u32 vk, int down) {
    if (vk >= 256) fail("key", vk);
    held[vk] = down;
    post(down ? WM_KEYDOWN : WM_KEYUP, vk, (MapVirtualKeyW(vk, MAPVK_VK_TO_VSC) << 16) | (down ? 1 : 0xc0000001));
}

static RECT viewport(HWND hwnd) {
    RECT r;
    GetClientRect(hwnd, &r);
    int w = min(r.right, r.bottom * (int)width / (int)height), h = w * (int)height / (int)width;
    int x = (r.right - w) / 2, y = (r.bottom - h) / 2;
    return (RECT){x, y, x + w, y + h};
}

static LRESULT CALLBACK host_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(hwnd, &ps);
        RECT r = viewport(hwnd);
        if (dib.bmiHeader.biSize)
            StretchDIBits(dc, r.left, r.top, r.right-r.left, r.bottom-r.top, 0, 0, width, height,
                          pixels, &dib, DIB_RGB_COLORS, SRCCOPY);
        EndPaint(hwnd, &ps);
        return 0;
    }
    case WM_SETCURSOR:
        if (LOWORD(lp) == HTCLIENT) { SetCursor(cursor ? LoadCursorW(NULL, MAKEINTRESOURCEW(32512)) : NULL); return TRUE; }
        break;
    case WM_MOUSEMOVE: case WM_LBUTTONDOWN: case WM_LBUTTONUP: case WM_RBUTTONDOWN: case WM_RBUTTONUP: {
        RECT r = viewport(hwnd);
        if (r.right == r.left || r.bottom == r.top) return 0;
        int x = MulDiv(GET_X_LPARAM(lp)-r.left, width, r.right-r.left);
        int y = MulDiv(GET_Y_LPARAM(lp)-r.top, height, r.bottom-r.top);
        if (msg == WM_LBUTTONUP || msg == WM_RBUTTONUP) ReleaseCapture();
        if ((u32)x >= width || (u32)y >= height) {
            if (msg != WM_LBUTTONUP && msg != WM_RBUTTONUP) return 0;
            x = min(max(x, 0), (int)width-1);
            y = min(max(y, 0), (int)height-1);
        }
        if (msg == WM_LBUTTONDOWN || msg == WM_RBUTTONDOWN) SetCapture(hwnd);
        post(msg, wp, MAKELONG(x, y));
        return 0;
    }
    case WM_KEYDOWN: case WM_KEYUP: key(wp, msg == WM_KEYDOWN); return 0;
    case WM_KILLFOCUS:
        for (int i = 0; i < 256; i++) if (held[i]) key(i, 0);
        if (hwnd && GetCapture() == hwnd) ReleaseCapture();
        post(msg, 0, 0); return 0;
    case WM_SETFOCUS: post(msg, 0, 0); return 0;
    case WM_ACTIVATEAPP: post(msg, !!wp, 0); return 0;
    case WM_CLOSE:
        post(WM_CLOSE, 0, 0);
#ifdef GAME_SKIP_ON_CLOSE
        skip_requested = 1;
#endif
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

static void shot(const char *name) {
    if (!dib.bmiHeader.biSize || strlen(name) > 60 ||
        strspn(name, "abcdefghijklmnopqrstuvwxyz0123456789_-") != strlen(name)) fail("checkpoint", tick);
    char path[80];
    snprintf(path, sizeof path, "%s.bmp", name);
    FILE *f = fopen(replay_path(path), "wbx");
    BITMAPFILEHEADER h = {.bfType = 0x4d42, .bfOffBits = sizeof h + sizeof dib.bmiHeader};
    u32 bytes = width * height * 4;
    h.bfSize = h.bfOffBits + bytes;
    if (!f || !fwrite(&h, sizeof h, 1, f) || !fwrite(&dib.bmiHeader, sizeof dib.bmiHeader, 1, f)
        || !fwrite(pixels, bytes, 1, f) || fclose(f)) fail("write checkpoint", tick);
    fprintf(stderr, "[frame] %s %08X\n", name, replay_hash(pixels, bytes));
}

void present(const void *bits, u32 w, u32 h, u32 bpp, const u32 *palette) {
    if (!w || !h || w > 800 || h > 600) fail("screen size", w);
    width = w;
    height = h;
    dib.bmiHeader = (BITMAPINFOHEADER){.biSize = sizeof(BITMAPINFOHEADER), .biWidth = w,
        .biHeight = -(LONG)h, .biPlanes = 1, .biBitCount = 32, .biCompression = BI_RGB};
    for (u32 i = 0; i < w*h; ++i) {
        if (bpp == 8) pixels[i] = palette[((const BYTE *)bits)[i]];
        else {
            u32 p = ((const uint16_t *)bits)[i];
            pixels[i] = ((p & 0xf800) << 8) | ((p & 0x7e0) << 5) | ((p & 31) << 3);
        }
    }
    if (window) InvalidateRect(window, NULL, FALSE);
}

static void events(void) {
    const char *e;
    while ((e = replay_due(tick))) {
        unsigned v, x, y;
        fprintf(stderr, "[event] %u %s \n", tick, e);
        if (!strcmp(e, "end") || !strcmp(e, "close")) post(WM_CLOSE, 0, 0);
        else if (!strcmp(e, "blur")) host_proc(NULL, WM_KILLFOCUS, 0, 0);
        else if (!strcmp(e, "focus")) post(WM_SETFOCUS, 0, 0);
        else if (!strncmp(e, "shot ", 5)) shot(e + 5);
        else if (sscanf(e, "down %u", &v) == 1) key(v, 1);
        else if (sscanf(e, "up %u", &v) == 1) key(v, 0);
        else if (sscanf(e, "mouse %u %u %u", &v, &x, &y) == 3 && v <= 4 && x < width && y < height) {
            static const u32 msgs[] = {WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP, WM_RBUTTONDOWN, WM_RBUTTONUP};
            post(msgs[v], v == 1 ? MK_LBUTTON : v == 3 ? MK_RBUTTON : 0, MAKELONG(x,y));
        }
#ifdef PE_VERIFY_EVENT
        else {
            void verify_event(const char *event);
            verify_event(e);
        }
#else
        else fail("unknown event", tick);
#endif
    }
}

static int message(u32 *out, int peek, int remove) {
    if (peek && defer_release) {
        defer_release = 0;
        return 0;
    }
    if (head == tail) {
        ++tick;
        audio_poll();
        if (testing) {
            if (tick > 500000) fail("replay timeout", tick);
            events();
        } else {
            MSG m;
            while (PeekMessageW(&m, NULL, 0, 0, PM_REMOVE)) DispatchMessageW(&m);
#ifdef GAME_SKIP_ON_CLOSE
            if (skip_requested && head == tail) {
                key(GAME_SKIP_ON_CLOSE, 1);
                key(GAME_SKIP_ON_CLOSE, 0);
                skip_requested = 0;
            }
#endif
            if (peek && head == tail && !(tick & 31))
                MsgWaitForMultipleObjects(0, NULL, FALSE, 1, QS_ALLINPUT);
        }
    }
    if (head == tail) {
        if (!peek) {
            if (!testing) WaitMessage();
            post(WM_NULL, 0, 0);
        } else return 0;
    }
    memcpy(out, queue[head % ARRAYSIZE(queue)], 16);
    out[4] = clock_ms(); out[5] = out[6] = 0;
    if (remove) {
        ++head;
        if (!testing && (out[1] == WM_KEYDOWN || out[1] == WM_LBUTTONDOWN || out[1] == WM_RBUTTONDOWN))
            defer_release = 1;
    }
    return peek || out[1] != WM_QUIT;
}

void window_api(u32 id, u32 *a) {
    switch (id) {
    case api_RegisterClassA:
        wndproc = MEM32(a[1] + 4);
        cursor = MEM32(a[1] + 24);
        if (!recomp_lookup(wndproc)) fail("window procedure", wndproc);
        RET(1, 1);
    case api_CreateWindowExA:
        style = a[4];
        if (!testing) {
            WNDCLASSW wc = {.lpfnWndProc = host_proc, .lpszClassName = GAME_TITLE,
                .hbrBackground = GetStockObject(BLACK_BRUSH), .hInstance = GetModuleHandleW(NULL),
                .style = CS_HREDRAW | CS_VREDRAW};
            if (!RegisterClassW(&wc)) fail("window class", GetLastError());
            RECT r = {0,0,960,720};
            AdjustWindowRect(&r, WS_OVERLAPPEDWINDOW, FALSE);
            window = CreateWindowW(wc.lpszClassName, GAME_TITLE, WS_OVERLAPPEDWINDOW,
                CW_USEDEFAULT, CW_USEDEFAULT, r.right-r.left, r.bottom-r.top, NULL, NULL, wc.hInstance, NULL);
            if (!window) fail("window", GetLastError());
        } else {
            post(WM_ACTIVATEAPP, 1, 0);
            post(WM_SETFOCUS, 0, 0);
        }
        RET(12, 1);
    case api_LoadCursorA: case api_LoadIconA: RET(2, 1);
    case api_SetCursor: { u32 old = cursor; cursor = a[1]; RET(1, old); }
    case api_SetCursorPos: {
        if (window && GetForegroundWindow() == window) {
            RECT r = viewport(window);
            POINT p = {r.left + MulDiv(a[1], r.right-r.left, width), r.top + MulDiv(a[2], r.bottom-r.top, height)};
            ClientToScreen(window, &p);
            SetCursorPos(p.x, p.y);
        }
        RET(2, TRUE);
    }
    case api_GetStockObject: RET(1, a[1] + 1);
    case api_GetSystemMetrics: RET(1, !a[1] ? width : a[1] == 1 ? height : GetSystemMetrics(a[1]));
    case api_ShowWindow: if (window) ShowWindow(window, SW_SHOW); RET(2, FALSE);
    case api_SetFocus: if (window) SetFocus(window); RET(1, 0);
    case api_GetWindowLongA: RET(2, (int)a[2] == GWLP_WNDPROC ? wndproc : style);
    case api_SetWindowLongA: {
        u32 *p = (int)a[2] == GWLP_WNDPROC ? &wndproc : &style;
        u32 old = *p; *p = a[3]; RET(3, old);
    }
    case api_GetDC: RET(1, 1);
    case api_ReleaseDC: RET(2, 1);
    case api_GetDeviceCaps: RET(2, a[2] == BITSPIXEL ? 16 : a[2] == PLANES ? 1 : a[2] == HORZRES ? width : a[2] == VERTRES ? height : 0);
    case api_GetClientRect: case api_GetWindowRect: *(RECT *)PTR(a[2]) = (RECT){0, 0, width, height}; RET(2, TRUE);
    case api_ClientToScreen: RET(2, TRUE);
    case api_OffsetRect: RET(3, OffsetRect(PTR(a[1]), a[2], a[3]));
    case api_SetWindowPos:
        if (window && !(a[7] & SWP_NOSIZE) && a[5] && a[6] && a[5] <= 800 && a[6] <= 600) {
            RECT r = {0, 0, a[5], a[6]};
            AdjustWindowRect(&r, WS_OVERLAPPEDWINDOW, FALSE);
            SetWindowPos(window, NULL, 0, 0, r.right-r.left, r.bottom-r.top, SWP_NOZORDER | SWP_NOMOVE | SWP_NOACTIVATE);
        }
        RET(7, TRUE);
    case api_PeekMessageA: RET(5, message(PTR(a[1]), 1, a[5] & PM_REMOVE));
    case api_GetMessageA: RET(4, message(PTR(a[1]), 0, 1));
    case api_DispatchMessageA: RET(1, callback(wndproc, PTR(a[1]), 4));
    case api_TranslateMessage: RET(1, MEM32(a[1] + 4) == WM_KEYDOWN);
    case api_PostQuitMessage: post(WM_QUIT, a[1], 0); RET(1, 0);
    case api_DefWindowProcA:
        if (a[2] == WM_CLOSE && !closing++) post(WM_DESTROY, 0, 0);
        RET(4, 0);
    case api_MessageBoxA: {
        if (testing) { fprintf(stderr, "[MessageBox] %s\n", STR(a[2])); fail("dialog", a[2]); }
        wchar_t text[1024] = {0};
        MultiByteToWideChar(GAME_CP, 0, STR(a[2]), -1, text, ARRAYSIZE(text));
        RET(4, MessageBoxW(window, text, GAME_TITLE, a[4]));
    }
    default: game_api(id, a);
    }
}
