/* Included in captains.c by the multiplayer build. No local UI state is
 * consulted on replay. The adapter supplies the physical sender's flag. */
#ifndef NAVY_FIXTURE
#define NAVY_SYNC_EXPORT __declspec(dllexport)
#else
#define NAVY_SYNC_EXPORT
#endif
static uint64_t displayed_skills;

/* Before native scene creation (including loading a save), discard history
 * from the previous game. In particular serial affects names and sequence
 * affects gunnery. The save reader then restores every owner's live posts. */
NAVY_SYNC_EXPORT void navy_begin_session(NavyQueue queue) {
    queue_order=queue;
    displayed_skills=0;
    shown=(Selection){0};
    used=engaged=serial=0;
    navy_combat_begin();
    navy_merchant_begin();
    navy_watch_begin();
}

static uint32_t yard_position(void *yard) {
    uint32_t position=0;
    if (yard) memcpy(&position,(unsigned char *)yard+0xa,sizeof position);
    return position;
}

static void request_order(void *ship,const Post *a,int action,void *other,const Post *b,void *yard) {
    void *owner=PTR(ship,0x270);
    uint64_t skills=a ? a->captain.mask : 0;
    NavyOrder order={
        .version=NAVY_PROTOCOL, .owner=(uint8_t)AT(uint32_t,owner,8), .action=(uint8_t)action,
        .tick=AT(uint32_t,PTR(ship,0x20),0x1fc), .source=AT(uint32_t,ship,8), .source_captain=id(a),
        .yard=yard_position(yard), .skills_lo=(uint32_t)skills, .skills_hi=(uint32_t)(skills>>32)
    };
    if (action==MOVE_CAPTAIN) {
        order.target=AT(uint32_t,other,8);
        order.target_captain=id(b);
    }
    queue_order(owner,&order);
}

/* Resolve only through the server-authorised player's registered ship list.
 * A wire ID is never a pointer, offset, or unchecked native array index. */
static void *order_source(void *world,unsigned flag,const NavyOrder *order) {
    void *table=PTR(world,0x210);
    if (!table || PTR(table,0)!=welt()+0xfdbc0 || order->owner>=NAVY_PLAYERS) return NULL;
    void *owner=PTR(table,8+8*order->owner);
    if (!owner || PTR(owner,0)!=welt()+0xfabe0 || PTR(owner,0x10)!=world ||
        AT(uint32_t,owner,8)!=order->owner || AT(uint8_t,owner,0xcc)!=flag) return NULL;
    void *prev=NULL, *match=NULL;
    unsigned walked=0;
    for (void *node=PTR(owner,0x2e8);node;node=PTR(node,8)) {
        if (++walked>FLEET_LIMIT || PTR(node,0)!=prev) return NULL;
        prev=node;
        void *ship=PTR(node,0x10);
        if (!ship || AT(uint32_t,ship,8)!=order->source) continue;
        if (match || !owned(ship) || PTR(ship,0x270)!=owner ||
            AT(int16_t,ship,0xc0)<=0 || (AT(uint16_t,ship,0x54)&6)) return NULL;
        match=ship;
    }
    return prev==PTR(owner,0x2f0) ? match : NULL;
}

NAVY_SYNC_EXPORT void navy_replay_order(void *world,unsigned flag,const NavyOrder *order) {
    if (!navy_network() || !navy_simulation(world) || !order || !flag || flag>8 ||
        order->version!=NAVY_PROTOCOL || order->reserved ||
        AT(uint32_t,world,0x1fc)-order->tick>=6000u) return;
    void *ship=order_source(world,flag,order);
    if (!ship) return;
    Post *a=active(ship);
    if (id(a)!=order->source_captain || (a ? a->captain.mask : 0)!=
        (((uint64_t)order->skills_hi<<32)|order->skills_lo)) return;
    unsigned action=order->action;
    if (action!=MOVE_CAPTAIN && (order->target || order->target_captain)) return;
    if (action>=20 && action<20+NAVY_NODES) {
        const NavySkill *s=navy_tree+action-20;
        if (a && !order->yard && skill_state(&a->captain,s,1,ship)==NAVY_LEARN)
            learn(ship,&a->captain,s);
        return;
    }
    if (action<HIRE || action>RESET_SKILLS) return;
    int32_t *gold=navy_balance(PTR(ship,0x270));
    Candidates list={0};
    candidates(ship,&list);
    if (!list.home) return;
    if (action==MOVE_CAPTAIN) {
        if (!a || *gold<TRANSFER_COST) return;
        for (unsigned i=0;i<list.count;++i) {
            void *other=list.ship[i];
            if (AT(uint32_t,other,8)!=order->target || yard_position(list.yard[i])!=order->yard)
                continue;
            Post *b=active(other);
            a=active(ship); /* active(other) can compact the fleet. */
            if (!a || id(b)!=order->target_captain || blocked_swap(a,b)) return;
            *gold-=TRANSFER_COST;
            exchange(a,b,other);
            return;
        }
    } else if (yard_position(list.home)==order->yard) {
        if (action==HIRE && !a && *gold>=RECRUIT_COST && used<FLEET_LIMIT && recruit(ship))
            *gold-=RECRUIT_COST;
        if (action==RESET_SKILLS && a && a->captain.mask && *gold>=RESET_COST && !unload_first(a,NULL)) {
            *gold-=RESET_COST;
            reset_skills(a);
        }
    }
}
