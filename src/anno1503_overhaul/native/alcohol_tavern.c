/* History Edition Tavern and small farm, offline Food development build.
 * A resident carries WIRTSHAUS home. A porter carries one physical good. */
#define EXPORT __declspec(dllexport)
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef __UINTPTR_TYPE__ uptr;
typedef struct { u32 tag, pad; uptr value; u8 extra[112]; } Value;

enum { VODKA = 29, BEER = 54, RUM = 55, TAVERN = 76 };
enum { PIONEER = 0, SETTLER, CITIZEN, MERCHANT, ALL = 255 };
enum { BREWERY = 1u << 10, DISTILLERY = 1u << 12 };
#include "alcohol_prices.h"

typedef struct {
    void *vtable;
    u8 prefix[6];
    u16 last_tick;
    u8 flags, padding[3];
    u16 phases;
    u8 unused, next_drink;
    void *city;
    void *definition;
    u16 vodka, activity, beer, rum;
    void *workers[2];
} Tavern;
typedef struct { u32 stock; u16 sold, pad, removed, tail; } Ledger;
typedef struct { u32 vodka, beer, rum; } Stock;
#include "alcohol_fulfillment.h"

/* The three tBewohnerZivilist cargo slots have a four-byte aligned gap.
 * The ordinary worker still carries good 76 and the real service amount.
 * Only the house hand-in credits the accompanying drink mix. */
typedef struct {
    void *vtable;
    u8 good, pad;
    u16 amount;
    u32 mix;
} ResidentCargo;
_Static_assert(__builtin_offsetof(ResidentCargo, mix) == 12 && sizeof(ResidentCargo) == 16,
               "Resident cargo layout");
_Static_assert(__builtin_offsetof(Tavern, phases) == 0x14, "Tavern padding");
_Static_assert(__builtin_offsetof(Tavern, vodka) == 0x28, "Tavern stock");
_Static_assert(__builtin_offsetof(Tavern, workers) == 0x30 && sizeof(Tavern) == 0x40, "Tavern layout");
_Static_assert(sizeof(Ledger) == 12 && sizeof(Value) == 128, "City layout");

typedef void *(*GetProfile)(void *);
typedef void (*GetProperty)(void *, u32, Value *, u32);
typedef u32 (*Sale)(void *, u32, u32, u32, u32);
typedef u32 (*Serve)(Tavern *, u32, u32, u32);

int _DllMainCRTStartup(void *module, u32 reason, void *reserved) {
    (void)module; (void)reason; (void)reserved;
    return 1;
}

static void *method(void *object, u32 offset) {
    if (!object || !*(void ***)object) return 0;
    return (*(void ***)object)[offset / sizeof(void *)];
}

static u32 min_u32(u32 a, u32 b) { return a < b ? a : b; }

static Ledger *record(void *city, u32 good) {
    return (Ledger *)((u8 *)city + 0x478) + good;
}

/* The 0x3260-byte tStadt ends with ten pointers and a four-byte count
 * at 0x3258. Use the four bytes of final alignment padding. The constructor
 * clears it alongside that count. At most three 16-bit sales totals fit.
 * These are units already sold, never extra stock or extra service. */
static u32 *large_sales(void *city) {
    return (u32 *)((u8 *)city + 0x325c);
}

static int drink(u32 good) {
    return good == VODKA || good == BEER || good == RUM;
}

/* Keep the 56 native eight-byte city stock records and whole-tonne
 * quantities. Only the three drink records use their zero high dword.
 * Each carries a tag, six of the 18 large-sale bits and its own sold
 * count. Untagged old saves have no pending revenue to restore. */
static u32 sale_shift(u32 good) {
    return good == VODKA ? 0 : good == BEER ? 6 : 12;
}

#define SALES_TAG 0xd5c00000u
EXPORT uptr city_stock_save(void *city, u32 good) {
    const Ledger *entry = record(city, good);
    u32 stock = good | ((u32)(u16)(entry->stock >> 8) << 16);
    if (!drink(good)) return stock;
    u32 part = (*large_sales(city) >> sale_shift(good)) & 63u;
    if (!part && !entry->sold) return stock;
    return stock | ((uptr)(SALES_TAG | (part << 16) | entry->sold) << 32);
}

EXPORT void city_stock_load(void *city, u32 good, uptr saved) {
    if (good >= 56) return;
    Ledger *entry = record(city, good);
    entry->stock = (u32)(u16)(saved >> 16) << 8;
    if (!drink(good)) return;
    u32 pending = (u32)(saved >> 32);
    if ((pending & 0xffc00000u) != SALES_TAG) pending = 0;
    entry->sold = (u16)pending;
    u32 shift = sale_shift(good);
    *large_sales(city) = (*large_sales(city) & ~(63u << shift)) | (((pending >> 16) & 63u) << shift);
}

