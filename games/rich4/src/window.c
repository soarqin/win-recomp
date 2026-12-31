#include "host.h"

HWND window;
u32 tick;
static u32 wndproc, timer, hook, head, tail, queue[256][4], alarm, interval, due;
static int show, dirty, x = 320, y = 240;
static unsigned char keys[256];
static BITMAPINFO info = {.bmiHeader = {40, WIDTH, -HEIGHT, 1, 16, BI_RGB}};
static int closing;

static u32 virtual_ms=10000;
u32 clock_ms(void) { return testing ? virtual_ms : GetTickCount(); }

void post(u32 msg, u32 wp, u32 lp) {
    if (tail-head >= ARRAYSIZE(queue)) fail("message overflow",msg);
    u32 *m = queue[tail++ % ARRAYSIZE(queue)];
    m[0]=1; m[1]=msg; m[2]=wp; m[3]=lp;
}

static void key(u32 vk, int down) {
    if (vk>=256) fail("virtual key",vk);
    post(down ? WM_KEYDOWN : WM_KEYUP,vk,1 | (MapVirtualKeyW(vk,0)<<16) |
        (keys[vk] ? 0x40000000 : 0) | (down ? 0 : 0x80000000));
    keys[vk]=down;
}

static void focus(int on) {
    if (!on) for (int i=0;i<256;i++) if (keys[i]) key(i,0);
    post(WM_ACTIVATEAPP,on,0);
}

static void mouse(u32 msg, u32 flags, int px, int py) {
    x = max(0,min(WIDTH-1,px));
    y = max(0,min(HEIGHT-1,py));
    post(msg,flags,MAKELONG(x,y));
}

static LRESULT CALLBACK proc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(hwnd,&ps);
        if (screen) SetDIBitsToDevice(dc,0,0,WIDTH,HEIGHT,0,0,0,HEIGHT,screen,&info,DIB_RGB_COLORS);
        EndPaint(hwnd,&ps);
        return 0;
    }
    case WM_MOUSEMOVE: case WM_LBUTTONDOWN: case WM_LBUTTONUP: case WM_RBUTTONDOWN: case WM_RBUTTONUP:
        mouse(msg,wp,(short)LOWORD(lp),(short)HIWORD(lp)); return 0;
    case WM_SETCURSOR:
        if (LOWORD(lp)==HTCLIENT && show<0) { SetCursor(NULL); return TRUE; }
        break;
    case WM_KEYDOWN: case WM_KEYUP: key(wp,msg==WM_KEYDOWN); return 0;
    case MM_MCINOTIFY: post(msg,wp,lp); return 0;
    case WM_ACTIVATEAPP: focus(wp!=0); return 0;
    case WM_CLOSE: post(WM_CLOSE,0,0); return 0;
    }
    return DefWindowProcW(hwnd,msg,wp,lp);
}

static void shot(const char *name) {
    if (!screen || !*name || strlen(name)>60 || strspn(name,"abcdefghijklmnopqrstuvwxyz0123456789_-")!=strlen(name))
        fail("invalid checkpoint", tick);
    char path[80];
    snprintf(path,sizeof path,"%s.bmp",name);
    FILE *f = fopen(replay_path(path),"wbx");
    BITMAPFILEHEADER header = {.bfType=0x4d42,.bfOffBits=sizeof header+40};
    unsigned size = WIDTH*HEIGHT*2;
    header.bfSize = header.bfOffBits+size;
    if (!f || !fwrite(&header,sizeof header,1,f) || !fwrite(&info,40,1,f) || !fwrite(screen,size,1,f) || fclose(f))
        fail("write frame", tick);
    fprintf(stderr,"[frame] %s %08X\n",name,replay_hash(screen,size));
}

