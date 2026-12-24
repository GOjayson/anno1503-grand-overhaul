/* Anno 1503 HE AMD64, single-ship view. The loader verifies View.dll and
 * the original five tViewInfoSchiff vtable entries. The page, its controls
 * and its drawing surface belong to the game and use native destruction.
 * Never grow the ship object or change the eight existing tab IDs. */
#include "navy.h"
#include <stddef.h>
#include <string.h>

#if defined(_WIN32)
#define PANEL_EXPORT __declspec(dllexport)
#else
#define PANEL_EXPORT
#endif

typedef unsigned char *Object;
typedef uintptr_t Word;
typedef intptr_t (*Method)(Object, Word, Word, Word);
typedef intptr_t (*Input)(Object, Word, Word, int, int);
typedef void (*Click)(Object, unsigned, unsigned, int, int);
typedef struct {
    unsigned state, pad;
    Word data;
    unsigned char extra[264];
} Value;
_Static_assert(sizeof(void *) == 8 && offsetof(Value, data) == 8, "HE AMD64");

enum {
    SHIP_VIEW = 0xad7e8, EMPTY_VIEW = 0xab6f0, TAB_STRIP = 0xa51f0,
    CAPTAIN = 8, TAB_WIDTH = 42, TAB_HEIGHT = 46,
    SUBJECT_WIDTH = 26, SUBJECT_LEFT = 25 + (220 - SUBJECT_WIDTH * NAVY_TABS) / 2,
    CELLS = 6, LINES = 3, EDGES = 8, YARD_ROWS = 3,
    PLATE = 0, CATEGORY, ARROW = CATEGORY + NAVY_TABS, PAINT = ARROW + EDGES,
    BADGE = PAINT + CELLS, BAR = BADGE + CELLS, NAME = BAR + YARD_ROWS, PROGRESS,
    TITLE, NOTE, SUMMARY, BONUS, YARD_TITLE = BONUS + LINES, DESTINATION, ACTION, RESET,
    CAPTION, PREVIOUS = CAPTION + CELLS, NEXT,
    FIRST_CLICK, YARD_CLICK = FIRST_CLICK + CELLS, TAB_CLICK = YARD_CLICK + YARD_ROWS,
    BACK_CLICK = TAB_CLICK + NAVY_TABS, LAST_CLICK,
    GAD_TEXT = 0xb1c, GAD_PICTURE = 0xb17, GAD_CLICK = 0xb08,
    GAD_TAB = 0xb0d, INFO_EMPTY = 0xa1b
};
#define AT(type, obj, pos) (*(type *)((obj) + (pos)))
#define PTR(obj, pos) AT(Object, obj, pos)
#define VIRTUAL(type, obj, slot) AT(type, PTR(obj, 0), slot)
#define FAIL ((int32_t)0x80004005u)
#define NAVY_VIEW_ORIGINAL(view, rva) ((Word)PTR(view, 0) - SHIP_VIEW + (rva))

static intptr_t invoke(Object obj, unsigned slot, Word a, Word b, Word c) {
    return VIRTUAL(Method, obj, slot)(obj, a, b, c);
}

static Object item(Object owner, unsigned first, unsigned index) {
    if (!owner) return NULL;
    Word begin = AT(Word, owner, first), end = AT(Word, owner, first + 8);
    if (!begin || end < begin || (end - begin) / sizeof(Object) <= index)
        return NULL;
    return ((Object *)begin)[index];
}

static Object control(Object view, unsigned slot) {
    return item(view, 0x750, slot);
}

static Object our_page(Object view) {
    Object page = item(view, 0x768, CAPTAIN);
    if (!page || (Word)PTR(page, 0) != (Word)PTR(view, 0) - SHIP_VIEW + EMPTY_VIEW)
        return NULL;
    return page;
}

static void property(Object obj, unsigned key, Word data) {
    Value value = {0};
    value.data = data;
    invoke(obj, 0xa0, key, (Word)&value, 0);
}

/* Resolve names at runtime. 8-bit and localized resource IDs differ. */
static unsigned resource(Object view, const char *name) {
    Value value = {0};
    memcpy((unsigned char *)&value + 8, name, strlen(name) + 1);
    Object sheet = PTR(view, 0x710);
    if (!sheet || !invoke(sheet, 0x98, 10, (Word)&value, 0)) return UINT32_MAX;
    return (unsigned)value.data;
}

