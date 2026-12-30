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
void present(const void *bits, const BITMAPINFO *info);
void media_shutdown(void);
void init_decoder(void);