typedef struct { u8 metadata[4]; u16 climate[7], level[4]; } Price;
_Static_assert(sizeof(Price) == 26, "Native retail price stride");

/* Same 1/256 coin numerator and single rounding bias as Food's income
 * helper. Leave crediting, the rolling balance and upkeep to the caller. */
EXPORT u32 tavern_income(void *city, const Price *prices, u32 climate, u32 level) {
    static const u8 goods[] = {26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,24,25,45,54,55};
    u32 total = 128, drinks = 0;
    for (u32 i = 0; i < sizeof(goods); ++i) {
        u32 good = goods[i];
        Ledger *entry = record(city, good);
        u32 sold = entry->sold;
        if (!sold) continue;
        entry->sold = 0;
        const Price *p = &prices[drink(good) ? VODKA : good];
        u32 price = p->climate[climate] + p->level[level];
        if (drink(good)) {
            price = drink_price(price, good, 0);
            drinks += sold;
        }
        total += sold * price;
    }
    total += drink_markup(1336) * min_u32(*large_sales(city), drinks);
    *large_sales(city) = 0;
    return total;
}

static u32 gates(Tavern *t) {
    GetProfile profile = (GetProfile)method(t->city, 0x40);
    if (!profile) return 0;
    void *owner = profile(t->city);
    GetProperty property = (GetProperty)method(owner, 0x98);
    if (!property) return 0;
    Value v = {0};
    property(owner, 0x21, &v, 0);
    return (u32)v.value;
}

static u32 local_stock(Tavern *t, u32 good) {
    if (good == VODKA) return t->vodka;
    if (good == BEER) return t->beer;
    if (good == RUM) return t->rum;
    return 0;
}

static u32 capacity(Tavern *t) {
    return drink_capacity_tonnes(drink_definition_id(t->definition)) * 256u;
}

static void set_local(Tavern *t, u32 good, u32 amount) {
    u16 count = (u16)min_u32(amount, capacity(t));
    if (good == VODKA) t->vodka = count;
    if (good == BEER) t->beer = count;
    if (good == RUM) t->rum = count;
}

EXPORT u32 tavern_input(Tavern *t, u32 good) {
    return local_stock(t, good ? good : VODKA);
}

/* The original ten-byte record stores Vodka at +2 and activity at +8.
 * A tagged first word distinguishes our two new stocks from the previous
 * build's bonus counter. Preserve independent rounding for each tier. */
static u32 phase(Tavern *t, u32 tier) {
    if (tier == PIONEER) return 0;
    return ((t->phases >> ((tier - 1) * 3)) & 7u) % 5;
}

static u16 inbound(Tavern *t, int good);

EXPORT void tavern_save(Tavern *t, u16 *words) {
    /* Production workers disappear on reload. Finish only the collected
     * load in the snapshot, never in the live or displayed stock. */
    u16 vodka = inbound(t, VODKA), beer = inbound(t, BEER), rum = inbound(t, RUM);
    u32 next = vodka ? 1 : beer ? 2 : rum ? 0 : t->next_drink % 3u;
    words[0] = (u16)(0xa000u | (next << 9) |
                     phase(t, SETTLER) | (phase(t, CITIZEN) << 3) | (phase(t, MERCHANT) << 6));
    words[1] = t->vodka + vodka;
    words[2] = t->beer + beer;
    words[3] = t->rum + rum;
    words[4] = t->activity;
}

EXPORT void tavern_load(Tavern *t, const u16 *words) {
    u32 current = (words[0] & 0xf800u) == 0xa000u;
    t->phases = current ? words[0] & 0x1ffu : 0;
    t->next_drink = current ? (u8)(((words[0] >> 9) & 3u) % 3u) : 0;
    set_local(t, VODKA, words[1]);
    set_local(t, BEER, current ? words[2] : 0);
    set_local(t, RUM, current ? words[3] : 0);
    t->activity = words[4];
}

static u32 sellable(Tavern *t, u32 good) {
    return min_u32(local_stock(t, good), 65535u - record(t->city, good)->sold);
}

static Stock stock(Tavern *t, u32 unlocked) {
    Stock s = {sellable(t, VODKA), 0, 0};
    if (unlocked & BREWERY) s.beer = sellable(t, BEER);
    if (unlocked & DISTILLERY) s.rum = sellable(t, RUM);
    return s;
}