static void events(void) {
    const char *e;
    while ((e=replay_due(tick))) {
        unsigned vk;
        int px,py;
        fprintf(stderr,"[event] %u %s \n",tick,e);
        if (!strcmp(e,"end") || !strcmp(e,"close")) post(WM_CLOSE,0,0);
        else if (!strcmp(e,"blur")) focus(0);
        else if (!strcmp(e,"focus")) focus(1);
        else if (!strncmp(e,"shot ",5)) shot(e+5);
        else if (sscanf(e,"down %u",&vk)==1) key(vk,1);
        else if (sscanf(e,"up %u",&vk)==1) key(vk,0);
        else if (sscanf(e,"move %d %d",&px,&py)==2) mouse(WM_MOUSEMOVE,0,px,py);
        else if (!strcmp(e,"press")) mouse(WM_LBUTTONDOWN,1,x,y);
        else if (!strcmp(e,"release")) mouse(WM_LBUTTONUP,0,x,y);
        else if (!strcmp(e,"right")) { mouse(WM_RBUTTONDOWN,2,x,y); mouse(WM_RBUTTONUP,0,x,y); }
        else fail("unknown event", tick);
    }
}

static int peek(u32 *out, int remove) {
    static ULONGLONG next;
    if (head == tail && !testing) {
        MSG msg;
        while (PeekMessageW(&msg,NULL,0,0,PM_REMOVE)) {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }
    if (head == tail && dirty) { dirty=0; post(WM_PAINT,0,0); }
    if (head == tail) {
        if (!testing) {
            ULONGLONG now=GetTickCount64();
            if (now < next) {
                MsgWaitForMultipleObjects(0,NULL,FALSE,(DWORD)(next-now),QS_ALLINPUT);
                return 0;
            }
            next = now+20;
            InvalidateRect(window,NULL,FALSE);
        }
        ++tick;
        virtual_ms+=20;
        if (testing) events();
        if (timer) callback(timer,(u32[]){1,0,0,0,0},5);
        if (interval && tick>=due) { due=tick+interval; post(WM_TIMER,alarm,0); }
    }
    if (head == tail) return 0;
    memcpy(out,queue[head%ARRAYSIZE(queue)],16);
    if (remove) head++;
    out[4]=clock_ms(); out[5]=x; out[6]=y;
    if (hook && (out[1]==WM_KEYDOWN || out[1]==WM_KEYUP))
        callback(hook,(u32[]){remove ? HC_ACTION : HC_NOREMOVE,out[2],out[3]},3);
    if (testing && out[1]!=WM_PAINT && out[1]!=WM_TIMER)
        fprintf(stderr,"[msg] %u %x %x %x handler %x\n",tick,out[1],out[2],out[3],MEM32(0x48a010+4*MEM32(0x46cad8)));
    /* The animation waits remove messages without DispatchMessage. Deliver
       system close synchronously, as the native default window proc does. */
    if (out[1]==WM_CLOSE) {
        callback(wndproc,out,4);
        return 0;
    }
    return 1;
}

void window_api(u32 id, u32 *a) {
    switch (id) {
    case api_RegisterClassA:
        wndproc=MEM32(a[1]+4);
        if (!recomp_lookup(wndproc)) fail("window procedure",wndproc);
        RET(1,1);
    case api_CreateWindowExA:
        if (!testing) {
            WNDCLASSW wc={.lpfnWndProc=proc,.lpszClassName=L"Rich4Port",.hInstance=GetModuleHandleW(NULL),
                .hCursor=LoadCursorW(NULL,MAKEINTRESOURCEW(32512)),.hbrBackground=GetStockObject(BLACK_BRUSH)};
            DWORD style=WS_OVERLAPPED|WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX;
            RECT r={0,0,WIDTH,HEIGHT};
            AdjustWindowRect(&r,style,FALSE);
            if (!RegisterClassW(&wc)) fail("window class",GetLastError());
            window=CreateWindowW(wc.lpszClassName,L"大富翁4",style,CW_USEDEFAULT,CW_USEDEFAULT,
                r.right-r.left,r.bottom-r.top,NULL,NULL,wc.hInstance,NULL);
            if (!window) fail("window",GetLastError());
        }
        RET(12,1);
    case api_LoadCursorA: case api_LoadIconA: RET(2,1);
    case api_GetSystemMetrics: RET(1,a[1]==0 ? WIDTH : HEIGHT);
    case api_ShowWindow: if (window) ShowWindow(window,SW_SHOW); else focus(1); RET(2,0);
    case api_UpdateWindow: RET(1,!window || UpdateWindow(window));
    case api_SetFocus: if (window) SetFocus(window); RET(1,1);
    case api_ShowCursor: show+=a[1]?1:-1; RET(1,show);
    case api_GetCursorPos: *(POINT *)PTR(a[1])=(POINT){x,y}; RET(1,1);
    case api_SetCursorPos: {
        mouse(WM_MOUSEMOVE,0,a[1],a[2]);
        POINT p={x,y};
        if (window && GetForegroundWindow()==window && ClientToScreen(window,&p)) SetCursorPos(p.x,p.y);
        RET(2,1);
    }
    case api_SetWindowsHookExA:
        if (a[1]!=WH_KEYBOARD || !recomp_lookup(a[2])) fail("keyboard hook",a[2]);
        hook=a[2]; RET(4,1);
    case api_UnhookWindowsHookEx: hook=0; RET(1,1);
    case api_PeekMessageA: RET(5,peek(PTR(a[1]),a[5]&1));
    case api_DispatchMessageA: RET(1,callback(wndproc,PTR(a[1]),4));
    case api_TranslateMessage: RET(1,MEM32(a[1]+4)==WM_KEYDOWN);
    case api_PostMessageA: post(a[2],a[3],a[4]); RET(4,1);
    case api_DestroyWindow: post(WM_DESTROY,0,0); RET(1,TRUE);
    case api_PostQuitMessage:
        fprintf(stderr,"[quit] %u tick %u\n",a[1],tick);
        if (closing) exit(a[1]);
        post(WM_QUIT,a[1],0); RET(1,0);
    case api_DefWindowProcA:
        if (a[2]==WM_CLOSE && !closing) {
            closing=1;
            if (testing) fprintf(stderr,"[msg] %u 2 0 0 destroy\n",tick);
            callback(wndproc,(u32[]){1,WM_DESTROY,0,0},4);
        }
        RET(4,0);
    case api_InvalidateRect: dirty=1; RET(3,TRUE);
    case api_ValidateRect: dirty=0; RET(2,TRUE);
    case api_BeginPaint:
        memset(PTR(a[2]),0,64);
        MEM32(a[2])=1;
        *(RECT *)PTR(a[2]+8)=(RECT){0,0,WIDTH,HEIGHT};
        RET(2,1);
    case api_EndPaint: RET(2,1);
    case api_IntersectRect: RET(3,IntersectRect(PTR(a[1]),PTR(a[2]),PTR(a[3])));
    case api_SetTimer:
        if (a[4]) fail("timer callback",a[4]);
        alarm=a[2]; interval=(a[3]+19)/20; due=tick+interval; RET(4,alarm ? alarm : 1);
    case api_KillTimer: interval=0; RET(2,TRUE);
    case api_timeSetEvent:
        timer=a[3];
        if (!recomp_lookup(timer) || a[1]!=20 || a[4]!=0) fail("timer",timer);
        RET(5,1);
    case api_timeKillEvent: timer=0; RET(1,0);
    case api_timeGetTime: if (testing) virtual_ms++; RET(0,clock_ms());
    case api_MessageBoxA: {
        if (testing) { fprintf(stderr,"[MessageBox] %s\n",STR(a[2])); fail("dialog",a[2]); }
        wchar_t text[1024]={0};
        MultiByteToWideChar(950,0,STR(a[2]),-1,text,ARRAYSIZE(text));
        RET(4,MessageBoxW(window,text,L"Rich4",a[4]));
    }
    default: fail("window import",id);
    }
}
