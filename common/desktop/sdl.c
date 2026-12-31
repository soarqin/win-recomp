#include <SDL.h>
#include <pthread.h>
#include "internal.h"

static SDL_Window *window;
static SDL_Renderer *renderer;
static SDL_Texture *texture;
static const char *charset;
static int initialized;
const char *desktop_encoding(void) { return charset; }

static void fatal(void) {
    fprintf(stderr, "SDL: %s\n", SDL_GetError());
    exit(2);
}
void desktop_configure(const char *title, int width, int height, const char *encoding) {
    charset = encoding;
    int test = getenv("WINPORT_TEST") != NULL;
    desktop_init(width, height, test);
    if (test) return;
    if (SDL_Init(SDL_INIT_VIDEO) < 0) fatal();
    atexit(SDL_Quit);
    int h = height + GetSystemMetrics(SM_CYMENU);
    window = SDL_CreateWindow(title, SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, width, h,
                              SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI);
    if (!window) fatal();
    renderer = SDL_CreateRenderer(window, -1, 0);
    if (!renderer || SDL_RenderSetLogicalSize(renderer, width, h) < 0) fatal();
    texture = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_RGB888, SDL_TEXTUREACCESS_STREAMING, width, h);
    if (!texture) fatal();
    initialized = 1;
}
void desktop_present(const Surface *s) {
    if (!initialized) return;
    if (SDL_UpdateTexture(texture, NULL, s->pixels, s->pitch * 4) < 0 || SDL_RenderClear(renderer) < 0 ||
        SDL_RenderCopy(renderer, texture, NULL, NULL) < 0)
        fatal();
    SDL_RenderPresent(renderer);
}

static int translate(SDL_Keycode k) {
    if (k >= SDLK_a && k <= SDLK_z) return k - SDLK_a + 'A';
    if (k >= SDLK_F1 && k <= SDLK_F12) return k - SDLK_F1 + VK_F1;
    if (k >= SDLK_KP_1 && k <= SDLK_KP_9) return k - SDLK_KP_1 + VK_NUMPAD1;
    switch (k) {
    case SDLK_RCTRL:
    case SDLK_LCTRL:
        return VK_CONTROL;
    case SDLK_RSHIFT:
    case SDLK_LSHIFT:
        return VK_SHIFT;
    case SDLK_RALT:
    case SDLK_LALT:
        return VK_MENU;
    case SDLK_KP_ENTER:
        return VK_RETURN;
    case SDLK_DOWN:
        return VK_DOWN;
    case SDLK_UP:
        return VK_UP;
    case SDLK_RIGHT:
        return VK_RIGHT;
    case SDLK_LEFT:
        return VK_LEFT;
    case SDLK_HOME:
        return VK_HOME;
    case SDLK_END:
        return VK_END;
    case SDLK_PAGEUP:
        return VK_PRIOR;
    case SDLK_PAGEDOWN:
        return VK_NEXT;
    case SDLK_DELETE:
        return VK_DELETE;
    default:
        return k < 128 ? k : 0;
    }
}
void desktop_pump(void) {
    SDL_Event e;
    while (initialized && SDL_PollEvent(&e)) {
        switch (e.type) {
        case SDL_QUIT:
            desktop_close();
            break;
        case SDL_WINDOWEVENT:
            if (e.window.event == SDL_WINDOWEVENT_FOCUS_LOST) desktop_blur();
            if (e.window.event == SDL_WINDOWEVENT_EXPOSED || e.window.event == SDL_WINDOWEVENT_SIZE_CHANGED)
                desktop_refresh();
            break;
        case SDL_MOUSEMOTION:
            desktop_pointer(WM_MOUSEMOVE, e.motion.x, e.motion.y);
            break;
        case SDL_MOUSEBUTTONDOWN:
        case SDL_MOUSEBUTTONUP: {
            int down = e.type == SDL_MOUSEBUTTONDOWN;
            if (e.button.button == SDL_BUTTON_LEFT || e.button.button == SDL_BUTTON_RIGHT)
                desktop_pointer(e.button.button == SDL_BUTTON_LEFT ? (down ? WM_LBUTTONDOWN : WM_LBUTTONUP)
                                                                   : (down ? WM_RBUTTONDOWN : WM_RBUTTONUP),
                                e.button.x, e.button.y);
            break;
        }
        case SDL_KEYDOWN:
        case SDL_KEYUP: {
            int k = translate(e.key.keysym.sym);
            if (k) desktop_key(k, e.type == SDL_KEYDOWN);
            break;
        }
        }
    }
}

