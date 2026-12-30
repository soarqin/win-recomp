/* Count the polls in the game's dialog loop, including empty queues.
 * Wall time is a watchdog, never an input coordinate. */
/* Keep private file selection and Borland initialization in the port. */
#define COMMDLG_GETOPENFILENAME host_open_dialog
#define COMMDLG_GETSAVEFILENAME host_save_dialog
#define COMMDLG_COMMDLGEXTENDEDERROR host_dialog_error
#define WIN87EM___FPMATH host_math
#define USER_SHOWWINDOW host_show
#define USER_CREATEWINDOW host_create_window
#define USER_SENDMESSAGE host_send
#define USER_PEEKMESSAGE host_peek
#define USER_SETFOCUS host_setfocus
#include <windows.h>
static ATOM register_class(const WNDCLASSA *);
static HFONT civ_font(const LOGFONTA *);
#define CreateFontIndirectA civ_font
#define RegisterClassA register_class
#ifdef CIV2_VERIFY
#include "../tests/timers.h"
#define SetTimer replay_timer
#define KillTimer replay_cancel
#endif
#include "win32_backend.c"
#ifdef CIV2_VERIFY
#undef SetTimer
#undef KillTimer
#endif
#undef COMMDLG_GETOPENFILENAME
#undef COMMDLG_GETSAVEFILENAME
#undef COMMDLG_COMMDLGEXTENDEDERROR
#undef WIN87EM___FPMATH
#undef USER_SHOWWINDOW
#undef USER_CREATEWINDOW
#undef USER_SENDMESSAGE
#undef RegisterClassA
static uint16_t drive_list;
#undef USER_PEEKMESSAGE
#undef USER_SETFOCUS
#undef CreateFontIndirectA
#include "replay.h"
#ifdef CIV2_VERIFY
#include "../tests/entries.h"
#endif

void USER_SHOWWINDOW(CPU *cpu) {
    if (getenv("WINPORT_TEST") && getenv("WINPORT_REFERENCE") && b_a16(cpu, 0) == SW_MAXIMIZE) {
        HWND h = get_hwnd(b_a16(cpu, 2));
        cpu->ax = h ? ShowWindow(h, SW_MAXIMIZE) : 0;
        b_ret(cpu, 4);
        return;
    }
    host_show(cpu);
}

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