/* Every five fixed-point units are VVVVB, VMMMM or VBRBR. The saved
 * offset keeps frequent, small purchases in ratio across different houses
 * and reloads. Count the shares using cumulative totals at each endpoint. */
static Stock shares(u32 tier, u32 offset, u32 amount) {
    Stock sale = {amount, 0, 0};
    if (tier == SETTLER) {
        sale.beer = (offset + amount) / 5;
        sale.vodka -= sale.beer;
    } else if (tier == CITIZEN || tier == MERCHANT) {
        u32 end = offset + amount;
        sale.vodka = (end + 4) / 5 - (offset + 4) / 5;
        sale.beer = amount - sale.vodka;
        if (tier == MERCHANT) {
            sale.rum = (end + 2) / 5 + end / 5 - (offset + 2) / 5;
            sale.beer -= sale.rum;
        }
    }
    return sale;
}

/* Service is the native household quantity. Optional shares add income
 * only when stocked. Dropping one never inflates another drink's sale. */
static u32 available_service(Stock s, u32 tier, u32 offset, u32 limit) {
    if (!s.vodka) return 0;
    if (tier == PIONEER) return min_u32(limit, s.vodka);
    if (tier == MERCHANT && !s.beer && !s.rum) return 0;
    u32 low = 0, high = min_u32(limit, s.vodka * 5 + 4);
    while (low < high) {
        u32 mid = (low + high + 1) / 2;
        Stock q = shares(tier, offset, mid);
        int fits = q.vodka <= s.vodka;
        if (tier == MERCHANT) fits &= q.beer <= s.beer || q.rum <= s.rum;
        if (fits) low = mid;
        else high = mid - 1;
    }
    return low;
}

/* 0x88df0 scores 128 at reserve == population * rate / 12. One worker
 * unit becomes 16 reserve units. Round the remaining room once, in worker
 * units. A single stocked share must not trigger a useless trip every tick
 * while the other share is missing. Use the normal 12/128 shopping margin
 * on that share as well as the original margin on the combined need. */
static u32 room(const DrinkNeed *n, u32 weight, u32 part, int alone) {
    unsigned long long target = (unsigned long long)n->demand * weight;
    unsigned long long held = (unsigned long long)n->reserve * 12 * part;
    if (alone) {
        if (held * 128 > target * 116) return 0;
        return (u32)((target - held + 96000) / 192000);
    }
    /* With both parts available keep Anno's normal refill headroom
     * (0x88a60 requests 10/9 of full less what is already at home). */
    target = target * 10 / 9;
    return held >= target ? 0 : (u32)((target - held + 191999) / 192000);
}

static Stock citizen_limits(Stock s, const void *home) {
    DrinkNeed n;
    if (!drink_need(home, &n)) return (Stock){0, 0, 0};
    u32 v = room(&n, 200, n.part[0], !s.beer && !s.rum);
    u32 m = room(&n, 800, n.part[1] + n.part[2], !s.vodka);
    /* Beer and Rum draw on a single budget, even across separate visits. */
    s.vodka = min_u32(s.vodka, v);
    if (s.beer >= s.rum) {
        s.beer = min_u32(s.beer, m);
        s.rum = min_u32(s.rum, m - s.beer);
    } else {
        s.rum = min_u32(s.rum, m);
        s.beer = min_u32(s.beer, m - s.rum);
    }
    return s;
}

EXPORT u32 tavern_stock(Tavern *t, u32 good, const void *home, u32 tier) {
    if (!t || !t->city) return 0;
    if (good != TAVERN) return tavern_input(t, good);
    if (!method(t->city, 0x118)) return 0;
    u32 unlocked = gates(t);
    Stock s = stock(t, unlocked);
    if (tier == ALL) return s.vodka + s.beer + s.rum;
    if (tier > MERCHANT) return 0;
    if (tier == CITIZEN && (unlocked & DISTILLERY)) {
        Stock useful = citizen_limits(s, home);
        /* The native chooser compares against a minimum *seller stock*.
         * Comparing the last few units of household room instead can make
         * the only remaining drink impossible to buy. */
        return (useful.vodka ? 5 * s.vodka : 0) +
               (useful.beer || useful.rum ? (s.beer + s.rum) * 5 / 4 : 0);
    }
    return available_service(s, tier, phase(t, tier), 65535);
}

static void sell(Tavern *t, Sale sale, u32 good, u32 amount, u32 tier) {
    if (!amount) return;
    set_local(t, good, local_stock(t, good) - amount);
    /* The warehouse was debited on pickup. Register local sales only. */
    sale(t->city, good, amount, tier, 0);
    if (drink_markup(drink_definition_id(t->definition)))
        *large_sales(t->city) += amount;
}

