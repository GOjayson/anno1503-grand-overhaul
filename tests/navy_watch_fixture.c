/* Portable ABI fixture for the actual Navy sight and harbor handlers. */
#define NAVY_WATCH_FIXTURE
#undef NDEBUG
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <string.h>

static _Alignas(8) unsigned char module[0x110000];
static uintptr_t watch_base(void) { return (uintptr_t)module; }
static uintptr_t game_base(void) { return (uintptr_t)module; }
static char message[144];
static int deliveries, busy;
static int alert_line(const char *text) {
    if (busy) return 0;
    assert(strlen(text)<sizeof message);
    strcpy(message,text);
    deliveries++;
    return 1;
}
#include "../src/anno1503_overhaul/native/navy/watch.c"

static _Alignas(8) unsigned char world[0x7040], islands[4][0x158], list[0x60], ore[0x48], definition[0x20];
static _Alignas(8) unsigned char players[8 + 32*8], player[0x300], enemy[0x300], neutral[0x300];
/* Local ship, 513 enemy ships for the limit check, and one neutral. */
static _Alignas(8) unsigned char vessels[515][0x300], nodes[515][0x18];
static uint64_t learned;
static unsigned calls, clock_ms=60000;
uint32_t navy_now(void *ship) { (void)ship; return clock_ms; }
uint64_t navy_chart_skills(void *ship) { return navy_skills(ship); }
static struct { int radius, viewer, flags; } reveals[2];

uint64_t navy_skills(void *ship) { return ship == vessels[0] ? learned : 0; }

int navy_hostile(void *owner, void *target) {
    assert(owner == player && (target == enemy || target == neutral));
    return target == enemy;
}

static void reveal(void *map, int x, int z, unsigned char r, unsigned flags, int viewer) {
    assert(map == world && x == 83 && z == 40 && calls < 2);
    reveals[calls].radius = r;
    reveals[calls].flags = (int)flags;
    reveals[calls++].viewer = viewer;
}

static void fleet(void *owner, unsigned slot, unsigned first, unsigned size) {
    PTR(players, 8 + 8*slot) = owner;
    PTR(owner, 0) = module + 0xfabe0;
    FIELD(uint32_t, owner, 8) = slot;
    PTR(owner, 0x10) = world;
    PTR(owner, 0x2e8) = size ? nodes[first] : NULL;
    PTR(owner, 0x2f0) = size ? nodes[first + size - 1] : NULL;
    for (unsigned i = first; i < first + size; ++i) {
        PTR(nodes[i], 0) = i == first ? NULL : nodes[i-1];
        PTR(nodes[i], 8) = i + 1 == first + size ? NULL : nodes[i+1];
        PTR(nodes[i], 0x10) = vessels[i];
        memset(vessels[i], 0, sizeof vessels[i]);
        PTR(vessels[i], 0) = module + 0xee000;
        PTR(vessels[i], 0x20) = world;
        PTR(vessels[i], 0x270) = owner;
        FIELD(int16_t, vessels[i], 0xc0) = 9000;
        FIELD(float, vessels[i], 0x28) = 100;
        FIELD(float, vessels[i], 0x30) = 100;
    }
}

static void prepare(void) {
    PTR(world, 0) = module + 0xff650;
    PTR(module + 0xff650, 0x1a0) = (void *)reveal;
    PTR(world, 0x208) = NULL; /* Reports must work without the resident query. */
    PTR(world, 0x210) = players;
    PTR(players, 0) = module + 0xfdbc0;
    fleet(player, 0, 0, 1);
    fleet(neutral, 6, 514, 1);
    fleet(enemy, 31, 1, 8);
}

