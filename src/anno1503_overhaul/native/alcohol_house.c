/* Read-only house panel. The Tavern bar summarizes the same delivered
 * percentages shown on the individual drinks, including on older saves. */
#define EXPORT __declspec(dllexport)
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef unsigned long long u64;
typedef __UINTPTR_TYPE__ uptr;
typedef __INTPTR_TYPE__ iptr;
typedef iptr (*Method)(void *, uptr, uptr, uptr);
typedef struct { u32 state, pad; uptr value; u8 rest[256]; } Property;

int _DllMainCRTStartup(void *module, u32 reason, void *reserved) {
    (void)module; (void)reason; (void)reserved;
    return 1;
}

static void *ptr(const void *p, u32 at) { return *(void *const *)((const u8 *)p + at); }
static u16 word(const void *p, u32 at) { return *(const u16 *)((const u8 *)p + at); }
static u32 dword(const void *p, u32 at) { return *(const u32 *)((const u8 *)p + at); }
static iptr call(void *p, u32 slot, uptr a, uptr b, uptr c) {
    return ((Method)ptr(ptr(p, 0), slot))(p, a, b, c);
}

#include "alcohol_nearby.h"
#include "alcohol_fulfillment.h"

EXPORT u32 house_drinks(void *house) { return nearby_drinks(house); }

enum { PIONEER, SETTLER, CITIZEN, MERCHANT };
enum { BREWERY = 1u << 10, DISTILLERY = 1u << 12, SERVICE = 76 };
enum { FOOD_TILE = 7, FOOD_LABEL, MESSAGE, TILE, PUB_LABEL = TILE + 3 };
enum { VODKA = 1, BEER = 2, RUM = 4, NEARBY = 8, TOGETHER = 16, UNKNOWN = 0x80000000u };

/* Tooltip pointers are retained. Keep all their targets in the image.
 * Each row is English, Dutch, German, French, Italian and Spanish in the
 * game's single-byte encoding. No external language files are replaced. */
enum { ONLY_VODKA, OPTIONAL_BEER, UNTIL_200, EITHER, EXTRA, NEED_TAVERN,
       NEED_VODKA, NEED_MIDDLE, NEED_BOTH, ONE_TAVERN, LOCKED, UNTRACKED,
       FOOD, PUB, BEER_EXTRA, BEER_OPTION, RUM_OPTION };
static const char messages[][6][44] = {
    {"Vodka required", "Wodka nodig", "Wodka erforderlich", "Vodka requise", "Serve vodka", "Se necesita vodka"},
    {"Beer optional", "Bier optioneel", "Bier optional", "Bi\350re facultative", "Birra facoltativa", "Cerveza opcional"},
    {"Beer or Rum at 200 Citizens", "Bier of Rum vanaf 200 burgers", "Bier oder Rum ab 200 B\374rgern",
     "Bi\350re ou rhum d\350s 200 citoyens", "Birra o rum da 200 cittadini", "Cerveza o ron desde 200 ciudadanos"},
    {"Beer or Rum required", "Bier of Rum vereist", "Bier oder Rum erforderlich",
     "Bi\350re ou rhum requis", "Serve birra o rum", "Se necesita cerveza o ron"},
    {"One enough, both earn more", "E\351n volstaat, twee geven meer", "Eins gen\374gt, beide bringen mehr",
     "Un suffit, deux rapportent plus", "Uno basta, due rendono di pi\371", "Una basta, dos dan m\341s"},
    {"Need a nearby Tavern", "Taveerne in de buurt nodig", "Wirtshaus in der N\344he fehlt",
     "Taverne proche requise", "Serve una taverna vicina", "Falta una taberna cercana"},
    {"Supply Vodka", "Lever Wodka", "Wodka liefern", "Livrer de la vodka", "Fornisci vodka", "Suministra vodka"},
    {"Supply Beer or Rum", "Lever Bier of Rum", "Bier oder Rum liefern",
     "Livrer bi\350re ou rhum", "Fornisci birra o rum", "Suministra cerveza o ron"},
    {"Vodka + Beer or Rum", "Wodka + Bier of Rum", "Wodka + Bier oder Rum",
     "Vodka + bi\350re ou rhum", "Vodka + birra o rum", "Vodka + cerveza o ron"},
    {"Stock one Tavern with both", "Samen in \351\351n taveerne", "Zusammen in ein Wirtshaus",
     "Dans la m\352me taverne", "Nella stessa taverna", "En la misma taberna"},
    {"%s0: Not unlocked yet", "%s0: Nog niet vrijgespeeld", "%s0: Noch nicht freigeschaltet",
     "%s0: Pas encore disponible", "%s0: Non ancora disponibile", "%s0: A\372n no disponible"},
    {"%s0: No delivery history", "%s0: Geen leveringsgegevens", "%s0: Keine Lieferdaten",
     "%s0: Livraisons inconnues", "%s0: Consegne sconosciute", "%s0: Entregas desconocidas"},
    {"Food", "Voedsel", "Nahrung", "Nourriture", "Cibo", "Alimentos"},
    {"Tavern", "Taveerne", "Wirtshaus", "Taverne", "Taverna", "Taberna"},
    {"Beer (optional)", "Bier (optioneel)", "Bier (optional)",
     "Bi\350re (facultative)", "Birra (facoltativa)", "Cerveza (opcional)"},
    {"Beer (or Rum)", "Bier (of Rum)", "Bier (oder Rum)", "Bi\350re (ou rhum)", "Birra (o rum)", "Cerveza (o ron)"},
    {"Rum (or Beer)", "Rum (of Bier)", "Rum (oder Bier)", "Rhum (ou bi\350re)", "Rum (o birra)", "Ron (o cerveza)"}
};

