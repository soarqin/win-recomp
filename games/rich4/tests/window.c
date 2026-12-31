#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>

static HWND frame;
static DWORD child;

static BOOL CALLBACK find(HWND hwnd, LPARAM ignored) {
    DWORD pid;
    GetWindowThreadProcessId(hwnd, &pid);
    if (pid == child && IsWindowVisible(hwnd)) {
        wchar_t name[64];
        GetClassNameW(hwnd, name, 64);
        if (wcscmp(name, L"Rich4Port") == 0) {
            frame = hwnd;
            return FALSE;
        }
    }
    return TRUE;
}

static int check(HDESK desk, PROCESS_INFORMATION *pi) {
    child = pi->dwProcessId;
    for (int i=0; i<200 && !frame; i++) {
        if (WaitForSingleObject(pi->hProcess, 50) != WAIT_TIMEOUT) return 5;
        EnumDesktopWindows(desk, find, 0);
    }
    if (!frame) return 6;
    RECT client, before, after;
    if (!GetClientRect(frame,&client) || client.right!=640 || client.bottom!=480) return 7;
    if (!GetWindowRect(frame,&before) || (GetWindowLongW(frame,GWL_STYLE) & WS_THICKFRAME)) return 8;
    if (!SetWindowPos(frame,NULL,74,56,0,0,SWP_NOSIZE|SWP_NOZORDER) || !GetWindowRect(frame,&after) ||
        before.right-before.left != after.right-after.left || before.bottom-before.top != after.bottom-after.top ||
        after.left!=74 || after.top!=56) return 9;
    POINT pt={332,448};
    if (!ClientToScreen(frame,&pt)) return 10;
    if (SendMessageW(frame,WM_NCHITTEST,0,MAKELPARAM(pt.x,pt.y)) != HTCLIENT ||
        SendMessageW(frame,WM_NCHITTEST,0,MAKELPARAM(after.left+180,after.top+14)) != HTCAPTION) return 11;
    if (!ScreenToClient(frame,&pt) || pt.x!=332 || pt.y!=448) return 12;
    LPARAM pos=MAKELPARAM(pt.x,pt.y);
    if (!PostMessageW(frame,WM_MOUSEMOVE,0,pos) || !PostMessageW(frame,WM_LBUTTONDOWN,MK_LBUTTON,pos) ||
        !PostMessageW(frame,WM_LBUTTONUP,0,pos)) return 13;
    DWORD result;
    if (WaitForSingleObject(pi->hProcess,10000)!=WAIT_OBJECT_0 || IsWindow(frame) ||
        !GetExitCodeProcess(pi->hProcess,&result) || result) return 14;
    return 0;
}

int main(void) {
    wchar_t name[64], command[]=L"Rich4Port.exe";
    swprintf(name,64,L"Rich4Test%lu",GetCurrentProcessId());
    HDESK desk=CreateDesktopW(name,NULL,NULL,0,GENERIC_ALL,NULL);
    if (!desk || !SetThreadDesktop(desk)) return 2;
    HANDLE job=CreateJobObjectW(NULL,NULL);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits={0};
    limits.BasicLimitInformation.LimitFlags=JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if (!job || !SetInformationJobObject(job,JobObjectExtendedLimitInformation,&limits,sizeof limits)) return 3;
    STARTUPINFOW si={.cb=sizeof si,.lpDesktop=name};
    PROCESS_INFORMATION pi={0};
    if (!CreateProcessW(L".\\Rich4Port.exe",command,NULL,NULL,FALSE,CREATE_SUSPENDED,NULL,NULL,&si,&pi))
        return 4;
    if (!AssignProcessToJobObject(job,pi.hProcess)) {
        TerminateProcess(pi.hProcess,1);
        return 15;
    }
    ResumeThread(pi.hThread);
    int rc=check(desk,&pi);
    CloseHandle(job);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    printf("Native window check %d\n",rc);
    return rc;
}