static void check_discovery(void) {
    const uint64_t look = NAVY_LOOKOUT, nest = look | NAVY_NEST;
    const uint64_t variants[] = {0, look, nest, NAVY_EXPLORER, nest | NAVY_EXPLORER};
    const int expected[] = {14, 15, 16, 20, 22};
    const unsigned terrain[]={48,56,64,56,72};
    for (int i = 0; i < 5; ++i) {
        learned = variants[i];
        assert(navy_chart_radius(vessels[0])==terrain[i]);
        assert(navy_chart_radius(vessels[1])==48);
        calls = 0;
        navy_discover(vessels[0], 83, 40, 14, 5, 0);
        assert(calls == 1 && reveals[0].viewer == 0);
        assert(reveals[0].radius == expected[i] && reveals[0].flags == 5);
    }
    learned |= NAVY_CARTOGRAPHER;
    calls = 0;
    navy_discover(vessels[0], 83, 40, 14, 5, 0);
    assert(calls == 2 && reveals[0].radius == 22 && reveals[0].flags == 5);
    assert(reveals[1].radius == 26 && reveals[1].flags == 4 && reveals[1].viewer == 0);
    calls = 0;
    navy_discover(vessels[0], 83, 40, 14, 5, 3);
    assert(calls == 1 && reveals[0].radius == 14 && reveals[0].viewer == 3);
    calls = 0;
    navy_discover(vessels[0], 83, 40, 14, 1, 0);
    assert(calls == 1 && reveals[0].radius == 14 && reveals[0].flags == 1);
    calls = 0;
    navy_discover(vessels[1], 83, 40, 14, 5, 0);
    assert(calls == 1 && reveals[0].radius == 14);
}

static int cost(void *def,int slot,unsigned good) {
    assert(def == definition && slot == 0);
    return good==41 ? 256 : good==42 ? 6*256 : good==43 ? 0 : 99;
}

static void check_pioneer(void) {
    PTR(definition,0)=module+0x21038;
    PTR(module+0x21038,0x1a0)=(void *)cost;
    learned=NAVY_PIONEER;
    assert(navy_material(definition,vessels[0],41)==192);
    assert(navy_material(definition,vessels[0],42)==1152);
    assert(navy_material(definition,vessels[0],43)==0);
    assert(navy_material(definition,vessels[0],0)==99);
    assert(navy_material(definition,vessels[1],41)==256);
    learned=0;
    assert(navy_material(definition,vessels[0],42)==1536);
}

static _Alignas(8) unsigned char list2[0x60],ore2[0x48],def2[0x20];
static int single=1,writes,events;
static unsigned last_event;
static void announce(void *map,unsigned event,const float *pos,unsigned type,
                     unsigned arg,unsigned viewer,unsigned last) {
    assert(map==world && type==9 && !arg && !viewer && last==255);
    void *o=pos[0]==75 ? ore2 : ore;
    assert(pos[0]==FIELD(float,o,0x20) && pos[1]==0 && pos[2]==FIELD(float,o,0x28));
    assert(!(FIELD(uint32_t,o,0x3c)&1) && events==writes);
    last_event=event;
    events++;
}
int navy_singleplayer(void *w) { return single && w==world; }

static void *first(void *collection,unsigned x,unsigned y) {
    assert(y==92);
    if (collection==list) { assert(x==105); return ore; }
    assert(collection==list2 && x==70);
    return ore2;
}
static void *next(void *collection,void *item) {
    assert((collection==list && item==ore) || (collection==list2 && item==ore2));
    return NULL;
}
static uint32_t known(void *o,int field) {
    assert((o==ore || o==ore2) && field==0);
    return FIELD(uint32_t,o,0x3c);
}
static void discover(void *o,int field,uint32_t mask) {
    assert(known(o,field)==(mask&~1u) && (mask&1));
    FIELD(uint32_t,o,0x3c)=mask;
    writes++;
}
static void setup_ore(unsigned i,void *collection,void *o,void *def,unsigned id,unsigned x) {
    void *land=islands[i];
    PTR(world,0x6640+8*i)=land;
    PTR(land,0)=module+(i ? 0xf33e8 : 0xf2da8);
    PTR(land,0x38)=world;
    FIELD(uint16_t,land,8)=x;
    FIELD(uint16_t,land,10)=92;
    FIELD(uint16_t,land,12)=i ? 20 : 80;
    FIELD(uint16_t,land,14)=20;
    PTR(land,0x48)=collection;
    PTR(collection,0)=module+0xf42f8;
    PTR(collection,0x58)=land;
    PTR(o,0)=module+0xf58e8;
    PTR(o,8)=def;
    PTR(o,0x10)=land;
    PTR(def,0)=module+0x21038;
    FIELD(unsigned,def,8)=id;
    FIELD(float,o,0x20)=(float)x+5;
    FIELD(float,o,0x28)=100;
    FIELD(int32_t,o,0x38)=300*256;
    FIELD(uint32_t,o,0x3c)=0x80000008u;
}

