/* History Edition. Keep order execution, hold transfers and
 * the counterparty's invoice in the stock engine. All money amounts here
 * are whole coins. Cargo uses 256 subunits per ton. */
#include "navy.h"
#include <limits.h>
#include <stddef.h>

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#define MEXPORT __declspec(dllexport)
static uintptr_t merchant_base(void) {
    return (uintptr_t)GetModuleHandleW(L"AnnoWelt.dll");
}

#define MFIELD(t, o, offset) (*(t *)((unsigned char *)(o) + (offset)))
#define MPTR(o, offset) MFIELD(void *, o, offset)
#define MMETHOD(t, o, slot) ((t)MFIELD(uintptr_t, MPTR(o, 0), slot))
enum {
    M_SHIP = 0xee000, M_PLAYER = 0xfabe0, M_CITY = 0xfc678,
    M_HOLD = 0xee320, M_TRADE = 0xddd80, M_WOOD = 42, M_TON = 256,
    M_ROUTE = 3, M_YARD = 24, M_MAX_SHIPS = 512
};
typedef int (*Trade)(void *, const void *, void *, int, void *);
typedef void (*Wait)(void *, float, int, int, const void *);
typedef int (*Count)(void *, unsigned);
typedef int (*MaxHull)(void *);
typedef void (*Refresh)(void *);
typedef void (*Withdraw)(void *, int);

/* View.dll +80a0 draws two strips when the split flag is set, filling
 * the first one at 50 t regardless of the ship's limit. Use the native
 * proportional mode (+8128) on cargo tiles. The original maximum (1bc),
 * actual amount (1c1) and tooltip (1cb) stay in whole tons. */
MEXPORT void navy_ship_gauge(void *tile, int property, void *value) {
    typedef void (*Set)(void *, int, void *);
    Set set = MMETHOD(Set, tile, 0xa0);
    uint64_t proportional[2] = {0, 0};
    set(tile, property, value);
    set(tile, 0x1c2, proportional);
}

static int is_vtable(void *item, unsigned rva) {
    return item && MFIELD(uintptr_t, item, 0) == merchant_base() + rva;
}

static void *treasury(void *ship) {
    if (!is_vtable(ship, M_SHIP)) return NULL;
    void *owner = MPTR(ship, 0x270), *world = MPTR(ship, 0x20);
    if (!is_vtable(owner, M_PLAYER) || MFIELD(uint32_t, owner, 8)>=navy_player_limit() ||
        MPTR(owner, 0x10) != world || !navy_simulation(world)) return NULL;
    return owner;
}

/* Same signed treasury used for ship purchases/sales at de2dc and de8f8.
 * Credits are separate from invoices and cannot wrap the cash balance. */
int navy_credit(void *ship, unsigned gold) {
    void *owner = treasury(ship);
    if (!owner || !gold || gold > INT32_MAX) return 0;
    int32_t balance = *navy_balance(owner);
    if (balance > INT32_MAX - (int32_t)gold) return 0;
    *navy_balance(owner) = balance + (int32_t)gold;
    return 1;
}

/* Both automatic (8b2a9/8b427) and manual orders dispatch this world
 * method. A partial fill returns the actual subunits transferred. The
 * native code also handles guns, barter, failed and internal orders.
 * Require matching cash movements in both accounts for trade bonuses. */
