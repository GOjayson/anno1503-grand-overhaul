/* AnnoWelt, History Edition AMD64. navy_combat.py verifies the call sites
 * in the independently fingerprinted stock image. Only the shot and the
 * individual ship change. Figure definitions are shared between players. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <math.h>
#include <string.h>
#include "navy.h"

#define FIELD(type, obj, off) (*(type *)((unsigned char *)(obj) + (off)))
#define METHOD(type, obj, slot) ((type)FIELD(uintptr_t, FIELD(void *, obj, 0), slot))
#define EXPORT __declspec(dllexport)

enum {
    SHIP_PLAYER = 0xee000, RELOAD = 0x13c60, IMPACT = 0x114b0,
    MOVING = 1, SINKING_OR_REMOVED = 6, TURNING = 0x200
};

typedef void (*Reload)(void *, float, int);
typedef int (*Launch)(void *, int, const uint32_t *, const float *, unsigned);
typedef void (*Impact)(void *, void *, int);
typedef void (*SetHP)(void *, int);
typedef int (*MaxHP)(void *);
typedef void *(*Entities)(void *);
typedef void *(*FindEntity)(void *, uint32_t);
typedef int (*Relation)(void *, int, void *);
typedef int (*Fire)(void *, int, const void *, const float *, unsigned);
typedef int (*BuildingHP)(void *, int, int);
typedef float (*Range)(void *, void *);
typedef int (*Order)(void *, void *, unsigned, const void *, unsigned, void *, void *, float);
typedef int (*Aim)(void *, void *, const float *, void *, void *, float *);
typedef int (*Solution)(void *, void *, const float *, void *, void *, unsigned, float *);
typedef int (*Bearing)(void *, const float *, int);
typedef int (*Coast)(void *, int, int, void *, void *, void *, void *);
typedef int (*GetField)(void *, unsigned, void *);

static uintptr_t welt(void) {
    return (uintptr_t)GetModuleHandleW(L"AnnoWelt.dll");
}

static int is_ship(void *actor, uintptr_t base) {
    return actor && FIELD(uintptr_t, actor, 0) == base + SHIP_PLAYER;
}

static int hp(void *ship) {
    return FIELD(int16_t, ship, 0xc0);
}

static int max_hp(void *ship) {
    void *figure = FIELD(void *, ship, 0x10);
    return METHOD(MaxHP, figure, 0x128)(figure);
}

/* Stock automatic target filter, 1aed7..1aefb. Validate the index before
 * the diplomacy lookup at 9a6d0 indexes the owner's relation table. */
int navy_hostile(void *owner, void *other) {
    uintptr_t player = welt() + 0xfabe0;
    if (!owner || !other || owner == other || FIELD(uintptr_t, owner, 0) != player ||
        FIELD(uintptr_t, other, 0) != player || FIELD(unsigned, other, 8) >= 32 ||
        FIELD(void *, owner, 0x10) != FIELD(void *, other, 0x10)) return 0;
    int status = METHOD(Relation, owner, 0x100)(owner, 2, other);
    return status == 2 || status == 3;
}

/* Ropes hit by chain shot belong to the hull, even without a captain.
 * The simulation discards these brief effects on load. Do not write slower
 * velocities into native saves or leave a stale slowdown after expiration.
 * The ship factory and destructor both clear recycled addresses. */
typedef struct { void *ship; uint32_t start; } Rigging;
static Rigging tangled[512];
static unsigned count;

static void untangle(void *ship) {
    for (unsigned i=0; i<count; ++i)
        if (tangled[i].ship == ship) {
            tangled[i] = tangled[--count];
            tangled[count] = (Rigging){0};
            return;
        }
}

/* One ticket per cannonball, including the second round from Double Shot.
 * The native projectile constructor zeroes its mode at 10e69. Launch sets
 * it at 1096f and the dispatcher reads it once, after flight, at 1104c.
 * The private mode deliberately matches none of the damage branches.
 * A ticket can only be used by that projectile and that target. A lost
 * ticket (even 4096 newer balls mid-flight) lands harmlessly in the sea. */
enum { BALL_LIMIT = 4096, ROLLED_MODE = 0x4e560000 };
typedef struct {
    void *shot, *target, *owner;
    uint32_t index, chance, roll;
} Round;
static Round rounds[BALL_LIMIT];
static uint32_t sequence;
static unsigned round_end;

void navy_combat_forget(void *ship) {
    untangle(ship);
    for (unsigned i=0; i<round_end; ++i)
        if (rounds[i].target == ship) rounds[i].target = NULL;
}

static int slowed(void *ship) {
    for (unsigned i=0; i<count; ++i)
        if (tangled[i].ship == ship) {
            if (navy_now(ship) - tangled[i].start < 8000u) return 1;
            untangle(ship);
            break;
        }
    return 0;
}

static void check_pursuit_wait(void *ship);

/* 1c5fd. HE uses the same scheduler for sailing, waits, turns and sinking.
 * Both attack turns (1a463) and route turns (17706) have action 3, but
 * only the latter set flag 0x200. A wait for guns is action 4 (13c92). */
