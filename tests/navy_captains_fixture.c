/* Run the production career logic with simulated world and yard methods. */
#define NAVY_FIXTURE
#undef NDEBUG
#include <assert.h>
#include <stddef.h>
static unsigned char world_module[0x110000], frame_module[0xc7000];
static unsigned char *welt(void) { return world_module; }
static unsigned char *frame(void) { return frame_module; }
#include "../src/anno1503_overhaul/native/navy/captains.c"
#include "../src/anno1503_overhaul/native/navy/tree.c"
void navy_combat_forget(void *ship) { (void)ship; }
static void *watch_cleared;
void navy_watch_forget(void *ship) { watch_cleared=ship; }
const char *navy_report(void *ship,uint64_t skill) { (void)ship; (void)skill; return NULL; }

static unsigned char world[0x220], owner[0x300], table[0x20], nodes[3][24];
#define CASH AT(int32_t,owner,0x98)
static unsigned char ships[3][0x300], yard[4][8], yard_methods[0x48];
static unsigned serviced[3]={3,6,8};
static NavyPanel panel;
static unsigned char residents[0x30], lookup[0x20], enemy[0x300];
static int war;
static void *entities(void *w) { assert(w==world); return residents; }
static void *lookup_ship(void *list,uint32_t index) {
    assert(list==residents && index<4);
    return index==3 ? NULL : ships[index==2 ? 2 : 0];
}
int navy_hostile(void *player,void *other) {
    return war && player==owner && other==enemy;
}
static int recalculations;
static int query(void *ship, int selector, void **output) {
    assert(selector==2);
    int which = ship==ships[0] ? 0 : ship==ships[1] ? 1 : 2;
    int n = 0;
    for (unsigned i=0; i<4; i++) if (serviced[which] & (1u<<i)) output[n++]=yard[i];
    return n;
}
static void *building_owner(void *building) {
    return building == yard[3] ? NULL : owner;
}
static void recalc(void *ship) {
    assert(owned(ship));
    ++recalculations;
}
static void click(unsigned i, int command) {
    assert(navy_ui(ships[i],command,&panel));
}
static void commission(unsigned i) {
    int32_t before=CASH;
    click(i,0);
    assert(!post(ships[i]) && panel.can_act && !panel.can_reset && !panel.can_cycle);
    assert(!strcmp(panel.action,"Recruit 5,000 gold"));
    click(i,9); click(i,0);
    assert(!strcmp(panel.action,"Confirm 5,000 gold") && !post(ships[i]) && CASH==before);
    click(i,9); click(i,0);
    assert(post(ships[i]) && CASH==before-5000 && !panel.can_reset);
    assert(!strcmp(panel.reset,"No skills to reset"));
    click(i,10);
    assert(!navy_skills(ships[i]) && CASH==before-5000);
}
static void check_recruitment(void) {
    CASH=4999;
    click(0,0); click(0,9); click(0,9);
    assert(!panel.can_act && !used && CASH==4999);
    assert(!strcmp(panel.destination,"Need 5,000 gold"));
    assert(!strcmp(panel.action,"Recruit 5,000 gold"));
    CASH=5000;
    click(0,0); click(0,9);
    assert(!strcmp(panel.action,"Confirm 5,000 gold"));
    /* Spending money elsewhere while the confirmation is open cancels it. */
    CASH=-1;
    click(0,9);
    assert(!panel.can_act && !used && CASH==-1);
    CASH=5000;
    click(0,0); click(0,9);
    assert(!used && CASH==5000);
    click(1,0); click(0,0); click(0,9);
    assert(!used && CASH==5000 && !strcmp(panel.action,"Confirm 5,000 gold"));
    navy_cancel();
    click(0,0); click(0,9);
    assert(!used && CASH==5000);
    /* Leaving the yard between presses also invalidates a paid action. */
    serviced[0]=0;
    click(0,9);
    assert(!used && !panel.can_act && CASH==5000);
    serviced[0]=3;
    commission(0);
    assert(CASH==0 && used==1);
}
static void check_transfer_cost(void) {
    uint32_t source=id(post(ships[0])), target=id(post(ships[1]));
    CASH=2499;
    click(0,0); click(0,9); click(0,9);
    assert(!panel.can_act && !strcmp(panel.action,"Need 2,500 gold"));
    assert(CASH==2499 && id(post(ships[0]))==source && id(post(ships[1]))==target);
    CASH=2500;
    click(0,0);
    assert(panel.can_act && !strcmp(panel.action,target ? "Swap Mara 2,500 gold" : "Transfer 2,500 gold"));
    click(0,9); click(0,0);
    assert(!strcmp(panel.action,"Confirm 2,500 gold") && CASH==2500);
    CASH=-1;
    click(0,9);
    assert(!panel.can_act && CASH==-1 && id(post(ships[0]))==source && id(post(ships[1]))==target);
    CASH=2500;
    click(0,0);
    assert(panel.can_act && !strstr(panel.action,"Confirm"));
}
static void check_gunnery(int armed) {
    /* Gun Drill stays checked even when the upgraded reload replaces it. */
    for (unsigned i=0; i<3; ++i)
        assert(panel.state[i]==(armed ? NAVY_LEARNED : NAVY_UNARMED));
    assert(panel.state[21]==NAVY_LEARNED && panel.state[14]==NAVY_WAIT);
    assert(panel.state[15]==NAVY_LOCKED);
    assert(!strcmp(panel.bonus[0],armed ? "Reload -10%" : "Reload -10% (no guns)"));
    assert(!strcmp(panel.bonus[1],armed ? "Gun damage +15%" : "Damage +15% (no guns)"));
    assert(!strcmp(panel.bonus[2],"Cargo drag -50%") && !panel.bonus[3]);
}
static void check_hull(void) {
    assert(panel.state[14]==NAVY_LEARNED && panel.state[15]==NAVY_LEARNED);
    assert(!strcmp(panel.bonus[0],"Hull drag -50%"));
    assert(!strcmp(panel.bonus[1],"-20% dmg below 30% HP"));
    assert(!panel.bonus[2] && !panel.bonus[3]);
}
static void check_sailing_cap(void) {
    unsigned char *a=ships[0], saved[NAVY_SAVE_BYTES];
    navy_forget(a);
    CASH=5000;
    commission(0);
    /* Finish a partially earned point after a round trip through the save. */
    navy_miles(a,15*SAIL_UNITS_PER_TILE);
    assert(!post(a)->captain.xp && post(a)->captain.distance==3840);
    assert(navy_encode(a,saved)==NAVY_SAVE_BYTES);
    navy_forget(a);
    assert(navy_decode(a,saved,NAVY_SAVE_BYTES));
    Captain *c=&post(a)->captain;
    navy_miles(a,SAIL_UNITS_PER_TILE);
    assert(c->xp==1 && !c->distance);
    navy_miles(a,1399*UNITS_PER_XP-1);
    assert(c->xp==1399 && level(c)==4 && c->distance==4095);
    navy_miles(a,UINT32_MAX);
    assert(c->xp==1400 && level(c)==5 && !c->distance && points(c)==5);
    navy_miles(a,UINT32_MAX);
    assert(c->xp==1400 && !c->distance);
    navy_xp(a,5);
    navy_xp(a,25);
    navy_miles(a,UNITS_PER_XP);
    assert(c->xp==1430);
    /* A combat promotion can cross the same boundary mid-voyage. */
    navy_forget(a);
    CASH=5000;
    commission(0);
    navy_miles(a,1400*UNITS_PER_XP-1);
    navy_xp(a,5);
    navy_miles(a,1);
    assert(post(a)->captain.xp==1404 && post(a)->captain.distance==4095);
    assert(navy_encode(a,saved)==NAVY_SAVE_BYTES);
    navy_forget(a);
    assert(navy_decode(a,saved,NAVY_SAVE_BYTES));
    navy_miles(a,UINT32_MAX);
    assert(post(a)->captain.xp==1404 && post(a)->captain.distance==4095);
}
static void check_reset(void) {
    /* Keep a second captain at the yard to exercise the two confirmations
     * on one panel, then sail that ship away for the solo reset. */
    unsigned char *a=ships[0], saved[NAVY_SAVE_BYTES];
    navy_forget(a);
    AT(uint16_t,a,0x278)=0;
    CASH=15000;
    commission(0);
    navy_miles(a,1234);
    navy_xp(a,5400);
    const unsigned train[]={20,21,22,24,25,37,38,58,40,41,53};
    for (unsigned i=0;i<sizeof train/sizeof *train;i++) click(0,train[i]);
    Post *p=post(a);
    Captain original=p->captain;
    assert(points(&original)==0 && !legend_open(&original) && original.distance==1234);
    assert(panel.can_act && panel.can_reset && !strcmp(panel.reset,"Reset skills 10,000 gold"));
    click(0,9);
    assert(!strcmp(panel.action,"Confirm 2,500 gold"));
    click(0,10);
    assert(!strcmp(panel.reset,"Confirm 10,000 gold") && !strstr(panel.action,"Confirm"));
    click(0,9);
    assert(!strcmp(panel.action,"Confirm 2,500 gold") && !strstr(panel.reset,"Confirm"));
    click(0,10); click(0,20); click(0,10);
    assert(!strcmp(panel.reset,"Confirm 10,000 gold"));
    assert(navy_skills(a)==original.mask && id(post(a))==original.id && CASH==10000);
    click(1,0); click(0,0); click(0,10);
    assert(!strcmp(panel.reset,"Confirm 10,000 gold") && CASH==10000);
    AT(uint32_t,world,0x1fc)+=6000; click(0,0);
    assert(!strstr(panel.reset,"Confirm"));
    click(0,10);
    CASH=9999;
    click(0,10);
    assert(!panel.can_reset && CASH==9999 && navy_skills(a)==original.mask);
    assert(!strcmp(panel.reset,"Reset needs 10,000 gold"));
    CASH=10000;
    click(0,0); click(0,10); navy_cancel(); click(0,0);
    assert(!strcmp(panel.reset,"Reset skills 10,000 gold") && CASH==10000);
    /* A different owned yard must not inherit the previous confirmation. */
    click(0,10);
    serviced[0]=2;
    click(0,10);
    assert(!strcmp(panel.reset,"Reset skills 10,000 gold") && CASH==10000);

    serviced[1]=0;
    serviced[0]=8; /* Only a foreign yard. */
    click(0,0); click(0,10); click(0,10);
    assert(!panel.can_reset && CASH==10000);
    serviced[0]=3;
    AT(float,a,0x34)=0.01f;
    click(0,0); click(0,10);
    assert(!panel.can_reset && CASH==10000);
    AT(float,a,0x34)=0;
    AT(uint16_t,a,0x278)=0x0a0a;
    AT(uint32_t,a,0x280)=2;
    check_pursuit(p);
    click(0,0);
    assert(p->pursuing && !panel.can_reset);
    /* The ship has just stopped. A cached pursuit and an active battle
     * timer still exist when the player opens the yard services. */
    AT(uint16_t,a,0x278)=0;
    navy_battle(a);
    assert(navy_cooldown(a,NAVY_DOUBLE,20000) && navy_volley(a)==0);
    assert(navy_cooldown(a,NAVY_UNSINKABLE,90000));
    watch_cleared=NULL;
    int before=recalculations;
    click(0,0);
    assert(!panel.can_act && !panel.can_cycle && panel.can_reset);
    click(0,10); click(0,0);
    assert(!strcmp(panel.reset,"Confirm 10,000 gold") && CASH==10000 && !watch_cleared);
    click(0,10);
    assert(CASH==0 && !panel.can_reset && !navy_skills(a));
    assert(watch_cleared==a && recalculations==before+1 && !p->pursuing);
    assert(!navy_peace(a) && !p->captain.started && !p->captain.volley);
    for (unsigned i=0;i<sizeof p->captain.last/sizeof *p->captain.last;i++)
        assert(!p->captain.last[i]);
    assert(!strcmp(panel.progress,"Points 10 + 1 legend"));
    assert(panel.state[0]==NAVY_LEARN && panel.state[1]==NAVY_LOCKED);
    assert(panel.state[32]==NAVY_LEARN && panel.state[33]==NAVY_LEARN);
    CASH=10000;
    click(0,0); click(0,10); click(0,10);
    assert(!panel.can_reset && CASH==10000);
    assert(navy_encode(a,saved)==NAVY_SAVE_BYTES);
    navy_forget(a);
    assert(navy_decode(a,saved,NAVY_SAVE_BYTES));
    const Captain *restored=&post(a)->captain;
    assert(restored->id==original.id && !strcmp(restored->name,original.name));
    assert(restored->xp==original.xp && restored->distance==original.distance);
    assert(!restored->mask && points(restored)==10 && legend_open(restored) && !navy_peace(a));
    click(0,0); click(0,52); click(0,59);
    assert(navy_skills(a)==(NAVY_ADMIRAL|NAVY_AIM) && CASH==10000);
}
static void *excess_goods, *excess_units;
int navy_holds_fit(void *ship, uint64_t future) {
    return ship!=excess_goods || (future&NAVY_HOLDS);
}
int navy_quarters_fit(void *ship, uint64_t future) {
    return ship!=excess_units || (future&NAVY_QUARTERS);
}
static unsigned char hulls[3][64];
static void setup(void) {
    PTR(world,0)=welt()+0xff650;
    PTR(world,0x210)=table;
    PTR(table,0)=welt()+0xfdbc0;
    PTR(table,8)=owner;
    PTR(owner,0)=welt()+0xfabe0;
    PTR(owner,0x10)=world;
    PTR(owner,0x2e8)=nodes[0];
    PTR(owner,0x2f0)=nodes[2];
    PTR(welt()+0xee000,0x190)=(void *)query;
    PTR(welt()+0xee000,0x148)=(void *)recalc;
    PTR(yard_methods,0x40)=(void *)building_owner;
    for (int i=0;i<4;i++) PTR(yard[i],0)=yard_methods;
    for (int i=0;i<3;i++) {
        PTR(ships[i],0)=welt()+0xee000;
        PTR(ships[i],0x10)=hulls[i];
        AT(uint32_t,hulls[i],8)=1504;
        PTR(ships[i],0x270)=owner;
        PTR(ships[i],0x20)=world;
        PTR(nodes[i],0)=i ? nodes[i-1] : NULL;
        PTR(nodes[i],8)=i<2 ? nodes[i+1] : NULL;
        PTR(nodes[i],16)=ships[i];
        AT(float,ships[i],0x44)=0.01f;  /* normal wait animation */
        AT(int16_t,ships[i],0xc0)=9000;
        AT(unsigned,ships[i],8)=i;
        snprintf((char *)ships[i]+0x298,32,"Hull %d",i);
    }
}
int main(void) {
    setup();
    CASH=5000;
    unsigned char *a=ships[0], *b=ships[1], *c=ships[2], saved[NAVY_SAVE_BYTES], again[NAVY_SAVE_BYTES];
    assert(!navy_encode(a,saved));
    click(2,0); click(2,9); assert(!post(c) && !panel.can_act); /* foreign yard */
    click(0,0);
    assert(panel.can_act && strstr(panel.action,"Recruit"));
    assert(strstr(panel.bonus[0],"Recruit") && !strcmp(panel.heading,"Captain training"));
    assert(panel.state[0]==NAVY_WAIT && panel.state[1]==NAVY_LOCKED);
    check_recruitment();
    assert(post(a) && strstr(panel.name,"Mara") && strstr(panel.destination,"Hull 1"));
    assert(!panel.can_cycle && !strchr(panel.destination,'>'));
    assert(panel.state[0]==NAVY_LEARN && panel.state[21]==NAVY_LEARN && panel.state[14]==NAVY_LEARN);
    assert(panel.state[1]==NAVY_LOCKED && panel.state[2]==NAVY_LOCKED && panel.state[15]==NAVY_LOCKED);
    assert(strstr(panel.bonus[0],"learn") && strstr(panel.progress,"Points 1"));
    click(0,21); assert(!navy_skills(a)); /* needs Drill */
    click(0,20); click(0,21);
    assert(navy_skills(a)==1 && panel.state[0]==NAVY_UNARMED);
    assert(!strcmp(panel.heading,"Learned bonuses") && !strcmp(panel.bonus[0],"Reload -5% (no guns)"));
    assert(!panel.bonus[1] && !panel.bonus[2] && !panel.bonus[3]);
    assert(panel.state[1]==NAVY_WAIT && panel.state[2]==NAVY_WAIT);
    AT(unsigned char,a,0xce)=6;
    navy_miles(a,UNITS_PER_XP*200-1); click(0,21);
    assert(navy_skills(a)==1 && strstr(panel.progress,"199/200"));
    assert(panel.state[0]==NAVY_LEARNED && !strcmp(panel.bonus[0],"Reload -5%"));
    navy_miles(a,1); click(0,0);
    assert(panel.state[1]==NAVY_LEARN && panel.state[2]==NAVY_LEARN);
    click(0,21);
    assert(navy_skills(a)==3 && panel.state[0]==NAVY_LEARNED && panel.state[1]==NAVY_LEARNED);
    assert(!strcmp(panel.bonus[0],"Reload -10%") && !panel.bonus[1]);
    navy_xp(a,300); click(0,22); assert(navy_skills(a)==35);
    click(0,35); assert(navy_skills(a)==35);
    navy_xp(a,400); click(0,41);
    assert(navy_skills(a)==39 && post(a)->captain.xp==900);
    check_gunnery(1);
    assert(navy_encode(a,saved)==NAVY_SAVE_BYTES && !navy_decode(b,saved,NAVY_SAVE_BYTES));
    unsigned char original[sizeof ships];
    memcpy(original,ships,sizeof ships);
    check_transfer_cost();
    /* A stale release must never redirect a command to a new target. */
    click(0,9); assert(strstr(panel.action,"Confirm"));
    serviced[1]=4; serviced[2]=2; click(0,0); click(0,9);
    assert(post(a) && !post(b) && !post(c));
    serviced[1]=6; click(0,8); assert(panel.can_cycle && strstr(panel.destination,"Hull 1"));
    AT(float,b,0x34)=0.01f; click(0,9); assert(post(a) && !post(b));
    AT(float,b,0x34)=0; serviced[2]=8; click(0,0);
    AT(unsigned char,b,0x278)=1; click(0,9); assert(post(a) && !post(b));
    AT(unsigned char,b,0x278)=0; click(0,0);
    AT(unsigned short,b,0xc6)=10; click(0,9); assert(post(a) && !post(b));
    AT(unsigned short,b,0xc6)=0; click(0,0); click(0,9);
    assert(strstr(panel.action,"Confirm") && navy_skills(a)==39);
    AT(uint32_t,world,0x1fc)=6000; click(0,0);
    assert(CASH==2500 && !strstr(panel.action,"Confirm"));
    click(0,9); click(0,0); click(0,9);
    assert(CASH==0 && !post(a) && navy_skills(b)==39 && !memcmp(original,ships,sizeof ships));
    assert(navy_encode(b,again)==NAVY_SAVE_BYTES && !memcmp(again,saved,NAVY_SAVE_BYTES));
    assert(strstr(panel.bonus[0],"Recruit") && panel.state[0]==NAVY_WAIT);
    click(1,0); check_gunnery(0); /* unarmed destination */
    CASH=5000;
    commission(0); click(0,34); navy_xp(a,200); click(0,0);
    assert(panel.state[14]==NAVY_LEARNED && panel.state[15]==NAVY_LEARN);
    click(0,35);
    assert(navy_skills(a)==24);
    check_hull();
    check_transfer_cost();
    CASH=7500;
    click(0,9); assert(!strcmp(panel.action,"Confirm 2,500 gold") && CASH==7500);
    click(0,9); click(0,0);
    assert(CASH==5000 && navy_skills(a)==39 && navy_skills(b)==24 && used==2);
    /* A repeated release must not pay for a second swap. */
    click(0,9); navy_cancel(); click(0,0);
    assert(CASH==5000 && navy_skills(a)==39 && navy_skills(b)==24);
    check_gunnery(1); /* swap back to the armed hull */
    click(1,0); check_hull();
    assert(!memcmp(original,ships,sizeof ships) && recalculations==6);
    PTR(frame(),MENU_CLIENT_GLOBAL)=owner;
    assert(!navy_singleplayer(world) && !navy_skills(a) && !navy_ui(a,9,&panel));
    PTR(frame(),MENU_CLIENT_GLOBAL)=NULL;
    navy_forget(a); navy_forget(b);
    assert(!used && !navy_decode(a,saved,47));
    for (unsigned i=0; i<NAVY_SAVE_BYTES; i++) {
        saved[i]^=1; assert(!navy_decode(a,saved,NAVY_SAVE_BYTES)); saved[i]^=1;
    }
    assert(navy_decode(b,saved,NAVY_SAVE_BYTES) && navy_skills(b)==39);
    assert(!navy_decode(b,saved,NAVY_SAVE_BYTES));
    click(1,0); check_gunnery(0);
    PTR(b,0x270)=NULL;
    assert(!navy_skills(b) && !used && !navy_ui(b,0,&panel));
    /* Four distinct benefits fit when no reload upgrade is chosen. */
    CASH=500000;
    commission(0); navy_xp(a,900);
    click(0,20); click(0,22); click(0,41); click(0,34);
    assert(!strcmp(panel.bonus[0],"Reload -5%") && !strcmp(panel.bonus[1],"Gun damage +15%"));
    assert(!strcmp(panel.bonus[2],"Hull drag -50%") && !strcmp(panel.bonus[3],"Cargo drag -50%"));
    assert(panel.state[15]==NAVY_WAIT && !navy_ui(a,0,NULL));
    /* Each node can be trained on a legitimate path. */
    navy_forget(a);
    PTR(b,0x270)=owner;
    /* A last-second load cancels a confirmed order, including the other
     * hull in a two-way exchange. No funds or training are lost. */
    commission(0); navy_xp(a,5400);
    click(0,41); click(0,42); click(0,61);
    assert(navy_skills(a)&NAVY_HOLDS);
    commission(1); navy_xp(b,5400);
    click(1,28);
    AT(uint32_t,hulls[1],8)=1501;
    click(1,62);
    assert(panel.state[42]==NAVY_LOCKED && !(navy_skills(b)&NAVY_QUARTERS));
    AT(uint32_t,hulls[1],8)=1506;
    click(1,62);
    assert(panel.berth_change && (navy_skills(b)&NAVY_QUARTERS));
    int32_t before_test=CASH;
    click(0,0); click(0,9);
    excess_units=b;
    click(0,9);
    assert(CASH==before_test && !panel.can_act && strstr(panel.action,"troops"));
    click(1,0); assert(!panel.can_reset && strstr(panel.reset,"troops"));
    excess_units=NULL;
    click(0,0); click(0,10);
    excess_goods=a;
    click(0,10); click(0,9); click(0,9);
    assert(!panel.can_act && !panel.can_reset && strstr(panel.reset,"cargo"));
    assert(CASH==before_test && (navy_skills(a)&NAVY_HOLDS));
    excess_goods=NULL;
    click(0,9); click(0,9);
    assert(panel.berth_change && CASH==before_test-2500 && (navy_skills(b)&NAVY_HOLDS));
    navy_forget(a); navy_forget(b);
    uint64_t covered=0;
    for (unsigned i=0;i<NAVY_NODES;i++) {
        const NavySkill *skill=navy_tree+i;
        assert(skill->bit && !(covered&skill->bit) && !(skill->requires&~covered));
        covered |= skill->bit;
        commission(0);
        if (skill->requires || (skill->bit & NAVY_LEGENDS)) {
            click(0,20+i); assert(!navy_skills(a));
        }
        navy_xp(a,UINT32_MAX);
        assert(post(a)->captain.xp==5400);
        uint64_t needed=skill->requires;
        for (int j=(int)i-1;j>=0;j--)
            if (needed&navy_tree[j].bit) needed|=navy_tree[j].requires;
        for (unsigned j=0;j<i;j++)
            if (needed&navy_tree[j].bit) click(0,20+j);
        click(0,20+i); click(0,20+i);
        assert(navy_skills(a)==(needed|skill->bit));
        if (skill->bit & NAVY_LEGENDS) {
            click(0,52+(i-31)%6);
            assert(navy_skills(a)==skill->bit && points(&post(a)->captain)==10);
        }
        assert(navy_encode(a,saved)==NAVY_SAVE_BYTES);
        navy_forget(a);
        assert(navy_decode(b,saved,NAVY_SAVE_BYTES));
        assert(navy_skills(b)==(needed|skill->bit));
        navy_forget(b);
    }
    assert(covered==(UINT64_C(1)<<NAVY_NODES)-1);
    commission(0);
    const char *names[]={"Ensign","Ensign","Lt.","Lt.","Cmdr.","Cmdr.","Capt.","Capt.","Cdre.","Admiral"};
    const unsigned thresholds[]={0,200,500,900,1400,2000,2700,3500,4400,5400};
    for (int i=0;i<10;i++) {
        if (i) {
            unsigned cost=thresholds[i]-thresholds[i-1];
            char progress[64];
            snprintf(progress,sizeof progress,"%u/%u XP   Points %d",cost-1,cost,i);
            navy_xp(a,cost-1);
            click(0,0);
            assert(!strcmp(panel.progress,progress) && panel.state[32]==NAVY_LOCKED);
            navy_xp(a,1);
        }
        click(0,0);
        if (i>=4) navy_miles(a,UINT32_MAX);
        assert(post(a)->captain.xp==thresholds[i]);
        assert(strstr(panel.name,names[i])==panel.name);
        assert(points(&post(a)->captain)==i+1);
        assert(panel.state[32]==(i==9?NAVY_LEARN:NAVY_LOCKED));
    }
    for (int i=0;i<10;i++) click(0,20+i);
    click(0,30);
    assert(panel.state[10]==NAVY_WAIT && points(&post(a)->captain)==0);
    click(0,57); click(0,53);
    assert(navy_skills(a)&NAVY_WOLFPACK);
    assert(!(navy_skills(a)&NAVY_UNSINKABLE));
    assert(navy_cooldown(a,NAVY_DOUBLE,20000) && !navy_cooldown(a,NAVY_DOUBLE,20000));
    assert(!navy_cooldown(a,NAVY_UNSINKABLE,90000));
    assert(navy_volley(a)==0);
    navy_battle(a);
    AT(uint32_t,world,0x1fc)+=1000;
    assert(navy_encode(a,saved)==NAVY_SAVE_BYTES);
    navy_forget(a);
    AT(uint32_t,world,0x1fc)=1;
    assert(navy_decode(a,saved,NAVY_SAVE_BYTES));
    assert(navy_elapsed(a,NAVY_DOUBLE)==2000 && navy_volley(a)==1 && !navy_peace(a));
    AT(uint32_t,world,0x1fc)+=9000;
    assert(navy_peace(a) && navy_cooldown(a,NAVY_DOUBLE,20000));
    assert(navy_allies(b,8)&NAVY_WOLFPACK);
    AT(float,b,0x28)=8.01f;
    assert(!navy_allies(b,8));
    int32_t balance=CASH;
    click(0,0); click(0,9); click(0,9);
    assert(CASH==balance-2500 && !navy_skills(a) && (navy_skills(b)&NAVY_WOLFPACK));
    assert(!navy_cooldown(b,NAVY_DOUBLE,20000));
    commission(0); click(0,37);
    assert(navy_sail(a,100)>104.9f);
    navy_battle(a);
    assert(navy_sail(a,100)==100);
    AT(uint32_t,world,0x1fc)+=7500;
    navy_xp(a,500); click(0,38); click(0,39);
    assert(navy_sail(a,100)>109.9f);
    post(a)->captain.mask|=NAVY_EXPLORER;
    assert(navy_sail(a,100)>119.9f && navy_sail(a,100)<120.1f);
    post(a)->captain.mask&=~NAVY_EXPLORER;
    /* A pending order, shore, friendly and removed targets cannot grant pursuit. */
    PTR(welt()+0xff650,0x148)=(void *)entities;
    PTR(residents,0)=lookup;
    PTR(lookup,0x10)=(void *)lookup_ship;
    navy_xp(a,400);
    click(0,58);
    assert(points(&post(a)->captain)==0);
    AT(uint8_t,a,0x278)=10;
    AT(uint32_t,a,0x280)=2;
    Post *p=post(a);
    check_pursuit(p); assert(!p->pursuing);
    AT(uint8_t,a,0x279)=11;
    check_pursuit(p); assert(!p->pursuing);
    AT(uint8_t,a,0x279)=10;
    check_pursuit(p); assert(!p->pursuing);
    PTR(c,0x270)=enemy;
    check_pursuit(p); assert(!p->pursuing);
    war=1;
    int before=recalculations;
    check_pursuit(p); check_pursuit(p);
    assert(p->pursuing && recalculations==before+1 && navy_sail(a,100)==115.0f);
    navy_battle(a);
    assert(navy_sail(a,100)==115.0f);
    AT(uint16_t,c,0x54)=2;
    check_pursuit(p); assert(!p->pursuing && navy_sail(a,100)==100);
    AT(uint16_t,c,0x54)=0;
    AT(uint32_t,a,0x280)=3;
    check_pursuit(p); assert(!p->pursuing);
    AT(uint32_t,a,0x280)=2;
    check_pursuit(p); assert(p->pursuing);
    AT(uint8_t,a,0x279)=0;
    check_pursuit(p); assert(!p->pursuing);
    click(0,59); assert(!(navy_skills(a)&NAVY_AIM));
    navy_xp(a,1100); click(0,60); assert(!(navy_skills(a)&NAVY_MARKSMAN));
    click(0,59); click(0,60);
    assert(points(&p->captain)==0 && !strcmp(panel.bonus[3],"Ship hit chance 90%") && !panel.bonus[4]);
    navy_xp(a,3400);
    assert(legend_open(&p->captain));
    click(0,52); click(0,53);
    uint64_t all=navy_skills(a);
    assert((all&NAVY_LEGENDS)==NAVY_ADMIRAL && (all&NAVY_MARKSMAN) && (all&NAVY_PURSUIT));
    assert(points(&p->captain)==4 && navy_encode(a,saved)==NAVY_SAVE_BYTES);
    navy_forget(a);
    assert(navy_decode(a,saved,NAVY_SAVE_BYTES) && navy_skills(a)==all);
    assert(!post(a)->pursuing && !legend_open(&post(a)->captain));
    assert(points(&post(a)->captain)==4);
    check_reset();
    check_sailing_cap();
    return 0;
}