static void check_survey(void) {
    const uint64_t charts=NAVY_LOOKOUT|NAVY_CARTOGRAPHER, trained=charts|NAVY_EXPEDITION;
    void *ship=vessels[0];
    PTR(module+0xf42f8,0x28)=(void *)first;
    PTR(module+0xf42f8,0x20)=(void *)next;
    PTR(module+0xf58e8,0xf8)=(void *)known;
    PTR(module+0xf58e8,0xf0)=(void *)discover;
    PTR(module+0xff650,0x1a8)=(void *)announce;
    setup_ore(0,list,ore,definition,1561,105);
    setup_ore(1,list2,ore2,def2,1661,70);
    FIELD(float,ore,0x20)=156;
    navy_watch(ship,charts);
    navy_watch(vessels[1],trained);
    single=0;
    navy_watch(ship,trained);
    single=1;
    assert(!writes && !deliveries);
    /* Two coasts, no settlement or prior contact. Preserve both prior
     * viewers, the island discovery flags and the resource itself. */
    navy_watch(ship,trained);
    assert(writes==2 && events==2 && last_event==13 && !deliveries);
    assert(known(ore,0)==0x80000009u && known(ore2,0)==0x80000009u);
    assert(FIELD(int32_t,ore,0x38)==300*256 && !FIELD(uint16_t,islands[0],0x12e));
    assert(!navy_report(ship,NAVY_EXPEDITION));
    navy_watch(ship,trained);
    assert(writes==2 && events==2);
    /* Range follows this captain, using a disk rather than a square. */
    for (unsigned i=0;i<4;i++) {
        unsigned r=56+(i&1 ? 8 : 0)+(i&2 ? 8 : 0);
        uint64_t mask=trained|(i&1 ? NAVY_NEST : 0)|(i&2 ? NAVY_EXPLORER : 0);
        FIELD(uint32_t,ore,0x3c)=0;
        FIELD(unsigned,definition,8)=1560+i+(i>0);
        FIELD(float,ore,0x20)=(float)(100+r);
        FIELD(float,ore,0x28)=101;
        navy_watch(ship,mask);
        assert(!known(ore,0));
        FIELD(float,ore,0x28)=100;
        navy_watch(ship,mask);
        const unsigned expected[]={13,14,17,15};
        assert(known(ore,0)==1 && last_event==expected[i]);
    }
    FIELD(uint32_t,ore,0x3c)=0;
    FIELD(float,ore,0x20)=110;
    FIELD(unsigned,definition,8)=1565;
    navy_watch(ship,trained); /* unrelated occurrence */
    FIELD(unsigned,definition,8)=1561;
    FIELD(uint8_t,ore,0x41)=1;
    navy_watch(ship,trained);
    FIELD(uint8_t,ore,0x41)=0;
    FIELD(int32_t,ore,0x38)=0;
    navy_watch(ship,trained);
    FIELD(int32_t,ore,0x38)=256;
    FIELD(float,ore,0x20)=104; /* outside parent */
    navy_watch(ship,trained);
    FIELD(float,ore,0x20)=110;
    PTR(ore,0x10)=islands[1];
    navy_watch(ship,trained);
    PTR(ore,0x10)=islands[0];
    PTR(players,8)=enemy;
    navy_watch(ship,trained);
    PTR(players,8)=player;
    assert(!known(ore,0));
    PTR(world,0)=module+0xff1d8; /* abstract +1a8 is not callable */
    navy_watch(ship,trained);
    assert(!known(ore,0));
    PTR(world,0)=module+0xff650;
    navy_watch(ship,trained);
    assert(known(ore,0)==1 && last_event==16 && events==7 && writes==7);
}

