/* Only the two periodic UI timers owned by the guest use replay polls.
 * This keeps blink and redraw callbacks at the same point in both builds.
 * MM timers, desktop helpers and interactive play retain the host clock. */
#include <stdio.h>

typedef struct {
    HWND hwnd;
    UINT_PTR id;
    unsigned period, due;
} ReplayTimer;

static ReplayTimer timers[16];
static unsigned timer_poll;

static UINT_PTR replay_timer(HWND hwnd, UINT_PTR id, UINT ms, TIMERPROC proc) {
    if (!getenv("WINPORT_TEST") || !hwnd || proc ||
        !((id == 1 && ms == 165) || (id == 2 && ms == 550)))
        return SetTimer(hwnd, id, ms, proc);
    ReplayTimer *slot = NULL;
    for (int i = 0; i < 16; i++) {
        ReplayTimer *t = &timers[i];
        if (t->hwnd == hwnd && t->id == id) { slot = t; break; }
        if (!slot && (!t->hwnd || !IsWindow(t->hwnd))) slot = t;
    }
    if (!slot) exit(46);
    unsigned period = ms * 100;
    *slot = (ReplayTimer){hwnd, id, period, timer_poll + period};
    fprintf(stderr, "[timer] replay id=%u every %u polls\n", (unsigned)id, period);
    return id;
}

static BOOL replay_cancel(HWND hwnd, UINT_PTR id) {
    for (int i = 0; i < 16; i++) {
        ReplayTimer *t = &timers[i];
        if (t->hwnd && t->hwnd == hwnd && t->id == id) {
            t->hwnd = NULL;
            return TRUE;
        }
    }
    return KillTimer(hwnd, id);
}

static void replay_timers(unsigned frame) {
    timer_poll = frame;
    for (int i = 0; i < 16; i++) {
        ReplayTimer *t = &timers[i];
        if (!t->hwnd || (int)(frame - t->due) < 0) continue;
        if (!IsWindow(t->hwnd)) { t->hwnd = NULL; continue; }
        t->due += t->period;
        if (!PostMessageA(t->hwnd, WM_TIMER, t->id, 0)) exit(46);
    }
}
