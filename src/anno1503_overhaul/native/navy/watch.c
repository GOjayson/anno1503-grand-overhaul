/* Ship observer, settlement founding and live reports for Navy HE. */
#include "navy.h"
#include <stdio.h>
#include <stddef.h>
#include <string.h>
#ifndef NAVY_WATCH_FIXTURE
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#define WEXPORT __declspec(dllexport)
#include "alerts.inc"
static uintptr_t game_base(void) { return (uintptr_t)GetModuleHandleW(L"AnnoGame.dll"); }
static uintptr_t watch_base(void) { return (uintptr_t)GetModuleHandleW(L"AnnoWelt.dll"); }
#else
#define WEXPORT
#endif
#define FIELD(T,o,k) (*(T *)((unsigned char *)(o)+(k)))
#define PTR(o,k) FIELD(void *,o,k)
#define METHOD(T,o,k) ((T)PTR(PTR(o,0),k))

static unsigned radius(uint64_t skills) {
    return 14+((skills&NAVY_NEST) ? 2 : (skills&NAVY_LOOKOUT) ? 1 : 0)
             +((skills&NAVY_EXPLORER) ? 6 : 0);
}

/* Terra Incognita uses this ship's radius for terrain, contacts and settlements. */
static unsigned sight_radius(uint64_t s) {
    return 48 + ((s&NAVY_NEST) ? 16 : (s&NAVY_LOOKOUT) ? 8 : 0)
              + ((s&NAVY_EXPLORER) ? 8 : 0);
}

WEXPORT unsigned navy_chart_radius(void *ship) {
    return sight_radius(navy_chart_skills(ship));
}

/* HE 1b743..1b765. The ordinary call uses 5 = chart island + local
 * observation. Only the discovery bit is sent to the extra chart ring.
 * Keep the engine's own grid clamping and discovery state. */
WEXPORT void navy_discover(void *ship,int x,int z,unsigned char r,unsigned flags,int viewer) {
    typedef void (*Reveal)(void *,int,int,unsigned char,unsigned,int);
    void *world=PTR(ship,0x20);
    Reveal reveal=METHOD(Reveal,world,0x1a0);
    uint64_t skills=(unsigned)viewer<navy_player_limit() ? navy_skills(ship) : 0;
#ifdef ANNO_NAVY_OVERHAUL
    if (skills && navy_network() && (!PTR(ship,0x270) ||
        FIELD(uint32_t,PTR(ship,0x270),8)!=(unsigned)viewer)) skills=0;
#endif
    if (skills && r==14 && flags==5) r=(unsigned char)radius(skills);
    reveal(world,x,z,r,flags,viewer);
    if ((skills&NAVY_CARTOGRAPHER) && flags==5)
        reveal(world,x,z,(unsigned char)(r+4),4,viewer);
}

/* HE calls the same definition for the placement check and for taking
 * supplies. Amounts are fixed-point, so even one-ton costs can be reduced. */
static int material_cost(void *definition,void *ship,unsigned good,int preview) {
    typedef int (*Cost)(void *,int,unsigned);
    int cost=METHOD(Cost,definition,0x1a0)(definition,0,good);
    if (cost>0 && good>=41 && good<=45 && ship && (navy_skills(ship)&NAVY_PIONEER)) {
        cost-=cost/4;
        /* HE truncates its label to whole tons. Show the minimum whole
         * load that covers the exact debit, including a fractional ton. */
        if (preview) cost=(cost+255)&~255;
    }
    return cost;
}
WEXPORT int navy_material(void *definition,void *ship,unsigned good) {
    return material_cost(definition,ship,good,0);
}

/* View.dll also uses tViewBauInfo for ordinary land construction.
 * Only tViewInfoSchiff_Main as its direct parent supplies a ship.
 * Both vtables share the same relocation, with no cached selection. */
WEXPORT int navy_preview_material(void *definition,void *preview,unsigned good) {
    void *parent=PTR(preview,0x7b0);
    uintptr_t view=FIELD(uintptr_t,preview,0)-0xa9120;
    void *ship=parent && FIELD(uintptr_t,parent,0)==view+0xaf328 ? PTR(parent,0x7f8) : NULL;
    return material_cost(definition,ship,good,1);
}

