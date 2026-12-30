/* Run the player's unmodified EXE under a private winevdm. Only this child
 * on this noninteractive desktop receives events or supplies pixels. */
#include <windows.h>
#include <stdio.h>
#include <string.h>

static DWORD child;
static HWND dialog, previous;
static int width, height;

static BOOL CALLBACK find_dialog(HWND h, LPARAM unused) {
    DWORD pid;
    GetWindowThreadProcessId(h, &pid);
    if (pid != child || h == previous || !IsWindowVisible(h)) return TRUE;
    char cls[128];
    RECT rect;
    if (GetClassNameA(h, cls, sizeof cls) && strstr(cls, "MSWindowClass") &&
        GetClientRect(h, &rect) && rect.right == width && rect.bottom == height) {
        dialog = h;
        return FALSE;
    }
    return TRUE;
}

static int capture(HWND h, const char *name) {
    HDC dc = GetDC(h), dst = CreateCompatibleDC(dc);
    BITMAPINFO info = {0};
    info.bmiHeader = (BITMAPINFOHEADER){40, width, -height, 1, 32, BI_RGB};
    void *pixels = NULL;
    HBITMAP image = CreateDIBSection(dc, &info, DIB_RGB_COLORS, &pixels, NULL, 0);
    HGDIOBJ prev = SelectObject(dst, image);
    int ok = 0;
    if (pixels && BitBlt(dst, 0, 0, width, height, dc, 0, 0, SRCCOPY)) {
        GdiFlush();
        BITMAPFILEHEADER head = {0x4d42, 54 + 4 * width * height, 0, 0, 54};
        FILE *out = fopen(name, "wb");
        if (out) {
            ok = fwrite(&head, 14, 1, out) && fwrite(&info.bmiHeader, 40, 1, out)
                && fwrite(pixels, 4, width * height, out) == (size_t)(width * height);
            if (fclose(out)) ok = 0;
        }
    }
    SelectObject(dst, prev);
    DeleteObject(image);
    DeleteDC(dst);
    ReleaseDC(h, dc);
    return ok;
}

int main(int argc, char **argv) {
    /* Arguments after the loader are dimensions taken from the port.
     * Accept no output paths from the guest or command line. */
    if (argc < 6 || argc > 48) return 1;
    char id[64], cmd[1024], path[MAX_PATH];
    snprintf(id, sizeof id, "CivReference%lu", GetCurrentProcessId());
    HDESK desk = CreateDesktopExA(id, NULL, NULL, 0, GENERIC_ALL, NULL, 8192, NULL);
    if (!desk || !SetThreadDesktop(desk)) return 2;
    DWORD n = GetFullPathNameA("CIV2.EXE", sizeof path, path, NULL);
    if (!n || n >= sizeof path) return 3;
    snprintf(cmd, sizeof cmd, "\"%s\" \"%s\"", argv[1], path);
    STARTUPINFOA si = {sizeof si};
    si.lpDesktop = id;
    PROCESS_INFORMATION pi;
    HANDLE job = CreateJobObjectA(NULL, NULL);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits = {0};
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if (!job || !SetInformationJobObject(job, JobObjectExtendedLimitInformation, &limits, sizeof limits))
        return 4;
    if (!CreateProcessA(argv[1], cmd, NULL, NULL, FALSE, CREATE_NO_WINDOW | CREATE_SUSPENDED,
                        NULL, NULL, &si, &pi)) return 5;
    if (!AssignProcessToJobObject(job, pi.hProcess)) {
        TerminateProcess(pi.hProcess, 1);
        return 6;
    }
    ResumeThread(pi.hThread);
    child = pi.dwProcessId;
    for (int step = 0; step < argc - 1; ++step) {
        /* The original briefly shows the 640x480 movie backdrop before
         * the menu. Escape skips it. It is never scored as a checkpoint. */
        int movie = step == 3;
        int i = step > 3 ? step - 1 : step;
        if (movie) {
            width = 640;
            height = 480;
        } else if (sscanf(argv[i+2], "%dx%d", &width, &height) != 2 ||
                   width < 1 || width > 4096 || height < 1 || height > 4096) return 7;
        previous = dialog;
        dialog = NULL;
        /* Initial image loading can be slow on a busy disk. Later checks
         * run in the same initialized Win16 session. */
        int attempts = step == 0 ? 720 : movie ? 60 : 240;
        for (int tries = 0; !dialog && tries < attempts; tries++) {
            if (WaitForSingleObject(pi.hProcess, 50) != WAIT_TIMEOUT) return 7;
            EnumDesktopWindows(desk, find_dialog, 0);
        }
        if (!dialog && movie) continue;
        if (!dialog) {
            fprintf(stderr, "Original window %d did not reach %dx%d\n", step, width, height);
            return 8 + step;
        }
        if (WaitForSingleObject(pi.hProcess, 400) != WAIT_TIMEOUT) return 8 + step;
        if (!movie) {
            char name[40];
            snprintf(name, sizeof name, "../original-%02d.bmp", i);
            if (!capture(dialog, name)) return 8 + step;
        }
        if (step < argc - 2) {
            int vk = movie ? VK_ESCAPE : VK_RETURN;
            LPARAM scan = (LPARAM)MapVirtualKeyA(vk, MAPVK_VK_TO_VSC) << 16;
            if (!PostMessageA(dialog, WM_KEYDOWN, vk, scan | 1) ||
                !PostMessageA(dialog, WM_KEYUP, vk, scan | 0xc0000001)) return 8 + step;
        }
    }
    CloseHandle(job);
    WaitForSingleObject(pi.hProcess, 2000);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
