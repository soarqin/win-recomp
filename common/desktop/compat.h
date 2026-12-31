#pragma once
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <strings.h>
#include <unistd.h>
#include <windows.h>
#include <commdlg.h>
#include <mmsystem.h>

#define _stricmp strcasecmp
#define _strnicmp strncasecmp
#define _putenv putenv
FILE *host_fopen(const char *, const char *);
#define RECOMP_PORTABLE_DESKTOP 1
#define fopen host_fopen
#undef GetCurrentProcessId
#undef GetCurrentProcess
#define GetCurrentProcessId() ((DWORD)getpid())
#define GetCurrentProcess() ((HANDLE) - 1)
#define GR_GDIOBJECTS 0
#define GR_USEROBJECTS 1
#define GW_ENABLEDPOPUP 6
#define GetLastError() ((DWORD)errno)
#include <errno.h>
#define CaptureStackBackTrace(a, b, c, d) 0
#define SetThreadStackGuarantee(n) 0
#define AddVectoredExceptionHandler(a, b) NULL
