#include "host.h"
#include "replay.h"

static unsigned step;
static HWND frame;
static HWND control;
static BOOL CALLBACK find(HWND w, LPARAM id) {
    if (GetDlgCtrlID(w) == id && IsWindowVisible(w) && IsWindowEnabled(w)) {
        control = w;
        return FALSE;
    }
    return TRUE;
}

static HWND child(HWND w, int id) {
    control = NULL;
    EnumChildWindows(w, find, id);
    return control;
}

static void pick(HWND w, int id, int index) {
    HWND box = child(w, id);
    RECT r;
    if (!box || index < 0 || index >= SendMessageA(box, LB_GETCOUNT, 0, 0) ||
        SendMessageA(box, LB_GETITEMRECT, index, (LPARAM)&r) == LB_ERR) ExitProcess(11);
    POINT pt = {r.left + 5, (r.top + r.bottom) / 2};
    if (!PtInRect(&r, pt)) ExitProcess(11);
    LPARAM point = MAKELPARAM(pt.x, pt.y);
    PostMessageA(box, WM_LBUTTONDOWN, MK_LBUTTON, point);
    PostMessageA(box, WM_LBUTTONUP, 0, point);
}

static void shot(HWND w) {
    RECT rect;
    GetWindowRect(w, &rect);
    int width = rect.right - rect.left, height = rect.bottom - rect.top;
    if (width < 10 || height < 10 || width > 5000 || height > 4000) ExitProcess(10);
    HDC dc = CreateCompatibleDC(NULL);
    BITMAPINFO bmi = { .bmiHeader = { sizeof(BITMAPINFOHEADER), width, -height, 1, 32, BI_RGB } };
    void *bits;
    HBITMAP bmp = CreateDIBSection(dc, &bmi, DIB_RGB_COLORS, &bits, NULL, 0);
    if (!bmp) ExitProcess(10);
    HGDIOBJ prev = SelectObject(dc, bmp);
    PrintWindow(w, dc, 0);
    GdiFlush();
    DWORD size = width * height * 4, off = sizeof(BITMAPFILEHEADER) + sizeof(BITMAPINFOHEADER);
    BITMAPFILEHEADER file = {0x4d42, off + size, 0, 0, off};
    char name[32];
    snprintf(name, sizeof name, "frame-%u.bmp", step);
    FILE *f = fopen(name, "wb");
    if (!f || !fwrite(&file, sizeof file, 1, f) || !fwrite(&bmi.bmiHeader, sizeof bmi.bmiHeader, 1, f) ||
        !fwrite(bits, size, 1, f) || fclose(f)) ExitProcess(10);
    fprintf(stderr, "[frame] %s %dx%d %08X\n", name, width, height, replay_hash(bits, size));
    SelectObject(dc, prev);
    DeleteObject(bmp);
    DeleteDC(dc);
}

static void menus(HMENU m) {
    for (int i = 0; i < GetMenuItemCount(m); i++) {
        char s[128];
        GetMenuStringA(m, i, s, sizeof s, MF_BYPOSITION);
        HMENU sub = GetSubMenu(m, i);
        if (sub) menus(sub);
        else if (*s) fprintf(stderr, "[menu] %u %s\n", GetMenuItemID(m, i), s);
    }
}

static BOOL CALLBACK list(HWND w, LPARAM top) {
    if (!IsWindowVisible(w)) return TRUE;
    RECT r;
    char s[192], cls[64];
    GetClassNameA(w, cls, sizeof cls);
    GetWindowTextA(w, s, sizeof s);
    GetWindowRect(w, &r);
    fprintf(stderr, "[%s] %s %d %ld,%ld %ldx%ld %d %s\n", top ? "top" : "control", cls,
        GetDlgCtrlID(w), r.left, r.top, r.right-r.left, r.bottom-r.top, IsWindowEnabled(w), s);
    if (top) {
        if (GetMenu(w)) { frame = w; menus(GetMenu(w)); }
        EnumChildWindows(w, list, 0);
    }
    return TRUE;
}

