/* Internal interface of the Navy Overhaul DLL. */
#ifndef ANNO_NAVY_H
#define ANNO_NAVY_H
#include <stdint.h>

/* Bits 0..5 are the original careers. Bits 32..37 are exclusive legends. */
#define NAVY_DRILL (UINT64_C(1) << 0)
#define NAVY_GUNNERS (UINT64_C(1) << 1)
#define NAVY_CARGO (UINT64_C(1) << 2)
#define NAVY_RUDDER (UINT64_C(1) << 3)
#define NAVY_BULKHEADS (UINT64_C(1) << 4)
#define NAVY_CANNONEERS (UINT64_C(1) << 5)
#define NAVY_CHAIN (UINT64_C(1) << 6)
#define NAVY_DOUBLE (UINT64_C(1) << 7)
#define NAVY_VOLLEY (UINT64_C(1) << 8)
#define NAVY_PIRATE (UINT64_C(1) << 9)
#define NAVY_BOUNTY (UINT64_C(1) << 10)
#define NAVY_SHORE (UINT64_C(1) << 11)
#define NAVY_SIEGE (UINT64_C(1) << 12)
#define NAVY_HARBOUR (UINT64_C(1) << 13)
#define NAVY_CARPENTER (UINT64_C(1) << 14)
#define NAVY_EMERGENCY (UINT64_C(1) << 15)
#define NAVY_MASTER_CARPENTER (UINT64_C(1) << 16)
#define NAVY_LAST_STAND (UINT64_C(1) << 17)
#define NAVY_RIGGING (UINT64_C(1) << 18)
#define NAVY_HELMSMAN (UINT64_C(1) << 19)
#define NAVY_NAVIGATOR (UINT64_C(1) << 20)
#define NAVY_VIGILANT (UINT64_C(1) << 21)
#define NAVY_LOADING (UINT64_C(1) << 22)
#define NAVY_NEGOTIATOR (UINT64_C(1) << 23)
#define NAVY_MERCHANT (UINT64_C(1) << 24)
#define NAVY_MAGNATE (UINT64_C(1) << 25)
#define NAVY_LOOKOUT (UINT64_C(1) << 26)
#define NAVY_NEST (UINT64_C(1) << 27)
#define NAVY_CARTOGRAPHER (UINT64_C(1) << 28)
#define NAVY_EXPEDITION (UINT64_C(1) << 29)
#define NAVY_PIONEER (UINT64_C(1) << 30)
#define NAVY_SIGNAL (UINT64_C(1) << 31)
#define NAVY_ADMIRAL (UINT64_C(1) << 32)
#define NAVY_UNSINKABLE (UINT64_C(1) << 33)
#define NAVY_ROYAL (UINT64_C(1) << 34)
#define NAVY_EXPLORER (UINT64_C(1) << 35)
#define NAVY_SHIPWRIGHT (UINT64_C(1) << 36)
#define NAVY_WOLFPACK (UINT64_C(1) << 37)
#define NAVY_PURSUIT (UINT64_C(1) << 38)
#define NAVY_AIM (UINT64_C(1) << 39)
#define NAVY_MARKSMAN (UINT64_C(1) << 40)
#define NAVY_HOLDS (UINT64_C(1) << 41)
#define NAVY_QUARTERS (UINT64_C(1) << 42)
#define NAVY_LEGENDS (NAVY_ADMIRAL | NAVY_UNSINKABLE | NAVY_ROYAL | NAVY_EXPLORER | NAVY_SHIPWRIGHT | NAVY_WOLFPACK)
#define NAVY_LEGACY_BYTES 48
#define NAVY_SAVE_BYTES 68

int navy_singleplayer(void *world);
#ifdef ANNO_NAVY_OVERHAUL
#include "sync.h"
int navy_simulation(void *world);
int navy_network(void);
static inline unsigned navy_player_limit(void) {
    return navy_network() ? NAVY_PLAYERS : 1;
}
void navy_combat_begin(void);
void navy_merchant_begin(void);
void navy_watch_begin(void);
#else
#define navy_simulation navy_singleplayer
#define navy_player_limit() 1u
#endif
/* HE's signed balance in whole gold. Call only with a validated player. */
static inline int32_t *navy_balance(void *player) {
    return (int32_t *)((unsigned char *)player + 0x98);
}
uint64_t navy_skills(void *ship);
uint64_t navy_chart_skills(void *ship);
int navy_holds_fit(void *ship, uint64_t future_skills);
int navy_quarters_fit(void *ship, uint64_t future_skills);
void navy_xp(void *ship, unsigned amount);
/* Keep the saved fraction of the next XP in 4096ths across builds. */
enum { UNITS_PER_XP = 4096, SAIL_TILES_PER_XP = 16,
       SAIL_UNITS_PER_TILE = UNITS_PER_XP / SAIL_TILES_PER_XP };
void navy_miles(void *ship, uint32_t subunits);
int navy_encode(void *ship, unsigned char *out);
int navy_decode(void *ship, const unsigned char *in, unsigned len);
void navy_forget(void *ship);

uint32_t navy_now(void *ship);
int navy_near(void *ship, void *other, unsigned tiles);
int navy_hostile(void *owner, void *otherOwner);
uint64_t navy_allies(void *ship, unsigned tiles);
int navy_peace(void *ship);
void navy_battle(void *ship);
int navy_cooldown(void *ship, uint64_t skill, uint32_t ms);
uint32_t navy_elapsed(void *ship, uint64_t skill);
unsigned navy_volley(void *ship);
float navy_sail(void *ship, float speed);
void navy_trial(const char *format, ...);
void navy_combat_forget(void *ship);
void navy_merchant_tick(void *ship, uint64_t mask);
int navy_credit(void *ship, unsigned gold);
void navy_watch(void *ship, uint64_t mask);
const char *navy_report(void *ship, uint64_t skill);
void navy_watch_forget(void *ship);

enum { NAVY_NODES = 43, NAVY_POINTS = 11, NAVY_TABS = 8 };
typedef enum {
    NAVY_WAIT, NAVY_LOCKED, NAVY_LEARN, NAVY_LEARNED, NAVY_UNARMED
} NavyState;
typedef struct {
    uint64_t bit, requires;
    const char *label, *tip, *effect, *unarmed;
} NavySkill;
extern const NavySkill navy_tree[NAVY_NODES];
typedef struct {
    char name[64], progress[64], destination[64], action[64];
    NavyState state[NAVY_NODES];
    const char *heading, *bonus[NAVY_POINTS];
    int can_act;
    unsigned char bonus_node[NAVY_POINTS]; /* One-based tree index, zero for instructions. */
    char reset[64];
    int can_reset, can_cycle, berth_change;
} NavyPanel;

/* Commands 20..62 train, 8 cycles through shared-yard destinations,
 * 9 commissions, moves or swaps, 10 refunds training. Command 0 only
 * refreshes the display. Navigating away cancels any pending purchase. */
void navy_cancel(void);
int navy_ui(void *ship, int command, NavyPanel *panel);
#endif