static uptr base(void *view) { return (uptr)ptr(view, 0) - 0xb1758; }
static const char *name(void *view, u32 good) {
    const char *s = ptr((void *)base(view), 0xce010 + 8 * good);
    return s ? s : "";
}
static int same(const char *a, const char *b) {
    while (*a && *a == *b) { ++a; ++b; }
    return *a == *b;
}
static u32 language(void *view) {
    const char *beer = name(view, 54);
    if (same(beer, "Bier")) return same(name(view, 26), "Vis") ? 1 : 2;
    if (same(beer, "Bi\350re")) return 3;
    if (same(beer, "Birra")) return 4;
    if (same(beer, "Cerveza")) return 5;
    return 0;
}
static void *widget(void *view, u32 id) {
    void **first = ptr(view, 0x750), **last = ptr(view, 0x758);
    return first && last && last > first && (uptr)(last - first) > id ? first[id] : 0;
}
static void reset(Property *p) {
    for (u32 i = 0; i < sizeof(*p); ++i) ((u8 *)p)[i] = 0;
}
static void property(void *w, u32 key, u32 state, uptr value) {
    Property p;
    reset(&p);
    p.state = state;
    p.value = value;
    call(w, 0xa0, key, (uptr)&p, 0);
}
static void text(void *w, const char *s) { property(w, 0x1c4, 0, (uptr)s); }
static void place(void *view, void *w, int x, int y) {
    if (!w) return;
    if (x >= 0) {
        x += (int)*(float *)((u8 *)view + 0x6f8);
        y += (int)*(float *)((u8 *)view + 0x6fc);
    }
    call(w, 0xc0, (iptr)x, (iptr)y, 0);
}
static void position(void *view, u32 id, int x, int y) {
    place(view, widget(view, id), x, y);
}

/* B18 draws the picture and two fill layers even when positioned outside
 * the panel. Match B03's own visibility change (View 0x3f40..0x3fba):
 * hide the parent layer and turn off drawing and hit testing together. */
static void bar_visible(void *bar, u32 visible) {
    if (!bar || dword(bar, 0x64) == visible) return;
    void *layer = ptr(bar, 8);
    if (layer) call(layer, 0xf0, 4, !visible, 0);
    property(bar, 0x194, 0, visible);
}

static void hide(void *view, u32 from) {
    for (u32 i = from; i <= PUB_LABEL; ++i) {
        if (i == FOOD_TILE || (i >= TILE && i < PUB_LABEL))
            bar_visible(widget(view, i), 0);
        else
            position(view, i, -10000, -10000);
    }
}