static Object make(Object host, Object parent, Object surface,
                   unsigned kind, unsigned slot) {
    Object result = NULL;
    if ((int)invoke(host, 0x178, kind, (Word)&result, (Word)surface) < 0 || !result)
        return NULL;
    if ((unsigned)invoke(parent, 0x50, (Word)result, slot, 0) != slot) {
        invoke(result, 0, 1, 0, 0);
        return NULL;
    }
    return result;
}

static Object widget(Object page, unsigned slot, unsigned kind, int w, int h) {
    Object wgt = make(page, page, PTR(page, 0x6c8), kind, slot);
    if (!wgt) return NULL;
    invoke(wgt, 0x80, slot, 0, 0);
    invoke(wgt, 0xa8, w, h, 0);
    property(wgt, 0x19d, (Word)page);
    if (kind != GAD_CLICK) {
        /* Decorative controls never steal mouse input from the action rows. */
        property(wgt, 0x192, 1);
        invoke(wgt, 0x58, (Word)PTR(page, kind == GAD_TEXT ? 0x730 : 0x710), 0, 0);
    }
    return wgt;
}

/* The position is in the same logical coordinates as the existing pages,
 * independent of Windows DPI and the chosen game resolution. */
static void place(Object page, unsigned slot, int x, int y) {
    Object w = control(page, slot);
    if (!w) return;
    int left = (int)(AT(float, page, 0x6f8) + x);
    int top = (int)(AT(float, page, 0x6fc) + y);
    invoke(w, 0xc0, (Word)(intptr_t)left, (Word)(intptr_t)top, 0);
}

/* The ship page is 220 wide. Keep full-size school icons on a two-row
 * grid and put one strip of inset tabs inside the existing Captain page.
 * Each entry maps one screen position to navy_tree, independently of
 * the persistent skill bit. -1 leaves an empty cell. */
enum { GUNS, SEA, ARMS, CIVIL, TOWN, CRAFT, PORT, GOODS, PALETTES };
enum { ACCURACY = 1 };
typedef struct { int skill; unsigned set, frame; } Node;
typedef struct { const char *name, *tip; Node grid[CELLS]; } Discipline;
#define GAP {-1, 0, 0}
static const Discipline pages[NAVY_TABS] = {
    {"Gunnery", "Gunnery - reload, gun damage and special shots. See Accuracy for hit chance.", {
        {0,GUNS,4}, {1,GUNS,5}, {3,CRAFT,22},
        {2,GUNS,6}, {4,GUNS,8}, {5,ARMS,7}
    }},
    {"Accuracy", "Accuracy - chance to hit enemy ships with each cannonball.", {
        GAP, {39,ARMS,10}, GAP,
        GAP, {40,ARMS,12}, GAP
    }},
    {"Naval Warfare", "Naval Warfare - pirate hunting, shore bombardment and troops.", {
        {6,ARMS,0}, {8,GUNS,7}, {9,ARMS,1},
        {7,GOODS,1}, {10,CIVIL,4}, {42,ARMS,3}
    }},
    {"Survival", "Survival - ship repairs and protection at low hull strength.", {
        {11,CRAFT,20}, {12,CIVIL,5}, {13,CIVIL,8},
        {14,SEA,0}, {15,SEA,5}, {16,GUNS,0}
    }},
    {"Seamanship", "Seamanship - sailing, handling, pursuit and vigilance.", {
        {17,CRAFT,13}, {18,SEA,1}, {19,SEA,3},
        GAP, {20,TOWN,24}, {38,SEA,2}
    }},
    {"Commerce", "Commerce - cargo management and merchant profits.", {
        {21,PORT,0}, {23,CIVIL,9}, {24,TOWN,3},
        {22,PORT,4}, {41,PORT,1}, {25,PORT,2}
    }},
    {"Exploration", "Exploration - scouting, navigation and expeditions.", {
        {26,ARMS,4}, {27,CIVIL,3}, {31,PORT,5},
        {28,TOWN,12}, {29,CIVIL,6}, {30,TOWN,0}
    }},
    {"Legendary", "Legendary - choose one specialization at level 10. Reset skills at a shipyard to choose again.", {
        {32,SEA,4}, {33,GUNS,2}, {34,CRAFT,21},
        {35,CRAFT,25}, {36,CRAFT,24}, {37,ARMS,6}
    }},
};
#undef GAP