MEXPORT int navy_trade(void *world, const void *order, void *ship, int sale, void *city) {
    Trade execute = (Trade)(merchant_base() + M_TRADE);
    uint64_t skills = is_vtable(ship, M_SHIP) ? navy_skills(ship) : 0;
    void *owner = NULL, *buyer = NULL;
    int32_t before = 0, opposite = 0;
    int route = 0;
    if ((skills & (NAVY_NEGOTIATOR | NAVY_MERCHANT | NAVY_ROYAL | NAVY_MAGNATE)) &&
        MPTR(ship, 0x20) == world && is_vtable(city, M_CITY) &&
        order && MFIELD(uint8_t, order, 6) != 1 && (owner = treasury(ship))) {
        /* City's +40 owner method is 8ca0, a load from +28. */
        buyer = MPTR(city, 0x28);
        if (is_vtable(buyer, M_PLAYER) && MPTR(buyer, 0x10) == world) {
            before = *navy_balance(owner);
            opposite = *navy_balance(buyer);
            route = MFIELD(uint8_t, ship, 0x279) == M_ROUTE;
        } else owner = NULL;
    }
    int moved = execute(world, order, ship, sale, city);
    if (owner && moved >= M_TON) {
        int64_t delta = (int64_t)*navy_balance(owner) - before;
        int64_t paid = (int64_t)opposite - *navy_balance(buyer);
        if (owner != buyer && paid == delta) {
            int pct = sale ? ((skills & NAVY_MERCHANT) ? 5 : 0) +
                             ((skills & NAVY_ROYAL) ? 10 : 0)
                           : ((skills & NAVY_NEGOTIATOR) ? 5 : 0);
            int64_t cash = sale ? delta : -delta;
            if (cash > 0 && cash <= INT32_MAX)
                navy_credit(ship, (unsigned)(cash * pct / 100));
        }
        /* One service credit per delivery interval, even when unloading
         * multiple holds. Domestic routes qualify too. */
        if (route && sale && (skills & NAVY_MAGNATE) &&
            navy_cooldown(ship, NAVY_MAGNATE, 30000)) navy_credit(ship, 5);
    }
    return moved;
}

/* Only the route's loading/unloading action reaches this call. The native
 * method at 191f0 writes the wait distance to +40 and zeroes velocity. */
MEXPORT void navy_load_wait(void *ship, float duration, int mode, int task, const void *aim) {
    if (is_vtable(ship, M_SHIP) && duration > 0 && (navy_skills(ship) & NAVY_LOADING))
        duration *= 0.75f;
    MMETHOD(Wait, ship, 0x1c8)(ship, duration, mode, task, aim);
}

/* 1bcc4. The following instructions set +44 to 0.01 and clear MOVING.
 * Leave the yard's quote, bill, 5% step and requested HP ceiling alone. */
MEXPORT unsigned navy_yard_wait(void *ship) {
    MFIELD(float, ship, 0x40) = (navy_skills(ship) & NAVY_CARPENTER) ? 0.45f : 0.5f;
    return 0xfffe;
}

static int safe_hull(void *ship) {
    return is_vtable(ship, M_SHIP) && MFIELD(int16_t, ship, 0xc0) > 0 &&
           !(MFIELD(uint16_t, ship, 0x54) & 0x0e) &&
           MFIELD(uint8_t, ship, 0x278) != M_YARD &&
           MFIELD(uint8_t, ship, 0x279) != M_YARD && navy_peace(ship);
}

static int stopped(void *ship) {
    return !MFIELD(uint16_t, ship, 0x278) && !MPTR(ship, 0x98) &&
           MFIELD(float, ship, 0x34) == 0 && MFIELD(float, ship, 0x3c) == 0;
}

static void *spare_wood(void *ship) {
    /* The ship's route object begins at +100. Preserve assigned freight,
     * including a route that is temporarily stopped. */
    if (MPTR(ship, 0x128) || MPTR(ship, 0x138)) return NULL;
    void *figure = MPTR(ship, 0x10);
    int holds = MMETHOD(Count, figure, 0x118)(figure, 0);
    if (holds < 1 || holds > 8) return NULL;
    for (int i = 0; i < holds; ++i) {
        void *slot = (unsigned char *)ship + 0x148 + 0x18 * i;
        if (is_vtable(slot, M_HOLD) && MFIELD(uint8_t, slot, 8) == M_WOOD &&
            MFIELD(uint16_t, slot, 10) >= M_TON) return slot;
    }
    return NULL;
}

/* Use the positive repair path from 1bfdc, avoiding the hit handler
 * (16800 rolls for new fires when crossing HP thresholds). Consume wood
 * with the same hold method as settlement founding, after all checks. */
