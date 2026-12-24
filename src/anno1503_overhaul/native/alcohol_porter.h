/* 0x33 is WalkWare -> TakeWare -> WalkHomeProd. tBewohnerProduktion
 * returns the same cargo for every index (0x13a40). Use one real cargo
 * and keep the original route, pickup, in-transit save and return jobs. */
_Static_assert(__builtin_offsetof(Tavern, last_tick) == 0x0e, "Tavern clock");
_Static_assert(__builtin_offsetof(Tavern, flags) == 0x10, "Tavern flags");
_Static_assert(__builtin_offsetof(Tavern, workers) == 0x30, "Tavern workers");

typedef void *(*PorterOwner)(void *);
typedef void *(*HirePorter)(Tavern *, u32, void *, u32);
typedef u32 (*PorterWithdraw)(void *, u32, u32);

static u32 porter_room(Tavern *t, u32 good) {
    u32 current = local_stock(t, good);
    u32 limit = capacity(t);
    return current < limit ? limit - current : 0;
}

static int porter_unlocked(u32 good, u32 mask) {
    return good == VODKA || (good == BEER && (mask & BREWERY))
                         || (good == RUM && (mask & DISTILLERY));
}

/* The market and warehouse wildcard supplies this city's goods. Check
 * again at pickup in case the building changed while the porter walked. */
static int porter_storage(Tavern *t, void *source) {
    return source && ((PorterOwner)method(source, 0x38))(source) == t->city &&
           ((ReadSlot)method(source, 0x148))(source, 0) == 0x8e;
}

/* Retain the native one-ton minimum source lot and refill threshold.
 * Round-robin after each delivery, skipping locked or unavailable goods. */
static u32 porter_order(Tavern *t) {
    u32 mask = gates(t);
    for (u32 i = 0; i < 3; ++i) {
        u32 slot = (t->next_drink + i) % 3;
        u32 good = slot == 0 ? VODKA : slot == 1 ? BEER : RUM;
        if (!porter_unlocked(good, mask)) continue;
        u32 held = local_stock(t, good);
        if (held >= capacity(t) || (held >= 256 && held >= (t->activity >> 1))) continue;
        if (record(t->city, good)->stock >= 256) return good;
    }
    return 0;
}

EXPORT void porter_tick(Tavern *t, u32 tick) {
    if ((u16)(tick - t->last_tick) < 5000) return;
    t->last_tick += 5000;
    t->activity = (u16)(t->activity * 31u >> 5);
    /* One active porter owns the free space in this Tavern. Sales while
     * returning can only increase the available room for that load. */
    if ((t->flags & 0x30) || !t->city || !t->definition || t->workers[0] || t->workers[1]) return;
    u32 good = porter_order(t);
    if (!good || !((ReadSlot)method(t->definition, 0x178))(t->definition, 0)) return;
    void *type = ((JobType)method(t->definition, 0x170))(t->definition, 0, 0);
    void *worker = ((HirePorter)method(t, 0x230))(t, 0x33, type, tick);
    if (worker) {
        void *cargo = ((Cargo)method(worker, 0x110))(worker, 0);
        ((SetGood)method(cargo, 0))(cargo, good);
    }
}

/* WalkWare calls +1b0 both to filter possible stops and to choose its
 * cargo at a reachable stop. A search never removes any goods. */
EXPORT int porter_source(Tavern *t, void *source, u32 *chosen) {
    if (!t->city || !porter_storage(t, source)) return -1;
    u32 good = porter_order(t);
    if (!good) return -1;
    if (chosen) *chosen = good;
    return 128;
}

/* At 0x8a5d5, TakeWare has resolved the actual source and released any
 * reservation. Markets use a no-op reservation. The shared job still
 * calls the exact original +158 withdrawal for all other producers. */
EXPORT u32 porter_pickup(void *source, u32 good, u32 requested, void *worker) {
    Tavern *t = ((PorterOwner)method(worker, 0x40))(worker);
    if (method(t, 0x120) == (void *)porter_tick) {
        if (!t->city || !porter_storage(t, source) || !porter_unlocked(good, gates(t))) return 0;
        /* +110 tracks removals in a wrapping 16-bit statistic (0xb4f98).
         * Only actual stock and storage space limit a withdrawal. */
        requested = min_u32(porter_room(t, good), record(t->city, good)->stock);
        if (!requested) return 0;
    }
    return ((PorterWithdraw)method(source, 0x158))(source, good, requested);
}

typedef u32 (*PorterCargoRead)(void *);

/* Production figures are transient. Figure 204 has no serialized WAREN
 * slots, so count an inbound delivery only in the Tavern's save snapshot.
 * There is at most one active porter, but either linked slot may own it. */
static void *porter_cargo(Tavern *t, u32 good, u32 *amount) {
    for (u32 slot = 0; slot < 2; ++slot) {
        void *worker = t->workers[slot];
        if (!worker) continue;
        void *cargo = ((Cargo)method(worker, 0x110))(worker, 0);
        if (!cargo || ((PorterCargoRead)method(cargo, 8))(cargo) != good) continue;
        *amount = ((PorterCargoRead)method(cargo, 0x10))(cargo);
        return cargo;
    }
    return 0;
}

static u16 inbound(Tavern *t, int good) {
    u32 amount = 0;
    porter_cargo(t, good, &amount);
    return (u16)min_u32(amount, porter_room(t, good));
}

/* Only WalkHomeProd's original return callback credits the local stock.
 * The cargo already left city storage. Never charge for it a second time. */
EXPORT u32 porter_deliver(Tavern *t, u32 good, u32 amount) {
    if (!amount || (good != VODKA && good != BEER && good != RUM)) return 0;
    u32 added = min_u32(amount, porter_room(t, good));
    if (added) {
        set_local(t, good, local_stock(t, good) + added);
        t->next_drink = good == VODKA ? 1 : good == BEER ? 2 : 0;
        /* WalkHomeProd normally retains its payload until destruction.
         * Empty it now so a save during teardown never credits it twice. */
        u32 carried = 0;
        void *cargo = porter_cargo(t, good, &carried);
        if (cargo && carried == amount)
            ((PorterCargoRead)method(cargo, 0x28))(cargo);
    }
    return added;
}
