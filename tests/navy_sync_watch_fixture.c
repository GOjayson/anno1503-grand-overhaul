/* Survey knowledge is simulation state. Alerts and chart drawings are local. */
#define ANNO_NAVY_OVERHAUL
#define main run_solo_watch_fixture
#include "navy_watch_fixture.c"
#undef main

int navy_network(void) { return 1; }
int navy_simulation(void *map) { return map==world; }

static void survey_owner(void *deposit,int field,uint32_t mask) {
    assert(known(deposit,field)==0x80000008u);
    assert(mask==(0x80000008u | (1u<<5)));
    FIELD(uint32_t,deposit,0x3c)=mask;
    ++writes;
}

int main(void) {
    prepare();
    fleet(player,5,0,1);
    PTR(players,8+8*31)=NULL;
    fleet(enemy,0,1,1);
    learned=NAVY_LOOKOUT|NAVY_CARTOGRAPHER|NAVY_EXPEDITION|NAVY_VIGILANT;
    PTR(module+0xf42f8,0x28)=(void *)first;
    PTR(module+0xf42f8,0x20)=(void *)next;
    PTR(module+0xf58e8,0xf8)=(void *)known;
    PTR(module+0xf58e8,0xf0)=(void *)survey_owner;
    PTR(module+0xff650,0x1a8)=(void *)announce;

    /* A remote ship must not report or grant extra sight to the observer. */
    FIELD(uint32_t,world,0x1e4)=0;
    setup_ore(0,list,ore,definition,1561,105);
    navy_discover(vessels[0],83,40,14,5,0);
    assert(calls==1 && reveals[0].radius==14);
    navy_watch(vessels[0],learned);
    assert(!events && writes==1 && !deliveries && !navy_report(vessels[0],NAVY_VIGILANT));
    uint32_t mask=known(ore,0);

    /* Same world, own view. Include host slot zero when scanning enemies. */
    calls=writes=0;
    FIELD(uint32_t,world,0x1e4)=5;
    setup_ore(0,list,ore,definition,1561,105);
    navy_discover(vessels[0],83,40,14,5,5);
    assert(calls==2 && reveals[0].radius==15 && reveals[1].radius==19);
    navy_watch(vessels[0],learned);
    assert(events==1 && writes==1 && deliveries==1 && known(ore,0)==mask);
    assert(!strcmp(navy_report(vessels[0],NAVY_VIGILANT),"Watch: 1 hostile"));
    navy_watch_begin();
    assert(!navy_report(vessels[0],NAVY_VIGILANT));
    return 0;
}