static u32 unlocks(void *house) {
    void *city = (void *)call(house, 0x38, 0, 0, 0);
    if (!city) return 0;
    void *owner = (void *)call(city, 0x40, 0, 0, 0);
    if (!owner) return 0;
    Property p;
    reset(&p);
    call(owner, 0x98, 0x21, (uptr)&p, 0);
    return (u32)p.value;
}

static u32 guidance(u32 tier, int required, u32 stock) {
    if (!(stock & UNKNOWN)) {
        if (!(stock & NEARBY)) return NEED_TAVERN;
        if (!(stock & VODKA))
            return required && !(stock & (BEER | RUM)) ? NEED_BOTH : NEED_VODKA;
        if (required && !(stock & (BEER | RUM))) return NEED_MIDDLE;
        if (tier == MERCHANT && !(stock & TOGETHER)) return ONE_TAVERN;
    }
    if (tier == PIONEER) return ONLY_VODKA;
    if (tier == SETTLER) return OPTIONAL_BEER;
    if (!required) return UNTIL_200;
    if (tier == MERCHANT && (stock & TOGETHER)) return EXTRA;
    return EITHER;
}

/* A native need bar (B18) uses the good ID to enable its hover handler,
 * the format at +90h, and the %s0 / %d0 arguments at +E0h / +CCh.
 * The bar value (1C0) supplies %d0 as well as the fill height. */
static void need_hover(void *bar, u32 good, const char *title, const char *format) {
    property(bar, 0x1bf, 0, good);
    property(bar, 0x1ca, 0, (uptr)title);
    property(bar, 0x1c9, 0, (uptr)format);
}

/* Optional sales cannot reduce fulfilment. Citizens share one target
 * across Beer and Rum. Merchants have two independent 40% targets and
 * either can cover the requirement. Round the weighted result once. */
static u32 tavern_percent(u32 tier, int required, const u32 drinks[3]) {
    if (!required) return drinks[0];
    u32 middle = tier == MERCHANT
        ? (drinks[1] > drinks[2] ? drinks[1] : drinks[2])
        : drinks[1] + drinks[2];
    if (middle > 100) middle = 100;
    return (drinks[0] + 4 * middle + 2) / 5;
}

static void percentage(void *label, u32 value) {
    if (value > 100) {
        text(label, "-");
        return;
    }
    char percent[5], *p = percent;
    if (value == 100) *p++ = '1';
    if (value >= 10) *p++ = (char)('0' + value / 10 % 10);
    *p++ = (char)('0' + value % 10);
    *p++ = '%';
    *p = 0;
    text(label, percent);
}

/* Keep the original Tavern widget, image and native hover dispatch. Only
 * the three physical drinks need new bars. */
static u8 *layout_services(void *view, const char **format) {
    u8 *grid = widget(view, 6);
    u32 count = dword(view, 0x7f4);
    /* A newly selected panel can precede the first service update. B03
     * starts at -1 (all slots) while the panel still reports zero. Never
     * reposition it or index a child until the two counts agree. */
    if (!grid || count > 8 || dword(grid, 0xd8) != count) return 0;
    uptr first = (uptr)ptr(grid, 0x98), last = (uptr)ptr(grid, 0xa0);
    if (!first || last < first || (last - first) / sizeof(void *) < count) return 0;
    int x = (int)*(float *)((u8 *)view + 0x6f8) + 15;
    int y = (int)*(float *)((u8 *)view + 0x6fc) + 470;
    u8 *pub = 0;
    u32 slot = 0;
    for (u32 i = 0; i < count; ++i) {
        u8 *child = (u8 *)call(grid, 0x48, 0xb00, i, 0);
        if (!child) continue;
        if (!i) *format = ptr(child, 0x90);
        if (child[0xc0] == SERVICE) {
            pub = child;
            place(view, child, 177, 361);
        } else {
            place(view, child, 15 + 54 * slot, 470);
            ++slot;
        }
    }
    /* B03's input bounds and its drawing layer are separate. A reused
     * house panel can lose the mug on redraw if the layer still starts
     * at y=416. Match both rectangles without resetting the children. */
    int top = pub ? y - 109 : y;
    u32 height = pub ? 159 : slot ? 50 : 0;
    *(int *)(grid + 0x18) = x;
    *(int *)(grid + 0x1c) = top;
    call(grid, 0xa8, 212, height, 0);
    void *layer = ptr(grid, 8);
    if (layer && height) {
        call(layer, 0xb0, (iptr)x, (iptr)top, 0);
        call(layer, 0xd0, 212, height, 0);
    }
    return pub;
}