EXPORT float navy_delta(void *ship, unsigned ticks) {
    float time = (float)ticks * 0.2f;
    unsigned flags = FIELD(uint16_t, ship, 0x54);
    if (time > 0 && !(flags & SINKING_OR_REMOVED) && hp(ship) > 0) {
        int slow = count && slowed(ship);
        if (FIELD(uint8_t, ship, 0x48) == 4 && FIELD(float, ship, 0x40) > 0.2f &&
            !(flags & (MOVING | TURNING)) && FIELD(float, ship, 0x44) == 0.01f &&
            !FIELD(float, ship, 0x34) && !FIELD(float, ship, 0x3c))
            check_pursuit_wait(ship);
        if (FIELD(uint8_t, ship, 0x48) == 3 && !FIELD(float, ship, 0x34) &&
            !FIELD(float, ship, 0x3c) && (navy_skills(ship) & NAVY_HELMSMAN))
            time *= 1.20f;
        else if (slow && (flags & (MOVING | TURNING)) == MOVING &&
                 (FIELD(float, ship, 0x34) || FIELD(float, ship, 0x3c)))
            time *= 0.80f;
    }
    return time;
}

/* A second ball uses HE's entire native fire routine, including a fresh
 * muzzle, allocation, shot clock, trajectory, splash and hit credit. This
 * direct nested call runs synchronously on the simulation thread. Only the
 * first ball advances the reload/volley cycle. */
static void *second_ball;

EXPORT int navy_fire(void *ship, int mode, const void *target, const float *aim, unsigned flags) {
    Fire fire = METHOD(Fire, ship, 0x1e0);
    int result = fire(ship, mode, target, aim, flags);
    if (!result || !is_ship(ship, welt()) || second_ball || !target || !aim ||
        (mode != 2 && mode != 4) || hp(ship) <= 0 ||
        !(navy_skills(ship) & NAVY_DOUBLE)) return result;
    if (mode == 2) {
        void *world = FIELD(void *, ship, 0x20);
        void *list = METHOD(Entities, world, 0x148)(world);
        void *victim = METHOD(FindEntity, list, 0x10)(list, *(const uint32_t *)target);
        if (!victim || victim == ship || (is_ship(victim, welt()) && hp(victim) <= 0))
            return result;
    }
    if (navy_cooldown(ship, NAVY_DOUBLE, 20000u)) {
        second_ball = ship;
        fire(ship, mode, target, aim, flags);
        second_ball = NULL;
    }
    return result;
}

/* Original attack-order and aim checks are synchronous. Scope the siege
 * extension to the same owner + figure and coordinate-only order. d43b1
 * tests individual shore tiles and db129 sets the approach radius. Neither
 * the shared figure nor a ship-versus-ship distance is ever modified. */
typedef struct { void *owner, *figure; } Battery;
static Battery siege;

/* Manual orders carry a copy of the position. Scope the actual ship to
 * the synchronous +250 dispatch. Automatic fire passes &ship->position. */
typedef struct { void *ship; const float *point; } FiringWindow;
typedef struct {
    float forward_x, forward_z, offset;
    int rear;
} ApproachLane;
typedef struct {
    void *ship, *receding;
    int aiming, restricted, fallback;
    ApproachLane lane;
} PursuitOrder;
static PursuitOrder chase;
static FiringWindow window;

/* Use HE's registered owner and active ship job. A requested order, a
 * captain assignment or a nearby allied ship does not establish a fleet. */
static int registered_owner(uintptr_t base, void *world, void *owner) {
    void *table = FIELD(void *, world, 0x210);
    if (!table || FIELD(uintptr_t, table, 0) != base + 0xfdbc0 || !owner ||
        FIELD(uintptr_t, owner, 0) != base + 0xfabe0 || FIELD(void *, owner, 0x10) != world)
        return 0;
    unsigned id = FIELD(uint32_t, owner, 8);
    return id < 32 && FIELD(void *, table, 8 + id*8) == owner;
}

static int hunter(uintptr_t base, void *ship, void *world, void *owner, uint32_t target) {
    return is_ship(ship, base) && FIELD(void *, ship, 0x20) == world &&
           FIELD(void *, ship, 0x270) == owner && hp(ship) > 0 &&
           !(FIELD(uint16_t, ship, 0x54) & 0x0e) && FIELD(uint8_t, ship, 0xce) &&
           FIELD(uint8_t, ship, 0x279) == 10 && FIELD(uint32_t, ship, 0x280) == target;
}

static void *moving_enemy(uintptr_t base, void *world, void *owner, uint32_t id) {
    if (!world || !navy_simulation(world) || !registered_owner(base, world, owner)) return NULL;
    void *list = METHOD(Entities, world, 0x148)(world);
    void *target = list ? METHOD(FindEntity, list, 0x10)(list, id) : NULL;
    if (!is_ship(target, base) || FIELD(uint32_t, target, 8) != id ||
        FIELD(void *, target, 0x20) != world || hp(target) <= 0 ||
        (FIELD(uint16_t, target, 0x54) & (MOVING | TURNING | SINKING_OR_REMOVED)) != MOVING ||
        !navy_hostile(owner, FIELD(void *, target, 0x270))) return NULL;
    return target;
}

static int receding(const float *origin, void *target) {
    float dx = FIELD(float, target, 0x28) - origin[0];
    float dz = FIELD(float, target, 0x30) - origin[2];
    return dx*dx + dz*dz >= 25.0f &&
           dx*FIELD(float, target, 0x34) + dz*FIELD(float, target, 0x3c) > 0;
}

/* A stopped or turning target can get underway after HE parks the
 * attacker for a full reload. Resolve the current order afresh before
 * 1c627 consumes that wait. Keep queued paths and the +c6 gun deadline. */
static void check_pursuit_wait(void *ship) {
    uintptr_t base = welt();
    if (!is_ship(ship, base) || !FIELD(uint8_t, ship, 0x278) || FIELD(void *, ship, 0x98)) return;
    void *world = FIELD(void *, ship, 0x20), *owner = FIELD(void *, ship, 0x270);
    uint32_t id = FIELD(uint32_t, ship, 0x280);
    if (!hunter(base, ship, world, owner, id)) return;
    void *target = moving_enemy(base, world, owner, id);
    if (target && receding(&FIELD(float, ship, 0x28), target))
        FIELD(float, ship, 0x40) = 0.2f;
}

