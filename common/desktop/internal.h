#pragma once
#include "desktop.h"
#include "compat.h"
#undef fopen
#include <string.h>

Surface *window_surface(HWND h);
void compose_children(HWND h, Surface *dst, int x, int y, RECT clip);
void draw_label(Surface *surface, int x, int y, const char *text, uint32_t rgb, int height);
int label_width(const char *text, int height);
void copy_surface(const Surface *from, Surface *to, int x, int y, RECT clip);
void desktop_dirty(void);
int desktop_objects(void);
void desktop_init(int width, int height, int testing);
