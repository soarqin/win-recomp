static int window_event(const char *event) {
    HWND frame = g_main_hwnd;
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
        for (int i = 0; i <= 100; ++i)
            if (!SetWindowPos(map, HWND_TOP, 0, 0, w+i, h-50+i/2, SWP_NOACTIVATE)) exit(48);
        if (!SetWindowPos(map, HWND_TOP, 0, 0, 8192, 6000, SWP_NOACTIVATE) || !GetWindowRect(map, &r)
            || GetTopWindow(frame) != map || r.right - r.left != 640 || r.bottom - r.top != 480) exit(48);
    } else if (!strcmp(event, "window close")) {
        if (!PostMessageA(frame, WM_SYSCOMMAND, SC_CLOSE, 0)) exit(49);
    } else return 0;
    return 1;
}