typedef struct {
    LPTHREAD_START_ROUTINE fn;
    void *arg;
} Task;
static void *thread_start(void *v) {
    Task t = *(Task *)v;
    free(v);
    return (void *)(uintptr_t)t.fn(t.arg);
}
HANDLE CreateThread(LPSECURITY_ATTRIBUTES sa, SIZE_T size, LPTHREAD_START_ROUTINE fn, void *arg, DWORD flags,
                    DWORD *id) {
    pthread_t thread;
    Task *t = malloc(sizeof *t);
    if (!t) return NULL;
    *t = (Task){fn, arg};
    if (pthread_create(&thread, NULL, thread_start, t)) {
        free(t);
        return NULL;
    }
    pthread_detach(thread);
    return (HANDLE)thread;
}

typedef struct {
    char name[MAX_PATH];
    int directory;
} Entry;
static int entries(Entry **items, const char *root, const char *sub, const char *mask) {
    char path[MAX_PATH];
    if (snprintf(path, sizeof path, "%s/%s*", root, sub) >= sizeof path) return 0;
    WIN32_FIND_DATAA data;
    HANDLE search = FindFirstFileA(path, &data);
    if (search == INVALID_HANDLE_VALUE) return 0;
    int count = 0;
    do {
        int dir = !!(data.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY);
        const char *ext = strrchr(data.cFileName, '.');
        if (!dir && mask && (!ext || !strcasestr(mask, ext))) continue;
        if (count % 32 == 0) {
            Entry *list = realloc(*items, (count + 32) * sizeof(Entry));
            if (!list) break;
            *items = list;
        }
        Entry *e = &(*items)[count++];
        e->directory = dir;
        snprintf(e->name, sizeof e->name, "%s", data.cFileName);
    } while (FindNextFileA(search, &data));
    FindClose(search);
    return count;
}
static int choose_file(OPENFILENAMEA *o, int save) {
    const char *base = o->lpstrInitialDir;
    if (!initialized || !base || !*base || !o->nMaxFile) return 0;
    int width = GetSystemMetrics(SM_CXSCREEN);
    int height = GetSystemMetrics(SM_CYSCREEN) + GetSystemMetrics(SM_CYMENU);
    Surface panel = {width, height, width, calloc((size_t)width * height, 4)};
    if (!panel.pixels) return 0;
    const char *mask = o->lpstrFilter;
    if (mask) mask += strlen(mask) + 1;
    char sub[MAX_PATH] = "", file[MAX_PATH] = "";
    Entry *items = NULL;
    int rows = max(1, (height - 175) / 22), line = -1, top = 0, reload = 1, count = 0, confirm = 0, result = 0;
    SDL_StartTextInput();
    for (;;) {
        if (reload) {
            count = entries(&items, base, sub, save ? NULL : mask);
            top = reload = 0;
            line = count && !save ? 0 : -1;
            file[0] = 0;
        }
        if (line >= 0) top = max(0, min(line, max(top, line - rows + 1)));
        for (int i = 0; i < width * height; ++i)
            panel.pixels[i] = 0x17202c;
        draw_label(&panel, 24, 18, save ? "Save game" : "Open game", 0xffffff, 20);
        draw_label(&panel, 24, 52, *sub ? sub : "/", 0xbad9ff, 14);
        for (int i = top; i < min(top + rows, count); ++i) {
            Entry *it = items + i;
            int y = 80 + (i - top) * 22;
            if (i == line)
                for (int j = 0; j < 22; ++j)
                    for (int x = 18; x < width - 18; ++x)
                        panel.pixels[(y + j) * width + x] = 0x315887;
            draw_label(&panel, 25, y + 2, it->directory ? ">" : " ", 0xffffff, 14);
            draw_label(&panel, 47, y + 2, it->name, it->directory ? 0xbad9ff : 0xffffff, 14);
        }
        draw_label(&panel, 24, height - 76, *file ? file : line >= 0 ? items[line].name : "_", 0xffdf83, 17);
        draw_label(&panel, 24, height - 38,
                   confirm ? "Overwrite existing save?  Enter = yes   Esc = no"
                           : "Enter = select     Backspace = up     Esc = cancel",
                   0xffffff, 14);
        desktop_present(&panel);
        SDL_Event e;
        if (!SDL_WaitEvent(&e)) break;
        if (e.type == SDL_QUIT) {
            desktop_close();
            break;
        }
        int accept = 0;
        if (e.type == SDL_MOUSEBUTTONDOWN && e.button.button == SDL_BUTTON_LEFT && !confirm) {
            int at = top + (e.button.y - 80) / 22;
            if (e.button.y < 80 || at >= count || at >= top + rows) continue;
            line = at;
            file[0] = 0;
            accept = e.button.clicks >= 2;
        } else if (e.type == SDL_MOUSEWHEEL && !confirm) {
            top = max(0, min(max(0, count - rows), top - e.wheel.y * 3));
            line = -1;
        } else if (e.type == SDL_KEYDOWN) {
            SDL_Keycode k = e.key.keysym.sym;
            if (k == SDLK_ESCAPE) {
                if (confirm) {
                    confirm = 0;
                    continue;
                }
                break;
            }
            if (k == SDLK_RETURN || k == SDLK_KP_ENTER)
                accept = 1;
            else if (!confirm) {
                if ((k == SDLK_UP || k == SDLK_DOWN) && count) {
                    line = max(0, min(count - 1, line + (k == SDLK_DOWN ? 1 : -1)));
                    file[0] = 0;
                } else if (k == SDLK_BACKSPACE) {
                    if (*file)
                        file[strlen(file) - 1] = 0;
                    else if (*sub) {
                        sub[strlen(sub) - 1] = 0;
                        char *p = strrchr(sub, '\\');
                        *(p ? p + 1 : sub) = 0;
                        reload = 1;
                    }
                }
            }
        } else if (e.type == SDL_TEXTINPUT && !confirm && strlen(file) + strlen(e.text.text) < sizeof file) {
            strcat(file, e.text.text);
            line = -1;
        }
        if (!accept) continue;
        if (line >= 0 && items[line].directory) {
            if (strlen(sub) + strlen(items[line].name) + 2 <= sizeof sub) {
                strcat(sub, items[line].name);
                strcat(sub, "\\");
                reload = 1;
            }
            continue;
        }
        const char *name = *file ? file : line >= 0 ? items[line].name : "";
        if (!*name || strstr(name, "..") || *name == '/' || *name == '\\' || strchr(name, ':')) continue;
        size_t prefix = strlen(base);
        int n = snprintf(o->lpstrFile, o->nMaxFile, "%s%s%s%s%s", base, base[prefix - 1] == '\\' ? "" : "\\",
                         sub, name, save && !strchr(name, '.') ? ".sav" : "");
        if (n <= 0 || n >= o->nMaxFile) continue;
        for (char *p = o->lpstrFile + prefix; *p; ++p)
            if (*p == '/') *p = '\\';
        DWORD attr = GetFileAttributesA(o->lpstrFile);
        if (attr == INVALID_FILE_ATTRIBUTES && !save) continue;
        if (attr != INVALID_FILE_ATTRIBUTES && (attr & FILE_ATTRIBUTE_DIRECTORY)) continue;
        if (save && !confirm && attr != INVALID_FILE_ATTRIBUTES && (o->Flags & OFN_OVERWRITEPROMPT)) {
            confirm = 1;
            continue;
        }
        result = 1;
        break;
    }
    SDL_StopTextInput();
    desktop_blur();
    desktop_refresh();
    free(items);
    free(panel.pixels);
    return result;
}
BOOL GetOpenFileNameA(OPENFILENAMEA *o) { return choose_file(o, 0); }
BOOL GetSaveFileNameA(OPENFILENAMEA *o) { return choose_file(o, 1); }
DWORD CommDlgExtendedError(void) { return 0; }
