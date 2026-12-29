/* History Edition AnnoWelt, tInselServer. The caller verifies the exact
 * module, vtable identity, settlement and the complete plan before payment.
 * The native setters take world coordinates, the planner uses local ones. */
typedef struct { U16 x, y; Byte w, h; } SurfaceRect;
typedef struct { U16 id, x, y; Byte angle, flags, level, pad; } SurfaceCommand;

typedef void (*SurfaceWrite)(Byte *, SurfaceRect *, void *);
typedef void (*SurfaceWater)(Byte *, SurfaceRect *);
typedef void (*SurfaceClear)(Byte *, int, int, int);
typedef void (*SurfacePlace)(Byte *, SurfaceCommand *, U32);
typedef int (*SurfaceGround)(Byte *, int, int, int);

static int surface_ready(Byte *island) {
    Byte *table = PTR(island, 0), *catalog = PTR(island, 0x30);
    int w = AT(U16, island, 0xc), h = AT(U16, island, 0xe);
    if (!table || !catalog || !PTR(catalog, 0) || !PTR(PTR(catalog, 0), 0x118) ||
        !PTR(island, 0x10) || !PTR(island, 0x18) || !PTR(island, 0x20) ||
        !PTR(island, 0x28) || !PTR(island, 0x38) || !PTR(island, 0x118) ||
        !w || !h || w > 256 || h > 256 || ((w | h) & 7) ||
        AT(int, island, 0x110) != w / 8 || AT(int, island, 0x114) != h / 8) return 0;
    Byte *welt = table - 0xf37a0;
    return PTR(table, 0xf8) == welt + 0x52ec0 && PTR(table, 0x100) == welt + 0x530f0 &&
           PTR(table, 0x160) == welt + 0x453b0 && PTR(table, 0x170) == welt + 0x45c30 &&
           PTR(table, 0x310) == welt + 0x53870 && PTR(table, 0x330) == welt + 0x57580 &&
           PTR(table, 0x338) == welt + 0x448e0 && PTR(table, 0x340) == welt + 0x57300;
}

static int surface_pier(U16 id) {
    return id == 3974 || id == 3975 || id == 3977 || id == 3981 ||
           id == 3982 || id == 3983 || id == 3988;
}

static void surface_place(Byte *island, U16 word, int x, int y) {
    SurfaceCommand cmd = {(U16)(word & 0x3fff), (U16)x, (U16)y, (Byte)(word >> 14), 0, 48, 0};
    int index = (y-AT(U16, island, 10))*AT(U16, island, 12)+x-AT(U16, island, 8);
    /* Some objects merge their mask with the existing tile (42884). Start
     * with the same clear ground as a load, without the former sea mask. */
    AT(U16, PTR(island, 0x10), 8*index+6) &= 0xfe00;
    /* Use the loader's flags (4b77d and 4bae0). This reconstructs the
     * oriented 3x3 collision mask, speed, height and anchor bits. */
    METHOD(SurfacePlace, island, 0xf8)(island, &cmd, 0x04000000);
}

/* Each array is w*h, including the margin around changed vertices.
 * 0 preserves an object, 1 changes only the slope, 2 adds bare ground,
 * and a packed Venetian pier ID with rotation creates a new wall. */