typedef struct {
    void *ship;
    char watch[48], signal[48];
    uint32_t warned_at[2];
    unsigned alerted, pending, previous;
} Report;
static Report logs[512];
static unsigned count;
#ifdef ANNO_NAVY_OVERHAUL
void navy_watch_begin(void) {
    memset(logs,0,sizeof logs);
    count=0;
}
#endif
static Report *log_for(void *ship) {
    for (unsigned i=0;i<count;i++) if (logs[i].ship==ship) return &logs[i];
    return NULL;
}
void navy_watch_forget(void *ship) {
    Report *p=log_for(ship);
    if (p) { *p=logs[--count]; logs[count]=(Report){0}; }
}
const char *navy_report(void *ship,uint64_t skill) {
    if (skill!=NAVY_SIGNAL && skill!=NAVY_VIGILANT) return NULL;
    Report *r=log_for(ship);
    if (!r) return NULL;
    const char *line=skill==NAVY_SIGNAL ? r->signal : r->watch;
    return *line ? line : NULL;
}

/* Scout property 0 at 410ad and 41542. Use the same ore methods. A
 * generic scan with flag 2 would also collect treasure at 41473. */
static void mark_ore(void *o,void *island,float x,float z,float limit,
                         uintptr_t base,uintptr_t game,unsigned player) {
    typedef uint32_t (*Known)(void *,int);
    typedef void (*Reveal)(void *,int,uint32_t);
    if (FIELD(uintptr_t,o,0)!=base+0xf58e8 || FIELD(int32_t,o,0x38)<=0 ||
        FIELD(uint8_t,o,0x41)) return;
    float ox=FIELD(float,o,0x20), oz=FIELD(float,o,0x28);
    float left=FIELD(uint16_t,island,8), top=FIELD(uint16_t,island,10);
    float dx=x-ox, dz=z-oz;
    if (!(ox>=left && ox<left+FIELD(uint16_t,island,12) &&
          oz>=top && oz<top+FIELD(uint16_t,island,14) && dx*dx+dz*dz<=limit)) return;
    void *def=PTR(o,8);
    if (!def) return;
    uintptr_t vt=FIELD(uintptr_t,def,0)-game;
    if (vt!=0x21038 && vt!=0x211b0 && vt!=0x21328) return;
    unsigned id=FIELD(unsigned,def,8);
    if (id==1661) id=1560;
    if (id<1560 || id>1564) return;
    Known known=METHOD(Known,o,0xf8);
    Reveal reveal=METHOD(Reveal,o,0xf0);
#ifndef NAVY_WATCH_FIXTURE
    if ((uintptr_t)known!=base+0x718d0 || (uintptr_t)reveal!=base+0x718b0) return;
#endif
    uint32_t mask=known(o,0);
    uint32_t bit=1u<<player;
    if (mask&bit) return;
    /* Island scout branch 41216..41468. Queue the native discovery
     * announcement at the actual deposit before publishing the bit.
     * The concrete World's +1a8 checks its notification service. */
    typedef void (*Event)(void *,unsigned,const float *,unsigned,unsigned,unsigned,unsigned);
    void *world=PTR(island,0x38);
    if (FIELD(uintptr_t,world,0)!=base+0xff650
#ifdef ANNO_NAVY_OVERHAUL
        && FIELD(uintptr_t,world,0)!=base+0xff1d8
#endif
    ) return;
    Event announce=METHOD(Event,world,0x1a8);
#ifndef NAVY_WATCH_FIXTURE
    if ((uintptr_t)announce!=base+0xdfe40) return;
#endif
    static const unsigned event[]={13,16,14,17,15}; /* iron, gold, salt, gems, marble */
    float position[3]={ox,0,oz};
#ifdef ANNO_NAVY_OVERHAUL
    if (!navy_network() || FIELD(uint32_t,world,0x1e4)==player)
#endif
        announce(world,event[id-1560],position,9,0,0,255);
    reveal(o,0,mask|bit);
}

static void deposits(void *island,float x,float z,float limit,uintptr_t base,uintptr_t game,unsigned player) {
    typedef void *(*First)(void *,unsigned,unsigned);
    typedef void *(*Next)(void *,void *);
    void *list=PTR(island,0x48);
    if (!list || FIELD(uintptr_t,list,0)!=base+0xf42f8 || PTR(list,0x58)!=island) return;
    First first=METHOD(First,list,0x28);
    Next next=METHOD(Next,list,0x20);
#ifndef NAVY_WATCH_FIXTURE
    if ((uintptr_t)first!=base+0x5b340 || (uintptr_t)next!=base+0x5b6c0) return;
#endif
    unsigned steps=0;
    void *o=first(list,FIELD(uint16_t,island,8),FIELD(uint16_t,island,10));
    for (;o && ++steps<=4096;) {
        if (PTR(o,0x10)!=island) break;
        mark_ore(o,island,x,z,limit,base,game,player);
        void *following=next(list,o);
        if (following==o) break;
        o=following;
    }
}