/* Native school, goods and building paintings. The building groups store
 * triplets of regular, selected and grey paintings rather than two sheets. */
static const struct { const char *color, *grey; unsigned count; } sets[PALETTES] = {
    {"FORSCHUNGMILITAR2", "FORSCHUNGMILITAR2_GRAU", 9},
    {"FORSCHUNGSCHIFFE", "FORSCHUNGSCHIFFE_GRAU", 9},
    {"FORSCHUNGMILITAR1", "FORSCHUNGMILITAR1_GRAU", 13},
    {"FORSCHUNGZIVIL", "FORSCHUNGZIVIL_GRAU", 11},
    {"THUMBNAILDIVERSES", NULL, 29},
    {"THUMBNAILHANDWERK", NULL, 26},
    {"THUMBNAILSEEFAHRT", NULL, 10},
    {"WARENICONS_ROHSTOFF", "WARENICONS_ROHSTOFF_GREY", 21}
};
typedef struct {
    Object sheet;
    unsigned base[PALETTES][2], overlay, bar;
} Artwork;
static Artwork art;
static unsigned subject, folio;
static Object displayed;
enum { DOWN = 4, RIGHT = 6, ELBOW = 8, TABS = 10, CLEAR = TABS + NAVY_TABS*2 };

/* Never carry a pending purchase or transfer into another view. */
static void leave_page(void) {
    navy_cancel();
    displayed = NULL;
    subject = folio = 0;
}

/* Each display shares a sheet. Always resolve again on page construction,
 * even when a new display recycled the previous sheet address. */
static int artwork(Object view) {
    Artwork resolved = {0};
    resolved.sheet = PTR(view, 0x710);
    for (unsigned i = 0; i < PALETTES; ++i) {
        unsigned color = resource(view, sets[i].color);
        if (color > UINT32_MAX-3*sets[i].count) return 0;
        unsigned grey = sets[i].grey ? resource(view, sets[i].grey) : color + 2;
        if (grey > UINT32_MAX-sets[i].count) return 0;
        resolved.base[i][0] = grey;
        resolved.base[i][1] = color;
    }
    resolved.overlay = resource(view, "NAVY_CAPTAIN");
    resolved.bar = resource(view, "DIPLISTE_UNTERGRUND");
    if (resolved.overlay > UINT32_MAX-CLEAR || resolved.bar > UINT32_MAX-2) return 0;
    art = resolved;
    return 1;
}

/* Static arrow positions cover all seven curricula. The eighth page is a
 * single independent choice. Only paint an edge if the destination actually
 * requires its origin, so changing a skill can never light a spurious path. */
static const struct { unsigned from, to, kind; int x, y, w, h; } paths[EDGES] = {
    {0,3,DOWN, 57,224,15,24}, {1,4,DOWN,127,224,15,24}, {2,5,DOWN,197,224,15,24},
    {0,1,RIGHT,89,192,20,15}, {1,2,RIGHT,159,192,20,15},
    {3,4,RIGHT,89,266,20,15}, {4,5,RIGHT,159,266,20,15},
    {1,5,ELBOW,127,224,85,24}
};

/* Marksman spans 77 units in Dutch HE. It sits alone in the second row.
 * Other labels in that position fit the original 70-unit column. */
static int caption_width(unsigned cell) { return cell == 4 ? 82 : 70; }

static void position(Object page) {
    place(page, PLATE, 25, 57);
    place(page, NAME, 29, 61);
    place(page, PROGRESS, 29, 81);
    for (unsigned i = 0; i < NAVY_TABS; ++i) {
        place(page, CATEGORY+i, SUBJECT_LEFT+SUBJECT_WIDTH*i, 104);
        place(page, TAB_CLICK+i, SUBJECT_LEFT+SUBJECT_WIDTH*i, 104);
    }
    place(page, TITLE, 29, 133);
    place(page, NOTE, 29, 226);
    for (unsigned i = 0; i < EDGES; ++i)
        place(page, ARROW+i, paths[i].x, paths[i].y);
    for (unsigned i = 0; i < CELLS; ++i) {
        int x = 39 + 70*(i%3), y = i < 3 ? 174 : 248;
        place(page, PAINT + i, x, y);
        place(page, BADGE + i, x, y);
        place(page, CAPTION + i, x + 25 - caption_width(i)/2, i < 3 ? 153 : 299);
        place(page, FIRST_CLICK + i, x, y);
    }
    place(page, SUMMARY, 55, 323);
    for (unsigned i = 0; i < LINES; ++i)
        place(page, BONUS + i, 29, 344 + 20*i);
    for (unsigned i = 0; i < 2; ++i) {
        place(page, PREVIOUS + i, 30 + i*184, 323);
        place(page, BACK_CLICK + i, 30 + i*184, 321);
    }
    place(page, YARD_TITLE, 29, 405);
    for (unsigned i = 0; i < YARD_ROWS; ++i) {
        int y = 429 + i*31;
        place(page, BAR + i, 30, y);
        place(page, DESTINATION + i, 30, y + 4);
        place(page, YARD_CLICK + i, 30, y);
    }
}

