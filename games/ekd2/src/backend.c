#include <windows.h>
static ATOM register_class(const WNDCLASSA *);
static BOOL append_menu(HMENU, UINT, UINT_PTR, LPCSTR);
#define RegisterClassA register_class
#define AppendMenuA append_menu
#define USER_PEEKMESSAGE host_peek
#define USER_CREATEWINDOW host_create
#include "win32_backend.c"
#undef RegisterClassA
#undef AppendMenuA
#undef USER_CREATEWINDOW
#undef USER_PEEKMESSAGE
#include "replay.h"

static BOOL append_menu(HMENU menu, UINT flags, UINT_PTR id, LPCSTR text) {
    WCHAR label[256];
    if (!text) return AppendMenuW(menu, flags, id, NULL);
    if (!MultiByteToWideChar(950, 0, text, -1, label, 256)) return FALSE;
    return AppendMenuW(menu, flags, id, label);
}

static LRESULT CALLBACK window(HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    if (msg == WM_APP && h == g_main_hwnd && getenv("WINPORT_TEST")) {
        HWND dialog = g_dlg_depth == 1 ? g_dlg_hwnd[0] : NULL;
        uint16_t ps = 0, po = 0;
        if (dialog) hwnd_proc(dialog, &ps, &po);
        if (ps != 7 || po != 0x1412) exit(44);
        HWND ok = GetDlgItem(dialog, IDOK);
        if (!ok) exit(44);
        SendMessageA(ok, BM_CLICK, 0, 0);
        return 0;
    }
    if (msg == WM_CLOSE && h == g_main_hwnd) {
        uint16_t ps, po;
        hwnd_proc(h, &ps, &po);
        return call_guest_wndproc(ps, po, put_hwnd(h), WM_CLOSE, 0, 0);
    }
    if (msg == WM_DESTROY && h == g_main_hwnd && getenv("WINPORT_TEST"))
        fprintf(stderr, "[window] destroy\n");
    switch (msg) {
    case WM_DESTROY: case WM_PAINT: case WM_ERASEBKGND: case WM_COMMAND:
    case WM_CLOSE: case WM_ACTIVATE: case WM_SETFOCUS: case WM_KILLFOCUS:
    case WM_SIZE: case WM_MOVE: case WM_SYSCOMMAND: case WM_SETCURSOR:
    case WM_TIMER: case MM_MCINOTIFY: case WM_QUERYNEWPALETTE: case WM_PALETTECHANGED:
        break;
    default:
        if (!(msg >= WM_KEYFIRST && msg <= WM_KEYLAST) && !(msg >= WM_MOUSEFIRST && msg <= WM_MOUSELAST))
            return DefWindowProcA(h, msg, wp, lp);
    }
    LRESULT result = host_wndproc(h, msg, wp, lp);
    if (msg == WM_COMMAND && LOWORD(wp) == 40073 && h == g_main_hwnd && IsWindow(h)) {
        SetActiveWindow(h);
        SetFocus(h);
    }
    return result;
}

static int cancel_close;

void USER_MESSAGEBOX(CPU *cpu) {
    char body[512] = "", title[128] = "";
    WCHAR wbody[512], wtitle[128];
    UINT flags = b_a16(cpu, 0);
    if (b_a16(cpu, 8)) b_asciiz(cpu, b_a16(cpu, 8), b_a16(cpu, 6), body, sizeof body);
    if (b_a16(cpu, 4)) b_asciiz(cpu, b_a16(cpu, 4), b_a16(cpu, 2), title, sizeof title);
    if (getenv("WINPORT_TEST")) {
        if (flags == 0x2041 && b_a32(cpu, 2) == 0x00071894) {
            cpu->ax = cancel_close ? IDCANCEL : IDOK;
            fprintf(stderr, "[exit] reply %u\n", cpu->ax);
            cancel_close = 0;
        } else if ((flags & 15) == MB_YESNO && !strcmp(body, "\xb2\x7b\xa6\x62\xc0\x78\xa6\x73\xb6\xdc\xa1\x48")) {
            cpu->ax = IDYES;
            fprintf(stderr, "[dialog] save before battle\n");
        } else if (flags == 0x2024 && !strcmp(body, "\xa5\x69\xa5\x48\xb6\xdc\xa1\x48")) {
            cpu->ax = IDYES;
            fprintf(stderr, "[dialog] confirm selection\n");
        } else {
            fprintf(stderr, "[MessageBox] %04x %s | %s\n", flags, title, body);
            exit(39);
        }
    } else {
        MultiByteToWideChar(950, 0, body, -1, wbody, 512);
        MultiByteToWideChar(950, 0, title, -1, wtitle, 128);
        cpu->ax = MessageBoxW(get_hwnd(b_a16(cpu, 10)), wbody, wtitle, flags);
    }
    b_ret(cpu, 12);
}

