/* The WirtsHaus info panel already owns the Vodka tile (4), service switch
 * (5) and operating cost (11,12). Keep those controls and their lifecycle.
 * Register two more native input tiles and three caption controls with the
 * same parent so normal view teardown and resizing handle all five. */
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
    for (int slot = 13; slot <= 17; ++slot) {
        Object widget = 0;
        int tile = slot < 15;
        if (METHOD(Create, view, 0x178)(view, tile ? 0xb1a : 0xb1c, &widget,
                                        FIELD(Object, view, 0x6c8)) < 0 || !widget ||
            METHOD(Register, view, 0x50)(view, widget, slot) != slot) {
            return (int)0x80004005u;
        }
        METHOD(Attach, widget, 0x80)(widget, slot);
        METHOD(Pair, widget, 0xa8)(widget, tile ? 50 : 76, tile ? 50 : 15);
        if (tile) {
            METHOD(Attach, widget, 0x58)(widget, FIELD(Word, view, 0x710));
            METHOD(Attach, widget, 0x58)(widget, FIELD(Word, view, 0x738));
        } else {
            METHOD(Attach, widget, 0x58)(widget, FIELD(Word, view, 0x730));
            set(widget, 0x1c6, 0, 1);  /* centered */
        }
        set(widget, 0x19d, 0, (Word)view);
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
    for (int i = 0; i < 3; ++i) {
        place(view, i ? 12 + i : 4, 20 + i * 80, 58);
        place(view, 15 + i, 7 + i * 80, 109);
    }
    /* Leave the native title and price row fixed. Make room for captions
     * above the input arrow, preserving the frame/portrait alignment. */
    place(view, 2, 115, 124);
    place(view, 7, 55, 154);
    place(view, 6, 60, 164);
    place(view, 3, 115, 297);
    place(view, 5, 100, 342);
    place(view, 8, 156, 357);
    return result;
}

EXPORT void tavern_update(Object view) {
    Object base = image(view);
    ((Update)(base + 0x5e6c0))(view);
    Object *widgets = FIELD(Object *, view, 0x750);
    Object tavern = FIELD(Object, view, 0x7f8);
    for (int i = 0; i < 3; ++i) {
        int good = i ? 53 + i : 29;
        Word name = FIELD(Word, base, 0xce010 + 8 * good);
        /* Native captions require a non-null C string, even while the
         * language resources are loading. Prefer the localized name. */
        if (!name || !*(const char *)name)
            name = (Word)(i == 0 ? "Vodka" : i == 1 ? "Beer" : "Rum");
        set(widgets[15 + i], 0x1c4, 0, name);
        if (!i) continue;  /* original update already formatted local Vodka */
        Object tile = widgets[12 + i];
        set(tile, 0x198, 0, (u32)((Frame)(base + 0x3c930))(good));
        set(tile, 0x1c9, 0, name);
        set(tile, 0x1c9, 1, name);
        u32 stock = METHOD(Stock, tavern, 0x180)(tavern, good);
        char text[16];
        FIELD(Format, base, 0xa1288)(stock >> 8, text, 10);
        set(tile, 0x1c4, 0, (Word)text);
    }
}
