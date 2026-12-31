static void checkpoint(unsigned frame, HWND h, const char *file) {
    RECT rect;
    if (!h || !GetClientRect(h, &rect) || !rect.right || !rect.bottom) exit(31);
    int w = rect.right, height = rect.bottom;
    BITMAPINFO info = {0};
    info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    info.bmiHeader.biWidth = w;
    info.bmiHeader.biHeight = -height;
    info.bmiHeader.biPlanes = 1;
    info.bmiHeader.biBitCount = 32;
    void *pixels = NULL;
    HDC dc = GetDC(h);
    HDC dst = CreateCompatibleDC(dc);
    HBITMAP image = CreateDIBSection(dc, &info, DIB_RGB_COLORS, &pixels, NULL, 0);
    HGDIOBJ prev = SelectObject(dst, image);
    if (!pixels || !BitBlt(dst, 0, 0, w, height, dc, 0, 0, SRCCOPY)) exit(32);
    GdiFlush();
    unsigned size = w * height * 4u;
    BITMAPFILEHEADER header = {0};
    header.bfType = 0x4d42;
    header.bfOffBits = sizeof header + sizeof info.bmiHeader;
    header.bfSize = header.bfOffBits + size;
    FILE *f = fopen(replay_path(file), "wb");
    if (!f || fwrite(&header, sizeof header, 1, f) != 1 ||
        fwrite(&info.bmiHeader, sizeof info.bmiHeader, 1, f) != 1 ||
        fwrite(pixels, size, 1, f) != 1 || fclose(f)) exit(33);
    fprintf(stderr, "[shot] %u %s %dx%d %08x\n", frame, file, w, height, replay_hash(pixels, size));
    SelectObject(dst, prev);
    DeleteObject(image);
    DeleteDC(dst);
    ReleaseDC(h, dc);
}

static void input(void) {
    static unsigned frame;
    static unsigned release;
    static UINT button;
    static LPARAM pos;
    if (!frame) replay_init(NULL, NULL, NULL);
    ++frame;
    if (frame == release) PostMessageA(g_main_hwnd, button + 1, 0, pos);
    const char *event;
    while ((event = replay_due(frame))) {
        int x, y;
        char name[64];
        fprintf(stderr, "[event] %u %s focus=%u\n", frame, event, GetFocus() == g_main_hwnd);
        if (!strcmp(event, "end")) exit(0);
        if (sscanf(event, "shot %63[a-z0-9.]", name) == 1 && !strstr(name, "..") &&
                strlen(name) > 4 && !strcmp(name + strlen(name) - 4, ".bmp")) {
            checkpoint(frame, g_main_hwnd, name);
        } else if (sscanf(event, "movie %d", &x) == 1 && (x == 1 || x == 2)) {
            unsigned minimum;
            if (sscanf(event, "movie %*d %u", &minimum) == 1) {
                ULONGLONG deadline = GetTickCount64() + 40000;
                while (decoder && decoded < minimum) {
                    if (GetTickCount64() >= deadline) exit(38);
                    Sleep(10);
                    video_update();
                }
            }
            if (!movie || !decoder) exit(38);
            draw_movie();
            checkpoint(frame, movie, x == 1 ? "first.bmp" : "second.bmp");
        } else if (sscanf(event, "move %d %d", &x, &y) == 2) {
            RECT r;
            if (!SetWindowPos(g_main_hwnd, NULL, x, y, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
                    || !GetWindowRect(g_main_hwnd, &r) || r.left != x || r.top != y) exit(35);
        } else if (sscanf(event, "click %d %d", &x, &y) == 2 ||
                   sscanf(event, "hold %d %d", &x, &y) == 2 ||
                   sscanf(event, "drag %d %d", &x, &y) == 2 ||
                   sscanf(event, "right %d %d", &x, &y) == 2) {
            char cursor[64];
            snprintf(cursor, sizeof cursor, "RECOMP_CURSOR=%d,%d", x, y);
            _putenv(cursor);
            pos = MAKELPARAM(x, y);
            if (*event == 'd') {
                if (frame >= release) exit(37);
                PostMessageA(g_main_hwnd, WM_MOUSEMOVE, MK_LBUTTON, pos);
                continue;
            }
            button = event[0] == 'r' ? WM_RBUTTONDOWN : WM_LBUTTONDOWN;
            PostMessageA(g_main_hwnd, WM_MOUSEMOVE, 0, pos);
            PostMessageA(g_main_hwnd, button, button == WM_RBUTTONDOWN ? MK_RBUTTON : MK_LBUTTON, pos);
            release = frame + (*event == 'h' ? 100 : 20);
        } else if (sscanf(event, "key %d", &x) == 1) {
            PostMessageA(g_main_hwnd, WM_KEYDOWN, x, 1);
            PostMessageA(g_main_hwnd, WM_KEYUP, x, 0xc0000001);
        } else if (sscanf(event, "menu %d", &x) == 1) {
            UINT state = GetMenuState(GetMenu(g_main_hwnd), x, MF_BYCOMMAND);
            if (state & (MF_DISABLED | MF_GRAYED)) {
                fprintf(stderr, "[abort] unavailable menu %d state=%x\n", x, state);
                exit(36);
            }
            PostMessageA(g_main_hwnd, WM_COMMAND, x, 0);
            /* About runs a nested message pump without guest PeekMessage polls. */
            if (x == 40073) PostMessageA(g_main_hwnd, WM_APP, 0, 0);
        } else if (!strcmp(event, "close") || !strcmp(event, "cancel")) {
            cancel_close = !strcmp(event, "cancel");
            PostMessageA(g_main_hwnd, WM_CLOSE, 0, 0);
        } else exit(34);
    }
}
