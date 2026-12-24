/* Three columns in the native WirtsHaus panel. Reuse its first input
 * tile, service switch and price frame. The old single price caption
 * supplies the localized sales tooltip but no longer displays a number. */
#include "alcohol_prices.h"
#define EXPORT __declspec(dllexport)
typedef unsigned char *Object;
typedef unsigned int u32;
typedef unsigned long long Word;
#define FIELD(type, obj, off) (*(type *)((obj) + (off)))
#define METHOD(type, obj, off) FIELD(type, FIELD(Object, obj, 0), off)

typedef int (*Create)(Object, u32, Object *, Object);
typedef int (*Register)(Object, Object, int);
typedef void (*Attach)(Object, Word);
typedef void (*Pair)(Object, int, int);
typedef struct { u32 state, pad; Word data; unsigned char rest[256]; } Value;
typedef void (*Set)(Object, int, Value *);
typedef int (*Init)(Object);
typedef int (*Layout)(Object, const float *, const float *);
typedef void (*Update)(Object);
typedef int (*Frame)(int);
typedef u32 (*Stock)(Object, int);
typedef char *(*Format)(int, char *, int);
typedef Object (*Getter)(Object);
typedef Object (*At)(Object, u32, u32);
typedef u32 (*Coordinate)(Object);
typedef u32 (*Setting)(Object, u32);

enum { ORIGINAL_PRICE = 11, ORIGINAL_FRAME, EXTRA_TILE, CAPTION = 15,
       AMOUNT = 18, EXTRA_FRAME = 21, PRICE = 23, END = 26 };

int _DllMainCRTStartup(void *module, u32 reason, void *reserved) {
    (void)module; (void)reason; (void)reserved;
    return 1;
}

static Object image(Object view) {
    return FIELD(Object, view, 0) - 0xad5e0;
}

static void set(Object widget, int key, u32 state, Word data) {
    Value value;
    for (u32 i = 0; i < sizeof(value); ++i) ((Object)&value)[i] = 0;
    value.state = state;
    value.data = data;
    METHOD(Set, widget, 0xa0)(widget, key, &value);
}

EXPORT int tavern_init(Object view) {
    int result = ((Init)(image(view) + 0x5e870))(view);
    if (result < 0) return result;
    /* B17 stores its resolved MARKTSTAND_RAHMEN_1 at +a0 (View 11171).
     * B1C retains the localized hover pointer at +90 (View 616f).
     * Registration may move the vector, so only keep the two values. */
    Object *widgets = FIELD(Object *, view, 0x750);
    if (!widgets || !widgets[ORIGINAL_FRAME] || !widgets[ORIGINAL_PRICE]) return (int)0x80004005u;
    u32 picture = FIELD(u32, widgets[ORIGINAL_FRAME], 0xa0);
    Word tooltip = FIELD(Word, widgets[ORIGINAL_PRICE], 0x90);
    for (int slot = EXTRA_TILE; slot < END; ++slot) {
        Object widget = 0;
        int tile = slot < CAPTION;
        int frame = slot >= EXTRA_FRAME && slot < PRICE;
        if (METHOD(Create, view, 0x178)(view, tile ? 0xb1a : frame ? 0xb17 : 0xb1c, &widget,
                                        FIELD(Object, view, 0x6c8)) < 0 || !widget ||
            METHOD(Register, view, 0x50)(view, widget, slot) != slot) {
            return (int)0x80004005u;
        }
        METHOD(Attach, widget, 0x80)(widget, slot);
        if (tile || frame) {
            METHOD(Attach, widget, 0x58)(widget, FIELD(Word, view, 0x710));
            if (tile) METHOD(Attach, widget, 0x58)(widget, FIELD(Word, view, 0x738));
            METHOD(Pair, widget, 0xa8)(widget, tile ? 50 : 71, tile ? 50 : 34);
            if (frame) set(widget, 0x198, 0, picture);
        } else {
            METHOD(Attach, widget, 0x58)(widget, FIELD(Word, view, 0x730));
            METHOD(Pair, widget, 0xa8)(widget, slot < PRICE ? 76 : 40, 15);
            /* B1C mode 2 centers within the label. Mode 1 pins the
             * right edge, so short names drift away from their icons. */
            set(widget, 0x1c6, 0, 2);
        }
        set(widget, 0x19d, 0, (Word)view);
        if (slot >= EXTRA_FRAME && tooltip) set(widget, 0x1c9, 0, tooltip);
    }
    return result;
}

static void place(Object view, int slot, int x, int y) {
    Object widget = FIELD(Object *, view, 0x750)[slot];
    METHOD(Pair, widget, 0xc0)(widget, (int)(FIELD(float, view, 0x6f8) + x),
                               (int)(FIELD(float, view, 0x6fc) + y));
}