void USER_PEEKMESSAGE(CPU *cpu) {
    static int active = -1, recording;
    static uint32_t frame;
    if (active < 0) {
        active = replay_init(NULL, NULL, NULL);
        recording = getenv("RECOMP_RECORD") != NULL;
    }
    ++frame;
    extern void civ_wave_poll(CPU *);
    civ_wave_poll(cpu);
    /* A native timer message contains a 64-bit TIMERPROC. Consume it
     * before the Win16 MSG serializer truncates the callback pointer. */
    MSG timer;
    if (PeekMessageA(&timer, (HWND)-1, WM_TIMER, WM_TIMER, PM_REMOVE))
        DispatchMessageA(&timer);
    if (active) {
#ifdef CIV2_VERIFY
        replay_timers(frame);
#endif
        const char *event;
        while ((event = replay_due(frame))) {
            unsigned id, vk;
            int x, y;
            char file[128];
            fprintf(stderr, "[event] %u %s focus=%u\n", frame, event, GetFocus() ? put_hwnd(GetFocus()) : 0);
            if (!strcmp(event, "end")) {
                fprintf(stderr, "[resources] hwnd=%d gdi=%lu user=%lu\n", g_nhwnd,
                        GetGuiResources(GetCurrentProcess(), GR_GDIOBJECTS),
                        GetGuiResources(GetCurrentProcess(), GR_USEROBJECTS));
                exit(0);
            }
#ifdef CIV2_VERIFY
            if (getenv("WINPORT_TEST") && sscanf(event, "menu %d %d", &x, &y) == 2) {
                HWND root = GetAncestor(GetFocus(), GA_ROOT);
                HMENU group = GetSubMenu(GetMenu(root), x);
                UINT id = GetMenuItemID(group, y);
                UINT state = GetMenuState(group, y, MF_BYPOSITION);
                fprintf(stderr, "[menu] select %d:%d id=%u state=%x\n",x,y,id,state);
                if (!group || !id || id == (UINT)-1 || (state & (MF_GRAYED | MF_DISABLED | MF_SEPARATOR)) ||
                    !PostMessageA(root, WM_COMMAND, id, 0)) exit(39);
                continue;
            }
            if (getenv("WINPORT_TEST") && getenv("WINPORT_SPECIAL") && civ2_special(cpu, event))
                continue;
#endif
            extern char replay_open[128], replay_save[128];
            if (getenv("WINPORT_TEST") && (sscanf(event, "ctrl %u", &vk) == 1 ||
                                             sscanf(event, "shift %u", &vk) == 1)) {
                BYTE state[256];
                if (!GetKeyboardState(state)) exit(38);
                int shift = *event == 's';
                state[shift ? VK_SHIFT : VK_CONTROL] = state[shift ? VK_LSHIFT : VK_LCONTROL] = vk ? 0x80 : 0;
                if (!SetKeyboardState(state)) exit(38);
                continue;
            }
            if (getenv("WINPORT_TEST") && sscanf(event, "save %127s", replay_save) == 1) {
                continue;
            }
            if (getenv("WINPORT_TEST") && sscanf(event, "open %127s", replay_open) == 1) {
                continue;
            } else if (sscanf(event, "shot %u %127s", &id, file) == 2) {
                checkpoint(frame, id ? get_hwnd(id) : GetAncestor(GetFocus(), GA_ROOT), file);
            } else if (sscanf(event, "map %127s", file) == 1) {
                HWND map = NULL;
                RECT r;
                for (int i = 1; i < g_nhwnd; i++) {
                    if (IsWindowVisible(g_hwnd[i]) && GetClientRect(g_hwnd[i], &r) &&
                        r.right == 460 && r.bottom == 478) map = g_hwnd[i];
                }
                checkpoint(frame, map, file);
            } else if (sscanf(event, "key %u %u", &id, &vk) == 2) {
                HWND h = id ? get_hwnd(id) : GetFocus();
                LPARAM scan = (LPARAM)MapVirtualKeyA(vk, MAPVK_VK_TO_VSC) << 16;
                if (!IsWindow(h) || !PostMessageA(h, WM_KEYDOWN, vk, scan | 1) ||
                    !PostMessageA(h, WM_KEYUP, vk, scan | 0xC0000001)) exit(34);
            } else if (sscanf(event, "click %u %d %d", &id, &x, &y) == 3) {
                HWND h = get_hwnd(id);
                LPARAM point = MAKELPARAM(x, y);
                if (!IsWindow(h) || !PostMessageA(h, WM_MOUSEMOVE, 0, point) ||
                    !PostMessageA(h, WM_LBUTTONDOWN, MK_LBUTTON, point) ||
                    !PostMessageA(h, WM_LBUTTONUP, 0, point)) exit(35);
            } else exit(36);
        }
    }
    uint16_t offset = b_a16(cpu, 8), segment = b_a16(cpu, 10);
    int removed = b_a16(cpu, 0);
    host_peek(cpu);
    if (recording && removed && cpu->ax) {
        unsigned msg = mem_read16(cpu, segment, offset + 2);
        unsigned id = mem_read16(cpu, segment, offset);
        if (msg == WM_KEYDOWN)
            replay_log(frame, "key %u %u", id, (unsigned)mem_read16(cpu, segment, offset + 4));
        if (msg == WM_LBUTTONDOWN)
            replay_log(frame, "click %u %d %d", id, (int16_t)mem_read16(cpu, segment, offset + 6),
                       (int16_t)mem_read16(cpu, segment, offset + 8));
    }
}

/* The host menu renderer passes native pointers with the private UAH
 * messages. They cannot make a round trip through a Win16 LPARAM. */