/* 16b90 predicts positions a quarter second ahead. A ship pausing for
 * its guns can trigger a detour even when a teammate will pass safely
 * alongside it. Only waive that early warning for a parallel pursuit.
 * The perpendicular gap is the minimum over the entire straight pass. */
static int clear_pass(void *ship, void *other) {
    uintptr_t base = welt();
    if (!is_ship(ship, base) || !is_ship(other, base) ||
        FIELD(uint8_t, ship, 0x279) != 10 || FIELD(uint8_t, other, 0x48) != 4 ||
        (FIELD(uint16_t, ship, 0x54) & (MOVING | TURNING)) != MOVING ||
        (FIELD(uint16_t, other, 0x54) & TURNING) ||
        FIELD(float, other, 0x34) || FIELD(float, other, 0x3c)) return 0;
    float vx = FIELD(float, ship, 0x34), vz = FIELD(float, ship, 0x3c);
    float dx = FIELD(float, other, 0x28) - FIELD(float, ship, 0x28);
    float dz = FIELD(float, other, 0x30) - FIELD(float, ship, 0x30);
    float gap = dz*vx - dx*vz, speed2 = vx*vx + vz*vz;
    if (!(speed2 > 0 && gap*gap >= 2.75f*2.75f*speed2)) return 0;

    void *world = FIELD(void *, ship, 0x20), *owner = FIELD(void *, ship, 0x270);
    uint32_t id = FIELD(uint32_t, ship, 0x280);
    if (!hunter(base, ship, world, owner, id) || !hunter(base, other, world, owner, id)) return 0;
    void *target = moving_enemy(base, world, owner, id);
    if (!target) return 0;
    float tx = FIELD(float, target, 0x34), tz = FIELD(float, target, 0x3c);
    float forward = vx*tx + vz*tz, cross = vx*tz - vz*tx;
    return forward > 0 && fabsf(cross) <= 0.001f*forward &&
           (FIELD(float, target, 0x28) - FIELD(float, other, 0x28))*tx +
           (FIELD(float, target, 0x30) - FIELD(float, other, 0x30))*tz > 0;
}

/* 16d75. Retain every other conflict and every native obstacle entry,
 * including the passing ship if another obstacle requires a detour. */
EXPORT void navy_conflict(void *ship, void *other, void *obstacles) {
    if (!clear_pass(ship, other)) ++FIELD(uint32_t, obstacles, 0xc08);
}

static int track_index(float dx, float dz, float vx, float vz) {
    float side = (dz*vx - dx*vz)*8;
    return (int)(side + (side < 0 ? -0.5f : 0.5f));
}

/* Take one snapshot per failed firing decision, never per candidate.
 * Rank across the enemy's course so wings don't exchange sides. In a
 * column the leading ship keeps the middle and followers fan out.
 * Quantize to eighths of a tile to absorb diagonal floating-point noise. */
static void choose_lane(void *world, void *owner, void *ship, void *target, uintptr_t base) {
    if (!registered_owner(base, world, owner)) return;
    float vx = FIELD(float, target, 0x34), vz = FIELD(float, target, 0x3c);
    float speed = sqrtf(vx*vx + vz*vz);
    if (!(speed > 0)) return;
    vx /= speed;
    vz /= speed;
    float x = FIELD(float, target, 0x28), z = FIELD(float, target, 0x30);
    float dx = FIELD(float, ship, 0x28) - x, dz = FIELD(float, ship, 0x30) - z;
    float behind = -(dx*vx + dz*vz);
    if (!(behind > 0 && dx*dx + dz*dz <= 32*32)) return;
    int track = track_index(dx, dz, vx, vz);
    uint32_t id = FIELD(uint32_t, target, 8);
    int n = 0, left = 0, tied = 0, ahead = 0, walked = 0, found = 0;
    void *prev = NULL, *node = FIELD(void *, owner, 0x2e8);
    for (; node; prev = node, node = FIELD(void *, node, 8)) {
        if (++walked > 512 || FIELD(void *, node, 0) != prev) return;
        void *other = FIELD(void *, node, 0x10);
        if (!hunter(base, other, world, owner, id)) continue;
        float ox = FIELD(float, other, 0x28) - x, oz = FIELD(float, other, 0x30) - z;
        float back = -(ox*vx + oz*vz);
        if (!(back > 0 && ox*ox + oz*oz <= 32*32)) continue;
        found += other == ship;
        ++n;
        int row = track_index(ox, oz, vx, vz);
        if (row < track) ++left;
        if (row == track) {
            ++tied;
            if (back < behind || (back == behind &&
                FIELD(uint32_t, other, 8) < FIELD(uint32_t, ship, 8))) ++ahead;
        }
    }
    if (prev != FIELD(void *, owner, 0x2f0) || found != 1 || n < 2) return;
    /* Visit slots from the middle out, taking only those belonging to
     * this tied column. This is independent of the roster's list order. */
    for (int i = 0; i < n; ++i) {
        int rank = (n-1)/2 + (i%2 ? (i+1)/2 : -i/2);
        if (rank < left || rank >= left+tied) continue;
        if (ahead) { --ahead; continue; }
        int lane, rear = 0;
        if (n <= 5) {
            lane = 3*rank - 3*(n-1)/2;
            if (!(n%2) && lane < 0) --lane;
        } else if (rank == 0 || rank == n-1) {
            lane = rank ? 6 : -6;
        } else {
            /* Keep the two wings clear. Extra ships trail the three
             * inner lanes within gun range, with HE handling occupancy. */
            int column = (3*(rank-1)+1)/(n-2);
            lane = 3*(column-1);
            rear = rank > 1 && (3*(rank-2)+1)/(n-2) == column;
        }
        chase.lane = (ApproachLane){vx, vz, (float)lane, rear};
        return;
    }
}

