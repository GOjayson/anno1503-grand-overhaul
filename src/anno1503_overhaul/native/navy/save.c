/* AMD64 AnnoWelt, History Edition. The installer's stock hash and four
 * CALL preimages are prerequisites for these module-relative addresses. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include "navy.h"

enum {
    SHIP_VTABLE = 0xee000, SHIP_CTOR = 0x1e060, SHIP_BASE_DTOR = 0x19630,
    READ_PRIVATE = 0x260, WRITE_PRIVATE = 0x268,
    HEADER = 8, RECORD = HEADER + NAVY_SAVE_BYTES
};

typedef int (*ReadPrivate)(void *, void *, void *, unsigned, unsigned *);
typedef int (*WritePrivate)(void *, void *, unsigned, unsigned *);
typedef int (*Transfer)(void *, void *, unsigned, unsigned *);
typedef unsigned (*Seek)(void *, int, unsigned);
typedef void *(*Construct)(void *);
typedef void (*Destruct)(void *);

static uintptr_t world_base(void) {
    return (uintptr_t)GetModuleHandleW(L"AnnoWelt.dll");
}

static const uintptr_t *methods(void *object) {
    return *(const uintptr_t *const *)object;
}

/* The sole factory CALL at 0xc3480 constructs a tBewohnerSchiffPlayer.
 * Reset even a recycled address before any owner or name is attached. */
__declspec(dllexport) void *navy_ship_create(void *ship) {
    navy_forget(ship);
    return ((Construct)(world_base() + SHIP_CTOR))(ship);
}

/* Inside the deleting destructor, after route cleanup but before its base
 * destructor and possible operator delete. Preserve native deallocation. */
__declspec(dllexport) void navy_ship_destroy(void *ship) {
    navy_forget(ship);
    ((Destruct)(world_base() + SHIP_BASE_DTOR))(ship);
}

/* Both memory and file streams expose Write, Read and Seek in slots 0..2.
 * Short I/O is a failure even when the underlying function returns true. */
static int transfer(void *stream, unsigned slot, void *data, unsigned size) {
    unsigned actual = 0;
    Transfer io = (Transfer)methods(stream)[slot];
    return io(stream, data, size, &actual) && actual == size;
}

/* First child of PRIVAT, before NAME, VERK, route and crew. HE short
 * headers consist of six zero-padded tag bytes and a little-endian u16.
 * The original outer writer at 0x84a4 backpatches the enclosing length.
 * The unmodified ship reader skips unknown children at 0x1d2c8. */
__declspec(dllexport) int navy_write_private(void *entity, void *stream,
                                            unsigned mode, unsigned *used) {
    const uintptr_t *vt = methods(entity);
    WritePrivate original = (WritePrivate)vt[WRITE_PRIVATE / sizeof(*vt)];
    if ((uintptr_t)vt != world_base() + SHIP_VTABLE)
        return original(entity, stream, mode, used);

    unsigned char record[RECORD] = {'N','A','V','Y',0,0,NAVY_SAVE_BYTES,0};
    int bytes = navy_encode(entity, record + HEADER);
    if (!navy_quarters_fit(entity, bytes ? navy_chart_skills(entity) : 0)) return 0;
    if (!bytes) return original(entity, stream, mode, used);
    *used = 0;
    if (bytes != NAVY_SAVE_BYTES || !transfer(stream, 0, record, RECORD))
        return 0;
    if (!original(entity, stream, mode, used)) return 0;
    /* The outer writer reserved eight bytes. Expanding it to an extended
     * header would overwrite the first two bytes of the child. */
    if (*used >= 0xff00u - RECORD) return 0;
    *used += RECORD;
    return 1;
}

/* 0x7e62 dispatches for every resident type. Keep other readers unchanged.
 * Only accept a captain after the native reader finishes the ship itself. */
__declspec(dllexport) int navy_read_private(void *entity, void *stream, void *context,
                                           unsigned size, unsigned *used) {
    const uintptr_t *vt = methods(entity);
    ReadPrivate original = (ReadPrivate)vt[READ_PRIVATE / sizeof(*vt)];
    if ((uintptr_t)vt != world_base() + SHIP_VTABLE || size == 0)
        return original(entity, stream, context, size, used);

    unsigned char head[HEADER], data[NAVY_SAVE_BYTES];
    *used = 0;
    if (size < HEADER || !transfer(stream, 1, head, HEADER)) return 0;
    if (head[0] != 'N' || head[1] != 'A' || head[2] != 'V' ||
        head[3] != 'Y' || head[4] || head[5]) {
        /* Vanilla ship. Restore the original reader's starting position. */
        Seek seek = (Seek)methods(stream)[2];
        if (seek(stream, -HEADER, FILE_CURRENT) == INVALID_SET_FILE_POINTER)
            return 0;
        return original(entity, stream, context, size, used) && navy_quarters_fit(entity,0);
    }
    unsigned len=head[6], record=HEADER+len;
    if ((len!=NAVY_SAVE_BYTES && len!=NAVY_LEGACY_BYTES) || head[7] || size < record + HEADER ||
        !transfer(stream, 1, data, len)) return 0;
    if (!original(entity, stream, context, size - record, used) ||
        *used != size - record || !navy_decode(entity, data, len))
        return 0;
    uint64_t skills = navy_skills(entity);
    if (!navy_quarters_fit(entity, skills)) return 0;
    *used += record;
    return 1;
}