static u32 serve(Tavern *t, u32 good, u32 request, u32 tier, void *home, ResidentCargo *cargo) {
    if (!t || !t->city || !t->definition || !request || request > 65535) return 0;
    if (good != TAVERN || tier > MERCHANT) {
        Serve original = (Serve)((uptr)t->vtable - 0xf9a28u + 0x879e0u);
        return original(t, good, request, tier);
    }
    Sale sale = (Sale)method(t->city, 0x118);
    if (!sale) return 0;
    u32 unlocked = gates(t), offset = phase(t, tier);
    Stock s = stock(t, unlocked);
    int split = tier == CITIZEN && (unlocked & DISTILLERY);
    if (split && home) s = citizen_limits(s, home);
    u32 order = split ? request : available_service(s, tier, offset, request);
    if (!order) return 0;
    Stock q = shares(tier, offset, order);
    u32 served = order;
    if (tier == CITIZEN) {
        u32 need = q.beer;
        if (split) {
            q.vodka = min_u32(q.vodka, s.vodka);
            need = min_u32(need, s.beer + s.rum);
            /* The shopping basket can be smaller than one five-unit cycle.
             * When catching up, take the remaining deficit of the house,
             * never another share's stock in excess of its own target. */
            if (home && (!q.vodka && !need)) {
                if (s.vodka) q.vodka = 1;
                else if (s.beer || s.rum) need = 1;
            }
            served = q.vodka + need;
            if (!served) return 0;
        }
        if (s.beer >= s.rum) {
            q.beer = min_u32(need, s.beer);
            q.rum = min_u32(need - q.beer, s.rum);
        } else {
            q.rum = min_u32(need, s.rum);
            q.beer = min_u32(need - q.rum, s.beer);
        }
    } else {
        q.beer = min_u32(q.beer, s.beer);
        q.rum = min_u32(q.rum, s.rum);
    }
    if (tier != PIONEER) {
        u32 shift = (tier - 1) * 3;
        t->phases = (u16)((t->phases & ~(7u << shift)) | (((offset + order) % 5) << shift));
    }
    t->activity = (u16)min_u32(65535, t->activity + q.vodka + q.beer + q.rum);
    sell(t, sale, VODKA, q.vodka, tier);
    sell(t, sale, BEER, q.beer, tier);
    sell(t, sale, RUM, q.rum, tier);
    if (cargo) {
        u32 v = (q.vodka * 1000 + served / 2) / served;
        u32 b = (q.beer * 1000 + served / 2) / served;
        u32 r = (q.rum * 1000 + served / 2) / served;
        cargo->mix = 0x80000000u | v | (b << 10) | (r << 20);
    }
    return served;
}

EXPORT u32 tavern_serve(Tavern *t, u32 good, u32 request, u32 tier) {
    return serve(t, good, request, tier, 0, 0);
}

EXPORT u32 resident_buy(Tavern *t, ResidentCargo *cargo, u32 request, void *home) {
    cargo->mix = 0;
    const u8 *needs = *(const u8 **)((u8 *)home + 0x48);
    if (!needs || cargo->good != TAVERN || needs[0] > MERCHANT) return 0;
    return serve(t, TAVERN, request, needs[0], home, cargo);
}

EXPORT u32 resident_deliver(void *home, u32 good, u32 amount, ResidentCargo *cargo) {
    typedef u32 (*DeliverHome)(void *, u32, u32);
    DeliverHome deliver = (DeliverHome)method(home, 0x188);
    DrinkNeed n;
    if (good != TAVERN || !amount || !drink_need(home, &n))
        return deliver(home, good, amount);
    u32 packed = cargo->mix;
    u32 received = deliver(home, good, amount);
    if (!received) return 0;
    u32 added = received * 16;
    u32 total = n.reserve + added;
    u32 mix = 0x80000000u;
    for (u32 i = 0; i < 3; ++i) {
        u32 part = (packed >> (10 * i)) & 1023;
        if (packed >> 30 != 2 || part > 1000) part = 0;
        u32 ratio = (n.reserve * n.part[i] + added * part + total / 2) / total;
        mix |= ratio << (10 * i);
    }
    *(u32 *)((u8 *)home + 0x14) = mix;
    return received;
}

/* Player small farms are tProdPlantUniversal. The stock worker returns
 * one lot of 256 raw units per potato harvest. Give each enabled recipe
 * that same harvest, without treating pasture as a second food source. */