static int mend(void *source, void *target, void *slot, uint64_t skill,
                unsigned interval, int portion, int ceiling) {
    int hp = MFIELD(int16_t, target, 0xc0);
    int max = MMETHOD(MaxHull, target, 0x128)(target);
    if (max < 100 || max > INT16_MAX || hp >= max * ceiling / 100) return 0;
    int next = hp + max * portion / 100;
    if (next > max * ceiling / 100) next = max * ceiling / 100;
    if (!navy_cooldown(source, skill, interval)) return 0;
    if (slot) MMETHOD(Withdraw, slot, 0x20)(slot, M_TON);
    MFIELD(int16_t, target, 0xc0) = (int16_t)next;
    if (next > max / 2) MFIELD(uint8_t, target, 0xcb) = 0;
    MMETHOD(Refresh, target, 0x148)(target);
    return 1;
}

/* A recipient may have no captain of its own. Also rate-limit by hull,
 * so five shipwrights cannot restore the same ally five times in a tick.
 * No object references are retained for dereferencing after the call. */
typedef struct { uintptr_t world; uint32_t id, at; } YardVisit;
static YardVisit visits[M_MAX_SHIPS];
#ifdef ANNO_NAVY_OVERHAUL
void navy_merchant_begin(void) {
    for (unsigned i=0;i<M_MAX_SHIPS;i++) visits[i]=(YardVisit){0};
}
#endif

static YardVisit *available(void *ship) {
    uintptr_t world = MFIELD(uintptr_t, ship, 0x20);
    uint32_t id = MFIELD(uint32_t, ship, 8), now = navy_now(ship);
    YardVisit *empty = NULL;
    for (unsigned i = 0; i < M_MAX_SHIPS; ++i) {
        YardVisit *v = visits + i;
        if (!v->world || now - v->at >= 15000) {
            if (!empty) empty = v;
        } else if (v->world == world && v->id == id) return NULL;
    }
    return empty;
}

static void assist(void *ship, void *slot) {
    void *owner = MPTR(ship, 0x270), *node = MPTR(owner, 0x2e8), *prev = NULL;
    for (unsigned i = 0; node && i < M_MAX_SHIPS; ++i) {
        if (MPTR(node, 0) != prev) return;
        void *other = MPTR(node, 0x10);
        if (ship != other && is_vtable(other, M_SHIP) && MPTR(other, 0x270) == owner &&
            MPTR(other, 0x20) == MPTR(ship, 0x20) && navy_near(ship, other, 6) &&
            safe_hull(other) && stopped(other)) {
            YardVisit *entry = available(other);
            if (entry && mend(ship, other, slot, NAVY_SHIPWRIGHT, 15000, 5, 100)) {
                *entry = (YardVisit){MFIELD(uintptr_t, other, 0x20),
                                      MFIELD(uint32_t, other, 8), navy_now(other)};
                return;
            }
        }
        prev = node;
        node = MPTR(node, 8);
    }
}

void navy_merchant_tick(void *ship, uint64_t mask) {
    if (!(mask & (NAVY_EMERGENCY | NAVY_MASTER_CARPENTER | NAVY_SHIPWRIGHT)) ||
        !safe_hull(ship)) return;
    if ((mask & NAVY_EMERGENCY) && mend(ship, ship, NULL, NAVY_EMERGENCY, 10000, 1, 25))
        return;
    if (!(mask & (NAVY_MASTER_CARPENTER | NAVY_SHIPWRIGHT)) || !stopped(ship)) return;
    void *slot = spare_wood(ship);
    if (!slot) return;
    if ((mask & NAVY_MASTER_CARPENTER) &&
        mend(ship, ship, slot, NAVY_MASTER_CARPENTER, 10000, 5, 50)) return;
    if ((mask & NAVY_SHIPWRIGHT) && navy_elapsed(ship, NAVY_SHIPWRIGHT) >= 15000)
        assist(ship, slot);
}