static void refresh(void *view) {
    if (!widget(view, PUB_LABEL)) return;
    void *house = ptr(view, 0x808);
    if (!house || call(house, 0x30, 0, 0, 0) != 0x1a00) {
        hide(view, FOOD_TILE);
        return;
    }
    u32 lang = language(view);
    int occupied = word(house, 0x52) != 0;
    const char *format = 0;
    u8 *pub = layout_services(view, &format);
    if (!format || !*format) format = "%s0: %d0%%";
    void *icon = widget(view, FOOD_TILE);
    void *label = widget(view, FOOD_LABEL);
    position(view, FOOD_TILE, 177, 144);
    position(view, FOOD_LABEL, 171, 196);
    need_hover(icon, 26, messages[FOOD][lang], occupied ? format : "%s0: -");
    bar_visible(icon, 1);
    property(label, 0x1c9, 0, (uptr)messages[FOOD][lang]);
    percentage(label, occupied ? dword(icon, 0xc4) : 101);
    const u8 *needs = ptr(house, 0x48);
    if (!occupied || !needs || !needs[2] || needs[2] > 18 || needs[0] > MERCHANT ||
        needs[SERVICE + 3] >= needs[2] || needs[0x64 + 4 * needs[SERVICE + 3]] != SERVICE) {
        hide(view, MESSAGE);
        return;
    }

    u32 tier = needs[0], mask = unlocks(house);
    const u8 *records = ptr(needs, 0x118);
    if (!records || records[SERVICE * 26 + 2] >= 32 ||
        !(mask & (1u << records[SERVICE * 26 + 2]))) {
        hide(view, MESSAGE);
        return;
    }
    int required = tier == MERCHANT || (tier == CITIZEN && (mask & DISTILLERY));
    u32 percent[3] = {0};
    int tracked = drink_percentages(house, percent);
    u32 stock = house_drinks(house);
    if (!(mask & BREWERY)) {
        stock &= ~BEER;
        percent[1] = 0;
    }
    if (!(mask & DISTILLERY)) {
        stock &= ~RUM;
        percent[2] = 0;
    }
    /* The reviewed diets use at most eleven native goods. Reserve column
     * four of rows three and four for the summary, in line with Food. */
    if (!pub || dword(pub, 0xa0) == 0xffff || dword(view, 0x7f0) > 11) {
        hide(view, MESSAGE);
        return;
    }
    u32 hint = guidance(tier, required, stock);
    u32 total = tavern_percent(tier, required, percent);
    void *amount = widget(view, PUB_LABEL);
    property(pub, 0x1c0, 0, total);
    property(pub, 0x1ca, 0, (uptr)messages[PUB][lang]);
    percentage(amount, total);
    property(amount, 0x1c9, 0, (uptr)messages[hint][lang]);
    position(view, PUB_LABEL, 173, 413);

    u32 count = tier == PIONEER ? 1 : tier == SETTLER ? 2 : 3;
    for (u32 i = 0; i < 3; ++i) {
        void *tile = widget(view, TILE + i);
        if (i >= count) {
            bar_visible(tile, 0);
            continue;
        }
        u32 good = i ? 53 + i : 29;
        u32 locked = (i == 1 && !(mask & BREWERY)) || (i == 2 && !(mask & DISTILLERY));
        const char *title = name(view, good);
        if (!locked && i && tier != MERCHANT)
            title = messages[!required ? BEER_EXTRA : i == 1 ? BEER_OPTION : RUM_OPTION][lang];
        const char *tip = locked ? messages[LOCKED][lang] :
                          tracked ? format : messages[UNTRACKED][lang];
        /* Nearby stock is only a hint. A last delivery still counts after
         * the Tavern runs dry. A full local stock cannot fill a house bar. */
        u32 value = percent[i];
        int grey = locked || (!value && !(stock & (UNKNOWN | (1u << i))));
        typedef int (*Frame)(int);
        int frame = ((Frame)(base(view) + (grey ? 0x3c970 : 0x3c930)))(good);
        property(tile, 0x198, 0, (u32)frame);
        property(tile, 0x1c0, 0, value);
        need_hover(tile, good, title, tip);
        place(view, tile, 15 + 54 * i, 398);
        bar_visible(tile, 1);
    }
    text(widget(view, MESSAGE), messages[hint][lang]);
    property(widget(view, MESSAGE), 0x1c9, 0, (uptr)messages[hint][lang]);
    int height = (int)*(float *)((u8 *)view + 0x708);
    if (height >= 548) position(view, MESSAGE, 5, 526);
    else position(view, MESSAGE, -10000, -10000);
}

