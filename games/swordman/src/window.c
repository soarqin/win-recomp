#include "host.h"

static HWND window;
static BITMAPINFO dib;
static uint16_t pixels[320 * 200];
static unsigned char keys[256];
static u32 wndproc, timer, period, user, head, tail;
static u32 queue[128][4];
static int dirty;
static unsigned victory_boxes;
static u32 victory_tick;
u32 tick;

static void post(u32 msg, u32 wp, u32 lp) {
    if (tail - head >= ARRAYSIZE(queue)) fail("message overflow", msg);
    u32 *q = queue[tail++ % ARRAYSIZE(queue)];
    q[0] = 1; q[1] = msg; q[2] = wp; q[3] = lp;
}

static void draw(HWND hwnd, HDC dc) {
    RECT r;
    GetClientRect(hwnd, &r);
    int w = min(r.right, r.bottom * 8 / 5), h = w * 5 / 8;
    if (dib.bmiHeader.biSize)
        StretchDIBits(dc, (r.right-w)/2, (r.bottom-h)/2, w, h, 0, 0, 320, 200, pixels, &dib, DIB_RGB_COLORS, SRCCOPY);
}

void present(const void *bits, const BITMAPINFO *info) {
    const BITMAPINFOHEADER *h = &info->bmiHeader;
    if (h->biWidth != 320 || (h->biHeight != 200 && h->biHeight != -200) ||
        h->biBitCount != 16 || h->biCompression != BI_RGB) fail("DIB", h->biBitCount);
    dib.bmiHeader = *h;
    memcpy(pixels, bits, sizeof pixels);
    if (window) InvalidateRect(window, NULL, FALSE);
}

static void key(u32 vk, int down) {
    if (vk >= 256) fail("invalid key", vk);
    post(down ? WM_KEYDOWN : WM_KEYUP, vk, down ? 1 : 0xc0000001u);
}

static LRESULT CALLBACK host_proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(hwnd, &ps);
        draw(hwnd, dc);
        EndPaint(hwnd, &ps);
        return 0;
    }
    case WM_KEYDOWN: case WM_KEYUP: key(wp, msg == WM_KEYDOWN); return 0;
    case WM_KILLFOCUS:
        for (int i = 0; i < 256; i++) if (keys[i]) key(i, 0);
        post(msg, 0, 0);
        return 0;
    case WM_SETFOCUS: post(msg, 0, 0); return 0;
    case WM_CLOSE: post(WM_DESTROY, 0, 0); return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

static void shot(const char *name) {
    if (!dib.bmiHeader.biSize || strspn(name, "abcdefghijklmnopqrstuvwxyz0123456789_-") != strlen(name))
        fail("invalid checkpoint", tick);
    char path[80];
    snprintf(path, sizeof path, "%s.bmp", name);
    FILE *f = fopen(replay_path(path), "wbx");
    BITMAPFILEHEADER header = {.bfType = 0x4d42, .bfOffBits = sizeof header + sizeof dib.bmiHeader};
    header.bfSize = header.bfOffBits + sizeof pixels;
    if (!f || !fwrite(&header, sizeof header, 1, f) || !fwrite(&dib.bmiHeader, sizeof dib.bmiHeader, 1, f)
        || !fwrite(pixels, sizeof pixels, 1, f) || fclose(f)) fail("write checkpoint", tick);
    fprintf(stderr, "[frame] %s %08X\n", name, replay_hash(pixels, sizeof pixels));
}

static void events(void) {
    const char *e;
    while ((e = replay_due(tick))) {
        unsigned vk;
        fprintf(stderr, "[event] %u %s \n", tick, e);
        if (!strcmp(e, "end")) {
            if (victory_boxes) fail("missing victory dialog", victory_boxes);
            post(WM_DESTROY, 0, 0);
        }
        else if (!strcmp(e, "ack-victory") && !victory_tick) {
            victory_tick = tick;
            victory_boxes = 2;
        }
        else if (!strncmp(e, "shot ", 5)) shot(e + 5);
        else if (sscanf(e, "down %u", &vk) == 1) key(vk, 1);
        else if (sscanf(e, "up %u", &vk) == 1) key(vk, 0);
        else fail("unknown event", tick);
    }
}

static int message(u32 *out) {
    static ULONGLONG due;
    while (head == tail) {
        if (dirty) { dirty = 0; post(WM_PAINT, 0, 0); break; }
        if (!testing) {
            MSG msg;
            while (PeekMessageW(&msg, NULL, 0, 0, PM_REMOVE)) {
                TranslateMessage(&msg);
                DispatchMessageW(&msg);
            }
            if (head != tail) break;
            ULONGLONG now = GetTickCount64();
            if (now < due) {
                MsgWaitForMultipleObjects(0, NULL, FALSE, (DWORD)(due - now), QS_ALLINPUT);
                continue;
            }
            due = now + period;
        }
        if (!timer) fail("missing timer", tick);
        ++tick;
        if (testing) events();
        callback(timer, (u32[]){1, 0, user, 0, 0}, 5);
    }
    memcpy(out, queue[head++ % ARRAYSIZE(queue)], sizeof queue[0]);
    out[4] = tick * period;
    out[5] = out[6] = 0;
    if (out[1] == WM_KEYDOWN || out[1] == WM_KEYUP) keys[out[2] & 255] = out[1] == WM_KEYDOWN;
    return out[1] != WM_QUIT;
}

