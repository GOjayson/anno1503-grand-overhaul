/* History Edition. Report local stock at active Taverns in the household's
 * shopping area. No shopping jobs, route searches or inventory changes.
 * The resident still needs to walk to a seller and bring the service home. */
typedef struct { u16 x, y; u8 width, height; } DrinkArea;

static int drink_pointer(const void *p) {
    uptr a = (uptr)p;
    return a >= 0x10000u && a < ((uptr)1 << 47) && !(a & 7);
}

/* The production +f8 getter returns the definition and rotates the footprint.
 * Check the definition before entering the native getter at 0x832a0. */
static void *drink_footprint(void *building, DrinkArea *area) {
    void *definition = ptr(building, 0x20);
    if (!drink_pointer(definition) || !drink_pointer(ptr(definition, 0))) return 0;
    void *methods = ptr(definition, 0);
    if (!ptr(methods, 0xa8) || !ptr(methods, 0xb0)) return 0;
    if ((void *)call(building, 0xf8, (uptr)area, 0, 0) != definition) return 0;
    return area->width && area->height ? definition : 0;
}

static u32 nearby_drinks(void *house) {
    const u32 invalid = 0x80000000u;
    if (!drink_pointer(house)) return invalid;
    void *methods = ptr(house, 0);
    if (!drink_pointer(methods) || (uptr)methods < 0xf9ee8u) return invalid;
    uptr welt = (uptr)methods - 0xf9ee8u; /* tProdWohnPionier */
    if ((welt & 0xfffu) || (uptr)ptr(methods, 0x38) != welt + 0x84fe0u ||
        (uptr)ptr(methods, 0xf8) != welt + 0x832a0u) return invalid;
    void *city = (void *)call(house, 0x38, 0, 0, 0);
    if (!drink_pointer(city) || (uptr)ptr(city, 0) != welt + 0xfc678u) return invalid;
    void *index = (void *)call(city, 0xc8, 0, 0, 0);
    if ((uptr)index != (uptr)city + 0x1b0u || (uptr)ptr(index, 0) != welt + 0xfc228u ||
        ptr(index, 0x58) != city) return invalid;

    /* WalkWareZivilist 0x90890..0x909bd uses a centered six-byte rectangle.
     * The two center tiles of an even-sized footprint both count. */
    DrinkArea home;
    void *definition = drink_footprint(house, &home);
    if (!definition || !ptr(ptr(definition, 0), 0xf8)) return invalid;
    u32 radius = (u8)call(definition, 0xf8, 0, 0, 0);
    u32 w = home.width - 1u, h = home.height - 1u;
    u32 left = (u16)(home.x + w / 2 - radius);
    u32 top = (u16)(home.y + h / 2 - radius);
    u32 width = 1u + (w & 1u) + 2u * radius;
    u32 height = 1u + (h & 1u) + 2u * radius;
    if (width > 255 || height > 255) return invalid;

    /* Type 0x42 is registered at 0xa7649. Use the read-only, sparse
     * 0x41..0x60 list (0xa6350 and 0xa6310). The spatial visitor at
     * 0xa66a0 can sort a bucket in place and is unsuitable for a UI read. */
    uptr first = (uptr)ptr(index, 0xa0), last = (uptr)ptr(index, 0xa8);
    uptr limit = (uptr)ptr(index, 0xb0);
    if (!first && !last && !limit) return 0;
    if (!drink_pointer((void *)first) || !drink_pointer((void *)last) ||
        !drink_pointer((void *)limit) || first > last || last > limit ||
        last - first > 65536u * sizeof(void *)) return invalid;
    u32 count = (u32)call(index, 0x48, 0x42, 0, 0);
    if (count != (last - first) / sizeof(void *)) return invalid;

    u32 result = 0;
    for (u32 i = 0; i < count; ++i) {
        void *shop = (void *)call(index, 0x20, i, 0, 0);
        if (!shop) continue;
        if (!drink_pointer(shop)) return invalid;
        if ((uptr)ptr(shop, 0) != welt + 0xf9a28u) continue; /* tProdWirtshaus */
        if (ptr(shop, 0x18) != city || (((const u8 *)shop)[0x10] & 0x30)) continue;
        DrinkArea pub;
        void *pub_def = drink_footprint(shop, &pub);
        if (!pub_def || !ptr(ptr(pub_def, 0), 0x160)) return invalid;
        if (pub.x >= left + width || pub.x + pub.width <= left ||
            pub.y >= top + height || pub.y + pub.height <= top) continue;
        if (call(shop, 0x148, 0, 0, 0) != 76) continue;
        /* The unmodified getter ignores the good and returns Vodka for all. */
        uptr getter = (uptr)ptr(ptr(shop, 0), 0x180);
        if (!getter || getter == welt + 0x878a0u) return invalid;
        u32 drinks = (call(shop, 0x180, 29, 0, 0) ? 1u : 0u) |
                     (call(shop, 0x180, 54, 0, 0) ? 2u : 0u) |
                     (call(shop, 0x180, 55, 0, 0) ? 4u : 0u);
        result |= 8u | drinks;
        /* Separate shops cannot fulfill a single mixed order together. */
        if ((drinks & 1u) && (drinks & 6u)) result |= 16u;
    }
    return result;
}
