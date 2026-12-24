/* Deep Holds. A figure is shared by every ship of its class. Only ask for
 * the captain's allowance while processing this specific ship. Quantities in
 * memory use 256 units/ton, whereas WAREN and route orders use whole tons. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include "navy.h"

#define EXPORT __declspec(dllexport)
#define FIELD(t, p, off) (*(t *)((unsigned char *)(p) + (off)))
#define METHOD(t, p, off) FIELD(t, FIELD(void *, p, 0), off)
enum {
    SHIP = 0xee000, HOLD = 0xee320, BASE = 50 * 256, DEEP = 60 * 256,
    MAX_HOLDS = 8, FIRST = 0x148, STRIDE = 0x18
};
typedef void *(*Figure)(void *);
typedef int (*Limit)(void *);
typedef void (*Refresh)(void *);

static uintptr_t world_base(void) {
    return (uintptr_t)GetModuleHandleW(L"AnnoWelt.dll");
}

static int hull(void *ship, void *figure) {
    return ship && FIELD(uintptr_t, ship, 0) == world_base() + SHIP &&
           figure && FIELD(void *, ship, 0x10) == figure;
}

/* Preserve the original getter even when a shared call site handles a
 * resident other than a ship. No allocation, figure substitution or cache. */
EXPORT int navy_hold_limit(void *figure, void *ship) {
    int amount = METHOD(Limit, figure, 0x110)(figure);
    if (amount == BASE && hull(ship, figure) && (navy_chart_skills(ship) & NAVY_HOLDS))
        return DEEP;
    return amount;
}

EXPORT int navy_ship_limit(void *ship) {
    return navy_hold_limit(METHOD(Figure, ship, 0xf8)(ship), ship);
}

/* WAREN comes before the captain in PRIVAT. Preserve up to 60 t until the
 * native reader's final refresh. Quantities beyond the provisional ceiling
 * still take the stock overflow branch and its original definition limit. */
EXPORT int navy_hold_pending(void *figure, void *ship) {
    int amount = METHOD(Limit, figure, 0x110)(figure);
    return amount == BASE && hull(ship, figure) ? DEEP : amount;
}

/* The constructor installs a fixed vector of eight holds at +148. The
 * figure's +fe count selects the usable prefix. Refuse an inconsistent
 * layout before charging for any reset or swap. */
static int checked_count(void *ship, void *figure) {
    if (!hull(ship, figure) || FIELD(uint16_t, figure, 0xfa) != BASE) return 0;
    int n = FIELD(uint8_t, figure, 0xfe);
    if (n < 1 || n > MAX_HOLDS) return 0;
    uintptr_t table = world_base() + HOLD;
    for (int i = 0; i < n; ++i)
        if (FIELD(uintptr_t, ship, FIRST + STRIDE * i) != table) return 0;
    return n;
}

int navy_holds_fit(void *ship, uint64_t future_skills) {
    if (!ship) return 0;
    int n = checked_count(ship, FIELD(void *, ship, 0x10));
    int limit = (future_skills & NAVY_HOLDS) ? DEEP : BASE;
    for (int i = 0; i < n; ++i)
        if (FIELD(uint16_t, ship, FIRST + STRIDE * i + 10) > limit) return 0;
    return n > 0;
}

/* At this point all children, including an optional validated career, have
 * been read. Restore the original limit on unskilled ships before the
 * engine computes speed. Every other resident takes its original dispatch. */
EXPORT void navy_hold_loaded(void *entity) {
    if (FIELD(uintptr_t, entity, 0) == world_base() + SHIP) {
        int n = checked_count(entity, FIELD(void *, entity, 0x10));
        if (!(navy_chart_skills(entity) & NAVY_HOLDS)) {
            for (int i = 0; i < n; ++i) {
                uint16_t *q = &FIELD(uint16_t, entity, FIRST + STRIDE * i + 10);
                if (*q > BASE) *q = BASE;
            }
        }
    }
    METHOD(Refresh, entity, 0x148)(entity);
}