/* Recheck the selected ship and viewer when a native click is delivered.
 * navy_ui additionally verifies the actual game owner and shared yard. */
static Object selected(Object view) {
    Object ship = PTR(view, 0x7f8), viewer = PTR(view, 0x7c8);
    if (!ship || !viewer || invoke(ship, 0x30, 0, 0, 0) != 0x1500 ||
        (Object)invoke(ship, 0x40, 0, 0, 0) != viewer) return NULL;
    return ship;
}

/* tGadText copies property 0x1c4. Skip allocation on unchanged frames. */
static void text(Object page, unsigned slot, const char *value) {
    Object label = control(page, slot);
    const char *prior = AT(const char *, label, 0xa8);
    if (!value) value = "";
    if (!prior || strcmp(prior, value)) property(label, 0x1c4, (Word)value);
}

/* Even a concealed picture can submit its previous frame to the native
 * display. A dedicated clear frame erases unused cells, edges and seals
 * when paginating. All input targets are also disabled independently. */
static void picture(Object page, unsigned slot, unsigned frame) {
    Object w = control(page, slot);
    if (AT(unsigned, w, 0xa0) != frame) property(w, 0x198, frame);
}

static int learned(NavyState state) {
    return state == NAVY_LEARNED || state == NAVY_UNARMED;
}

static void clickable(Object page, unsigned slot, int enabled, const char *tip) {
    Object target = control(page, slot);
    property(target, 0x193, enabled);
    if (tip) property(target, 0x1c9, (Word)tip);
}

/* Both counters fit one decimal digit. No formatting allocation is needed
 * on the display's per-frame path. */
static void counted(Object page, unsigned slot, const char *title, unsigned at, unsigned total) {
    char line[32];
    unsigned n = 0;
    while (*title && n < sizeof line - 6) line[n++] = *title++;
    line[n++] = ' '; line[n++] = ' ';
    line[n++] = (char)('0'+at); line[n++] = '/'; line[n++] = (char)('0'+total);
    line[n] = 0;
    text(page, slot, line);
}

static void curriculum(Object page, const NavyPanel *panel, int allowed) {
    const Discipline *course = pages + subject;
    unsigned count = 0, known = 0, clear = art.overlay + CLEAR;
    for (unsigned i = 0; i < NAVY_TABS; ++i) {
        picture(page, CATEGORY+i, art.overlay + TABS + i*2 + (i == subject));
        clickable(page, TAB_CLICK+i, allowed, NULL);
    }
    for (unsigned i = 0; i < EDGES; ++i) {
        int a = course->grid[paths[i].from].skill, b = course->grid[paths[i].to].skill;
        unsigned frame = clear;
        if (allowed && a >= 0 && b >= 0 && (navy_tree[a].bit & navy_tree[b].requires))
            frame = art.overlay + paths[i].kind + learned(panel->state[a]);
        picture(page, ARROW+i, frame);
    }
    for (unsigned i = 0; i < CELLS; ++i) {
        const Node *node = course->grid + i;
        int k = node->skill;
        if (!allowed || k < 0) {
            picture(page, PAINT+i, clear);
            picture(page, BADGE+i, clear);
            text(page, CAPTION+i, "");
            clickable(page, FIRST_CLICK+i, 0, "");
            continue;
        }
        NavyState state = panel->state[k];
        ++count;
        known += learned(state);
        int color = learned(state) || state == NAVY_LEARN;
        unsigned stride = sets[node->set].grey ? 1 : 3;
        unsigned frame = art.base[node->set][color] + node->frame * stride;
        picture(page, PAINT+i, frame);
        picture(page, BADGE+i, state == NAVY_WAIT ? frame : art.overlay + (unsigned)state - 1);
        text(page, CAPTION+i, navy_tree[k].label);
        property(control(page, CAPTION+i), 0x1c5,
                 state == NAVY_UNARMED ? 0xffde9d : state == NAVY_LEARNED ? 0x98ff9b :
                 state == NAVY_LEARN ? 0x72e0ff : 0xeeeae4);
        clickable(page, FIRST_CLICK+i, 1, navy_tree[k].tip);
    }
    if (allowed && subject == ACCURACY) {
        static const char *const chances[] = {"Accuracy 70%", "Accuracy 80%", "Accuracy 90%"};
        counted(page, TITLE, chances[known], known, count);
    } else if (allowed) counted(page, TITLE, course->name, known, subject == NAVY_TABS-1 ? 1 : count);
    else text(page, TITLE, "");
    text(page, NOTE, !allowed || subject != NAVY_TABS-1 ? "" :
         known ? "Legend chosen" : "Choose one at Lv 10");
}

