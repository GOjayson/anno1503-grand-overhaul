/* History Edition single-player construction. Read only on the simulation
 * thread. No player, profile or resident pointer survives this command. */
#ifndef ANNO_QUAY_GUARD_H
#define ANNO_QUAY_GUARD_H

/* Same 1..31 ASCII names as quay_pipe.validate_profile. Player capability
 * 0x3d (Welt a2a22) reads the profile pointer at +40, not the display name. */
static int quay_same_profile(const Byte *a, const Byte *b) {
    if (!a || !b || *a == ' ') return 0;
    for (int i = 0; i < 32; ++i) {
        int c = a[i], d = b[i];
        if (c >= 'A' && c <= 'Z') c += 32;
        if (d >= 'A' && d <= 'Z') d += 32;
        if (c != d) return 0;
        if (!c) return i && a[i-1] != ' ';
        if (!(c >= 'a' && c <= 'z') && !(c >= '0' && c <= '9') &&
            c != ' ' && c != '-' && c != '_') return 0;
    }
    return 0;
}

static int single_player(Byte *welt, Byte *frame, Byte *city, Byte *island) {
    /* Reject both network client and server objects. */
    if (!welt || !frame || !island || !city ||
        PTR(frame, 0xc6c10) || PTR(frame, 0xc6c18)) return 0;
    Byte *it = PTR(island, 0);
    if (it != welt + 0xf2da8 && it != welt + 0xf33e8 && it != welt + 0xf37a0) return 0;
    Byte *world = PTR(island, 0x38);
    /* Frame 75e11 and 7615f choose ANNOADDON1 from world setting 14.
     * The getter in both world classes (Welt d19bf) reads +6ef8. */
    if (!world || (PTR(world, 0) != welt + 0xff650 && PTR(world, 0) != welt + 0xff1d8) ||
        !(AT(U32, world, 0x6ef8) & 2) || AT(U32, world, 0x1e4) != 0) return 0;
    int registered = 0;
    for (int i = 0; i < 255; ++i)
        if (PTR(world, 0x6640 + i*8) == island) ++registered;
    if (registered != 1) return 0;

    /* Same city slots as the ownership nibble in the tile plane.
     * Slot 15 means no settlement. No other settlement may share this island. */
    int cities = 0;
    for (int i = 0; i < 15; ++i) {
        Byte *other = PTR(island, 0x68 + i*8);
        if (!other) continue;
        if (other != city) return 0;
        ++cities;
    }
    if (cities != 1 || PTR(city, 0) != welt + 0xfc678 || PTR(city, 0x20) != island) return 0;
    Byte *table = PTR(world, 0x210), *owner = PTR(city, 0x28);
    if (!table || PTR(table, 0) != welt + 0xfdbc0 || !owner || PTR(table, 8) != owner ||
        PTR(owner, 0) != welt + 0xfabe0 || AT(U32, owner, 8) || PTR(owner, 0x10) != world) return 0;
    return quay_same_profile(frame + 0xc6c90, PTR(owner, 0x40));
}

static int ships_clear(Byte *welt, Byte *island, int x, int y, int w, int h) {
    if (!welt || !island || (U32)x > 65535 || (U32)y > 65535 ||
        w <= 0 || w > 256 || h <= 0 || h > 256) return 0;
    Byte *world = PTR(island, 0x38);
    if (!world) return 0;
    /* Welt dbb17..dbb63 registers tBewohnerTabServer. Its base and server
     * interfaces use c1390/c13c0 for 32-byte slot lookup/count. Walk this
     * array instead of a player's list to include independent water actors.
     * c02a2 clears a freed pointer before releasing its resident. */
    Byte *tab = PTR(world, 0x208);
    if (!tab || (PTR(tab, 0) != welt + 0xffa20 && PTR(tab, 0) != welt + 0xfcec8) ||
        PTR(tab, 0x48) != world) return 0;
    Byte *begin = PTR(tab, 0x18), *end = PTR(tab, 0x20);
    if (!begin || end <= begin || end > PTR(tab, 0x28) ||
        end-begin > 32*1048576 || (end-begin)%32) return 0;
    for (Byte *slot = begin; slot != end; slot += 32) {
        Byte *actor = PTR(slot, 0x18);
        if (!actor) continue;
        Byte *vt = PTR(actor, 0);
        /* native/world_options/start_visibility_actor_layouts.h. All ship
         * classes share the same position, including whalers, cargo and ice.
         * Fishing boats instead use the production worker layout. */
        int fishing = vt == welt + 0xfd130;
        if (!fishing && vt != welt + 0xedbb0 && vt != welt + 0xee000 &&
            vt != welt + 0xee388 && vt != welt + 0xee6a8 && vt != welt + 0xee9c8) continue;
        if (PTR(actor, fishing ? 0x28 : 0x20) != world) return 0;
        int pos = fishing ? 0x40 : 0x28;
        if ((AT(U32, actor, pos) & 0x7f800000) == 0x7f800000 ||
            (AT(U32, actor, pos+8) & 0x7f800000) == 0x7f800000) return 0;
        float sx = AT(float, actor, pos), sy = AT(float, actor, pos+8);
        if (sx >= x-6 && sx < x+w+6 && sy >= y-6 && sy < y+h+6) return 0;
    }
    return 1;
}
#endif
