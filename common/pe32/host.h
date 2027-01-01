#pragma once
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <mmsystem.h>
#include "recomp_types.h"
#include "replay.h"
#include "image.h"
#include "game.h"

typedef uint32_t u32;
enum {
#define IMPORT(id, va) api_##id = va,
#include "imports.h"
#undef IMPORT
};
#define PTR(va) ((va) ? (void *)ADDR(va) : NULL)
#define STR(va) ((const char *)PTR(va))
#define RET(n, value) do { g_eax = (u32)(value); g_esp += 4 * ((n) + 1); return; } while (0)

extern HWND window;
extern int testing;
void audio_poll(void);
void sound_api(u32 id, u32 *a);
extern u32 tick;
const char *api_name(u32 id);
_Noreturn void fail(const char *reason, u32 detail);
u32 alloc_guest(u32 bytes);
int free_guest(u32 va);
u32 callback(u32 target, const u32 *args, int count);
void game_api(u32 id, u32 *a);
int game_writable(const char *name);
void window_api(u32 id, u32 *a);
void draw_api(u32 id, u32 *a);
void present(const void *pixels, u32 width, u32 height, u32 bpp, const u32 *palette);
u32 clock_ms(void);
enum { DD_BASE = 0x71000000, AUDIO_BASE = 0x72000000 };
