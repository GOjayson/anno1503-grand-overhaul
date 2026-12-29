/* QBRG contains only the two clicks, bounds and ordered bridge pieces.
 * The city thread derives the cost, checks the complete crossing again
 * and uses the same loader commands as walkable Venetian quay walls. */
#define ARCH_BASE 1420

static int arch_piece(int id) {
    return id>=ARCH_BASE && id<ARCH_BASE+8;
}

static int bridge_landing(Byte *island, Request *r, int x, int y, int dx, int dy) {
    int entrance=1;
    for (int i=0; i<2; ++i) {
        x+=dx; y+=dy;
        int k=y*r->w+x, stride=r->w+1;
        Byte *tile=PTR(island,0x10)+8*k, *z=PTR(island,0x20)+k+y;
        U16 id=AT(U16,tile,0);
        if (((AT(U32,tile,4)>>25)&15)!=r->slot || (tile[2]&63)) return 0;
        if (flat(z,stride)) return dry_ground(tile) ? entrance : 0;
        if (i || !wall(id) || id==3981 || tile[4]!=48 || (tile[3]&63) ||
            (tile[2]>>6)!=(dx ? (dx<0 ? 1 : 3) : (dy<0 ? 0 : 2))) return 0;
        if (id==3988) entrance=2; /* Walkable along the bollard, not through it. */
        for (int j=0; j<4; ++j) {
            int height=z[(j/2)*stride+(j&1)];
            if (height<32 || height>48) return 0;
        }
    }
    return 0;
}

/* A whole bridge or an opened quay wall leaves implicit water.
 * Preserve settlement ownership and visibility, remove the object
 * anchor, speed and collision bits, then run the ordinary water pass. */
static void clear_span(Byte *island, int x, int y) {
    Byte *tile=PTR(island,0x10)+8*(y*AT(U16,island,12)+x);
    U32 flags=AT(U32,tile,4)&0xfe000000u;
    METHOD(SurfaceClear,island,0x100)(island,x+AT(U16,island,8),y+AT(U16,island,10),0);
    AT(U32,tile,0)=0;
    AT(U32,tile,4)=flags;
}

static void span_water(Byte *island, int wx, int wy, int w, int h) {
    SurfaceRect water={(U16)wx,(U16)wy,(Byte)w,(Byte)h};
    METHOD(SurfaceWater,island,0x330)(island,&water);
}

static U32 bridge_price(Byte *city, int count, int high_lanes, int preview) {
    int spans=high_lanes ? count-2*high_lanes : 0, ends=count-spans;
    int coins=400*spans+250*ends;
    Byte *owner=PTR(city,0x28);
    if (AT(int,owner,0x98)<coins) return 22;
    for (int i=1;i<=3;++i) {
        U32 amount=256*(2*i*spans+(i==3 ? 4 : i)*ends);
        if (AT(U32,city,0x478+12*(40+i))<amount) return 22+i;
    }
    if (!preview) {
        AT(int,owner,0x98)-=coins;
        for (int i=1;i<=3;++i) {
            U32 amount=256*(2*i*spans+(i==3 ? 4 : i)*ends);
            AT(U32,city,0x71c+8*(i-1))+=amount;
            AT(U16,city,0x480+12*(40+i))+=(U16)amount;
            AT(U32,city,0x478+12*(40+i))-=amount;
        }
    }
    return 0;
}

