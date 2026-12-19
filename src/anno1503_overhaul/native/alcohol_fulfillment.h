/* A house still owns one native Tavern reserve, in sixteenths of a worker
 * unit. Keep its composition as three permille fractions in the aligned
 * gap before the city pointer. Native consumption and save normalization
 * thus apply to every delivered drink together. A missing optional drink
 * or an older, unattributed balance can leave the sum below 1000. */
typedef struct {
    u32 demand, reserve, part[3];
} DrinkNeed;

static inline int drink_need(const void *home, DrinkNeed *out) {
    const u8 *house = home;
    if (!house) return 0;
    const u8 *needs = *(const u8 *const *)(house + 0x48);
    if (!needs || needs[0] > 3 || !needs[2] || needs[2] > 18) return 0;
    u32 index = needs[76 + 3];
    if (index >= needs[2] || needs[0x64 + 4 * index] != 76) return 0;
    out->demand = (u32)*(const u16 *)(house + 0x52) *
                  *(const u16 *)(needs + 0x66 + 4 * index);
    out->reserve = *(const u16 *)(house + 0x54 + 2 * index);
    u32 packed = *(const u32 *)(house + 0x14);
    if (packed >> 30 != 2 || !out->reserve) packed = 0;
    for (u32 i = 0; i < 3; ++i) {
        u32 value = (packed >> (10 * i)) & 1023;
        out->part[i] = value <= 1000 ? value : 0;
    }
    return out->demand != 0;
}

/* The native score is reserve * 1536 / demand, where 128 means full.
 * A Citizen's two substitutes each show their contribution toward the
 * same 80% target. No warehouse stock or undelivered sale counts here. */
static inline int drink_percentages(const void *home, u32 percent[3]) {
    DrinkNeed n;
    if (!drink_need(home, &n)) return 0;
    if (n.reserve && (*(const u32 *)((const u8 *)home + 0x14) >> 30) != 2) return 0;
    u32 tier = **(const u8 *const *)((const u8 *)home + 0x48);
    static const u16 weights[4][3] = {{1000,0,0}, {800,200,0}, {200,800,800}, {200,400,400}};
    for (u32 i = 0; i < 3; ++i) {
        unsigned long long target = (unsigned long long)n.demand * weights[tier][i];
        unsigned long long supplied = (unsigned long long)n.reserve * 1200 * n.part[i];
        percent[i] = !target ? 0 : supplied >= target * 100 ? 100 :
                     (u32)((supplied + target / 2) / target);
    }
    return 1;
}
