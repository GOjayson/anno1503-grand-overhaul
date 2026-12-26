/* The Navy + World Settings runtimes share this observer in both menus.
 * The transaction verifies NavyOverhaul.dll alongside its host modules.
 * Resolve a read-only function from the already loaded runtime. No cached
 * hull or captain pointers cross snapshots, transfers or loads. */
static unsigned char wsNavyChartRadius(void *ship) {
    typedef unsigned (*Radius)(void *);
    static void *volatile cached;
    Radius radius = (Radius)InterlockedCompareExchangePointer(&cached, NULL, NULL);
    if (!radius) {
        HMODULE navy = GetModuleHandleW(L"NavyOverhaul.dll");
        if (!navy) return 48;
        radius = (Radius)GetProcAddress(navy, "navy_chart_radius");
        if (!radius) return 48;
        InterlockedCompareExchangePointer(&cached, (void *)radius, NULL);
    }
    unsigned r = radius(ship);
    return (r == 56 || r == 64 || r == 72) ? (unsigned char)r : 48;
}
