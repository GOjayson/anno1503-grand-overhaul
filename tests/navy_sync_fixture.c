/* Use the production captain UI and native Frame copy/dispatch functions.
 * The transport and native World are fixtures. No sockets or game required. */
#define ANNO_NAVY_OVERHAUL
#define main run_solo_fixture
#include "navy_captains_fixture.c"
#undef main

void navy_combat_begin(void) {}
void navy_watch_begin(void) {}
void navy_merchant_begin(void) {}

/* The window enumeration stub deliberately finds no game window. */
#ifndef _WIN32
#define __declspec(x)
#endif
#define CALLBACK
#define FALSE 0
#define TRUE 1
#define GWLP_USERDATA 0
typedef void *HWND;
typedef void *HMODULE;
typedef int BOOL;
typedef intptr_t LPARAM;
#define GetCurrentThreadId() 1
#define GetCurrentProcess() 0
#define GetWindowThreadProcessId(window, pid) ((window) ? 1 : 0)
#define GetWindowLongPtrW(window, index) ((intptr_t)(window))
#define ReadProcessMemory(process, src, dst, size, bytes) (memcpy((dst), (src), (size)) != NULL)
#define EnumThreadWindows(thread, callback, user) ((void)(callback), (void)(user))
#define EnumChildWindows(window, callback, user) ((void)(callback), (void)(user))
#define GetModuleHandleW(name) (frame_module)
static void *GetProcAddress(HMODULE library,const char *name) {
    assert(library==frame_module);
    if (!strcmp(name,"navy_begin_session")) return (void *)navy_begin_session;
    if (!strcmp(name,"navy_replay_order")) return (void *)navy_replay_order;
    return NULL;
}
enum { ROSTER_GLOBAL=0x100, NODE_COLOR=0x42, MENU_NATIVE_FLAG_COUNT=8 };
static int coop;
static bool menu_coop_active(void) { return coop!=0; }
static bool menu_native_flag(unsigned colour) { return colour>=1 && colour<=8; }
static uint16_t get16(const unsigned char *p) { uint16_t n; memcpy(&n,p,sizeof n); return n; }
static uint32_t get32(const unsigned char *p) { uint32_t n; memcpy(&n,p,sizeof n); return n; }
#include "../src/anno1503_overhaul/native/multiplayer_menu/coop_selection.h"

static unsigned char network[0x30], roster[0x28], seats[2][0x50];
static unsigned char docks[2][0x18];
static NavyOrder actions[12];
static unsigned submitted;
static void capture(void *actor,const NavyOrder *order) {
    assert(actor==owner && submitted<12);
    actions[submitted++]=*order;
}

static int sync_query(void *ship,int selector,void **out) {
    assert(selector==2);
    if (ship==ships[2]) return 0;
    out[0]=docks[0];
    return 1;
}

static void prepare(unsigned local) {
    setup();
    PTR(welt()+0xee000,0x190)=(void *)sync_query;
    PTR(docks[0],0)=yard_methods;
    AT(uint16_t,docks[0],10)=38;
    AT(uint16_t,docks[0],12)=42;
    PTR(table,8)=NULL;
    PTR(table,16)=owner;
    AT(uint32_t,owner,8)=1;
    AT(uint8_t,owner,0xcc)=6;
    AT(uint32_t,world,0x1e4)=local;
    AT(uint32_t,world,0x1fc)=50;
    CASH=50000;

    PTR(frame(),MENU_CLIENT_GLOBAL)=network;
    PTR(network,0)=frame()+COOP_NET_VTABLE;
    PTR(network,0x10)=world;
    PTR(frame(),ROSTER_GLOBAL)=roster;
    PTR(roster,0x20)=seats[1];
    PTR(seats[1],8)=seats[0];
    AT(uint32_t,seats[1],0x20)=1;
    seats[1][NODE_COLOR]=6;
    seats[0][NODE_COLOR]=2;
    assert(navy_prepare_session(frame()));
    navy_snapshot_players(frame());
    assert(navy_flags[0]==2 && navy_flags[1]==6);
    navy_begin_session(capture);
    assert(!navy_singleplayer(world) && navy_network() && navy_simulation(world));
    assert(!used && !engaged && !serial);
}

static void replay(unsigned sender,NavyOrder action,unsigned length) {
    unsigned char from[8+sizeof action]={0}, to[4+sizeof action]={0};
    AT(uint16_t,from,0)=NAVY_OPCODE;
    AT(uint16_t,from,2)=(uint16_t)length;
    AT(uint16_t,from,4)=(uint16_t)sender;
    memcpy(from+8,&action,sizeof action);
    memcpy(to,from,4);
    assert(AnnoMenuCoopCopyCommand(to+4,from+8,length)==length);
    assert(AnnoMenuCoopBeginCommand(network,to)==frame()+COOP_COMMAND_NEXT);
    assert(AnnoMenuCoopEndCommand(network,to+4)==to+4+length);
}
static void run(unsigned index) { replay(1,actions[index],sizeof(NavyOrder)); }
static void confirm(unsigned ship,int command) {
    unsigned prior=submitted;
    click(ship,0);
    click(ship,command);
    click(ship,0);
    click(ship,command);
    assert(submitted==prior+1);
}