static void summary(Object page, const NavyPanel *panel, int command, unsigned nav) {
    unsigned n = 0;
    while (n < NAVY_POINTS && panel->bonus[n]) ++n;
    unsigned total = n ? (n + LINES - 1)/LINES : 1;
    if (folio >= total) folio = 0;
    if (nav == BACK_CLICK) folio = (folio + total - 1) % total;
    if (nav == LAST_CLICK) folio = (folio + 1) % total;
    if (command >= 20 && command < 20 + NAVY_NODES) {
        /* Watch and Signals change their text as the ship moves.
         * Find the learned skill even when a live report replaces its label. */
        for (unsigned i = 0; i < n; ++i)
            if (panel->bonus_node[i] == command - 20 + 1)
                folio = i / LINES;
    }
    if (total > 1) counted(page, SUMMARY, "Bonuses", folio+1, total);
    else text(page, SUMMARY, panel->heading);
    text(page, PREVIOUS, total > 1 ? "<" : "");
    text(page, NEXT, total > 1 ? ">" : "");
    clickable(page, BACK_CLICK, total > 1, NULL);
    clickable(page, LAST_CLICK, total > 1, NULL);
    for (unsigned i = 0; i < LINES; ++i) {
        unsigned at = i + folio * LINES;
        text(page, BONUS+i, at < n ? panel->bonus[at] : "");
    }
}

static void refresh(Object view, unsigned click) {
    Object page = our_page(view);
    Object button = item(control(view, 3), 0x98, CAPTAIN);
    if (!page || !button || !control(page, LAST_CLICK)) {
        leave_page();
        return;
    }
    Object ship = selected(view);
    int active = AT(int, view, 0x780) == CAPTAIN;
    if (!active || !ship || ship != displayed) {
        leave_page();
        displayed = active ? ship : NULL;
        click = 0;
    }

    int command = 0;
    if (click >= FIRST_CLICK && click < YARD_CLICK) {
        int k = pages[subject].grid[click-FIRST_CLICK].skill;
        if (k >= 0) command = 20 + k;
    } else if (click >= YARD_CLICK && click < TAB_CLICK) {
        command = 8 + (int)(click - YARD_CLICK);
        folio = 0;
    } else if (click >= TAB_CLICK) {
        navy_cancel();
        if (click < BACK_CLICK) subject = click - TAB_CLICK;
    }
    NavyPanel panel = {0};
    int allowed = ship && (!active || navy_ui(ship, command, &panel));
    /* HE 6d570 repaints the count but 6d650 alone lays out the extra
     * troop row. Refresh that exact cargo page once on a capacity change. */
    if (allowed && panel.berth_change && PTR(ship,0x10) &&
        AT(uint32_t,PTR(ship,0x10),8)==1506) {
        for (unsigned i=0;i<CAPTAIN;++i) {
            Object cargo=item(view,0x768,i);
            if (cargo && (Word)PTR(cargo,0)==NAVY_VIEW_ORIGINAL(view,0xaf328) &&
                (Word)PTR(PTR(cargo,0),0xe0)==NAVY_VIEW_ORIGINAL(view,0x6d650)) {
                invoke(cargo,0xe0,(Word)ship,0,0);
                break;
            }
        }
    }
    property(button, 0x193, allowed);
    if (!active) return;
    if (art.sheet != PTR(view, 0x710) && !artwork(view)) {
        leave_page();
        return;
    }

    text(page, NAME, allowed ? panel.name : "Captain unavailable");
    text(page, PROGRESS, panel.progress);
    curriculum(page, &panel, allowed);
    summary(page, &panel, command, click);
    text(page, DESTINATION, panel.destination);
    text(page, ACTION, panel.action);
    text(page, RESET, panel.reset);
    const int enabled[YARD_ROWS] = {panel.can_cycle, panel.can_act, panel.can_reset};
    for (unsigned i = 0; i < YARD_ROWS; ++i) {
        int hidden = DESTINATION+i == RESET && !panel.reset[0];
        int ready = allowed && !hidden && enabled[i];
        picture(page, BAR+i, hidden ? art.overlay + CLEAR : art.bar + ready);
        clickable(page, YARD_CLICK+i, ready, NULL);
    }
}

