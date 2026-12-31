#pragma once
#include <stdint.h>

typedef struct {
    int width, height, pitch;
    uint32_t *pixels;
} Surface;

void desktop_configure(const char *title, int width, int height, const char *encoding);
void desktop_set_palette(uint32_t (*resolve)(uint32_t color));
void desktop_palette_changed(void);
void desktop_pump(void);
void desktop_present(const Surface *frame);
void desktop_pointer(unsigned message, int x, int y);
void desktop_key(unsigned key, int down);
void desktop_close(void);
void desktop_blur(void);
void desktop_refresh(void);
void desktop_audio_poll(void);
const char *desktop_encoding(void);