static LRESULT CALLBACK civ_window(HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    if (msg >= 0x0090 && msg <= 0x0095) return DefWindowProcA(h, msg, wp, lp);
    LRESULT result = host_wndproc(h, msg, wp, lp);
    if (msg == WM_NCDESTROY) {
#ifdef CIV2_VERIFY
        for (int i = 0; i < 16; ++i) if (timers[i].hwnd == h) timers[i].hwnd = NULL;
#endif
        for (int i = 1; i < g_nhwnd; ++i) if (g_hwnd[i] == h) {
            if (drive_list == i) drive_list = 0;
            g_hwnd[i] = NULL;
            g_hwnd_proc_seg[i] = g_hwnd_proc_off[i] = 0;
            memset(g_wextra[i], 0, sizeof g_wextra[i]);
        }
        /* Dialogs are allocated in batches. Reclaim only a fully dead tail
         * so that every surviving guest handle remains stable. */
        if (g_nhwnd >= MAXH * 3 / 4)
            while (g_nhwnd > 1 && !g_hwnd[g_nhwnd - 1]) --g_nhwnd;
    }
    return result;
}

/* A Win16 edit subclass asks its original EDIT procedure to own the
 * text and selection. Keep native pointers inside the real edit control
 * and return navigation keys to the application's dialog procedure. */
static WNDPROC edit_box, combo_box, list_box;

static LRESULT CALLBACK choice_window(HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    char name[48] = "";
    GetClassNameA(h, name, sizeof name);
    int combo = !_stricmp(name, "MSComboBoxClass");
    if ((msg == WM_KEYDOWN || msg == WM_KEYUP || msg == WM_CHAR) &&
        (wp == VK_ESCAPE || wp == VK_RETURN || wp == VK_TAB) &&
        !(combo && SendMessageA(h, CB_GETDROPPEDSTATE, 0, 0)))
        return host_wndproc(h, msg, wp, lp);
    return CallWindowProcA(combo ? combo_box : list_box, h, msg, wp, lp);
}

/* Win16 uses WM_USER offsets for these controls. Only marshal strings
 * for messages that take an input string. No raw far pointer reaches GDI. */
static int choice_message(CPU *cpu, HWND box, UINT msg, uint16_t item) {
    char name[48] = "", text[512] = "";
    GetClassNameA(box, name, sizeof name);
    int combo = !_stricmp(name, "MSComboBoxClass");
    if (!combo && _stricmp(name, "MSListBoxClass")) return 0;
    UINT op;
    WPARAM wp = item;
    LPARAM lp = 0;
    if (msg == WM_SETFONT) {
        op = WM_SETFONT;
        wp = (WPARAM)get_hgdi(item);
        lp = b_a16(cpu, 0) != 0;
    } else if (combo) {
        switch (msg) {
        case 0x403: op = CB_ADDSTRING; break;
        case 0x404: op = CB_DELETESTRING; break;
        case 0x406: op = CB_GETCOUNT; break;
        case 0x407: op = CB_GETCURSEL; break;
        case 0x40a: op = CB_INSERTSTRING; break;
        case 0x40b: op = CB_RESETCONTENT; break;
        case 0x40e: op = CB_SETCURSEL; break;
        case 0x40f: op = CB_SHOWDROPDOWN; break;
        default: return 0;
        }
    } else {
        switch (msg) {
        case 0x401: op = LB_ADDSTRING; break;
        case 0x402: op = LB_INSERTSTRING; break;
        case 0x403: op = LB_DELETESTRING; break;
        case 0x405: op = LB_RESETCONTENT; break;
        case 0x407: op = LB_SETCURSEL; break;
        case 0x409: op = LB_GETCURSEL; break;
        case 0x40c: op = LB_GETCOUNT; break;
        default: return 0;
        }
    }
    if (op == CB_ADDSTRING || op == CB_INSERTSTRING || op == LB_ADDSTRING || op == LB_INSERTSTRING) {
        b_asciiz(cpu, b_a16(cpu, 2), b_a16(cpu, 0), text, sizeof text);
        lp = (LPARAM)text;
    }
    if (op == CB_SETCURSEL || op == LB_SETCURSEL || op == CB_INSERTSTRING || op == LB_INSERTSTRING)
        wp = (int16_t)item;
    b_ret(cpu, 10);
    LRESULT value = SendMessageA(box, op, wp, lp);
    cpu->ax = (uint16_t)value;
    cpu->dx = (uint16_t)((uint32_t)value >> 16);
    return 1;
}