/* tGadKlick only calls through 0x6320 on release of the left button.
 * Unlike a screen-coordinate test this honors drag cancellation, the
 * active page, parent clipping, and the native mouse capture lifecycle. */
static void choose(Object view, unsigned id, unsigned flags, int x, int y) {
    (void)x; (void)y;
    if (id < FIRST_CLICK || id > LAST_CLICK || (flags & 1u)) return;
    refresh(view, id);
}

static int contents(Object view, Object page, unsigned bg) {
    leave_page();
    if (!widget(page, PLATE, GAD_PICTURE, 220, 466)) return 0;
    property(control(page, PLATE), 0x198, bg);
    for (unsigned i = 0; i < NAVY_TABS; ++i)
        if (!widget(page, CATEGORY+i, GAD_PICTURE, SUBJECT_WIDTH, 28)) return 0;
    for (unsigned i = 0; i < EDGES; ++i)
        if (!widget(page, ARROW+i, GAD_PICTURE, paths[i].w, paths[i].h)) return 0;
    /* Child order is draw order. Create the frames above the paintings,
     * then the labels and finally the input-only controls. */
    for (unsigned slot = PAINT; slot < BAR; ++slot)
        if (!widget(page, slot, GAD_PICTURE, 50, 50)) return 0;
    for (unsigned slot = BAR; slot < NAME; ++slot)
        if (!widget(page, slot, GAD_PICTURE, 210, 28)) return 0;
    for (unsigned slot = NAME; slot < FIRST_CLICK; ++slot) {
        int width = slot >= PREVIOUS ? 26 : slot >= CAPTION ? caption_width(slot-CAPTION) :
                    slot == SUMMARY ? 160 : 210;
        Object w = widget(page, slot, GAD_TEXT, width, 20);
        if (!w) return 0;
        property(w, 0x1c6, 2);
        if (slot == SUMMARY || slot == YARD_TITLE || slot == NAME ||
            slot == TITLE || slot == NOTE || slot >= PREVIOUS)
            property(w, 0x1c5, 0x86e5ff);
        if (slot == YARD_TITLE) property(w, 0x1c4, (Word)"Shipyard");
    }
    for (unsigned i = FIRST_CLICK; i <= LAST_CLICK; ++i) {
        int width = i < YARD_CLICK ? 50 : i < TAB_CLICK ? 210 : i < BACK_CLICK ? SUBJECT_WIDTH : 26;
        int height = i < YARD_CLICK ? 50 : i < BACK_CLICK ? 28 : 23;
        Object w = widget(page, i, GAD_CLICK, width, height);
        if (!w) return 0;
        property(w, 0x1aa, 1);
        /* HE retains the tip address. All strings have static lifetime. */
        const char *tip = i < YARD_CLICK ? "" :
            i == YARD_CLICK ? "Select another ship at the same shipyard." :
            i == YARD_CLICK+1 ? "Recruit a captain for 5,000 gold at your shipyard. Each transfer or swap costs 2,500 gold." :
            i == YARD_CLICK+2 ? "Reset skills for 10,000 gold. Recover all points and your legendary choice. Keep rank and XP." :
            i < BACK_CLICK ? pages[i-TAB_CLICK].tip :
            i == BACK_CLICK ? "Previous learned bonuses." : "Next learned bonuses.";
        clickable(page, i, 0, tip);
        AT(Click, w, 0x50) = choose;
        PTR(w, 0x58) = view;
    }
    return 1;
}

