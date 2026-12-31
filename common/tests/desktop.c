#include "../desktop/desktop.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <windows.h>

static int messages;

static LRESULT CALLBACK panel(HWND h, UINT m, WPARAM wp, LPARAM lp) {
    if (m == WM_LBUTTONDOWN) {
        ++messages;
        SetCapture(h);
    } else if (m == WM_LBUTTONUP) {
        ++messages;
        ReleaseCapture();
    }
    return DefWindowProcA(h, m, wp, lp);
}

int main(void) {
    setenv("WINPORT_TEST", "1", 1);
    desktop_configure("Fixture", 640, 480, "CP936");
    WNDCLASSA cls = {.lpszClassName = "Fixture", .lpfnWndProc = panel};
    assert(RegisterClassA(&cls));
    HWND frame = CreateWindowExA(0, "Fixture", "", WS_CAPTION, 0, 0, 640, 480, NULL, NULL, NULL, NULL);
    ShowWindow(frame, SW_SHOW);
    DWORD style = WS_CHILD | WS_VISIBLE;
    HWND a = CreateWindowExA(0, "Fixture", "", style, 14, 12, 100, 100, frame, NULL, NULL, NULL);
    HWND b = CreateWindowExA(0, "Fixture", "", style, 52, 52, 100, 100, frame, NULL, NULL, NULL);
    POINT overlap = {65, 60};
    assert(BringWindowToTop(b) && WindowFromPoint(overlap) == b);
    assert(BringWindowToTop(a) && WindowFromPoint(overlap) == a);
    MSG m;
    int bar = GetSystemMetrics(SM_CYMENU);
    desktop_pointer(WM_LBUTTONDOWN, overlap.x, overlap.y + bar);
    assert(PeekMessageA(&m, NULL, WM_LBUTTONDOWN, WM_LBUTTONDOWN, PM_REMOVE) && m.hwnd == a);
    DispatchMessageA(&m);
    desktop_pointer(WM_LBUTTONUP, 130, 130 + bar);
    assert(PeekMessageA(&m, NULL, WM_LBUTTONUP, WM_LBUTTONUP, PM_REMOVE) && m.hwnd == a);
    DispatchMessageA(&m);
    assert(messages == 2);
    assert(PostMessageA(a, WM_USER, 0, 0));
    assert(DestroyWindow(a));
    assert(!PeekMessageA(&m, NULL, WM_USER, WM_USER, PM_REMOVE));
    assert(WindowFromPoint(overlap) == b);
    assert(DestroyWindow(frame) && !IsWindow(b));
    puts("Desktop stacking, capture, stale messages and destruction passed.");
    return 0;
}