static LRESULT CALLBACK edit_window(HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    if ((msg == WM_KEYDOWN || msg == WM_KEYUP || msg == WM_CHAR) &&
        (wp == VK_RETURN || wp == VK_ESCAPE || wp == VK_TAB)) {
        return host_wndproc(h, msg, wp, lp);
    }
    LRESULT result = CallWindowProcA(edit_box, h, msg, wp, lp);
    if (msg == WM_SETFOCUS && !(GetKeyState(VK_LBUTTON) & 0x8000))
        SendMessageA(h, EM_SETSEL, 0, -1);
    return result;
}

static ATOM register_class(const WNDCLASSA *cls) {
    WNDCLASSA copy = *cls;
    if (!IS_INTRESOURCE(cls->lpszClassName) &&
        (!_stricmp(cls->lpszClassName, "MSComboBoxClass") || !_stricmp(cls->lpszClassName, "MSListBoxClass"))) {
        int combo = !_stricmp(cls->lpszClassName, "MSComboBoxClass");
        if (!GetClassInfoA(NULL, combo ? "COMBOBOX" : "LISTBOX", &copy)) return 0;
        if (combo) combo_box = copy.lpfnWndProc;
        else list_box = copy.lpfnWndProc;
        copy.lpfnWndProc = choice_window;
        copy.hInstance = cls->hInstance;
        copy.lpszClassName = cls->lpszClassName;
        return RegisterClassA(&copy);
    }
    if (!IS_INTRESOURCE(cls->lpszClassName) && !_stricmp(cls->lpszClassName, "MSEditBoxClass")) {
        if (!GetClassInfoA(NULL, "EDIT", &copy)) return 0;
        edit_box = copy.lpfnWndProc;
        copy.lpfnWndProc = edit_window;
        copy.hInstance = cls->hInstance;
        copy.lpszClassName = cls->lpszClassName;
        return RegisterClassA(&copy);
    }
    if (copy.lpfnWndProc == host_wndproc) copy.lpfnWndProc = civ_window;
    return RegisterClassA(&copy);
}

void USER_SETFOCUS(CPU *cpu) {
    HWND h = get_hwnd(b_a16(cpu, 0));
    cpu->ax = hwnd_guest(SetFocus(h));
    b_ret(cpu, 2);
}

static HFONT civ_font(const LOGFONTA *font) {
    LOGFONTA lf = *font;
    lf.lfQuality = NONANTIALIASED_QUALITY;
    return CreateFontIndirectA(&lf);
}

/* Civ2 creates a temporary list box to enumerate drives. Only translate
 * the Win16 LB_* values on that control. Its lParam is a guest pointer. */
extern int civ_drive_type(unsigned);
static char drives[26];
static int drive_count;

void USER_CREATEWINDOW(CPU *cpu) {
    char cls[64] = "";
    if (b_a16(cpu, 28)) b_asciiz(cpu, b_a16(cpu, 28), b_a16(cpu, 26), cls, sizeof cls);
    int list = !_stricmp(cls, "LISTBOX") && b_a16(cpu, 6) == 100;
    uint16_t control = b_a16(cpu, 6);
    host_create_window(cpu);
    if (cpu->ax && (!_stricmp(cls, "MSComboBoxClass") || !_stricmp(cls, "MSListBoxClass")))
        SetWindowLongPtrA(get_hwnd(cpu->ax), GWLP_ID, control);
    if (list) drive_list = cpu->ax;
}

