/* Shared by the two Navy-enabled DLLs. HE copies the opcode as one byte
 * and orders the remaining bytes with its regular simulation commands. */
#ifndef ANNO_NAVY_SYNC_H
#define ANNO_NAVY_SYNC_H
#include <stdint.h>

enum { NAVY_OPCODE = 0x99, NAVY_PROTOCOL = 1, NAVY_PLAYERS = 16 };
typedef struct {
    uint8_t version, owner, action, reserved;
    uint32_t tick, source, source_captain, target, target_captain, yard;
    uint32_t skills_lo, skills_hi;
} NavyOrder;
_Static_assert(sizeof(NavyOrder) == 36, "Fixed-size, pointer-free HE order");
typedef void (*NavyQueue)(void *actor, const NavyOrder *order);
typedef void (*NavyBegin)(NavyQueue queue);
typedef void (*NavyReplay)(void *world, unsigned flag, const NavyOrder *order);
#endif