enum { POTATOES = 40, POTATO_FIELD = 68, FIELD_JOB = 0x2a };
typedef struct {
    void *vtable;
    u8 prefix[6];
    u16 last_tick;
    u8 flags, padding[15];
    void *definition;
    u16 output[2], activity[2], reserved[2], raw[2];
    u8 unknown[2], field_workers, livestock[4], enabled[2];
} Farm;
_Static_assert(__builtin_offsetof(Farm, last_tick) == 0x0e, "Farm clock");
_Static_assert(__builtin_offsetof(Farm, definition) == 0x20, "Farm definition");
_Static_assert(__builtin_offsetof(Farm, raw) == 0x34, "Farm buffers");
_Static_assert(__builtin_offsetof(Farm, field_workers) == 0x3a, "Farm workers");
_Static_assert(__builtin_offsetof(Farm, enabled) == 0x3f, "Farm flags");

typedef u32 (*ReadSlot)(void *, u32);
typedef void (*Tick)(Farm *, u32);
typedef u32 (*Deliver)(Farm *, u32, u32);
typedef u16 (*Process)(Farm *, u32, u32, u32, u32);
typedef void *(*JobType)(void *, u32, u32);
typedef void *(*Hire)(Farm *, u32, void *, u32);
typedef void *(*Cargo)(void *, u32);
typedef void (*SetGood)(void *, u32);

static u32 read_slot(Farm *farm, u32 property, u32 slot) {
    return ((ReadSlot)method(farm->definition, property))(farm->definition, slot);
}

static int potato_farm(Farm *farm) {
    /* Both the ordinary and functional Pirate farm share this recipe.
     * The NPC sugarcane/livestock farm uses the same class but other goods. */
    return read_slot(farm, 0x160, 1) == POTATOES &&
           read_slot(farm, 0x160, 0) == VODKA &&
           read_slot(farm, 0x168, 0) == POTATO_FIELD;
}

static uptr farm_base(Farm *farm) {
    return (uptr)farm->vtable - 0xf8688u;
}

/* Same stock and work queue checks as the original field worker. One
 * blocked output cannot stockpile raw inputs or stop its sibling. */
static int wants_crop(Farm *farm, u32 slot, u32 yield, u32 cost) {
    return yield && cost && farm->output[slot] < read_slot(farm, 0x188, 0) &&
           farm->raw[slot] / cost <= 384u / yield;
}

EXPORT u32 farm_deliver(Farm *farm, u32 good, u32 amount) {
    if (!potato_farm(farm))
        return ((Deliver)(farm_base(farm) + 0x80640u))(farm, good, amount);
    if (good != POTATO_FIELD || !amount || amount > 65535) return 0;
    u32 accepted = 0;
    for (u32 slot = 0; slot < 2; ++slot) {
        if (!farm->enabled[slot] ||
            !wants_crop(farm, slot, read_slot(farm, 0x1c8, slot), read_slot(farm, 0x1d0, slot))) continue;
        u32 added = min_u32(amount, 65535u - farm->raw[slot]);
        farm->raw[slot] += (u16)added;
        if (added > accepted) accepted = added;
    }
    return accepted;
}

EXPORT void farm_tick(Farm *farm, u32 tick) {
    if ((u16)(tick - farm->last_tick) < 500) return;
    uptr base = farm_base(farm);
    if (!potato_farm(farm)) {
        ((Tick)(base + 0x80280u))(farm, tick);
        return;
    }
    farm->last_tick += 500;
    if (!farm->enabled[0] && !farm->enabled[1]) return;
    int paused = farm->flags & 0x30;
    int harvest = 0;
    for (u32 i = 0; i < 2; ++i) {
        if (!paused && !farm->enabled[i]) continue;
        farm->activity[i] = (u16)(farm->activity[i] * 255u >> 8);
        if (paused) continue;
        u32 cost = read_slot(farm, 0x1d0, i);
        u32 yield = read_slot(farm, 0x1c8, i);
        /* Native production owns input consumption, quantities, status,
         * activity, storage and the normal city collection notifications. */
        u16 made = ((Process)(base + 0x800e0u))(farm, i, yield, cost, tick);
        if (!made && wants_crop(farm, i, yield, cost)) harvest = 1;
    }
    if (!harvest || farm->field_workers) return;
    void *type = ((JobType)method(farm->definition, 0x170))(farm->definition, 0, 0);
    void *worker = ((Hire)(base + 0x84500u))(farm, FIELD_JOB, type, tick);
    if (worker) {
        void *cargo = ((Cargo)method(worker, 0x110))(worker, 0);
        ((SetGood)method(cargo, 0))(cargo, POTATO_FIELD);
    }
}

#include "alcohol_porter.h"