static Battery battery(void *ship) {
    if (navy_skills(ship) & NAVY_SIEGE)
        return (Battery){FIELD(void *, ship, 0x270), FIELD(void *, ship, 0x10)};
    return (Battery){0};
}

EXPORT int navy_attack_order(void *world, void *actor, unsigned mode, const void *target,
                             unsigned action, void *path, void *extra, float margin) {
    /* r9 = &ship->target at 1b9a7, mode 4 is a building attack. */
    Battery prior = siege;
    PursuitOrder previous = chase;
    FiringWindow outer = window;
    chase = (PursuitOrder){0};
    if (mode == 2 && action == 3 && target)
        chase.ship = (void *)((uintptr_t)target - 0x280);
    window = (FiringWindow){0};
    siege = mode == 4 ? battery((void *)((uintptr_t)target - 0x280)) : (Battery){0};
    Order order = METHOD(Order, world, 0x250);
    int result = order(world, actor, mode, target, action, path, extra, margin);
    /* A headland or harbour can make a closer approach impossible. On
     * no-route (-2), HE has not yet allocated or assigned any segments.
     * Retry once with its usual stopping distance, never after a shot. */
    if (result == -2 && chase.restricted) {
        chase.fallback = 1;
        result = order(world, actor, mode, target, action, path, extra, margin);
    }
    /* HE parks the ship for a whole reload at 13c7f, then for up to
     * another second per check at d9b87. Recheck a retreating target
     * promptly. The independent gun deadline at +c6 stays untouched.
     * Keep a positive wait so the movement scheduler consumes time. */
    if (result == 2 && chase.aiming && chase.receding &&
        FIELD(uint8_t, chase.ship, 0x48) == 4 && FIELD(float, chase.ship, 0x40) > 0.2f)
        FIELD(float, chase.ship, 0x40) = 0.2f;
    siege = prior;
    chase = previous;
    window = outer;
    return result;
}

/* HE's ship approach search (d38d0) tests hypothetical firing positions.
 * Sailing to the first tile at maximum range repeatedly aims at water
 * the merchant has left. Ask the same pathfinder for a closer position.
 * Only the path search uses this threshold. Actual gun range is unchanged. */
EXPORT int navy_approach(void *world, void *target, const float *origin, void *figure,
                         void *owner, unsigned flags, float *out) {
    int ok = METHOD(Solution, world, 0x2e0)(world, target, origin, figure, owner, flags, out);
    if (ok && !flags && chase.receding && target == chase.receding &&
        !chase.aiming && !chase.fallback && FIELD(void *, chase.ship, 0x20) == world &&
        FIELD(void *, chase.ship, 0x10) == figure && FIELD(void *, chase.ship, 0x270) == owner) {
        float dx = FIELD(float, target, 0x28) - origin[0];
        float dz = FIELD(float, target, 0x30) - origin[2];
        ApproachLane lane = chase.lane;
        if (lane.forward_x || lane.forward_z) {
            float side = dx*lane.forward_z - dz*lane.forward_x;
            float back = dx*lane.forward_x + dz*lane.forward_z;
            /* Half the spacing between rows of tile centres, including
             * diagonal tracks. Native gun and occupancy checks still apply. */
            float tolerance = 0.501f * fmaxf(fabsf(lane.forward_x), fabsf(lane.forward_z));
            if (fabsf(side - lane.offset) <= tolerance &&
                back >= (lane.rear ? 5.0f : 0.0f) &&
                back <= (lane.rear ? 6.5f : 4.5f) &&
                dx*dx + dz*dz <= 7.25f*7.25f) return ok;
            chase.restricted = 1;
            return 0;
        }
        /* Once alongside the target's track, keep the current lateral
         * offset. Even a single diagonal tile can cost the next shot.
         * Compare perpendicular distances without normalizing velocity.
         * The ordinary search is still available if the lane is blocked. */
        float vx = FIELD(float, target, 0x34), vz = FIELD(float, target, 0x3c);
        float sx = origin[0] - FIELD(float, chase.ship, 0x28);
        float sz = origin[2] - FIELD(float, chase.ship, 0x30);
        float speed2 = vx*vx + vz*vz;
        float track = (sx + dx)*vz - (sz + dz)*vx;
        float drift = sx*vz - sz*vx;
        if (dx*dx + dz*dz > 4.5f * 4.5f ||
            (track*track <= 9.0f*speed2 && drift*drift > 0.18f*speed2)) {
            chase.restricted = 1;
            return 0;
        }
    }
    return ok;
}

/* +328 returns 3 for an invalid target, 2 for a usable solution, or 0
 * when +2e0 rejects the projected position. Keep a working native lead.
 * Only on the last result, retry the same gun, muzzle and terrain checks
 * with the prediction bit cleared. A failed retry leaves the original
 * approach point intact. This is independent of captain training. */
