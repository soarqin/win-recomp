#include <digitalv.h>

extern int recomp_map_guest_path(const char *, char *, int);
extern void host_mci(CPU *);
static HWND movie;
static UINT video_id;

#include "cinepak.h"

void MMSYSTEM_MCISENDCOMMAND(CPU *cpu) {
    UINT device = b_a16(cpu, 10), msg = b_a16(cpu, 8);
    DWORD flags = b_a32(cpu, 4);
    uint16_t s = b_a16(cpu, 2), o = b_a16(cpu, 0);
    MCIERROR error;
    if (msg == MCI_OPEN && flags == (MCI_DGV_OPEN_WS | MCI_DGV_OPEN_PARENT | MCI_OPEN_ELEMENT)) {
        char file[192], path[MAX_PATH];
        b_asciiz(cpu, mem_read16(cpu, s, o + 14), mem_read16(cpu, s, o + 12), file, sizeof file);
        MCI_OPEN_PARMSA p = {0};
        HWND parent = get_hwnd(mem_read16(cpu, s, o + 24));
        p.lpstrElementName = path;
        int mapped = parent && recomp_map_guest_path(file, path, sizeof path);
        if (mapped && !_stricmp(file, "@ND.AVI") && GetFileAttributesA(path) == INVALID_FILE_ATTRIBUTES &&
                GetLastError() == ERROR_FILE_NOT_FOUND)
            mapped = recomp_map_guest_path("END.AVI", path, sizeof path);
        error = mapped ? mciSendCommandA(0, msg, MCI_OPEN_ELEMENT, (DWORD_PTR)&p) : MCIERR_FILE_NOT_FOUND;
        if (!error) {
            movie = CreateWindowExA(0, "STATIC", "", WS_CHILD | SS_NOTIFY, 0, 0, 320, 240,
                                    parent, NULL, GetModuleHandle(NULL), NULL);
            MCI_DGV_WINDOW_PARMSA window = {0};
            window.hWnd = movie;
            error = movie ? mciSendCommandA(p.wDeviceID, MCI_WINDOW, MCI_DGV_WINDOW_HWND, (DWORD_PTR)&window)
                          : MCIERR_CREATEWINDOW;
            if (error) {
                mciSendCommandA(p.wDeviceID, MCI_CLOSE, MCI_WAIT, 0);
                if (movie) DestroyWindow(movie);
                movie = NULL;
            } else {
                video_id = p.wDeviceID;
                if (video_start(path)) {
                    MCI_SET_PARMS set = {0};
                    mciSendCommandA(video_id, MCI_SET, MCI_SET_VIDEO | MCI_SET_OFF, (DWORD_PTR)&set);
                    fprintf(stderr, "[video] decoding Cinepak\n");
                }
                mem_write16(cpu, s, o + 4, video_id);
            }
        }
        fprintf(stderr, "[video] open %s result=%lu\n", file, error);
    } else if (msg == MCI_WINDOW && flags == MCI_DGV_WINDOW_STATE) {
        if (!movie || device != video_id) error = MCIERR_NO_WINDOW;
        else {
            ShowWindow(movie, mem_read16(cpu, s, o + 8));
            error = 0;
        }
    } else if (msg == MCI_WHERE && flags == MCI_DGV_WHERE_SOURCE) {
        MCI_DGV_RECT_PARMS p = {0};
        error = mciSendCommandA(device, msg, flags, (DWORD_PTR)&p);
        if (!error) {
            mem_write16(cpu, s, o + 4, p.rc.left);
            mem_write16(cpu, s, o + 6, p.rc.top);
            mem_write16(cpu, s, o + 8, p.rc.right);
            mem_write16(cpu, s, o + 10, p.rc.bottom);
        }
    } else if (msg == MCI_STATUS && mem_read32(cpu, s, o + 8) == MCI_DGV_STATUS_HWND) {
        error = movie && device == video_id ? 0 : MCIERR_NO_WINDOW;
        if (!error) mem_write32(cpu, s, o + 4, put_hwnd(movie));
    } else if (msg == MCI_PLAY && movie && device == video_id && !decoder) {
        MCI_DGV_RECT_PARMS rect = {0};
        GetClientRect(movie, &rect.rc);
        error = mciSendCommandA(device, MCI_PUT, MCI_DGV_PUT_DESTINATION | MCI_WAIT, (DWORD_PTR)&rect);
        if (!error) {
            host_mci(cpu);
            return;
        }
    } else {
        host_mci(cpu);
        if (msg == MCI_CLOSE && device == video_id && movie) {
            video_stop();
            DestroyWindow(movie);
            movie = NULL;
            video_id = 0;
        }
        return;
    }
    if (error) fprintf(stderr, "[video] command %x failed %lu\n", msg, error);
    cpu->ax = LOWORD(error);
    cpu->dx = HIWORD(error);
    b_ret(cpu, 12);
}