void USER_DLGDIRLIST(CPU *cpu) {
    drive_count = 0;
    if (drive_list && b_a16(cpu, 4) == 100 && (b_a16(cpu, 0) & DDL_DRIVES)) {
        for (int i = 0; i < 26; i++) if (civ_drive_type(i)) drives[drive_count++] = 'a' + i;
    }
    fprintf(stderr, "[disc] list=%u id=%u flags=%04x drives=%d\n", drive_list,
            b_a16(cpu, 4), b_a16(cpu, 0), drive_count);
    cpu->ax = drive_count != 0;
    b_ret(cpu, 12);
}

void USER_SENDMESSAGE(CPU *cpu) {
    unsigned msg = b_a16(cpu, 6), item = b_a16(cpu, 4);
    HWND box = get_hwnd(b_a16(cpu, 8));
    if ((combo_box || list_box) && box && choice_message(cpu, box, msg, item)) return;
    if (edit_box && box && (WNDPROC)GetWindowLongPtrA(box, GWLP_WNDPROC) == edit_window) {
        uint16_t seg = b_a16(cpu, 2), off = b_a16(cpu, 0);
        char buf[512] = "";
        LRESULT result = 0;
        switch (msg) {
        case WM_SETFONT:
            SendMessageA(box, WM_SETFONT, (WPARAM)get_hgdi(item), off != 0);
            SendMessageA(box, EM_SETMARGINS, EC_LEFTMARGIN | EC_RIGHTMARGIN, 0);
            break;
        case WM_SETTEXT:
            if (seg) b_asciiz(cpu, seg, off, buf, sizeof buf);
            result = SetWindowTextA(box, buf);
            if (GetFocus() == box) SendMessageA(box, EM_SETSEL, 0, -1);
            break;
        case WM_GETTEXT:
            if (seg && item && (unsigned)off + item <= 65536) {
                result = GetWindowTextA(box, buf, item < sizeof buf ? item : sizeof buf);
                for (int i = 0; i <= result; ++i) mem_write8(cpu, seg, off+i, (uint8_t)buf[i]);
            }
            break;
        case WM_GETTEXTLENGTH:
            result = GetWindowTextLengthA(box);
            break;
        case 0x415: /* Win16 EM_LIMITTEXT */
            SendMessageA(box, EM_LIMITTEXT, item, 0);
            break;
        case 0x401: /* Win16 EM_SETSEL packs start and end into LPARAM. */
            SendMessageA(box, EM_SETSEL, (int16_t)off, (int16_t)seg);
            break;
        default:
            host_send(cpu);
            return;
        }
        cpu->ax = (uint16_t)result;
        cpu->dx = (uint16_t)((uint32_t)result >> 16);
        b_ret(cpu, 10);
        return;
    }
    if (!drive_list || b_a16(cpu, 8) != drive_list || (msg != 0x40a && msg != 0x40c)) {
        host_send(cpu);
        return;
    }
    int result = -1;
    if (msg == 0x40c) result = drive_count;
    else if (item < drive_count && b_a16(cpu, 2) && b_a16(cpu, 0) <= 65530) {
        char name[] = "[-c-]";
        name[2] = drives[item];
        for (int i = 0; i < sizeof name; ++i)
            mem_write8(cpu, b_a16(cpu, 2), b_a16(cpu, 0) + i, name[i]);
        result = 5;
    }
    cpu->ax = (uint16_t)result;
    cpu->dx = result < 0 ? 0xffff : 0;
    b_ret(cpu, 10);
}

void USER_DESTROYCURSOR(CPU *cpu) {
    /* All cursors loaded by this backend are shared system cursors. */
    unsigned g = b_a16(cpu, 0);
    cpu->ax = g && g < g_ncur && g_cur[g] != NULL;
    b_ret(cpu, 2);
}

/* Only the display driver has meaningful equivalents on this host. */
void GDI_CREATEDC(CPU *cpu) {
    char driver[64] = "";
    if (b_a16(cpu, 14)) b_asciiz(cpu, b_a16(cpu, 14), b_a16(cpu, 12), driver, sizeof driver);
    HDC dc = !_stricmp(driver, "DISPLAY") ? CreateDCA("DISPLAY", NULL, NULL, NULL) : NULL;
    cpu->ax = dc ? put_hdc(dc) : 0;
    b_ret(cpu, 16);
}