static void ship_name(void *ship,char title[48]) {
    const char *name=(const char *)ship+0x298;
    if (*name) snprintf(title,48,"%.22s",name);
    else snprintf(title,48,"Ship %u",FIELD(uint32_t,ship,8));
}

/* One simulation sample per second. Inspect every coast intersecting
 * this ship's sight disk. Do not grant contact, ownership or terrain. */
static void survey(void *ship,unsigned range) {
    uintptr_t base=watch_base(), game=game_base();
    void *world=PTR(ship,0x20), *owner=PTR(ship,0x270);
    if (!base || !game || !navy_simulation(world) || !owner ||
        FIELD(uintptr_t,ship,0)!=base+0xee000 || FIELD(int16_t,ship,0xc0)<=0 ||
        (FIELD(uint16_t,ship,0x54)&0x0e) || FIELD(uintptr_t,owner,0)!=base+0xfabe0 ||
        FIELD(uint32_t,owner,8)>=navy_player_limit() || PTR(owner,0x10)!=world) return;
    unsigned player=FIELD(uint32_t,owner,8);
    void *table=PTR(world,0x210);
    if (!table || FIELD(uintptr_t,table,0)!=base+0xfdbc0 || PTR(table,8+8*player)!=owner) return;
    float x=FIELD(float,ship,0x28), z=FIELD(float,ship,0x30), limit=(float)range*range;
    for (unsigned i=0;i<255;i++) {
        void *island=PTR(world,0x6640+8*i);
        if (!island) continue;
        uintptr_t tag=FIELD(uintptr_t,island,0)-base;
        if ((tag!=0xf2da8 && tag!=0xf33e8 && tag!=0xf37a0) ||
            PTR(island,0x38)!=world) continue;
        float a=FIELD(uint16_t,island,8), b=FIELD(uint16_t,island,10);
        float right=a+FIELD(uint16_t,island,12), bottom=b+FIELD(uint16_t,island,14);
        float dx=x<a ? a-x : x>right ? x-right : 0;
        float dz=z<b ? b-z : z>bottom ? z-bottom : 0;
        if (dx*dx+dz*dz<=limit) deposits(island,x,z,limit,base,game,player);
    }
}

/* One warning per contact episode. An approach can escalate a previous
 * Watch report. A busy display may retry while that threat is still real. */
static void notify(void *ship,Report *r,unsigned hostiles,const char *bearing,
                   unsigned distance,uint64_t skills) {
    unsigned active=((skills&NAVY_VIGILANT) && hostiles ? 1u : 0u) | (bearing ? 2u : 0u);
    r->pending=(r->pending | (active & ~r->previous)) & active;
    r->previous=active;
    if (!r->pending) return;
    uint32_t now=navy_now(ship);
    unsigned index=bearing ? 1 : 0;
    if ((r->alerted&(1u<<index)) && now-r->warned_at[index]<30000u) return;
    char title[48],line[144];
    ship_name(ship,title);
    if (bearing) snprintf(line,sizeof line,"%s   |   %u hostile%s   |   Closing from %s, %u tiles",
                          title,hostiles,hostiles==1 ? "" : "s",bearing,distance);
    else snprintf(line,sizeof line,"%s   |   Watch spotted %u hostile ship%s",
                  title,hostiles,hostiles==1 ? "" : "s");
    if (alert_line(line)) {
        r->alerted|=active;
        if (active&1) r->warned_at[0]=now;
        if (active&2) r->warned_at[1]=now;
        r->pending=0;
    }
}

/* HE C6D80: 32 player slots. A3237..A32B9: each player's ship list,
 * also used for shipyard transfers. Stay out of the resident grid while
 * its scheduler is updating a moving ship. Never cache foreign hulls. */