static int moving_aim(void *world, void *target, const float *origin, void *figure,
                      void *owner, float *out, void *ship, int manual) {
    int status = METHOD(Aim, world, 0x328)(world, target, origin, figure, owner, out);
    window = (FiringWindow){0};
    if ((status != 0 && status != 2) || !ship || !target || !out || ship == target ||
        !navy_simulation(world)) return status;
    uintptr_t base = welt();
    if (!is_ship(ship, base) || !is_ship(target, base) ||
        FIELD(void *, ship, 0x20) != world || FIELD(void *, target, 0x20) != world ||
        FIELD(void *, ship, 0x10) != figure || FIELD(void *, ship, 0x270) != owner ||
        !FIELD(uint8_t, ship, 0xce) || hp(ship) <= 0 || hp(target) <= 0 ||
        (FIELD(uint16_t, ship, 0x54) & SINKING_OR_REMOVED) ||
        (FIELD(uint16_t, target, 0x54) & (MOVING | TURNING | SINKING_OR_REMOVED)) != MOVING ||
        !(FIELD(float, target, 0x34) || FIELD(float, target, 0x3c)) ||
        (manual && (FIELD(uint8_t, ship, 0x279) != 10 ||
                    FIELD(uint32_t, ship, 0x280) != FIELD(uint32_t, target, 8))) ||
        !navy_hostile(owner, FIELD(void *, target, 0x270))) return status;
    if (manual && receding(origin, target)) chase.receding = target;
    if (status == 0) {
        float current[3];
        if (!METHOD(Solution, world, 0x2e0)(world, target, origin, figure, owner, 1, current)) {
            if (manual && chase.receding && !chase.fallback)
                choose_lane(world, owner, ship, target, base);
            return status;
        }
        memcpy(out, current, sizeof current);
    }
    if (manual) chase.aiming = 1;
    window = (FiringWindow){ship, out};
    return 2;
}

EXPORT int navy_pursuit_aim(void *world, void *target, const float *origin,
                            void *figure, void *owner, float *out) {
    return moving_aim(world, target, origin, figure, owner, out, chase.ship, 1);
}

EXPORT int navy_auto_aim(void *world, void *target, const float *origin,
                         void *figure, void *owner, float *out) {
    /* 1b0e0..1b108. The automatic target search has already selected it. */
    void *ship = (void *)((uintptr_t)origin - 0x28);
    return moving_aim(world, target, origin, figure, owner, out, ship, 0);
}

/* d9b1a and 1b19c immediately consume the successful aim on this thread.
 * Don't stop for repeated one-step turns while the target sails away.
 * HE still chooses the muzzle and checks the reload before firing. */
EXPORT int navy_bearing(void *ship, const float *point, int broadside) {
    FiringWindow ready = window;
    window = (FiringWindow){0};
    if (broadside == 1 && ship == ready.ship && point == ready.point) return 0;
    return METHOD(Bearing, ship, 0x210)(ship, point, broadside);
}

EXPORT int navy_check_shore(void *world, int x, int z, void *origin, void *figure,
                            void *owner, void *out) {
    /* r9 = &ship->position at 15eb3. */
    Battery prior = siege;
    siege = battery((void *)((uintptr_t)origin - 0x28));
    int result = METHOD(Coast, world, 0x318)(world, x, z, origin, figure, owner, out);
    siege = prior;
    return result;
}

EXPORT float navy_range(void *owner, void *figure) {
    float range = METHOD(Range, owner, 0x1f8)(owner, figure);
    if (owner == siege.owner && figure == siege.figure && range > 0) range += 1;
    return range;
}

/* 495a4..495d8. The first two bytes of each eight-byte island cell are
 * the building definition ID. Only HE WACHTURM and KANONENTURM qualify. */
static int tower(void *island, int x, int z) {
    int col = x - FIELD(uint16_t, island, 8);
    int row = z - FIELD(uint16_t, island, 10);
    unsigned width = FIELD(uint16_t, island, 12);
    void *tiles = FIELD(void *, island, 16);
    if (!tiles || (unsigned)col >= width || (unsigned)row >= FIELD(uint16_t, island, 14))
        return 0;
    switch (FIELD(uint16_t, tiles, 8ull * ((unsigned)row * width + (unsigned)col))) {
    case 2227: case 2229: case 2230: case 2231: case 2246: case 2247: case 3862:
        return 1;
    default: return 0;
    }
}

/* 113b6. HE subtracts the ordinary projectile damage at 113d4, then
 * clamps to zero. Account for the extra amount on the struck tile only. */
EXPORT int navy_shore(void *island, int x, int z, void *shot) {
    int current = METHOD(BuildingHP, island, 0x1a8)(island, x, z);
    int damage = FIELD(int, shot, 0xf8);
    void *ship = FIELD(void *, shot, 0x108);
    if (current > 0 && damage > 0 && damage <= UINT16_MAX && is_ship(ship, welt()) &&
        FIELD(void *, shot, 0x88) == FIELD(void *, ship, 0x270)) {
        uint64_t skills = navy_skills(ship);
        unsigned extra = (skills & NAVY_SHORE) ? 15 : 0;
        if ((skills & NAVY_HARBOUR) && tower(island, x, z)) extra += 25;
        current -= (int)(damage * extra / 100u);
    }
    return current;
}

/* 15fdb. The engine has already accounted for installed guns, including
 * its single-gun special case. Keep the 16-bit deadline and wait mode in
 * the original scheduler so both wrap and order handling remain native. */
EXPORT void navy_reload(void *ship, float seconds, int wait) {
    uintptr_t base = welt();
    if (ship == second_ball) return;
    if (is_ship(ship, base)) {
        uint64_t skills = navy_skills(ship);
        if (skills & NAVY_GUNNERS) seconds *= 0.90f;
        else if (skills & NAVY_DRILL) seconds *= 0.95f;
        if (skills & NAVY_VOLLEY) seconds *= navy_volley(ship) % 3 == 2 ? 1.20f : 0.75f;
        if (navy_allies(ship, 8) & NAVY_ADMIRAL) seconds *= 0.95f;
        navy_battle(ship);
    }
    ((Reload)(base + RELOAD))(ship, seconds, wait);
}

