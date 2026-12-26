/* Ship commands run on the native game thread. No pointers leave this DLL
 * in saves. A post is tied to a live hull, a career moves between posts. */
#include "navy.h"
#include "../multiplayer_menu/menu_factory_types.h"
#include <stdio.h>
#include <string.h>
#ifndef NAVY_FIXTURE
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdarg.h>
#include <wchar.h>
static unsigned char *welt(void) { return (unsigned char *)GetModuleHandleW(L"AnnoWelt.dll"); }
static unsigned char *frame(void) { return (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll"); }

/* Opt-in local trial only. Never create a log in ordinary games. An empty
 * NavyTrial.csv next to this copy's executable arms the first sample.
 * Closing each entry lets a tester finish the trial without restarting. */
void navy_trial(const char *format, ...) {
    static int state;
    static wchar_t path[MAX_PATH];
    if (state<0) return;
    if (!state) {
        state=-1;
        DWORD length=GetModuleFileNameW(NULL,path,MAX_PATH);
        if (!length || length>=MAX_PATH) return;
        wchar_t *base=wcsrchr(path,L'\\');
        if (!base || base-path+1+sizeof L"NavyTrial.csv"/sizeof(wchar_t)>MAX_PATH) return;
        memcpy(base+1,L"NavyTrial.csv",sizeof L"NavyTrial.csv");
        state=1;
    }
    HANDLE out=CreateFileW(path,FILE_APPEND_DATA|FILE_READ_ATTRIBUTES,FILE_SHARE_READ,
                           NULL,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,NULL);
    if (out==INVALID_HANDLE_VALUE) { state=-1; return; }
    BY_HANDLE_FILE_INFORMATION info;
    if (!GetFileInformationByHandle(out,&info) || info.nNumberOfLinks!=1 ||
        (info.dwFileAttributes & (FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)) ||
        info.nFileSizeHigh || info.nFileSizeLow>1048576 ||
        (state==1 && info.nFileSizeLow)) {
        state=-1;
    } else {
        state=2;
        char line[192];
        va_list args;
        va_start(args,format);
        int n=vsnprintf(line,sizeof line,format,args);
        va_end(args);
        DWORD written=0;
        if (n<0 || (size_t)n>=sizeof line || !WriteFile(out,line,(DWORD)n,&written,NULL) ||
            written!=(DWORD)n) state=-1;
    }
    CloseHandle(out);
}
#endif

#define AT(type, obj, off) (*(type *)((unsigned char *)(obj) + (off)))
#define PTR(obj, off) AT(void *, obj, off)
enum { FLEET_LIMIT = 512, YARD_LIMIT = 256, MAX_XP = 5400, SAIL_MAX_LEVEL = 5 };
static const uint32_t rank_xp[] = {0,200,500,900,1400,2000,2700,3500,4400,MAX_XP};

typedef struct {
    uint32_t id, xp, distance;
    uint64_t mask;
    uint32_t last[9], started, volley;
    char name[20];
} Captain;
typedef struct {
    void *ship, *world, *owner;
    Captain captain;
    uint32_t last_tick;
    int sampled, peace, pursuing;
} Post;
static Post fleet[FLEET_LIMIT];
static unsigned used;
static uint32_t serial;
enum { RECRUIT_COST = 5000, TRANSFER_COST = 2500, RESET_COST = 10000 };
typedef enum { NO_ORDER, HIRE, MOVE_CAPTAIN, RESET_SKILLS } YardOrder;
typedef struct {
    void *ship, *other, *yard, *home;
    uint32_t source_id, target_id;
    YardOrder pending;
    uint32_t pending_since;
} Selection;
static Selection shown;

void navy_cancel(void) {
    shown.pending=NO_ORDER;
}

int navy_singleplayer(void *world) {
    unsigned char *w = welt(), *f = frame();
    return w && f && world && (PTR(world, 0) == w+0xff650 || PTR(world, 0) == w+0xff1d8)
           && !menu_network_active(f);
}

#ifdef ANNO_NAVY_OVERHAUL
static NavyQueue queue_order;
int navy_network(void) {
    return queue_order && menu_network_active(frame());
}
int navy_simulation(void *world) {
    unsigned char *w=welt();
    return navy_singleplayer(world) ||
        (w && world && (PTR(world,0)==w+0xff650 || PTR(world,0)==w+0xff1d8) && navy_network());
}
#endif

/* The viewer check in the native page is additional to the actual ownership
 * check. Neither the ship's name nor its reusable numeric ID grants control. */
static int owned(void *ship) {
    unsigned char *w = welt();
    if (!ship || !w || PTR(ship,0) != w+0xee000) return 0;
    void *world = PTR(ship,0x20), *owner = PTR(ship,0x270);
    if (!navy_simulation(world) || !owner || PTR(owner,0) != w+0xfabe0 ||
        PTR(owner,0x10) != world || AT(uint32_t,owner,8)>=navy_player_limit()) return 0;
    void *table = PTR(world,0x210);
    return table && PTR(table,0) == w+0xfdbc0 && PTR(table,8+8*AT(uint32_t,owner,8)) == owner;
}

static Post *post(void *ship) {
    for (unsigned i=0; i<used; ++i)
        if (fleet[i].ship == ship) return fleet+i;
    return NULL;
}
static uint32_t id(const Post *p) { return p ? p->captain.id : 0; }

static void leave_battle(void *ship);
void navy_forget(void *ship) {
    leave_battle(ship);
    navy_watch_forget(ship);
    navy_combat_forget(ship);
    if (shown.ship == ship || shown.other == ship) shown = (Selection){0};
    Post *p = post(ship);
    if (p) {
        *p = fleet[--used];
        fleet[used] = (Post){0};
    }
}

static Post *active(void *ship) {
    Post *p = post(ship);
    if (!p) return NULL;
    if (PTR(ship,0x20) != p->world || PTR(ship,0x270) != p->owner) {
        navy_forget(ship);
        return NULL;
    }
    return navy_simulation(p->world) ? p : NULL;
}

uint64_t navy_skills(void *ship) {
    Post *p = active(ship);
    return p ? p->captain.mask : 0;
}
/* Chart queries are read-only. Never retire a post from the renderer. */
uint64_t navy_chart_skills(void *ship) {
    const Post *p=post(ship);
    return p && PTR(ship,0x20)==p->world && PTR(ship,0x270)==p->owner &&
           navy_simulation(p->world) ? p->captain.mask : 0;
}
static void award(Captain *c, uint32_t amount, uint32_t limit) {
    if (c->xp >= limit) return;
    c->xp += amount < limit-c->xp ? amount : limit-c->xp;
}
void navy_xp(void *ship, unsigned amount) {
    Post *p = active(ship);
    if (p) award(&p->captain, amount, MAX_XP);
}
void navy_miles(void *ship, uint32_t subunits) {
    const uint32_t limit = rank_xp[SAIL_MAX_LEVEL-1];
    Post *p = active(ship);
    if (!p || p->captain.xp >= limit) return;
    Captain *c = &p->captain;
    uint64_t distance = (uint64_t)c->distance + subunits;
    award(c, (uint32_t)(distance / UNITS_PER_XP), limit);
    /* A step that reaches level 5 cannot bank distance toward level 6. */
    c->distance = c->xp == limit ? 0 : (uint32_t)(distance % UNITS_PER_XP);
}

/* Skill points belong to the officer. One additional, exclusive choice
 * opens at Admiral and never consumes a regular point. */
static unsigned level(const Captain *c) {
    unsigned n=1;
    while (n<sizeof rank_xp/sizeof rank_xp[0] && c->xp>=rank_xp[n]) n++;
    return n;
}
static int legend_open(const Captain *c) {
    return c && c->xp == MAX_XP && !(c->mask & NAVY_LEGENDS);
}
static int points(const Captain *c) {
    int left = (int)level(c);
    for (uint64_t m=c->mask & ~NAVY_LEGENDS; m; m &= m-1) --left;
    return left;
}
static NavyState skill_state(const Captain *c, const NavySkill *s, int guns, void *ship) {
    if (s->bit==NAVY_QUARTERS) {
        void *figure=PTR(ship,0x10);
        unsigned type=figure ? AT(uint32_t,figure,8) : 0;
        if (type!=1503 && type!=1504 && type!=1506)
            return c && (c->mask&s->bit) ? NAVY_UNARMED : NAVY_LOCKED;
        guns=1; /* Berths work even when this ship carries no cannons. */
    }
    uint64_t learned = c ? c->mask : 0;
    if (learned & s->bit)
        return s->unarmed && !guns ? NAVY_UNARMED : NAVY_LEARNED;
    if (s->bit & NAVY_LEGENDS) return legend_open(c) ? NAVY_LEARN : NAVY_LOCKED;
    if ((learned & s->requires) != s->requires) return NAVY_LOCKED;
    return c && points(c)>0 ? NAVY_LEARN : NAVY_WAIT;
}
static int valid(const Captain *c) {
    uint64_t legend=c->mask & NAVY_LEGENDS;
    if (!c->id || c->xp>MAX_XP || (c->mask >> NAVY_NODES) ||
        (legend && ((legend & (legend-1)) || c->xp!=MAX_XP)) ||
        c->distance >= UNITS_PER_XP || !c->name[0] || c->name[19] || points(c)<0) return 0;
    for (unsigned i=0; i<NAVY_NODES; i++) {
        const NavySkill *s = &navy_tree[i];
        if ((c->mask & s->bit) && (c->mask & s->requires)!=s->requires) return 0;
    }
    for (unsigned i=0; i<sizeof c->name; ++i)
        if (c->name[i] && (c->name[i]<' ' || c->name[i]>'~')) return 0;
    return 1;
}

uint32_t navy_now(void *ship) { return 2u*AT(uint32_t,PTR(ship,0x20),0x1fc); }
int navy_near(void *ship, void *other, unsigned tiles) {
    if (!ship || !other || PTR(ship,0x20)!=PTR(other,0x20)) return 0;
    float dx=AT(float,ship,0x28)-AT(float,other,0x28);
    float dz=AT(float,ship,0x30)-AT(float,other,0x30);
    return dx*dx+dz*dz <= (float)tiles*tiles;
}
uint64_t navy_allies(void *ship, unsigned tiles) {
    uint64_t flags=0;
    if (!ship || !used || !navy_simulation(PTR(ship,0x20))) return 0;
    for (unsigned i=0; i<used; ++i) {
        Post *p=&fleet[i];
        if (p->ship!=ship && PTR(ship,0x20)==p->world && PTR(ship,0x270)==p->owner &&
            PTR(p->ship,0x270)==p->owner && AT(int16_t,p->ship,0xc0)>0 &&
            navy_near(ship,p->ship,tiles)) flags |= p->captain.mask;
    }
    return flags;
}

/* Combat is a condition of the hull. A ship without a captain can still
 * come under fire and cannot receive free repairs during the grace period. */
typedef struct { void *ship; uint32_t when; } Battle;
static Battle battles[FLEET_LIMIT];
static unsigned engaged;
static void leave_battle(void *ship) {
    for (unsigned i=0; i<engaged; i++)
        if (battles[i].ship==ship) { battles[i]=battles[--engaged]; return; }
}
int navy_peace(void *ship) {
    for (unsigned i=0; i<engaged; i++) if (battles[i].ship==ship) {
        if (navy_now(ship)-battles[i].when<15000u) return 0;
        leave_battle(ship);
        break;
    }
    return 1;
}
static void mark_battle(void *ship,uint32_t when) {
    for (unsigned i=0;i<engaged;i++) if (battles[i].ship==ship) {
        battles[i].when=when;
        return;
    }
    if (engaged < FLEET_LIMIT) battles[engaged++] = (Battle){ship,when};
}
static void refresh(void *ship);
void navy_battle(void *ship) {
    if (!owned(ship)) return;
    int changed=navy_peace(ship);
    mark_battle(ship,navy_now(ship));
    if (changed && (navy_skills(ship)&(NAVY_RIGGING|NAVY_EXPLORER))) refresh(ship);
}
float navy_sail(void *ship, float speed) {
    Post *p=active(ship);
    if (!p) return speed;
    uint64_t s=p->captain.mask;
    if ((s&NAVY_PURSUIT) && p->pursuing) return speed*1.15f;
    if (!(s&(NAVY_RIGGING|NAVY_EXPLORER)) || !navy_peace(ship)) return speed;
    unsigned bonus=(s&NAVY_NAVIGATOR) ? 10 : (s&NAVY_RIGGING) ? 5 : 0;
    if (s&NAVY_EXPLORER) bonus+=10;
    return speed*((100+bonus)*0.01f);
}

/* HE 1bd76, 1bdb1 and 1b993. Job 10 in the active byte (+279) targets
 * a resident. +278 is only the requested job. Resolve on the simulation
 * thread, never while loading a save or drawing a menu. The native lookup
 * can return slot zero for a stale index, so check the returned ID too. */
static int pursuing(Post *p) {
    typedef void *(*Entities)(void *);
    typedef void *(*Find)(void *,uint32_t);
    void *ship=p->ship, *world=p->world;
    if (!(p->captain.mask&NAVY_PURSUIT) || AT(uint8_t,ship,0x279)!=10) return 0;
    uint32_t index=AT(uint32_t,ship,0x280);
    void *list=AT(Entities,PTR(world,0),0x148)(world);
    if (!list) return 0;
    void *target=AT(Find,PTR(list,0),0x10)(list,index);
    return target && target!=ship && PTR(target,0)==welt()+0xee000 &&
           AT(uint32_t,target,8)==index && PTR(target,0x20)==world &&
           AT(int16_t,target,0xc0)>0 && !(AT(uint16_t,target,0x54)&6) &&
           navy_hostile(p->owner,PTR(target,0x270));
}

static void check_pursuit(Post *p) {
    int chase=pursuing(p);
    if (chase!=p->pursuing) {
        p->pursuing=chase;
        refresh(p->ship);
    }
}
unsigned navy_volley(void *ship) {
    Post *p=active(ship);
    if (!p) return 0;
    unsigned n=p->captain.volley;
    p->captain.volley=(n+1)%3;
    return n;
}
static const uint64_t timed[9]={NAVY_DOUBLE,NAVY_LAST_STAND,NAVY_UNSINKABLE,
    NAVY_EMERGENCY,NAVY_MASTER_CARPENTER,NAVY_SHIPWRIGHT,NAVY_MAGNATE,NAVY_PIONEER,NAVY_SIGNAL};
static int timer_slot(uint64_t skill) {
    for (int i=0;i<9;i++) if (skill==timed[i]) return i;
    return -1;
}
uint32_t navy_elapsed(void *ship, uint64_t skill) {
    Post *p=active(ship);
    int n=timer_slot(skill);
    if (!p || n<0 || !(p->captain.started&(1u<<n))) return UINT32_MAX;
    return navy_now(ship)-p->captain.last[n];
}
int navy_cooldown(void *ship,uint64_t skill,uint32_t ms) {
    Post *p=active(ship);
    int n=timer_slot(skill);
    if (!p || n<0 || !(p->captain.mask&skill) || navy_elapsed(ship,skill)<ms) return 0;
    p->captain.last[n]=navy_now(ship);
    p->captain.started|=1u<<n;
    return 1;
}

#ifndef NAVY_FIXTURE
/* tBewohnerSchiffPlayer +F0, dispatched by the resident scheduler at C446C.
 * Advance timed skills from simulation time, never from UI refreshes. */
__declspec(dllexport) void navy_update(void *ship, unsigned tick) {
    typedef void (*Update)(void *,unsigned);
    Post *p=active(ship);
    if (p && AT(int16_t,ship,0xc0)>0 && !(AT(uint16_t,ship,0x54)&6)) {
        check_pursuit(p);
        uint32_t now=navy_now(ship);
        if (!p->sampled || now-p->last_tick>=1000) {
            uint64_t s=p->captain.mask;
            int peace=navy_peace(ship);
            if ((s&(NAVY_RIGGING|NAVY_EXPLORER)) && (!p->sampled || p->peace!=peace)) refresh(ship);
            p->sampled=1;
            p->last_tick=now;
            p->peace=peace;
            void *figure=PTR(ship,0x10);
            if (figure && (AT(uint16_t,ship,0x54)&0x201)==1)
                navy_trial("sail,%u,%u,%u,%u,%u,%d,%.5f,%.5f,%.5f,%.5f\n",
                           now, AT(uint32_t,ship,8), AT(uint32_t,figure,8),
                           AT(uint8_t,ship,0x279), AT(uint32_t,ship,0x280), p->pursuing,
                           AT(float,ship,0x4c), AT(float,ship,0x50),
                           AT(float,ship,0x34), AT(float,ship,0x3c));
            navy_merchant_tick(ship,s);
            navy_watch(ship,s);
        }
    }
    ((Update)(welt()+0x1c5d0))(ship,tick);
}
#endif

static int taken(void *world, uint32_t number) {
    for (unsigned i=0; i<used; ++i)
        if (fleet[i].world == world && fleet[i].captain.id == number) return 1;
    return 0;
}
static Post *assign(void *ship, Captain c) {
    if (used == FLEET_LIMIT || post(ship) || !valid(&c) || taken(PTR(ship,0x20),c.id))
        return NULL;
    Post *p = fleet+used++;
    *p = (Post){.ship=ship, .world=PTR(ship,0x20), .owner=PTR(ship,0x270), .captain=c};
    if (c.id > serial) serial = c.id;
    return p;
}
static Post *recruit(void *ship) {
    static const char *const names[] = {
        "Mara", "Pieter", "Ines", "Willem", "Duarte", "Lucia", "Hendrik", "Leonor",
        "Mateo", "Beatriz", "Joris", "Klara", "Raffaele", "Sabine", "Tomas", "Anne"
    };
    do { ++serial; } while (!serial || taken(PTR(ship,0x20),serial));
    Captain c = {.id = serial};
    snprintf(c.name, sizeof c.name, "%s", names[(serial-1)%16]);
    return assign(ship,c);
}

/* V1 is accepted exactly as shipped. V2 stores a split 64-bit skill set,
 * nine elapsed timers in tenths of a second, salvo phase and combat grace.
 * V3 keeps the V2 layout with the new cumulative XP scale.
 * No pointer, absolute clock or reusable ship ID is written. */
static uint32_t check_bytes(const unsigned char *bytes,unsigned len) {
    uint32_t sum = 2166136261u;
    for (unsigned i=0; i<len-4; i++) sum = (sum ^ bytes[i])*16777619u;
    return sum;
}
int navy_encode(void *ship, unsigned char *out) {
    Post *p = active(ship);
    if (!p || !out) return 0;
    const Captain *c = &p->captain;
    uint32_t fields[] = {3, c->id, c->xp, (uint32_t)c->mask, c->distance, (uint32_t)(c->mask>>32)};
    memcpy(out, fields, sizeof fields);
    memcpy(out+24, c->name, sizeof c->name);
    for (unsigned i=0;i<9;i++) {
        uint32_t elapsed=navy_elapsed(ship,timed[i]);
        uint16_t tenths=elapsed>=6553500 ? 65535 : (uint16_t)(elapsed/100);
        memcpy(out+44+i*2,&tenths,2);
    }
    out[62]=(unsigned char)c->volley;
    out[63]=0;
    for (unsigned i=0; i<engaged; i++) if (battles[i].ship==ship) {
        uint32_t elapsed=navy_now(ship)-battles[i].when;
        if (elapsed<15000) out[63]=(unsigned char)(150-elapsed/100);
    }
    uint32_t check = check_bytes(out,NAVY_SAVE_BYTES);
    memcpy(out+NAVY_SAVE_BYTES-4,&check,4);
    return NAVY_SAVE_BYTES;
}
int navy_decode(void *ship, const unsigned char *in, unsigned len) {
    if (!in || (len!=NAVY_SAVE_BYTES && len!=NAVY_LEGACY_BYTES) ||
        !ship || !welt() || PTR(ship,0)!=welt()+0xee000) return 0;
    uint32_t fields[6], check;
    memcpy(fields,in,sizeof fields);
    memcpy(&check,in+len-4,4);
    if (check!=check_bytes(in,len)) return 0;
    if (len==NAVY_LEGACY_BYTES) {
        if (fields[0]!=1 || fields[5] || fields[2]>300 || fields[3]>63) return 0;
    } else if ((fields[0]!=2 && fields[0]!=3) || in[62]>2 || in[63]>150) return 0;
    if (fields[0]<3) {
        /* Retain rank and exact percentage toward the next promotion. */
        uint32_t old=fields[2], i=old/100;
        if (old>900) return 0;
        fields[2]=old==900 ? MAX_XP : rank_xp[i]+(old%100)*(rank_xp[i+1]-rank_xp[i])/100;
    }
    Captain c = {.id=fields[1], .xp=fields[2], .mask=fields[3]|((uint64_t)fields[5]<<32),
                 .distance=fields[4]};
    memcpy(c.name,in+24,sizeof c.name);
    /* Native load has bound the ship and player but may still be assembling
     * the world's player table. The UI requires the fully registered owner. */
    void *owner = PTR(ship,0x270), *world = PTR(ship,0x20);
    if (!navy_simulation(world) || !owner || PTR(owner,0)!=welt()+0xfabe0 ||
        PTR(owner,0x10)!=world || AT(uint32_t,owner,8)>=navy_player_limit()) return 0;
    if (len==NAVY_SAVE_BYTES) {
        c.volley=in[62];
        if (c.volley && !(c.mask&NAVY_VOLLEY)) return 0;
        for (unsigned i=0;i<9;i++) {
            uint16_t elapsed;
            memcpy(&elapsed,in+44+2*i,2);
            if (elapsed==65535) continue;
            if (!(c.mask&timed[i])) return 0;
            c.started|=1u<<i;
            c.last[i]=navy_now(ship)-100u*elapsed;
        }
    }
    if (!assign(ship,c)) return 0;
    if (len==NAVY_SAVE_BYTES && in[63]) mark_battle(ship,navy_now(ship)-15000u+100u*in[63]);
    return 1;
}

/* The idle animation still advances the action timer at +44. Test the
 * horizontal velocity, active job, queued action and outstanding shot. */
static int ready(void *ship) {
    return AT(int16_t,ship,0xc0)>0 && !(AT(uint16_t,ship,0x54)&0x0e) &&
        AT(float,ship,0x34)==0 && AT(float,ship,0x3c)==0 &&
        !PTR(ship,0x98) && !AT(uint16_t,ship,0x278) &&
        (int16_t)(AT(uint16_t,ship,0xc6)-AT(uint16_t,ship,0x56))<=0;
}
static unsigned yards(void *ship, void **out) {
    typedef int (*Query)(void *,int,void **);
    typedef void *(*Owner)(void *);
    if (!ready(ship)) return 0;
    /* Same 0x800-byte result buffer as View's ship service search. */
    Query query = AT(Query,PTR(ship,0),0x190);
    int n = query(ship,2,out);
    if (n<0 || n>YARD_LIMIT) return 0;
    unsigned kept=0;
    for (int i=0; i<n; i++) {
        void *yard=out[i];
        if (yard && AT(Owner,PTR(yard,0),0x40)(yard)==PTR(ship,0x270))
            out[kept++]=yard;
    }
    return kept;
}

typedef struct {
    void *ship[FLEET_LIMIT], *yard[FLEET_LIMIT], *home;
    unsigned count;
} Candidates;
static void candidates(void *ship, Candidates *list) {
    void *nearby[YARD_LIMIT], *dest[YARD_LIMIT];
    unsigned n = yards(ship,nearby);
    if (!n) return;
    list->home = nearby[0];
    void *owner=PTR(ship,0x270), *prev=NULL, *node=PTR(owner,0x2e8);
    unsigned walked=0;
    while (node) {
        if (++walked>FLEET_LIMIT || PTR(node,0)!=prev) { list->count=0; return; }
        void *other=PTR(node,0x10);
        if (other!=ship && owned(other) && PTR(other,0x270)==owner) {
            unsigned m=yards(other,dest);
            void *common=NULL;
            for (unsigned i=0; i<n && !common; i++)
                for (unsigned j=0; j<m; j++)
                    if (nearby[i]==dest[j]) { common=nearby[i]; break; }
            if (common) {
                list->ship[list->count]=other;
                list->yard[list->count++]=common;
            }
        }
        prev=node;
        node=PTR(node,8);
    }
    if (prev!=PTR(owner,0x2f0)) list->count=0;
}

static void refresh(void *ship) {
    typedef void (*Speed)(void *);
    AT(Speed,PTR(ship,0),0x148)(ship);
}
static void exchange(Post *a, Post *b, void *target) {
    void *source=a->ship;
    if (b) {
        Captain moving=a->captain;
        a->captain=b->captain;
        b->captain=moving;
    } else {
        a->ship=target;
    }
    navy_watch_forget(source);
    navy_watch_forget(target);
    a->sampled=a->pursuing=0;
    if (b) b->sampled=b->pursuing=0;
    refresh(source);
    refresh(target);
}

/* Points and legendary eligibility are derived from XP and the skill mask.
 * The save reader rejects timers and salvo phases for unlearned skills.
 * Preserve career identity, partial travel and all hull combat state. */
static void reset_skills(Post *p) {
    Captain *c=&p->captain;
    c->mask=0;
    c->started=c->volley=0;
    memset(c->last,0,sizeof c->last);
    p->sampled=p->pursuing=0;
    navy_watch_forget(p->ship);
    refresh(p->ship);
}

static const char *unload_first(const Post *from, const Post *to) {
    if (!from) return NULL;
    uint64_t future=to ? to->captain.mask : 0;
    uint64_t lost=from->captain.mask & ~future;
    if ((lost&NAVY_HOLDS) && !navy_holds_fit(from->ship,future))
        return "Unload excess cargo";
    if ((lost&NAVY_QUARTERS) && !navy_quarters_fit(from->ship,future))
        return "Land extra troops";
    return NULL;
}
static const char *blocked_swap(const Post *a,const Post *b) {
    const char *reason=unload_first(a,b);
    return reason ? reason : unload_first(b,a);
}

/* Revalidate the exact transaction on every draw and on release. A reset
 * only requires the captain's own berth, even when a transfer destination
 * uses a different, overlapping yard. Never let a transfer confirm a hire. */
static YardOrder yard_order(int command, int current, Post *a, Post *b,
                            const Candidates *list, unsigned choice, int32_t gold) {
    if (!current) return NO_ORDER;
    if (command==10 || (!command && shown.pending==RESET_SKILLS)) {
        return a && a->captain.mask && list->home && list->home==shown.home &&
               gold>=RESET_COST && !unload_first(a,NULL) ? RESET_SKILLS : NO_ORDER;
    }
    if (command!=9 && command!=0) return NO_ORDER;
    if (!a) {
        return list->home && list->home==shown.home && used<FLEET_LIMIT &&
               gold>=RECRUIT_COST ? HIRE : NO_ORDER;
    }
    return gold>=TRANSFER_COST && list->count && list->ship[choice]==shown.other &&
           id(b)==shown.target_id && list->yard[choice]==shown.yard &&
           !blocked_swap(a,b) ? MOVE_CAPTAIN : NO_ORDER;
}

/* Derive the tree and summary from the same captain every frame. In
 * particular, changing ships can enable trained gunners without spending
 * a point. Experienced Gunners replaces the first reload bonus. */
static void training(NavyPanel *panel, void *ship, const Captain *c, int guns) {
    uint64_t learned = c ? c->mask : 0;
    unsigned n = 0;
    for (unsigned i=0; i<NAVY_NODES; ++i) {
        const NavySkill *s=navy_tree+i;
        panel->state[i]=skill_state(c,s,guns,ship);
        if (!(learned&s->bit)) continue;
        if ((s->bit==NAVY_DRILL && (learned&NAVY_GUNNERS)) ||
            (s->bit==NAVY_AIM && (learned&NAVY_MARKSMAN)) ||
            (s->bit==NAVY_RIGGING && (learned&NAVY_NAVIGATOR)) ||
            (s->bit==NAVY_LOOKOUT && (learned&NAVY_NEST))) continue;
        if (n>=NAVY_POINTS) break;
        const char *report=navy_report(ship,s->bit);
        panel->bonus_node[n]=(unsigned char)(i+1);
        panel->bonus[n++]=report ? report :
            (panel->state[i]==NAVY_UNARMED ? s->unarmed : s->effect);
    }
    panel->heading = n ? "Learned bonuses" : "Captain training";
    if (!n) {
        panel->bonus[0] = c ? "Click a gold + to learn" : "Recruit at a shipyard";
        panel->bonus[1] = "Arrows show unlocks";
        panel->bonus[2] = "Hover for details";
    }
}

static void learn(void *ship,Captain *c,const NavySkill *s) {
    c->mask |= s->bit;
    if (s->bit & (NAVY_CARGO|NAVY_RUDDER|NAVY_RIGGING|NAVY_NAVIGATOR|NAVY_PURSUIT|NAVY_EXPLORER|NAVY_HOLDS))
        refresh(ship);
}

#ifdef ANNO_NAVY_OVERHAUL
#include "sync.inc"
#endif

int navy_ui(void *ship, int command, NavyPanel *panel) {
    if (!panel || !owned(ship)) { shown=(Selection){0}; return 0; }
#ifdef ANNO_NAVY_OVERHAUL
    if (navy_network() && AT(uint32_t,PTR(ship,0x20),0x1e4)!=AT(uint32_t,PTR(ship,0x270),8)) {
        shown=(Selection){0};
        return 0;
    }
#endif
    *panel = (NavyPanel){0};
    Candidates list={0};
    candidates(ship,&list);
    Post *a=active(ship);
    int current=shown.ship==ship && id(a)==shown.source_id;
    unsigned choice=0;
    if (current) for (unsigned i=0; i<list.count; i++)
        if (list.ship[i]==shown.other) { choice=i; break; }
    if (command==8 && current && list.count) choice=(choice+1)%list.count;
    void *other=list.count ? list.ship[choice] : NULL;
    Post *b=other ? active(other) : NULL;
    /* active(other) can remove a stale post and compact the fleet. */
    a=active(ship);
    int32_t *gold=navy_balance(PTR(ship,0x270));
    uint32_t tick=AT(uint32_t,PTR(ship,0x20),0x1fc);
    uint64_t before=a ? a->captain.mask : 0;
#ifdef ANNO_NAVY_OVERHAUL
    if (navy_network() && ship==shown.ship) before=displayed_skills;
#endif
    uint32_t since=shown.pending_since;
    YardOrder order=yard_order(command,current,a,b,&list,choice,*gold);
    YardOrder pending=NO_ORDER;
    if (order!=NO_ORDER && order==shown.pending && tick-since<6000u) {
        if (!command) pending=order;
#ifdef ANNO_NAVY_OVERHAUL
        else if (navy_network())
            request_order(ship,a,order,other,b,order==MOVE_CAPTAIN ? list.yard[choice] : list.home);
#endif
        else if (order==HIRE) {
            a=recruit(ship);
            if (a) *gold-=RECRUIT_COST;
        } else if (order==RESET_SKILLS) {
            *gold-=RESET_COST;
            reset_skills(a);
        } else if (order==MOVE_CAPTAIN) {
            /* The yard charges once, including a two-officer exchange. */
            *gold-=TRANSFER_COST;
            exchange(a,b,other);
            a=active(ship);
            b=active(other);
        }
    } else if (command && order!=NO_ORDER) {
        pending=order;
        since=tick;
    }
    if (current && a && command>=20 && command<20+NAVY_NODES) {
        const NavySkill *s=&navy_tree[command-20];
        Captain *c=&a->captain;
        if (skill_state(c,s,1,ship)==NAVY_LEARN) {
#ifdef ANNO_NAVY_OVERHAUL
            if (navy_network()) request_order(ship,a,command,NULL,NULL,NULL);
            else
#endif
                learn(ship,c,s);
        }
    }
    if (a) {
        static const char *const ranks[]={"Ensign","Ensign","Lt.","Lt.","Cmdr.","Cmdr.",
                                         "Capt.","Capt.","Cdre.","Admiral"};
        const Captain *c=&a->captain;
        snprintf(panel->name,64,"%s %.9s  Lv %u",ranks[level(c)-1],c->name,level(c));
        if (c->xp<MAX_XP) {
            unsigned i=level(c)-1;
            snprintf(panel->progress,64,"%u/%u XP   Points %d",c->xp-rank_xp[i],
                     rank_xp[i+1]-rank_xp[i],points(c));
        }
        else if (legend_open(c))
            snprintf(panel->progress,64,"Points %d + 1 legend",points(c));
        else snprintf(panel->progress,64,"Max XP   Points %d",points(c));
    } else {
        strcpy(panel->name,"Captain wanted");
        strcpy(panel->progress,"Starts with 1 point");
    }
    panel->berth_change=((before^(a ? a->captain.mask : 0))&NAVY_QUARTERS)!=0;
#ifdef ANNO_NAVY_OVERHAUL
    displayed_skills=a ? a->captain.mask : 0;
#endif
    training(panel,ship,a ? &a->captain : NULL,AT(uint8_t,ship,0xce));
    panel->can_cycle = a && list.count>1;
    const char *block=a && other ? blocked_swap(a,b) : NULL;
    panel->can_act = a ? other && !block && *gold>=TRANSFER_COST :
        list.home && used<FLEET_LIMIT && *gold>=RECRUIT_COST;
    if (a && other) {
        const char *name=(const char *)other+0x298;
        const char *arrow=panel->can_cycle ? " >" : "";
        if (*name) snprintf(panel->destination,64,"%u/%u  %.12s%s",choice+1,list.count,name,arrow);
        else snprintf(panel->destination,64,"%u/%u  Ship %u%s",choice+1,list.count,AT(unsigned,other,8),arrow);
        if (block) strcpy(panel->action,block);
        else if (*gold<TRANSFER_COST) strcpy(panel->action,"Need 2,500 gold");
        else if (pending==MOVE_CAPTAIN) strcpy(panel->action,"Confirm 2,500 gold");
        else if (b) snprintf(panel->action,64,"Swap %.8s 2,500 gold",b->captain.name);
        else strcpy(panel->action,"Transfer 2,500 gold");
    } else if (a) {
        strcpy(panel->destination,list.home ? "No second ship" : "Stop at your shipyard");
        strcpy(panel->action,"Transfer 2,500 gold");
    } else {
        strcpy(panel->destination,!list.home ? "Stop at your shipyard" :
               used>=FLEET_LIMIT ? "Captain limit reached" :
               *gold<RECRUIT_COST ? "Need 5,000 gold" : "At shipyard");
        strcpy(panel->action,pending==HIRE ? "Confirm 5,000 gold" : "Recruit 5,000 gold");
    }
    if (a) {
        const char *reason=list.home ? unload_first(a,NULL) : NULL;
        panel->can_reset = list.home && !reason && a->captain.mask && *gold>=RESET_COST;
        strcpy(panel->reset,reason ? reason : !a->captain.mask ? "No skills to reset" :
               pending==RESET_SKILLS ? "Confirm 10,000 gold" :
               list.home && *gold<RESET_COST ? "Reset needs 10,000 gold" : "Reset skills 10,000 gold");
    }
    shown=(Selection){ship,other,list.yard[choice],list.home,id(a),id(b),pending,since};
    return 1;
}