static void build_surface(Byte *island, int x, int y, int w, int h,
                          Byte *heights, U16 *gfx, U16 *actions
#ifdef QUAY_ISLANDS
                          , Byte *soil, Byte *ground
#endif
                          ) {
    int width = AT(U16, island, 0xc);
    int wx = AT(U16, island, 8) + x, wy = AT(U16, island, 10) + y;
    SurfaceRect area = {(U16)wx, (U16)wy, (Byte)w, (Byte)h};
    Byte *cells = PTR(island, 0x10), *fertility = PTR(island, 0x28);
    Byte *catalog = PTR(island, 0x30);
    int grass = METHOD(SurfaceGround, catalog, 0x118)(catalog, 2, AT(Byte, island, 0x148), 0);

    for (int j = 0; j < h; ++j) for (int i = 0; i < w; ++i) {
        U16 action = actions[j*w+i];
#ifdef QUAY_ISLANDS
        if (action==3) continue;  /* Phase alignment only, preserve buildings and soil. */
#endif
        if (!action) continue;
        int index = (y+j)*width+x+i;
        Byte *cell = cells + 8*index;
        U16 id = AT(U16, cell, 0);
        /* A 4x4 plan has only one origin even across chunk boundaries.
         * Keep an already correct piece of the outer wall in place. */
        if (surface_pier(id) && action == (U16)(id | ((cell[2] >> 6) << 14))) continue;
        if (action == 1) fertility[index] &= 0xf0;
        else fertility[index] = 0;
        if ((id == 1479 && !(cell[2] & 0x3f)) || surface_pier(id))
            METHOD(SurfaceClear, island, 0x100)(island, wx+i, wy+j, 0);
    }

    /* Recompute 8x8 height bounds and invalidate terrain drawing through
     * the same events (201, 202) as the HEIGHT and GFXID readers. */
    METHOD(SurfaceWrite, island, 0x160)(island, &area, heights);
    METHOD(SurfaceWrite, island, 0x170)(island, &area, gfx);
    for (int j = 0; j < h; ++j) for (int i = 0; i < w; ++i) {
        U16 action = actions[j*w+i];
        int index = (y+j)*width+x+i;
#ifdef QUAY_ISLANDS
        if (ground && action == 1) {
            /* The previous grass anchor and its base height must not
             * survive on open water. Preserve the city and visibility bits,
             * then let the water pass rebuild the subcell collision mask.
             * An explicit fishing ground keeps its own anchor and rotation. */
            Byte *cell=cells+8*index;
            Byte *z=PTR(island,0x20)+(y+j)*(width+1)+x+i;
            Byte level=(Byte)((z[0]+z[1]+z[width+1]+z[width+2])/4);
            Byte original=ground[j*w+i];
            if (original!=11) {
                AT(U32,cell,0)=0;
                AT(U32,cell,4)&=0xfe000000u;
                if (original==2) {
                    SurfaceCommand cmd={2,(U16)(wx+i),(U16)(wy+j),0,0,level,0};
                    METHOD(SurfacePlace,island,0xf8)(island,&cmd,0x04000000);
                }
            }
            if (original) cell[4]=level;
            AT(U16,cell,6)&=0xfe00;
            fertility[index]=(Byte)((original==2 ? (grass&15)<<4 : fertility[index]&0xf0) | soil[j*w+i]);
            if (!original) fertility[index]=soil[j*w+i];
            continue;
        }
#endif
        if (action == 2) {
            surface_place(island, 2, wx+i, wy+j);
            fertility[index] = (Byte)((grass & 15) << 4);
        } else if (action == 1) {
            Byte *cell = cells + 8*index;
            U16 id = AT(U16, cell, 0);
            if (id == 0 || id == 2 || id == 11) {
                Byte *z = PTR(island, 0x20) + (y+j)*(width+1)+x+i;
                if (id) cell[4] = (Byte)((z[0]+z[1]+z[width+1]+z[width+2])/4);
                /* The native water pass only adds blocked subcells. First
                 * remove old water flags from these clear ground types. */
                AT(U16, cell, 6) &= 0xfe00;
            }
        }
    }

    /* Load order matters. Reapply the water barrier before placing piers
     * so stairs, corners and walkable wall tiles keep their own masks.
     * Limit each run to changed bare tiles, avoiding roads and buildings. */
    for (int j = 0; j < h; ++j) {
        for (int i = 0; i < w;) {
            int first = i;
            while (i < w && (actions[j*w+i] == 1 || actions[j*w+i] == 2)) {
                U16 id = AT(U16, cells, 8*((y+j)*width+x+i));
                if (id != 0 && id != 2 && id != 11) break;
                ++i;
            }
            if (i == first) { ++i; continue; }
            SurfaceRect row = {(U16)(wx+first), (U16)(wy+j), (Byte)(i-first), 1};
            METHOD(SurfaceWater, island, 0x330)(island, &row);
        }
    }
    for (int j = 0; j < h; ++j) for (int i = 0; i < w; ++i) {
        U16 action = actions[j*w+i];
        if (!surface_pier(action & 0x3fff)) continue;
        Byte *cell = cells + 8*((y+j)*width+x+i);
        if (AT(U16, cell, 0) != (action & 0x3fff) || (cell[2] >> 6) != (action >> 14))
            surface_place(island, action, wx+i, wy+j);
    }
}