/* 1c555. Retain the game's integer cargo and hull calculations. Apply the
 * hull-class ratio only at the final float store, so e.g. 4.3/3.0 never
 * rounds to a whole percent. HE uses +4c * +50 for each new sailing leg
 * (1771d). Reloads, turning, wake animations and figure data stay separate. */
EXPORT float navy_speed(void *ship, int cargo_percent) {
    int maximum = max_hp(ship);
    if (maximum <= 0) return cargo_percent * 0.01f;
    int current = hp(ship);
    uint64_t skills = current > 0 ? navy_skills(ship) : 0;
    if ((skills & NAVY_CARGO) && cargo_percent < 100)
        cargo_percent += (100 - cargo_percent) / 2;
    int health_percent = 65 + 35 * current / maximum;
    if ((skills & NAVY_RUDDER) && health_percent < 100)
        health_percent += (100 - health_percent) / 2;
    int percent = cargo_percent * health_percent / 100;
    if (skills & (NAVY_RIGGING | NAVY_NAVIGATOR | NAVY_EXPLORER))
        percent = (int)(navy_sail(ship, (float)percent) + 0.5f);
    float factor = percent * 0.01f;
    uint32_t type = FIELD(uint32_t, FIELD(void *, ship, 0x10), 8);
    if (navy_simulation(FIELD(void *, ship, 0x20))) {
        switch (type) {
        case 1504: return factor * (46.0f / 36.0f); /* small warship */
        case 1506: return factor * (43.0f / 30.0f); /* medium warship */
        case 1501: return factor * (39.0f / 32.0f); /* large warship */
        }
    }
    return factor;
}

static void *struck;
#ifdef ANNO_NAVY_OVERHAUL
void navy_combat_begin(void) {
    count=round_end=sequence=0;
    memset(rounds,0,sizeof rounds);
    struck=second_ball=NULL;
    siege=(Battery){0};
    chase=(PursuitOrder){0};
    window=(FiringWindow){0};
}
#endif

/* 1a4b5. Incoming damage is already adjusted for the owner's defenses.
 * Check HP before the hit. Integer rounding retains at least one point
 * of damage. The native setter handles fires, slowdown and sinking. */
EXPORT void navy_damage(void *ship, int next) {
    int current = hp(ship);
    if (current > 0 && next < current) {
        uint64_t skills = navy_skills(ship);
        navy_battle(ship);
        if ((skills & NAVY_BULKHEADS) && current * 10 < max_hp(ship) * 3)
            next += (int)(((int64_t)current - next) / 5);
        /* Rescue a lethal projectile hit. Scuttling and order cleanup
         * never enter the impact scope. Spend at most one rescue. */
        if (ship == struck && next <= 0) {
            if ((skills & NAVY_UNSINKABLE) && navy_cooldown(ship, NAVY_UNSINKABLE, 90000u))
                next = 1 + (max_hp(ship) - 1) / 10;
            else if ((skills & NAVY_LAST_STAND) && navy_cooldown(ship, NAVY_LAST_STAND, 120000u))
                next = 1;
        }
    }
    METHOD(SetHP, ship, 0x130)(ship, next);
}

/* 1c67d. The movement loop has just applied a step and still holds the
 * clamped distance in xmm3. The same loop handles turning and wait timers.
 * Count changes in fixed-point *remaining* distance so splitting a segment
 * across multiple simulation updates does not create extra XP. */
EXPORT float navy_travel(void *ship, float step) {
    float before = FIELD(float, ship, 0x40);
    float after = before - step;
    FIELD(float, ship, 0x40) = after;
    unsigned flags = FIELD(uint16_t, ship, 0x54);
    if ((flags & (MOVING | SINKING_OR_REMOVED | TURNING)) == MOVING &&
        before > 0 && before <= 2 && step > 0 && after >= 0 && hp(ship) > 0 &&
        (FIELD(float, ship, 0x34) != 0 || FIELD(float, ship, 0x3c) != 0)) {
        unsigned delta = (unsigned)(before * SAIL_UNITS_PER_TILE + 0.5f) -
                         (unsigned)(after * SAIL_UNITS_PER_TILE + 0.5f);
        if (delta) navy_miles(ship, delta);
    }
    return after;
}

/* d5a70..d5a8d. On iteration exhaustion HE leaves the windup-only point
 * instead of the flight estimate. Recognize this specific fallback at
 * the ship's launch, after HE has already chosen the gun and target.
 *
 * The ship moves by velocity * .2 per time unit (1c608), the projectile
 * at figure speed * 100 * .01 (10be6,10f09) after a separate .01 clock
 * windup. Solve |p + v*t| = speed*t in the horizontal plane. This is a
 * straight-sailing estimate. Turns and discrete impact updates still
 * matter. Keep native height, splash radius, falloff and impact time. */
