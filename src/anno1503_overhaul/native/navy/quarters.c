/* Troop Quarters. HE allocates twelve passenger pointers on each ship.
 * Never mutate the shared figure or repurpose storage after ship+0x267. */
#include "navy.h"

enum { BERTH_LIMIT = 12 };
typedef int (*CountSlots)(void *, int);
typedef void *(*GetCatalog)(void *);
typedef void *(*FindFigure)(void *, unsigned);

static void **crew(void *ship) {
    return (void **)((unsigned char *)ship + 0x208);
}

static int berths(void *figure, uint64_t skills) {
    CountSlots count = (CountSlots)(*(uintptr_t **)figure)[0x118 / sizeof(void *)];
    int n = count(figure, 1);
    if ((skills & NAVY_QUARTERS) && n > 0) {
        uint32_t type = *(uint32_t *)((unsigned char *)figure + 8);
        if (type != 1503 && type != 1504 && type != 1506) return n;
        if (n >= BERTH_LIMIT) return BERTH_LIMIT;
        n += n / 3;
        if (n > BERTH_LIMIT) return BERTH_LIMIT;
    }
    return n;
}

/* RCX is still the carrier's definition. The owner of that definition
 * instance arrives in RDX instead of the constant passenger selector. */
__declspec(dllexport) int navy_berths(void *figure, void *carrier) {
    return berths(figure, navy_chart_skills(carrier));
}

/* Validate indices, not population. Disembarking leaves holes in the array.
 * Also called after decoding a save, once the captain's mask is available. */
int navy_quarters_fit(void *ship, uint64_t future_skills) {
    if (!ship) return 0;
    for (int i = BERTH_LIMIT - 1; i >= 0; --i) {
        if (crew(ship)[i]) {
            void *figure = *(void **)((unsigned char *)ship + 0x10);
            if (!figure) return 0;
            int n = berths(figure, future_skills);
            return n <= BERTH_LIMIT && i < n;
        }
    }
    return 1;
}

/* Both HE crew record formats have been unpacked here. The native reader
 * uses header[6] as an unchecked index *before* reading the Navy extension.
 * Fail on duplicate or out-of-bounds slots before allocating the unit.
 * A null figure retains HE's separate skip-unknown-unit path. */
__declspec(dllexport) void *navy_passenger(void *ship, const unsigned char *header) {
    unsigned index = header[6];
    if (index >= BERTH_LIMIT || crew(ship)[index]) return (void *)UINTPTR_MAX;
    void *world = *(void **)((unsigned char *)ship + 0x20);
    GetCatalog get = (GetCatalog)(*(uintptr_t **)world)[0x38 / sizeof(void *)];
    void *catalog = get(world);
    FindFigure find = (FindFigure)(*(uintptr_t **)catalog)[0xe0 / sizeof(void *)];
    return find(catalog, header[4] | ((unsigned)header[5] << 8));
}