PANEL_EXPORT intptr_t navy_panel_create(Object view, Word a, Word b, Word c) {
    intptr_t result = ((Method)NAVY_VIEW_ORIGINAL(view, 0x5f7c0))(view, a, b, c);
    if ((int)result < 0) return result;
    Object tabs = control(view, 3);
    if (!tabs || (Word)PTR(tabs, 0) != (Word)PTR(view, 0) - SHIP_VIEW + TAB_STRIP ||
        !item(tabs, 0x98, 7) || !item(view, 0x768, 7) ||
        item(tabs, 0x98, CAPTAIN) || item(view, 0x768, CAPTAIN) ||
        !PTR(view, 0x710) || !PTR(view, 0x730) || !PTR(view, 0x7e8))
        return result;
    /* The original ship strip has exactly 16 sprites. Use the existing
     * sealed commission scroll's normal/selected pair instead of reading
     * past it into the ship-health images. */
    unsigned scroll = resource(view, "VIEWINFOPIELERTAB");
    unsigned bg = resource(view, "INFOUNTERGRUND_LEER");
    if (scroll >= UINT32_MAX - 3 || bg == UINT32_MAX || !artwork(view))
        return result;

    /* Mirror 0x5f800's native page lifecycle with an empty tViewInfoNix.
     * Its child controls, pointer events and surface are managed by View. */
    Object page = make(view, view, PTR(view, 0x6c8), INFO_EMPTY, CAPTAIN);
    if (!page || page != our_page(view)) return FAIL;
    property(page, 0x387, (Word)view);
    invoke(page, 0x80, CAPTAIN, 0, 0);
    invoke(page, 0x50, (Word)PTR(view, 0x710), 0, 0);
    invoke(page, 0x50, (Word)PTR(view, 0x730), 0, 0);
    invoke(page, 0x58, (Word)PTR(view, 0x7e8), 0, 0);
    /* View+0x1f130 stores the display before dispatching virtual 0x128. */
    if ((int)invoke(page, 0xa8, (Word)PTR(view, 0x6c0), 0, 0) < 0 ||
        !contents(view, page, bg)) return FAIL;

    Object tab = make(view, tabs, PTR(tabs, 8), GAD_TAB, CAPTAIN);
    if (!tab) return FAIL;
    invoke(tab, 0xa8, TAB_WIDTH, TAB_HEIGHT, 0);
    invoke(tab, 0x58, (Word)PTR(view, 0x710), 0, 0);
    property(tab, 0x198, scroll + 2);
    property(tab, 0x197, 1);
    property(tab, 0x19c, CAPTAIN);
    property(tab, 0x1c9, (Word)"Captain - Sail 16 tiles for 1 XP until level 5. Damage an enemy ship for 5 XP or sink it for 25.");
    property(tab, 0x193, 0);
    invoke(tabs, 0xa8, TAB_WIDTH, TAB_HEIGHT * (CAPTAIN + 1), 0);
    return result;
}

PANEL_EXPORT intptr_t navy_panel_layout(Object view, Word a, Word b, Word c) {
    intptr_t result = ((Method)NAVY_VIEW_ORIGINAL(view, 0x5f5a0))(view, a, b, c);
    Object page = our_page(view);
    if ((int)result >= 0 && page) position(page);
    return result;
}

PANEL_EXPORT intptr_t navy_panel_set(Object view, Word a, Word b, Word c) {
    intptr_t result = ((Method)NAVY_VIEW_ORIGINAL(view, 0x5f370))(view, a, b, c);
    if (a && PTR(view, 0x7f8) == (Object)a) refresh(view, 0);
    else leave_page();
    return result;
}

PANEL_EXPORT intptr_t navy_panel_update(Object view, Word a, Word b, Word c) {
    intptr_t result = ((Method)NAVY_VIEW_ORIGINAL(view, 0x5ebf0))(view, a, b, c);
    refresh(view, 0);
    return result;
}

PANEL_EXPORT intptr_t navy_panel_input(Object view, Word event, Word flags, int x, int y) {
    int before = AT(int, view, 0x780);
    intptr_t result = ((Input)NAVY_VIEW_ORIGINAL(view, 0x5f430))(view, event, flags, x, y);
    if (before != CAPTAIN && AT(int, view, 0x780) == CAPTAIN) refresh(view, 0);
    else if (before == CAPTAIN && AT(int, view, 0x780) != CAPTAIN) leave_page();
    return result;
}