static int intercept(void *shot, void *target, void *ship, const float *aim,
                     float *out) {
    void *projectile = FIELD(void *, shot, 0x50);
    void *figure = FIELD(void *, ship, 0x10);
    void *world = FIELD(void *, ship, 0x20);
    unsigned flags = FIELD(uint16_t, target, 0x54);
    if (!projectile || !figure || !world || world != FIELD(void *, target, 0x20) ||
        (flags & (MOVING | SINKING_OR_REMOVED | TURNING)) != MOVING || hp(target) <= 0)
        return 0;

    float x = FIELD(float, target, 0x28), z = FIELD(float, target, 0x30);
    float dx = FIELD(float, target, 0x34), dz = FIELD(float, target, 0x3c);
    float native_lead = FIELD(float, projectile, 0x3c) * 100.0f;
    if (!(fabsf(aim[0] - (x + dx * native_lead)) <= 0.0005f &&
          fabsf(aim[2] - (z + dz * native_lead)) <= 0.0005f))
        return 0;

    double speed = FIELD(float, projectile, 0x14);
    double radius = FIELD(float, projectile, 0x18);
    double range = FIELD(float, figure, 0x18);
    double motion = count && slowed(target) ? 0.16 : 0.2;
    double vx = dx * motion, vz = dz * motion;
    double a = speed * speed - vx * vx - vz * vz;
    if (!(speed > 0 && radius > 0 && range > 0 && native_lead > 0 && a > 0))
        return 0;

    /* The lead in the fallback uses projectile data. The actual delay
     * comes from the firing ship (162dc, 10950). The clock can round up
     * at windup expiry and flight completion. A third visit evaluates
     * splash (10f11..10f84). Entity visits are staggered (c43dc..c447f).
     * Center these three uncertainties over the tested 0..60 clock units
     * per visit. This is a prediction, not a limit on the game clock. */
    const double half_window = 3.0 * 60.0 / 2.0;
    double windup = FIELD(float, shot, 0xe4) * 100.0;
    double v2 = vx * vx + vz * vz;
    if (!(windup > 0 && v2 * half_window * half_window < radius * radius))
        return 0;
    double delay = windup + half_window;
    double mx = FIELD(float, shot, 0x14), mz = FIELD(float, shot, 0x1c);
    double sx = aim[0] - mx, sz = aim[2] - mz;
    double arrival = delay + sqrt(sx * sx + sz * sz) / speed;
    double ex = x + vx * arrival - aim[0], ez = z + vz * arrival - aim[2];
    if (!(ex * ex + ez * ez > radius * radius))
        return 0; /* Keep any stock shot expected to land inside splash. */

    double px = x + vx * delay - mx, pz = z + vz * delay - mz;
    double b = px * vx + pz * vz, c = px * px + pz * pz;
    double t = (b + sqrt(b * b + a * c)) / a;
    double nx = mx + px + vx * t, nz = mz + pz + vz * t;
    if (!(t > 0 && t * speed <= range &&
          nx >= 0 && nx < FIELD(uint32_t, world, 0x1d8) &&
          nz >= 0 && nz < FIELD(uint32_t, world, 0x1dc)))
        return 0;
    out[0] = (float)nx;
    out[1] = aim[1];
    out[2] = (float)nz;
    return 1;
}

/* Simulation-thread draws independent of HE's random stream. Mix the
 * per-ball serial with the world clock so even simultaneous shots differ.
 * Multiply-high maps a 32-bit sample to the half-open interval [0,100). */
static unsigned draw(uint32_t serial, uint32_t tick) {
    uint32_t x = serial * 0x9e3779b9u + tick;
    x = (x ^ (x >> 16)) * 0x7feb352du;
    x = (x ^ (x >> 15)) * 0x846ca68bu;
    x ^= x >> 16;
    return (unsigned)(((uint64_t)x * 100) >> 32);
}

static void wide(void *shot, void *world, unsigned roll, float *point) {
    /* A miss should also look like one. Offset across the line of fire,
     * avoiding invalid map coordinates and a near-zero flight distance. */
    float dx = point[0] - FIELD(float, shot, 0x14);
    float dz = point[2] - FIELD(float, shot, 0x1c);
    float length = sqrtf(dx*dx + dz*dz);
    if (!(length > 0.01f)) return;
    float side = (roll & 1 ? 1.5f : -1.5f) / length;
    float x = point[0] + dz * side, z = point[2] - dx * side;
    if (x >= 0 && x < FIELD(uint32_t, world, 0x1d8) &&
        z >= 0 && z < FIELD(uint32_t, world, 0x1dc)) {
        point[0] = x;
        point[2] = z;
    }
}

/* 16351. Mode 2 identifies an entity by its native index. Only actual
 * ship-on-ship fire uses the new rule. Aim affects the arc and timing
 * but never constitutes a second accuracy check. */
EXPORT int navy_launch(void *shot, int mode, const uint32_t *index,
                       const float *aim, unsigned flags) {
    uintptr_t base = welt();
    void *ship = FIELD(void *, shot, 0x108);
    if (is_ship(ship, base)) {
        int damage = FIELD(int, shot, 0xf8);
        uint64_t skills = navy_skills(ship);
        if (damage > 0 && damage <= UINT16_MAX) {
            int bonus = (skills & NAVY_CANNONEERS) ? 15 : 0;
            void *figure = FIELD(void *, ship, 0x10);
            if (figure && FIELD(uint32_t, figure, 8) == 1504 &&
                (navy_allies(ship, 8) & NAVY_WOLFPACK)) bonus += 15;
            FIELD(int, shot, 0xf8) = damage * (100 + bonus) / 100;
        }
        void *world = FIELD(void *, shot, 0x48);
        if (mode == 2 && index && aim && world && world == FIELD(void *, ship, 0x20) &&
            navy_simulation(world)) {
            void *list = METHOD(Entities, world, 0x148)(world);
            void *target = METHOD(FindEntity, list, 0x10)(list, *index);
            void *owner = FIELD(void *, shot, 0x88);
            if (is_ship(target, base) && target != ship && hp(target) > 0 &&
                FIELD(void *, target, 0x20) == world && owner &&
                FIELD(void *, ship, 0x270) == owner &&
                FIELD(void *, target, 0x270) && FIELD(void *, target, 0x270) != owner &&
                damage > 0 && damage <= UINT16_MAX) {
                unsigned chance = 70 + (skills & NAVY_AIM ? 10 : 0)
                                     + (skills & NAVY_MARKSMAN ? 10 : 0);
                uint32_t serial = ++sequence;
                unsigned roll = draw(serial, FIELD(uint32_t, world, 0x1fc));
                float point[3] = {aim[0], aim[1], aim[2]};
                intercept(shot, target, ship, aim, point);
                if (roll >= chance) wide(shot, world, roll, point);
                int ok = METHOD(Launch, shot, 0x1e0)(shot, mode, index, point, flags);
                if (ok && FIELD(void *, shot, 0xf0) == target) {
                    unsigned slot = serial % BALL_LIMIT;
                    rounds[slot] = (Round){shot, target, FIELD(void *, target, 0x270),
                                           *index, chance, roll};
                    if (round_end <= slot) round_end = slot + 1;
                    FIELD(uint32_t, shot, 0xfc) = ROLLED_MODE + slot;
                    navy_trial("fire,%u,%u,%u,%u,%u\n", FIELD(uint32_t, world, 0x1fc),
                               FIELD(uint32_t, ship, 8), *index, chance, roll);
                }
                return ok;
            }
        }
    }
    return METHOD(Launch, shot, 0x1e0)(shot, mode, index, aim, flags);
}