int main(void) {
    unsigned char *a=ships[0], *b=ships[1], first[NAVY_SAVE_BYTES], second[NAVY_SAVE_BYTES];
    unsigned char again[NAVY_SAVE_BYTES];
    prepare(1);
    confirm(0,9);
    assert(!post(a) && CASH==50000);
    replay(0,actions[0],sizeof(NavyOrder));  /* wrong physical player */
    replay(8,actions[0],sizeof(NavyOrder));
    replay(1,actions[0],sizeof(NavyOrder)-1);
    NavyOrder bad=actions[0]; bad.owner=255; replay(1,bad,sizeof bad);
    bad=actions[0]; bad.version++; replay(1,bad,sizeof bad);
    bad=actions[0]; bad.tick++; replay(1,bad,sizeof bad);
    bad=actions[0]; bad.yard++; replay(1,bad,sizeof bad);
    bad=actions[0]; bad.action=255; replay(1,bad,sizeof bad);
    AT(uint32_t,world,0x1fc)+=6000; run(0); AT(uint32_t,world,0x1fc)-=6000;
    CASH=4999; run(0); assert(CASH==4999); CASH=50000;
    AT(float,a,0x34)=1; run(0); AT(float,a,0x34)=0;
    assert(!used && CASH==50000);
    run(0); run(0);
    assert(used==1 && CASH==45000 && id(post(a))==1);
    click(0,0); click(0,20);
    assert(submitted==2 && !navy_skills(a));
    bad=actions[1]; bad.action=21; replay(1,bad,sizeof bad);
    assert(!navy_skills(a));
    run(1); assert(navy_skills(a)==NAVY_DRILL);
    confirm(0,9);
    assert(!post(b) && id(post(a))==1);
    AT(float,b,0x34)=1; run(2); AT(float,b,0x34)=0;
    assert(CASH==45000);
    run(2); run(2);
    assert(!post(a) && id(post(b))==1 && CASH==42500);
    confirm(0,9); run(3);
    assert(id(post(a))==2 && CASH==37500);
    confirm(0,9); run(4); run(4);
    assert(id(post(a))==1 && id(post(b))==2 && CASH==35000);
    confirm(0,10);
    assert(navy_skills(a)==NAVY_DRILL);
    run(5); run(5);
    assert(CASH==25000 && !navy_skills(a));
    navy_miles(a,200*UNITS_PER_XP);
    click(0,0); click(0,20); run(6);
    click(0,0); click(0,21); run(7);
    assert(navy_skills(a)==(NAVY_DRILL|NAVY_GUNNERS));
    navy_battle(a);
    assert(navy_encode(a,first)==NAVY_SAVE_BYTES && navy_encode(b,second)==NAVY_SAVE_BYTES);

    /* A different viewer replays the same stream without any local UI input.
     * Pollute the old serial to catch cross-campaign state leaks. */
    serial=1002;
    prepare(0);
    assert(!navy_ui(a,9,&panel));
    for (unsigned i=0;i<6;i++) run(i);
    navy_miles(a,200*UNITS_PER_XP); run(6); run(7); navy_battle(a);
    assert(submitted==8 && CASH==25000 && !navy_peace(a));
    assert(navy_encode(a,again)==NAVY_SAVE_BYTES && !memcmp(again,first,sizeof first));
    assert(navy_encode(b,again)==NAVY_SAVE_BYTES && !memcmp(again,second,sizeof second));
    prepare(0);
    assert(navy_decode(b,second,sizeof second) && navy_decode(a,first,sizeof first));
    assert(!navy_peace(a) && id(post(a))==1 && id(post(b))==2 && serial==2);
    assert(navy_encode(a,again)==NAVY_SAVE_BYTES && !memcmp(again,first,sizeof first));

    /* Shared flag gives co-op partners access to the same fleet, once. */
    prepare(0);
    coop=1; seats[0][NODE_COLOR]=6;
    navy_snapshot_players(frame());
    replay(0,actions[0],sizeof(NavyOrder)); run(0);
    assert(used==1 && CASH==45000);
    navy_close_session();
    assert(!navy_simulation(world) && !navy_ui(a,9,&panel));
    run(0); assert(!used && CASH==45000);

    /* A missed enqueue must never fall back to a local purchase. */
    coop=0;
    prepare(1);
    navy_begin_session(navy_queue);
    click(0,0); click(0,9); click(0,9);
    assert(!used && CASH==50000);
    navy_close_session();
    return 0;
}