EXPORT int tavern_layout(Object view, const float *position, const float *size) {
    int result = ((Layout)(image(view) + 0x5e7e0))(view, position, size);
    if (result < 0) return result;
    Object old = FIELD(Object *, view, 0x750)[ORIGINAL_PRICE];
    METHOD(Pair, old, 0xc0)(old, -10000, -10000);
    /* The recessed square is painted into the production background.
     * Keep Anno's original positions for the shadow and portrait. Put
     * the service switch above it and the three goods for sale below. */
    place(view, 5, 100, 54);
    place(view, 8, 156, 69);
    place(view, 2, 115, 105);
    place(view, 7, 55, 143);
    place(view, 6, 60, 153);
    place(view, 3, 115, 283);
    for (int i = 0; i < 3; ++i) {
        int center = 45 + i * 80;
        place(view, i ? EXTRA_TILE + i - 1 : 4, center - 25, 331);
        place(view, CAPTION + i, center - 38, 382);
        place(view, AMOUNT + i, center - 38, 398);
        place(view, i ? EXTRA_FRAME + i - 1 : ORIGINAL_FRAME, center - 35, 414);
        /* Center the digits in the free space to the right of the coin. */
        place(view, PRICE + i, center - 10, 424);
    }
    return result;
}

/* Mirror the original 5e6da..5e791 lookup, including this building's
 * climate and the world's price setting. Do not retain world pointers
 * between selections. A missing table must never leave the old prices. */
static u32 vodka_price(Object view, Object tavern) {
    Object world = FIELD(Object, view, 0x7e8);
    Object game = FIELD(Object, view, 0x7c8);
    if (!world || !game) return 0;
    Object map = METHOD(Getter, world, 0x120)(world);
    if (!map) return 0;
    u32 x = METHOD(Coordinate, tavern, 0xb0)(tavern);
    u32 y = METHOD(Coordinate, tavern, 0xb8)(tavern);
    Object area = METHOD(At, map, 0x120)(map, x, y);
    if (!area) return 0;
    u32 climate = METHOD(Setting, area, 0x190)(area, 7);
    u32 level = METHOD(Setting, map, 0xf0)(map, 10);
    if (climate >= 7 || level >= 4) return 0;
    Object rules = METHOD(Getter, game, 0xe0)(game);
    if (!rules) return 0;
    Object prices = METHOD(Getter, rules, 0x10)(rules);
    if (!prices) return 0;
    Object vodka = prices + 26 * 29;
    return FIELD(unsigned short, vodka, 4 + 2 * climate) +
           FIELD(unsigned short, vodka, 18 + 2 * level);
}

EXPORT void tavern_update(Object view) {
    Object base = image(view);
    Object tavern = FIELD(Object, view, 0x7f8);
    if (!tavern) return;
    Object definition = METHOD(Getter, tavern, 0xf0)(tavern);
    if (!definition) return;
    /* The original update starts with the shared producer update. Keep
     * that call, replacing only the following single Vodka price. */
    ((Update)(base + 0x56310))(view);
    Object *widgets = FIELD(Object *, view, 0x750);
    u32 ident = drink_definition_id(definition);
    u32 capacity = drink_capacity_tonnes(ident);
    u32 vodka = vodka_price(view, tavern);
    Format number = FIELD(Format, base, 0xa1288);
    for (int i = 0; i < 3; ++i) {
        int good = i ? 53 + i : 29;
        Word name = FIELD(Word, base, 0xce010 + 8 * good);
        /* Native captions require a non-null C string, even while the
         * language resources are loading. Prefer the localized name. */
        if (!name || !*(const char *)name)
            name = (Word)(i == 0 ? "Vodka" : i == 1 ? "Beer" : "Rum");
        set(widgets[CAPTION + i], 0x1c4, 0, name);
        Object tile = widgets[i ? EXTRA_TILE + i - 1 : 4];
        if (i) set(tile, 0x198, 0, (u32)((Frame)(base + 0x3c930))(good));
        set(tile, 0x1c9, 0, name);
        set(tile, 0x1c9, 1, name);
        /* Text is copied immediately (B1C +1c4). Use a separate label
         * wide enough for a full store without covering the icon. */
        set(tile, 0x1c4, 0, (Word)"");
        u32 stock = METHOD(Stock, tavern, 0x180)(tavern, good) >> 8;
        char text[24];
        number(stock, text, 10);
        char *end = text;
        while (*end) ++end;
        *end++ = '/';
        number(capacity, end, 10);
        while (*end) ++end;
        *end++ = ' ';
        *end++ = 't';
        *end = 0;
        set(widgets[AMOUNT + i], 0x1c4, 0, (Word)text);
        if (vodka) number(drink_price(vodka, good, ident), text, 10);
        set(widgets[PRICE + i], 0x1c4, 0, (Word)(vodka ? text : "-"));
    }
}