static int contacts(void *ship,Report *r,uint64_t skills) {
    uintptr_t base=watch_base();
    void *world=PTR(ship,0x20), *owner=PTR(ship,0x270);
    if (!world || !owner || !base) return 0;
    void *table=PTR(world,0x210);
#ifdef ANNO_NAVY_OVERHAUL
    unsigned player_id=FIELD(uint32_t,owner,8);
    if (!table || FIELD(uintptr_t,table,0)!=base+0xfdbc0 || player_id>=navy_player_limit() ||
        PTR(table,8+8*player_id)!=owner || FIELD(uintptr_t,owner,0)!=base+0xfabe0 ||
#else
    if (!table || FIELD(uintptr_t,table,0)!=base+0xfdbc0 || PTR(table,8)!=owner ||
        FIELD(uintptr_t,owner,0)!=base+0xfabe0 || FIELD(uint32_t,owner,8)!=0 ||
#endif
        PTR(owner,0x10)!=world) return 0;
    float x=FIELD(float,ship,0x28), z=FIELD(float,ship,0x30);
    unsigned range=radius(skills);
    if ((skills&NAVY_VIGILANT) && range<20) range=20;
    int hostiles=0;
    float limit=(float)range*range, nearest=limit;
    const char *bearing=NULL;
#ifdef ANNO_NAVY_OVERHAUL
    for (unsigned i=0;i<32;++i) {
        if (i==player_id) continue;
#else
    for (unsigned i=1;i<32;++i) {
#endif
        void *player=PTR(table,8+8*i);
        if (!player) continue;
        if (FIELD(uintptr_t,player,0)!=base+0xfabe0 ||
            FIELD(uint32_t,player,8)!=i || PTR(player,0x10)!=world) return 0;
        void *node=PTR(player,0x2e8), *tail=PTR(player,0x2f0), *prev=NULL;
        if (!node && !tail) continue;
        if (!node || !tail) return 0;
        if (!navy_hostile(owner,player)) continue;
        unsigned walked=0;
        for (;node;prev=node,node=PTR(node,8)) {
            if (++walked>512 || PTR(node,0)!=prev) return 0;
            void *other=PTR(node,0x10);
            if (!other || other==ship || FIELD(uintptr_t,other,0)!=base+0xee000 ||
                PTR(other,0x20)!=world || PTR(other,0x270)!=player ||
                FIELD(int16_t,other,0xc0)<=0 || (FIELD(uint16_t,other,0x54)&0x0e)) continue;
            float dx=FIELD(float,other,0x28)-x,dz=FIELD(float,other,0x30)-z;
            float d2=dx*dx+dz*dz;
            if (!(d2<=limit)) continue;
            ++hostiles;
            if (!(skills&NAVY_SIGNAL) || d2>nearest) continue;
            float vx=FIELD(float,other,0x34)-FIELD(float,ship,0x34);
            float vz=FIELD(float,other,0x3c)-FIELD(float,ship,0x3c);
            if (!(dx*vx+dz*vz<0)) continue;
            nearest=d2;
            bearing=dx*dx>dz*dz ? (dx<0?"W":"E") : (dz<0?"N":"S");
        }
        if (prev!=tail) return 0;
    }
    if (skills&NAVY_VIGILANT)
        snprintf(r->watch,sizeof r->watch,"Watch: %d hostile%s",hostiles,hostiles==1?"":"s");
    unsigned dist=0;
    if (bearing) {
        while ((float)dist*dist<nearest) ++dist;
        snprintf(r->signal,sizeof r->signal,"Closing %s, %u tiles",bearing,dist);
    } else if (skills&NAVY_SIGNAL) snprintf(r->signal,sizeof r->signal,"Signals: all clear");
    notify(ship,r,(unsigned)hostiles,bearing,dist,skills);
    return 1;
}
void navy_watch(void *ship,uint64_t mask) {
    if (mask&NAVY_EXPEDITION) survey(ship,sight_radius(mask));
#ifdef ANNO_NAVY_OVERHAUL
    if (navy_network() && FIELD(uint32_t,PTR(ship,0x20),0x1e4)!=FIELD(uint32_t,PTR(ship,0x270),8))
        return;
#endif
    if (!(mask&(NAVY_SIGNAL|NAVY_VIGILANT))) return;
    Report *r=log_for(ship);
    if (!r && count<512) { r=logs+count++; r->ship=ship; }
    if (!r) return;
    /* A partial roster cannot establish that the water is clear. Replace
     * stale reports for this tick and try again on the next update. */
    if ((mask&(NAVY_SIGNAL|NAVY_VIGILANT)) && !contacts(ship,r,mask)) {
        if (mask&NAVY_VIGILANT) snprintf(r->watch,sizeof r->watch,"Watch unavailable");
        if (mask&NAVY_SIGNAL) snprintf(r->signal,sizeof r->signal,"Signals unavailable");
    }
}
