static int window_event(const char *event) {
    HWND frame = g_main_hwnd;
    int x, y;
    char cls[48];
    if (sscanf(event, "window control %47s %d %d", cls, &x, &y) == 3) {
        HWND root = GetAncestor(GetFocus(), GA_ROOT);
        for (int i = 1; i < g_nhwnd; i++) {
            HWND h = g_hwnd[i];
            char name[48];
            if (!IsWindowVisible(h) || GetParent(h) != root || !GetClassNameA(h, name, sizeof name)
                || strcmp(name, cls)) continue;
            LPARAM point = MAKELPARAM(x, y);
            if (!PostMessageA(h, WM_MOUSEMOVE, 0, point) ||
                !PostMessageA(h, WM_LBUTTONDOWN, MK_LBUTTON, point) ||
                !PostMessageA(h, WM_LBUTTONUP, 0, point)) exit(35);
            return 1;
        }
        exit(35);
    }
    if (!strcmp(event, "window modal")) {
        HWND popup = GetAncestor(GetFocus(), GA_ROOT);
        if (!frame || !g_frame_disabled || GetWindow(popup, GW_OWNER) != frame) exit(47);
        SetActiveWindow(frame);
        UINT options = GetMenuItemID(GetSubMenu(GetMenu(frame), 0), 0);
        if (!options || options == (UINT)-1) exit(47);
        SendMessageA(frame, WM_COMMAND, options, 0);
        if (GetActiveWindow() != popup || !IsWindowEnabled(popup)) exit(47);
    } else if (!strcmp(event, "window panels")) {
        HWND map = get_hwnd(34);
        RECT r;
        if (!IsWindowVisible(map) || GetParent(map) != frame || g_frame_disabled ||
            !SetWindowPos(frame, NULL, 650, 550, 0, 0, SWP_NOSIZE | SWP_NOZORDER) ||
            !GetWindowRect(map, &r)) exit(48);
        int w = r.right - r.left, h = r.bottom - r.top;
        int hits[][3] = {
            {70, 12, HTCAPTION}, {70, 60, HTCLIENT}, {2, 50, HTLEFT}, {w-3, 50, HTRIGHT},
            {70, 2, HTTOP}, {70, h-3, HTBOTTOM}, {2, 2, HTTOPLEFT}, {w-3, 2, HTTOPRIGHT},
            {2, h-3, HTBOTTOMLEFT}, {w-1, h-1, HTBOTTOMRIGHT}
        };
        for (unsigned i = 0; i < sizeof hits / sizeof hits[0]; ++i) {
            LPARAM p = MAKELPARAM(r.left + hits[i][0], r.top + hits[i][1]);
            LRESULT hit = SendMessageA(map, WM_NCHITTEST, 0, p);
            if (hit != hits[i][2]) {
                fprintf(stderr, "Hit %u returned %d, expected %d\n", i, (int)hit, hits[i][2]);
                exit(48);
            }
        }
        HWND side = get_hwnd(32);
        if (!BringWindowToTop(side) || GetTopWindow(frame) != side) exit(48);
#ifdef RECOMP_PORTABLE_DESKTOP
        POINT at = {r.left + 70, r.top + 12};
        ScreenToClient(frame, &at);
        at.y += GetSystemMetrics(SM_CYMENU);
        desktop_pointer(WM_LBUTTONDOWN, at.x, at.y);
        desktop_pointer(WM_MOUSEMOVE, at.x + 24, at.y);
        desktop_pointer(WM_LBUTTONUP, at.x + 24, at.y);
        RECT moved, edge;
        if (!GetWindowRect(map, &moved) || moved.left != r.left + 24 || moved.right != r.right + 24 ||
            moved.top != r.top || moved.bottom != r.bottom) exit(48);
        POINT overlap = {moved.right - 3, moved.top + 60};
        if (WindowFromPoint(overlap) != map || !BringWindowToTop(side) || WindowFromPoint(overlap) != side ||
            !BringWindowToTop(map) || WindowFromPoint(overlap) != map) exit(48);
        ScreenToClient(frame, &overlap);
        overlap.y += GetSystemMetrics(SM_CYMENU);
        desktop_pointer(WM_LBUTTONDOWN, overlap.x, overlap.y);
        desktop_pointer(WM_MOUSEMOVE, overlap.x + 10, overlap.y);
        desktop_pointer(WM_LBUTTONUP, overlap.x + 10, overlap.y);
        if (!GetWindowRect(map, &edge) || edge.left != moved.left || edge.right != moved.right + 10 ||
            edge.top != moved.top || edge.bottom != moved.bottom) exit(48);
        fprintf(stderr, "[window] pointer drag, overlap and resize passed\n");
#endif
        for (int i = 0; i <= 100; ++i)
            if (!SetWindowPos(map, HWND_TOP, 0, 0, w+i, h-50+i/2, SWP_NOACTIVATE)) exit(48);
        if (!SetWindowPos(map, HWND_TOP, 0, 0, 8192, 6000, SWP_NOACTIVATE) || !GetWindowRect(map, &r)
            || GetTopWindow(frame) != map || r.right - r.left != 640 || r.bottom - r.top != 480) exit(48);
    } else if (!strcmp(event, "window close")) {
        if (!PostMessageA(frame, WM_SYSCOMMAND, SC_CLOSE, 0)) exit(49);
    } else return 0;
    return 1;
}