static VOID CALLBACK progress(HWND hwnd, UINT message, UINT_PTR timer, DWORD time) {
    const char *line;
    static int waiting;
    static int advance;
    if (advance && !IsWindowEnabled(frame)) {
        HWND w = GetFocus() ? GetFocus() : GetActiveWindow();
        PostMessageA(w, WM_KEYDOWN, VK_RETURN, 1);
        PostMessageA(w, WM_KEYUP, VK_RETURN, 0xc0000001);
        return;
    }
    advance = 0;
    if (waiting && !child(GetActiveWindow(), waiting)) return;
    waiting = 0;
    ++step;
    while ((line = replay_due(step))) {
        HWND w = GetActiveWindow();
        int id, x, y;
        fprintf(stderr, "[event] %u %s active=%p\n", step, line, w);
        if (!strcmp(line, "list")) EnumThreadWindows(GetCurrentThreadId(), list, 1);
        else if (!strcmp(line, "shot")) shot(w);
        else if (!strcmp(line, "frame")) shot(frame);
        else if (sscanf(line, "pick %d %d", &id, &x) == 2) pick(w, id, x);
        else if (!strcmp(line, "restore") && frame && IsWindowEnabled(frame)) {
            if (!MoveFileA("incoming.le3", "saves\\lde3s.le3")) ExitProcess(11);
            HMENU menu = GetSubMenu(GetMenu(frame), 0);
            SendMessageA(frame, WM_INITMENUPOPUP, (WPARAM)menu, 0);
            UINT state = GetMenuState(menu, 57601, MF_BYCOMMAND);
            fprintf(stderr, "[load-menu] %u\n", state);
            if (state == (UINT)-1 || (state & (MF_DISABLED | MF_GRAYED))) ExitProcess(11);
            PostMessageA(frame, WM_COMMAND, 57601, 0);
        }
        else if (!strcmp(line, "advance") && frame) { advance = 1; return; }
        else if (sscanf(line, "view %d %d", &x, &y) == 2) {
            HWND view = child(frame, 65280);
            RECT r;
            POINT at = {x, y};
            if (!view || !GetClientRect(view, &r) || !PtInRect(&r, at)) ExitProcess(11);
            LPARAM p = MAKELPARAM(x, y);
            PostMessageA(view, WM_MOUSEMOVE, 0, p);
            PostMessageA(view, WM_LBUTTONDOWN, MK_LBUTTON, p);
            PostMessageA(view, WM_LBUTTONUP, 0, p);
        }
        else if (!strcmp(line, "end")) ExitProcess(0);
        else if (!strcmp(line, "close")) PostMessageA(w, WM_CLOSE, 0, 0);
        else if (!strcmp(line, "right")) {
            PostMessageA(w, WM_RBUTTONDOWN, MK_RBUTTON, MAKELPARAM(200, 200));
            PostMessageA(w, WM_RBUTTONUP, 0, MAKELPARAM(200, 200));
        }
        else if (sscanf(line, "menu %d", &id) == 1 && frame && IsWindowEnabled(frame))
            PostMessageA(frame, WM_COMMAND, id, 0);
        else if (sscanf(line, "wait %d", &id) == 1) { waiting = id; return; }
        else if (sscanf(line, "button %d", &id) == 1 && child(w, id))
            PostMessageA(control, BM_CLICK, 0, 0);
        else if (sscanf(line, "key %d", &id) == 1 && GetFocus()) {
            PostMessageA(GetFocus(), WM_KEYDOWN, id, 1);
            PostMessageA(GetFocus(), WM_KEYUP, id, 0xc0000001);
        } else ExitProcess(7);
    }
}

static int WINAPI local_MessageBoxA(HWND w, LPCSTR msg, LPCSTR title, UINT flags) {
    fprintf(stderr, "[MessageBox] %s %s %u\n", title, msg, flags);
    ExitProcess(8);
}

static void WINAPI local_PostQuitMessage(int code) {
    fprintf(stderr, "[quit] %d\n", code);
    PostQuitMessage(code);
}

static void WINAPI local_ExitProcess(UINT code) {
    fprintf(stderr, "[exit] %u live=%d\n", code, IsWindow(frame));
    ExitProcess(code);
}

static LONG WINAPI crash(EXCEPTION_POINTERS *ex) {
    fprintf(stderr, "[CRASH] %08lX in %08X at %p, access %08X\n",
            ex->ExceptionRecord->ExceptionCode, g_cur_func, ex->ExceptionRecord->ExceptionAddress,
            ex->ExceptionRecord->ExceptionInformation[1]);
    native32_dump_icalls(8);
    return EXCEPTION_EXECUTE_HANDLER;
}

void replay_setup(void) {
    setvbuf(stderr, NULL, _IONBF, 0);
    SetUnhandledExceptionFilter(crash);
    if (!replay_init(NULL, "input.txt", NULL) || !SetTimer(NULL, 0, 30, progress)) ExitProcess(6);
    REDIRECT(MessageBoxA);
    REDIRECT(PostQuitMessage);
    REDIRECT(ExitProcess);
}