static void check_contacts(void) {
    const uint64_t signal = NAVY_SIGNAL | NAVY_NEST | NAVY_LOOKOUT;
    void *ship = vessels[0];
    FIELD(float, vessels[1], 0x28) = 97;
    FIELD(float, vessels[1], 0x34) = -2;   /* moving away */
    FIELD(uint16_t, vessels[1], 0x54) = 1;
    FIELD(float, vessels[2], 0x30) = 81;
    FIELD(float, vessels[2], 0x3c) = 1;    /* closing from the north */
    PTR(vessels[3], 0x270) = neutral;
    PTR(vessels[4], 0x20) = NULL;
    PTR(vessels[5], 0) = module;
    FIELD(int16_t, vessels[6], 0xc0) = 0;
    FIELD(uint16_t, vessels[7], 0x54) = 0x0e;
    FIELD(float, vessels[8], 0x28) = NAN;
    navy_watch(ship, signal);
    assert(!strcmp(navy_report(ship, NAVY_SIGNAL), "Signals: all clear"));
    assert(!navy_report(ship, NAVY_VIGILANT));
    navy_watch(ship, signal | NAVY_VIGILANT);
    assert(!strcmp(navy_report(ship, NAVY_VIGILANT), "Watch: 2 hostiles"));
    assert(!strcmp(navy_report(ship, NAVY_SIGNAL), "Closing N, 19 tiles"));
    assert(deliveries==1 && strstr(message,"Closing from N, 19 tiles"));
    FIELD(float, vessels[2], 0x30) = 78;
    navy_watch(ship, signal | NAVY_VIGILANT | NAVY_EXPLORER);
    assert(!strcmp(navy_report(ship, NAVY_SIGNAL), "Closing N, 22 tiles"));
    FIELD(float, ship, 0x34) = -3;         /* now catching up to the closer ship */
    navy_watch(ship, signal | NAVY_VIGILANT | NAVY_EXPLORER);
    assert(!strcmp(navy_report(ship, NAVY_SIGNAL), "Closing W, 3 tiles"));
    fleet(enemy, 31, 1, 0);
    navy_watch(ship, signal | NAVY_VIGILANT);
    assert(!strcmp(navy_report(ship, NAVY_VIGILANT), "Watch: 0 hostiles"));
    assert(!strcmp(navy_report(ship, NAVY_SIGNAL), "Signals: all clear"));
    assert(!navy_report(ship, NAVY_DRILL));
    navy_watch(vessels[1], NAVY_VIGILANT);
    navy_watch_forget(ship);
    assert(!navy_report(ship, NAVY_VIGILANT) && !navy_report(ship, NAVY_EXPEDITION));
    assert(navy_report(vessels[1], NAVY_VIGILANT));
}

