#pragma once
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <mmsystem.h>
#include "recomp_types.h"
#include "replay.h"

typedef uint32_t u32;
enum {
#define IMPORT(id, va, name) api_##id = va,
#include "imports.h"
#undef IMPORT
};

#define PTR(va) ((va) ? (void *)ADDR(va) : NULL)
#define STR(va) ((const char *)PTR(va))
#define RET(n, value) do { g_eax = (u32)(value); g_esp += 4 * ((n) + 1); return; } while (0)

extern int testing;
extern u32 tick;
_Noreturn void fail(const char *reason, u32 detail);
u32 alloc_guest(u32 bytes);
int free_guest(u32 va);
u32 callback(u32 target, const u32 *args, int count);
const char *local_path(const char *path);
void window_api(u32 id, u32 *a);
void media_api(u32 id, u32 *a);

enum { DD = 0x20000, SURFACE = 0x20100, DS = 0x20200, BUFFER = 0x20300,
       ACTIVE = 0x20400, WIDTH = 640, HEIGHT = 480 };
u32 object(u32 methods, u32 bytes);
extern uint16_t *screen;
extern HWND window;
void draw_api(u32 id, u32 *a);
void post(u32 msg, u32 wp, u32 lp);
void media_shutdown(void);
u32 clock_ms(void);