static U32 crossing(Byte *welt, Byte *city, Byte *island, Request *r,
                    Byte *job, U32 size, int preview, Feedback *hover) {
    U32 tool=r->reserved[0];
    if (size<14 || (tool!=AUTO_RAISED && tool!=AUTO_LOW && tool!=REMOVE_BRIDGE)) return 11;
    int x=job[0], y=job[1], w=job[2], h=job[3], n=w*h;
    int a=job[4], b=job[5], c=job[6], d=job[7], remove=tool==REMOVE_BRIDGE;
    if (!w || !h || n>=64 || AT(U16,job,8)!=n ||
        size!=12+2*(U32)n || x<3 || y<3 || x+w+4>r->w || y+h+4>r->h ||
        c!=r->x || d!=r->y) return 11;
    U16 *words=(U16 *)(job+12);
    int start=words[0]&16383;
    int high=tool==AUTO_RAISED || (remove && (start==1490 || arch_piece(start)));
    int covered=high && (remove ? start==ARCH_BASE+7 : r->angle==3);
    int axis=(words[0]>>14)&1, dx=1-axis, dy=axis;
    int length=axis?h:w, lanes=axis?w:h;
    /* Covered arches remain a single lane. Never infer the charged
     * number of ramps from a requested rotation or an unverified hint. */
    if (lanes>4 || job[11]!=lanes-1 || (high && (length<2 || lanes>(covered?1:3))) ||
        (!remove && (high || lanes>1) && r->angle!=(covered?3:lanes-1))) return 11;
    if (remove && a==c && b==d) {
        if (a<x || a>=x+w || b<y || b>=y+h) return 11;
    } else {
        int lane=axis?a-x:b-y;
        if (lane<0 || lane>=lanes || (!remove && lane) ||
            (a<c?a:c)!=x+lane*dy || (a>c?a:c)!=x+lane*dy+(length-1)*dx ||
            (b<d?b:d)!=y+lane*dx || (b>d?b:d)!=y+lane*dx+(length-1)*dy) return 11;
    }
    int ox=AT(U16,island,8), oy=AT(U16,island,10), stride=r->w+1;
    int clear=high && !remove && length>=10;
    if (hover) {
        int *rect=(int *)(hover+1);
        rect[0]=ox+x; rect[1]=oy+y; rect[2]=ox+x+w; rect[3]=oy+y+h;
        hover->tiles=(U16)n;
    }
    /* Native demolition can leave a strict subset of the original lanes.
     * The surviving approach ramps must be in increasing side order. Match
     * every cell and its live rotation below, including the opposite ramps.
     * This never permits a gap, a second bridge or a shortened crossing. */
    int saved_arch=remove && !covered && arch_piece(start);
    int sides[3], previous=-1, pass=0;
    for (int j=0; j<lanes; ++j) {
        if (saved_arch) {
            int side=(words[j*(axis?1:w)]&16383)-ARCH_BASE;
            if (!axis) side=2-side;
            if (side<=previous || side>2 || length*(side==1?3:2)>=64) return 13;
            previous=sides[j]=side;
        }
        int u=x+j*dy, v=y+j*dx;
        int first=bridge_landing(island,r,u,v,-dx,-dy);
        int last=bridge_landing(island,r,u+(length-1)*dx,v+(length-1)*dy,dx,dy);
        if (!first || !last) return 13;
        pass|=first==1 && last==1;
    }
    if (!remove && (lanes>1 || covered) && !pass) return 13;
    /* A saved rail design has a footbridge in the first outer lane,
     * just inside the entrance (or at the entrance for lengths 1/2).
     * Pick a single design for the entire removal. Never build old rails. */
    int rails=remove && !high && lanes>1 && (words[length>=3 ? (axis?w:1) : 0]&16383)==1485;
    int inset=length>=10 ? (length-1)/3 : length>=7 && (length&1) ? length/2 : -1;
    for (int i=0; i<n; ++i) {
        int u=x+i%w, v=y+i/w, k=v*r->w+u;
        Byte *tile=PTR(island,0x10)+8*k, *z=PTR(island,0x20)+k+v;
        U16 old=AT(U16,tile,0);
        int pos=axis?v-y:u-x, lane=axis?u-x:v-y;
        int ramp=pos==0 || pos==length-1;
        int angle=high && ramp ? (pos ? 3*axis : 2-axis) : axis;
        int id=high ? (ramp ? 1490 : 1486) : 1485;
        if (covered) id=ARCH_BASE+(ramp?7:6);
        else if (saved_arch || (high && lanes>1)) {
            /* Opposed ramps need opposite artwork at the same edge. */
            int side=saved_arch ? sides[lane] : !lane ? 0 : lane==lanes-1 ? 2 : 1;
            id=ARCH_BASE+(ramp?0:3)+(angle>=2 ? 2-side : side);
        } else if (lanes>1) {
            /* The two post rotations must face opposite canal edges. */
            int outer=!lane || lane==lanes-1;
            int posts=rails ? ramp && length>=3 : ramp || pos==inset || length-1-pos==inset;
            if (outer && posts) {
                id=1484;
                angle=axis+(lane ? 0 : 2);
            } else if (outer && rails) angle=axis+(lane ? 2 : 0);
            else {
                id=1477;
                angle=axis+2;
            }
        }
        if (hover) {
            hover->blocked_x=(U16)(ox+u);
            hover->blocked_y=(U16)(oy+v);
        }
        if (words[i]!=(id | (angle<<14)) || ((AT(U32,tile,4)>>25)&15)!=r->slot) return 13;
        if (remove) {
            if (old!=id || tile[2]!=(angle<<6) || (tile[3]&63) || tile[4]!=48) return 13;
        } else if ((old && old!=2 && old!=11) || tile[2] || tile[3]) return 13;
        /* Only the outside edges can border an unrelated crossing. */
        for (int s=-1; s<=1; s+=2) {
            if (lane+s>=0 && lane+s<lanes) continue;
            U16 neighbour=AT(U16,tile,8*s*(dy+dx*r->w));
            if (neighbour==1485 || neighbour==1486 || neighbour==1490 || arch_piece(neighbour) ||
                (!high && (neighbour==1477 || neighbour==1484))) return 13;
        }
        int lo=255, hi=0, shallow=0;
        for (int j=0; j<4; ++j) {
            int height=z[(j/2)*stride+(j&1)];
            if (height<lo) lo=height;
            if (height>hi) hi=height;
            if (height>=16 && height<48) shallow=1;
        }
        if (hi>48 || lo>=48 || hi-lo>16 || (ramp && !shallow)) return 14;
        int mid=pos-length/2;
        if ((mid>=-4 && mid<4 && hi>32) || (mid>=-2 && mid<2 && hi>8)) clear=0;
    }
    if (job[10]!=clear) return 14;
    if (hover) hover->blocked_x=hover->blocked_y=0xffff;
    if (!ships_clear(welt,island,x+ox,y+oy,w,h)) return 21;
    if (!walkers_clear(welt,island,x+ox,y+oy,w,h,words)) return 26;
    if (!remove) {
        U32 result=bridge_price(city,n,high ? lanes : 0,preview);
        if (result) return result;
    }
    if (preview) return 0;
    for (int i=0; i<n; ++i) {
        int u=x+i%w, v=y+i/w;
        if (remove) clear_span(island,u,v);
        else surface_place(island,words[i],ox+u,oy+v);
    }
    if (remove) span_water(island,ox+x,oy+y,w,h);
    return 0;
}