static void check_trade_route(void) {
    /* Ines learns Watch while sailing. Only the last ship is near the route. */
    uint64_t skills = NAVY_DRILL | NAVY_RIGGING | NAVY_HELMSMAN | NAVY_NAVIGATOR | NAVY_CARGO;
    void *ship = vessels[0];
    fleet(enemy, 31, 1, 257);
    strcpy((char *)ship+0x298,"Silassona");
    deliveries=0;
    FIELD(float, ship, 0x28) = 148.625f;
    FIELD(float, ship, 0x30) = 490.5f;
    FIELD(float, ship, 0x34) = 0.5f;
    FIELD(uint16_t, ship, 0x54) = 1;
    FIELD(float, vessels[257], 0x28) = 169.125f;
    FIELD(float, vessels[257], 0x30) = 490.5f;
    navy_watch(ship, skills);
    assert(!navy_report(ship, NAVY_VIGILANT));
    skills |= NAVY_VIGILANT;
    navy_watch(ship, skills);
    assert(!strcmp(navy_report(ship, NAVY_VIGILANT), "Watch: 0 hostiles"));
    FIELD(float, ship, 0x28) += 0.5f;
    navy_watch(ship, skills);
    assert(!strcmp(navy_report(ship, NAVY_VIGILANT), "Watch: 1 hostile"));
    assert(!navy_report(ship, NAVY_SIGNAL));
    assert(deliveries==1 && strstr(message,"Silassona") && strstr(message,"1 hostile ship"));
    clock_ms+=31000;
    navy_watch(ship,skills);
    assert(deliveries==1); /* persistent encounter */
    FIELD(float, ship, 0x28) += 40.5f;
    navy_watch(ship,skills);
    FIELD(float, ship, 0x28) -= 40.5f;
    busy=1;
    navy_watch(ship,skills);
    assert(deliveries==1);
    busy=0;
    navy_watch(ship,skills);
    assert(deliveries==2);
    FIELD(float, ship, 0x28) += 40.5f;
    navy_watch(ship,skills);
    FIELD(float, ship, 0x28) -= 40.5f;
    clock_ms+=29999;
    navy_watch(ship,skills);
    assert(deliveries==2);
    clock_ms++;
    navy_watch(ship,skills);
    assert(deliveries==3);
    FIELD(float, ship, 0x28) += 40.5f;
    navy_watch(ship, skills);
    assert(!strcmp(navy_report(ship, NAVY_VIGILANT), "Watch: 0 hostiles"));
}

static void check_unavailable(void) {
    void *ship = vessels[0];
    navy_watch(ship, NAVY_VIGILANT | NAVY_SIGNAL);
    assert(!strcmp(navy_report(ship, NAVY_VIGILANT), "Watch unavailable"));
    assert(!strcmp(navy_report(ship, NAVY_SIGNAL), "Signals unavailable"));
}

static void check_rosters(void) {
    /* Partial reports must never leave a stale count or a false all-clear. */
    fleet(player, 0, 0, 1);
    fleet(enemy, 31, 1, 2);
    PTR(world, 0x210) = NULL;
    check_unavailable();
    PTR(world, 0x210) = players;
    PTR(players, 8) = enemy;
    check_unavailable();
    PTR(players, 8) = player;
    FIELD(uint32_t, enemy, 8) = 32;
    check_unavailable();
    FIELD(uint32_t, enemy, 8) = 31;
    PTR(enemy, 0x10) = NULL;
    check_unavailable();
    PTR(enemy, 0x10) = world;
    PTR(enemy, 0x2e8) = NULL;
    check_unavailable();
    PTR(enemy, 0x2e8) = nodes[1];
    PTR(nodes[2], 0) = NULL;
    check_unavailable();
    PTR(nodes[2], 0) = nodes[1];
    PTR(nodes[2], 8) = nodes[1];
    check_unavailable();
    PTR(nodes[2], 8) = NULL;
    PTR(enemy, 0x2f0) = nodes[1];
    check_unavailable();
    fleet(enemy, 31, 1, 513);
    check_unavailable();
    fleet(enemy, 31, 1, 512);
    navy_watch(vessels[0], NAVY_VIGILANT | NAVY_SIGNAL);
    assert(!strcmp(navy_report(vessels[0], NAVY_VIGILANT), "Watch: 512 hostiles"));
    assert(!strcmp(navy_report(vessels[0], NAVY_SIGNAL), "Signals: all clear"));
}

int main(void) {
    prepare();
    check_discovery();
    check_pioneer();
    check_survey();
    check_contacts();
    check_trade_route();
    check_rosters();
    return 0;
}