static ATOM register_class(const WNDCLASSA *wc) {
    WNDCLASSA local = *wc;
    if (local.lpfnWndProc == host_wndproc) local.lpfnWndProc = window;
    return RegisterClassA(&local);
}

void USER_CREATEWINDOW(CPU *cpu) {
    /* Win16 implicitly frames an overlapped window. The host uses that
       caption to identify the main window before sending WM_CREATE. */
    if (!g_main_hwnd && !(b_a32(cpu, 18) & (WS_POPUP | WS_CHILD)))
        mem_write32(cpu, cpu->ss, cpu->sp + 22, b_a32(cpu, 18) | WS_CAPTION);
    host_create(cpu);
    HWND h = get_hwnd(cpu->ax);
    if (h && h == g_main_hwnd) {
        RECT r = {0, 0, 640, 440};
        g_vmax_hwnd = h;
        SetWindowTextW(h, L"\x4e09\x570b\x5fd7\x5b54\x660e\x50b3");
        AdjustWindowRectEx(&r, GetWindowLongA(h, GWL_STYLE), FALSE, GetWindowLongA(h, GWL_EXSTYLE));
        SetWindowPos(h, NULL, 80, 80, r.right - r.left, r.bottom - r.top, SWP_NOACTIVATE | SWP_NOZORDER);
    }
}

static uint32_t callback;

void USER_GETWINDOWTASK(CPU *cpu) {
    cpu->ax = get_hwnd(b_a16(cpu, 0)) ? 0xff : 0;
    b_ret(cpu, 2);
}

void USER_SETWINDOWSHOOKEX(CPU *cpu) {
    if (b_a16(cpu, 8) == WH_GETMESSAGE && b_a16(cpu, 0) == 0xff && !callback)
        callback = b_a32(cpu, 4);
    else {
        fprintf(stderr, "[abort] unexpected message hook\n");
        exit(7);
    }
    cpu->ax = callback != 0;
    cpu->dx = 0;
    b_ret(cpu, 10);
}

void USER_UNHOOKWINDOWSHOOKEX(CPU *cpu) {
    cpu->ax = callback && b_a32(cpu, 0) == 1;
    if (cpu->ax) callback = 0;
    b_ret(cpu, 4);
}

void USER_CALLNEXTHOOKEX(CPU *cpu) {
    /* This task has a single guest hook, and no native hooks see Win16 MSGs. */
    cpu->ax = cpu->dx = 0;
    b_ret(cpu, 12);
}

void USER_GETMENUSTATE(CPU *cpu) {
    cpu->ax = GetMenuState(get_hmenu(b_a16(cpu, 4)), b_a16(cpu, 2), b_a16(cpu, 0));
    b_ret(cpu, 6);
}

void USER_DESTROYCURSOR(CPU *cpu) {
    unsigned id = b_a16(cpu, 0);
    cpu->ax = id && id < MAXCUR && g_cur[id] && DestroyCursor(g_cur[id]);
    if (cpu->ax) g_cur[id] = NULL;
    b_ret(cpu, 2);
}

void KERNEL_DOS3CALL(CPU *cpu) {
    dos_int21(cpu);
    b_ret(cpu, 0);
}

void KERNEL_GETDRIVETYPE(CPU *cpu) {
    cpu->ax = b_a16(cpu, 0) == 2 ? DRIVE_FIXED : DRIVE_NO_ROOT_DIR;
    b_ret(cpu, 2);
}

void TOOLHELP_TERMINATEAPP(CPU *cpu) {
    if (!b_a16(cpu, 2) || b_a16(cpu, 2) == 0xff) {
        if (g_main_hwnd && !IsWindow(g_main_hwnd)) {
            fprintf(stderr, "[exit] task terminated after DestroyWindow\n");
            exit(0);
        }
        fprintf(stderr, "[abort] TerminateApp\n");
        exit(1);
    }
    cpu->ax = 0;
    b_ret(cpu, 4);
}

#include "video.h"
#include "input.h"

void USER_PEEKMESSAGE(CPU *cpu) {
    uint16_t args[] = { HC_ACTION, b_a16(cpu, 0), b_a16(cpu, 10), b_a16(cpu, 8) };
    if (movie) video_update();
    if (getenv("WINPORT_TEST")) input();
    host_peek(cpu);
    if (cpu->ax && callback)
        recomp_call_guest(HIWORD(callback), LOWORD(callback), args, 4);
}
