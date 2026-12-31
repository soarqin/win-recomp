/* Win64 MCI provides timing, PCM and notification. Feed the Cinepak video
   through a pipe so playback also works without a 64-bit VfW decoder. */
static HANDLE reader, decoder;
static unsigned char pixels[320 * 240 * 3];
static DWORD decoded;
static ULONGLONG next_check;

static void video_stop(void) {
    if (reader) CloseHandle(reader);
    if (decoder) {
        if (WaitForSingleObject(decoder, 250) == WAIT_TIMEOUT) {
            TerminateProcess(decoder, 0);
            WaitForSingleObject(decoder, 1000);
        }
        CloseHandle(decoder);
    }
    decoder = reader = NULL;
}

static int video_read(void) {
    ULONGLONG deadline = GetTickCount64() + 5000;
    for (DWORD pos = 0; pos < sizeof pixels;) {
        DWORD n;
        if (GetTickCount64() > deadline || !PeekNamedPipe(reader, NULL, 0, NULL, &n, NULL)) return 0;
        if (!n) { Sleep(1); continue; }
        if (n > sizeof pixels - pos) n = sizeof pixels - pos;
        if (!ReadFile(reader, pixels + pos, n, &n, NULL) || !n) return 0;
        pos += n;
    }
    return 1;
}

static int video_start(const char *path) {
    char program[MAX_PATH], cmd[1024];
    const char *dirs = getenv("PATH");
    const char *custom = getenv("WINPORT_FFMPEG");
    if (custom && *custom) {
        if (strlen(custom) >= MAX_PATH) return 0;
        strcpy(program, custom);
    } else {
        DWORD n = dirs && *dirs ? SearchPathA(dirs, "ffmpeg.exe", NULL, MAX_PATH, program, NULL) : 0;
        if (!n || n >= MAX_PATH) return 0;
    }
    if (strchr(program, '"') || strchr(path, '"')) return 0;
    snprintf(cmd, sizeof cmd, "\"%s\" -nostdin -v error -threads 1 -protocol_whitelist file,pipe "
             "-f avi -i \"%s\" -an -sn -vf scale=320:240 -pix_fmt bgr24 -f rawvideo pipe:1", program, path);
    SECURITY_ATTRIBUTES sa = {sizeof sa, NULL, TRUE};
    HANDLE write;
    if (!CreatePipe(&reader, &write, &sa, 0)) return 0;
    HANDLE null = CreateFileA("NUL", GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                              &sa, OPEN_EXISTING, 0, NULL);
    STARTUPINFOA si = {sizeof si};
    PROCESS_INFORMATION pi = {0};
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdOutput = write;
    si.hStdInput = si.hStdError = null;
    BOOL ok = null != INVALID_HANDLE_VALUE && SetHandleInformation(reader, HANDLE_FLAG_INHERIT, 0)
        && CreateProcessA(program, cmd, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi);
    CloseHandle(write);
    if (null != INVALID_HANDLE_VALUE) CloseHandle(null);
    if (!ok) { video_stop(); return 0; }
    CloseHandle(pi.hThread);
    decoder = pi.hProcess;
    decoded = 0;
    next_check = 0;
    if (!video_read()) { video_stop(); return 0; }
    return 1;
}

static void draw_movie(void) {
    BITMAPINFO info = {0};
    info.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    info.bmiHeader.biWidth = 320;
    info.bmiHeader.biHeight = -240;
    info.bmiHeader.biPlanes = 1;
    info.bmiHeader.biBitCount = 24;
    RECT r;
    if (!GetClientRect(movie, &r)) return;
    HDC dc = GetDC(movie);
    if (!dc) return;
    StretchDIBits(dc, 0, 0, r.right, r.bottom, 0, 0, 320, 240, pixels, &info, DIB_RGB_COLORS, SRCCOPY);
    ReleaseDC(movie, dc);
}

static void video_update(void) {
    ULONGLONG now = GetTickCount64();
    if (!decoder || now < next_check) return;
    next_check = now + 12;
    MCI_STATUS_PARMS status = {0};
    status.dwItem = MCI_STATUS_POSITION;
    if (mciSendCommandA(video_id, MCI_STATUS, MCI_STATUS_ITEM, (DWORD_PTR)&status)) return;
    while (decoded < status.dwReturn) {
        if (!video_read()) { video_stop(); return; }
        ++decoded;
    }
    draw_movie();
}