static iptr food(void *view, uptr rva, uptr a, uptr b, uptr c) {
    return ((Method)(base(view) + rva))(view, a, b, c);
}

EXPORT iptr house_create(void *view, uptr a, uptr b, uptr c) {
    iptr result = food(view, 0xe68c0, a, b, c);
    if ((int)result < 0) return result;
    if (!widget(view, MESSAGE) || widget(view, TILE)) return (int)0x80004005u;
    for (u32 i = FOOD_LABEL; i <= PUB_LABEL; ++i) {
        int tile = i >= TILE && i < PUB_LABEL;
        void *w = widget(view, i);
        if (i >= TILE) {
            if ((int)call(view, 0x178, tile ? 0xb18 : 0xb1c, (uptr)&w, (uptr)ptr(view, 0x6c8)) < 0 ||
                !w || (u32)call(view, 0x50, (uptr)w, i, 0) != i) return (int)0x80004005u;
            call(w, 0x80, i, 0, 0);
            call(w, 0x58, (uptr)ptr(view, tile ? 0x710 : 0x730), 0, 0);
            property(w, 0x19d, 0, (uptr)view);
        }
        u32 width = tile ? 50 : i == FOOD_LABEL ? 62 : i == MESSAGE ? 236 : 58;
        call(w, 0xa8, width, tile ? 50 : 18, 0);
        if (tile) {
            /* Food has already resolved BALKENWOHNHAUS from the active skin. */
            *(u32 *)((u8 *)w + 0xc8) = dword(widget(view, FOOD_TILE), 0xc8);
            /* Hidden bars also receive draw calls. Use the same initial
             * frame as the game's eight B18 service bars, never 0xffff. */
            property(w, 0x198, 0, dword(view, 0x7f8));
            property(w, 0x1bc, 0, 100);
            property(w, 0x194, 0, 1);
            property(w, 0x190, 0, 1);
            property(w, 0x1c2, 0, 0);
            property(w, 0x1c0, 0, 0);
        } else {
            if (i == PUB_LABEL) text(w, "-");
            property(w, 0x1c6, 0, 1);
        }
    }
    hide(view, FOOD_TILE);
    return result;
}

EXPORT iptr house_layout(void *view, uptr a, uptr b, uptr c) {
    iptr result = food(view, 0xe6dd0, a, b, c);
    if ((int)result >= 0) refresh(view);
    return result;
}
EXPORT iptr house_set(void *view, uptr a, uptr b, uptr c) {
    iptr result = food(view, 0xe6e10, a, b, c);
    if (a && ptr(view, 0x808) == (void *)a) refresh(view);
    else hide(view, FOOD_TILE);
    return result;
}
EXPORT iptr house_tick(void *view, uptr a, uptr b, uptr c) {
    iptr result = food(view, 0xe6e70, a, b, c);
    if (a == 1) refresh(view);
    return result;
}
EXPORT iptr house_update(void *view, uptr a, uptr b, uptr c) {
    iptr result = food(view, 0xe6eb0, a, b, c);
    refresh(view);
    return result;
}