/* 11129 and 112d1 also serve non-naval shots. Only credit actual lost HP
 * on a ship hostile at impact. HE nulls the shooter on death. A fatal hit
 * starts the native sinking animation before eventual actor destruction. */
EXPORT void navy_impact(void *shot, void *target, int damage) {
    uintptr_t base = welt();
    void *ship = FIELD(void *, shot, 0x108);
    void *owner = FIELD(void *, shot, 0x88);
    int before = 0, pirate = 0, chain = 0;
    uint64_t skills = 0;
    if (damage > 0 && owner && is_ship(ship, base) && is_ship(target, base) &&
        FIELD(void *, ship, 0x270) == owner && hp(ship) > 0 && hp(target) > 0 &&
        navy_hostile(owner, FIELD(void *, target, 0x270))) {
        before = hp(target);
        skills = navy_skills(ship);
        chain = !!(skills & NAVY_CHAIN);
        if (skills & (NAVY_BOUNTY | NAVY_PIRATE)) {
            void *enemy = FIELD(void *, target, 0x270);
            pirate = FIELD(uint16_t, enemy, 0x9c) == 15 &&
                     FIELD(uint16_t, enemy, 0x9e) == 11 &&
                     !memcmp((unsigned char *)enemy + 0x68, "PIRAT01", 8);
            if (pirate && (skills & NAVY_PIRATE) && damage <= UINT16_MAX)
                damage = damage * 110 / 100;
        }
    }
    void *prior = struck;
    struck = target;
    ((Impact)(base + IMPACT))(shot, target, damage);
    struck = prior;
    if (before > 0 && hp(target) < before) {
        navy_xp(ship, hp(target) <= 0 ? 25 : 5);
        if (hp(target) <= 0) {
            if (pirate && (skills & NAVY_BOUNTY)) navy_credit(ship, 150);
        } else if (chain) {
            untangle(target);
            if (count < sizeof tangled / sizeof tangled[0])
                tangled[count++] = (Rigging){target, navy_now(target)};
        }
    }
}

/* 10fab. HE has completed the muzzle delay and flight. Resolve the saved
 * entity index again BEFORE accessing any target fields. Address reuse is
 * invalidated separately by both ship factory and destruction hooks.
 * Retain HE's owner defenses, kill counters, impact effects and retirement.
 * Never run a second area attack at the previous location on a hit or miss. */
EXPORT int navy_splash(void *shot, unsigned field, void *out) {
    void *figure = FIELD(void *, shot, 0x50);
    unsigned slot = FIELD(uint32_t, shot, 0xfc) - ROLLED_MODE;
    if (slot < BALL_LIMIT && rounds[slot].shot == shot) {
        Round ball = rounds[slot];
        rounds[slot] = (Round){0};
        while (round_end && !rounds[round_end-1].shot) --round_end;
        void *world = FIELD(void *, shot, 0x48);
        void *target = NULL;
        if (ball.target && ball.target == FIELD(void *, shot, 0xf0) &&
            world && navy_simulation(world)) {
            void *list = METHOD(Entities, world, 0x148)(world);
            if (list) target = METHOD(FindEntity, list, 0x10)(list, ball.index);
        }
        int valid = target && target == ball.target && is_ship(target, welt()) &&
                    FIELD(void *, target, 0x20) == world && FIELD(void *, target, 0x10) &&
                    FIELD(void *, target, 0x270) == ball.owner &&
                    ball.owner != FIELD(void *, shot, 0x88) &&
                    !(FIELD(uint16_t, target, 0x54) & 0xc6) && hp(target) > 0;
        int before = valid ? hp(target) : 0;
        if (valid && ball.roll < ball.chance) {
            /* The drawn shot may lag or the ship may have turned. Place
             * the final impact effect at the hull that took the damage. */
            FIELD(float, shot, 0x2c) = FIELD(float, target, 0x28);
            FIELD(float, shot, 0x34) = FIELD(float, target, 0x30);
            navy_impact(shot, target, FIELD(int, shot, 0xf8));
        }
        void *owner = FIELD(void *, shot, 0x88);
        if (world && owner)
            navy_trial("shot,%u,%u,%u,%u,%u,%u,%d,%d\n", FIELD(uint32_t, world, 0x1fc),
                       FIELD(uint32_t, owner, 8), ball.index, ball.chance, ball.roll,
                       (unsigned)valid, before, valid ? hp(target) : 0);
    }
    return METHOD(GetField, figure, 0x98)(figure, field, out);
}