void window_api(u32 id, u32 *a) {
    switch (id) {
    case api_RegisterClassA:
        wndproc = MEM32(a[1] + 4);
        if (!recomp_lookup(wndproc)) fail("window procedure", wndproc);
        RET(1, 1);
    case api_CreateWindowExA:
        if (!testing) {
            WNDCLASSW wc = {.lpfnWndProc = host_proc, .lpszClassName = L"SwordmanPort",
                .hCursor = LoadCursorW(NULL, MAKEINTRESOURCEW(32512)),
                .hbrBackground = GetStockObject(BLACK_BRUSH), .hInstance = GetModuleHandleW(NULL),
                .style = CS_HREDRAW | CS_VREDRAW};
            if (!RegisterClassW(&wc)) fail("window class", GetLastError());
            window = CreateWindowW(wc.lpszClassName, L"天地劫 神魔至尊傳", WS_OVERLAPPEDWINDOW,
                CW_USEDEFAULT, CW_USEDEFAULT, a[7], a[8], NULL, NULL, wc.hInstance, NULL);
            if (!window) fail("window", GetLastError());
        }
        RET(12, 1);
    case api_LoadCursorA: case api_LoadIconA: RET(2, 1);
    case api_GetStockObject: RET(1, a[1] + 1);
    case api_GetSystemMetrics: RET(1, GetSystemMetrics(a[1]));
    case api_AdjustWindowRect: RET(3, AdjustWindowRect(PTR(a[1]), WS_OVERLAPPEDWINDOW, FALSE));
    case api_ShowWindow: if (window) ShowWindow(window, SW_SHOW); RET(2, FALSE);
    case api_UpdateWindow: RET(1, !window || UpdateWindow(window));
    case api_SetFocus: if (window) SetFocus(window); RET(1, 0);
    case api_GetMessageA: RET(4, message(PTR(a[1])));
    case api_DispatchMessageA: RET(1, callback(wndproc, PTR(a[1]), 4));
    case api_TranslateMessage: RET(1, MEM32(a[1] + 4) == WM_KEYDOWN);
    case api_PostMessageA: post(a[2], a[3], a[4]); RET(4, TRUE);
    case api_DestroyWindow: post(WM_DESTROY, 0, 0); RET(1, TRUE);
    case api_PostQuitMessage: post(WM_QUIT, a[1], 0); RET(1, 0);
    case api_DefWindowProcA: RET(4, 0);
    case api_GetKeyState: case api_GetAsyncKeyState: RET(1, keys[a[1] & 255] ? 0xffff8000 : 0);
    case api_InvalidateRect: dirty = 1; RET(3, TRUE);
    case api_GetClientRect: *(RECT *)PTR(a[2]) = (RECT){0, 0, 640, 400}; RET(2, TRUE);
    case api_BeginPaint: MEM32(a[2]) = 1; RET(2, 1);
    case api_EndPaint: RET(2, TRUE);
    case api_StretchDIBits: present(PTR(a[10]), PTR(a[11])); RET(13, 200);
    case api_timeGetDevCaps:
        MEM32(a[1]) = 1; MEM32(a[1] + 4) = 1000; RET(2, TIMERR_NOERROR);
    case api_timeBeginPeriod: case api_timeEndPeriod: RET(1, TIMERR_NOERROR);
    case api_timeSetEvent:
        period = a[1]; timer = a[3]; user = a[4];
        if (!recomp_lookup(timer) || period != 40) fail("timer", timer);
        RET(5, 1);
    case api_timeKillEvent: timer = 0; RET(1, TIMERR_NOERROR);
    case api_MessageBoxA: {
        if (testing) {
            /* The bonus-stage event formats two informational messages, in order. */
            u32 format = victory_boxes == 2 ? 0x45e868 : 0x45e7d4;
            if (victory_boxes && victory_tick == tick && g_cur_func == 0x408e40 &&
                a[4] == MB_ICONINFORMATION && a[2] && !strncmp(STR(a[2]), STR(format), 16)) {
                fprintf(stderr, "[victory] %u dialog %u OK\n", tick, 3 - victory_boxes);
                --victory_boxes;
                RET(4, IDOK);
            }
            fprintf(stderr, "[MessageBox] unexpected dialog from %08X\n", g_cur_func);
            fail("application error", a[2]);
        }
        wchar_t text[1024] = {0};
        MultiByteToWideChar(950, 0, STR(a[2]), -1, text, ARRAYSIZE(text));
        RET(4, MessageBoxW(window, text, L"Swordman", a[4]));
    }
    default: fail("unsupported window import", id);
    }
}
