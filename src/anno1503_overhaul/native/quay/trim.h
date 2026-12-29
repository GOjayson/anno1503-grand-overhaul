/* Demolition is a separate, zero-payment city action. The click is the
 * second corner. Both corners, land ownership, occupants and every proposed
 * terrain change are checked together on the simulation thread. */
#define TRIM 1491
#define QF12 0x32314651
#define QTRM 0x4d525451
#define QSEL 0x4c455351
#define QBLK 0x4b4c4251

static void trim_rect(Feedback *hover, int x, int y) {
    if (!hover) return;
    int *rect=(int *)(hover+1);
    rect[0]=x<hover->x ? x : hover->x;
    rect[1]=y<hover->y ? y : hover->y;
    rect[2]=1+(x>hover->x ? x : hover->x);
    rect[3]=1+(y>hover->y ? y : hover->y);
}

/* ships_clear already checked resident array bounds and water actors.
 * Same ground actor interfaces as start_visibility_actor_layouts.h. */
static int walkers_clear(Byte *welt, Byte *island, int x, int y, int w, int h, U16 *actions) {
    Byte *world=PTR(island,0x38), *tab=PTR(world,0x208);
    for (Byte *slot=PTR(tab,0x18); slot!=PTR(tab,0x20); slot+=32) {
        Byte *actor=PTR(slot,0x18);
        if (!actor) continue;
        Size vt=(Size)PTR(actor,0)-(Size)welt;
        if (vt!=0xeb040 && vt!=0xeb5f0 && vt!=0xeb9b0 && vt!=0xed820 &&
            vt!=0xeeff8 && vt!=0xef3a8 && vt!=0xef750 && vt!=0xefb00 && vt!=0xefeb8 &&
            vt!=0xf1ab0 && vt!=0xfd470 && vt!=0xfd7b0) continue;
        if (PTR(actor,0x28)!=world || (AT(U32,actor,0x40)&0x7f800000)==0x7f800000 ||
            (AT(U32,actor,0x48)&0x7f800000)==0x7f800000) return 0;
        float u=AT(float,actor,0x40)-x, v=AT(float,actor,0x48)-y;
        if (u>=0 && v>=0 && u<w && v<h) {
            U16 action=actions[(int)v*w+(int)u];
            if (action && action!=3) return 0;
        }
    }
    return 1;
}

static int paving(U16 paint) {
    return (paint>>8)==20 && (paint&3)==1 && ((paint>>2)&7)<3 && ((paint>>5)&7)<3;
}

static U32 cut(Byte *welt, Byte *island, Request *r, Byte *job, U32 size, int preview, Feedback *hover) {
    int x=job[0], y=job[1], w=job[2], h=job[3], n=w*h;
    int a=job[4], b=job[5], c=job[6], d=job[7];
    if (w<2 || h<2 || w>64 || h>64 || x+w>r->w || y+h>r->h || size!=8+7*(U32)n ||
        a<x || b<y || a>=x+w-1 || b>=y+h-1 || c<x || d<y || c>=x+w-1 || d>=y+h-1 ||
        c!=r->x || d!=r->y) return 11;
    int ox=AT(U16,island,8), oy=AT(U16,island,10);
    trim_rect(hover,ox+a,oy+b);
    int left=a<c?a:c, top=b<d?b:d, right=a>c?a:c, bottom=b>d?b:d;
    U16 *actions=(U16 *)(job+8), *gfx=actions+n;
    Byte *levels=(Byte *)(gfx+n), *soil=levels+n, *ground=soil+n;
    int removed=0;
    for (int j=0; j<h; ++j) for (int i=0; i<w; ++i) {
        int u=x+i, v=y+j, k=u+v*r->w, t=i+j*w;
        Byte *tile=PTR(island,0x10)+8*k;
        U16 old=AT(U16,tile,0), id=actions[t]&16383;
        Byte *z=PTR(island,0x20)+u+v*(r->w+1);
        U16 paint=AT(U16,PTR(island,0x18),2*k);
        int selected=u>=left && u<=right && v>=top && v<=bottom;
        if (selected) {
            if (!id || !paving(paint) || !flat(z,r->w+1) || (old && old!=2)) return 13;
            ++removed;
        }
        if (!id) {
            if (actions[t] || levels[t]!=*z || gfx[t]!=paint) return 12;
            continue;
        }
        if (i+1>=w || j+1>=h || ((AT(U32,tile,4)>>25)&15)!=r->slot ||
            (tile[2]&63) || (old && old!=2 && old!=11 && !wall(old)) ||
            (!selected && flat(z,r->w+1))) return 13;
        if (levels[t]>*z || *z>48 || flat(levels+t,w) || soil[t]>15) return 14;
        /* Every incident tile must be reviewed before lowering a shared
         * vertex, including the three neighbours above and to its left. */
        if (levels[t]!=*z && (!i || !j || !actions[t-1] || !actions[t-w] || !actions[t-w-1]))
            return 14;
        if (wall(id)) {
            if ((!selected && !wall(old)) || (gfx[t]>>8)!=23 || soil[t] || ground[t]) return 15;
            int edge=0;
            for (int dy=0;dy<=1;++dy) for (int dx=0;dx<=1;++dx) {
                int level=levels[t+dy*w+dx];
                if (level<32 || level>48) return 14;
                if (level==48) edge=1;
            }
            if (!edge) return 14;
        } else {
            if (actions[t]!=1 || (ground[t]!=0 && ground[t]!=2 && ground[t]!=11) ||
                ((ground[t]==11)!=(old==11 && (tile[3]&128)!=0))) return 15;
            if (u<left-4 || u>right+4 || v<top-4 || v>bottom+4) return 16;
        }
    }
    if (!removed) return 20;
    if (hover) hover->tiles=(U16)removed;
    if (!ships_clear(welt,island,left+ox,top+oy,right-left+1,bottom-top+1)) return 21;
    if (!walkers_clear(welt,island,x+ox,y+oy,w,h,actions)) return 26;
    if (preview) return 0;
    build_surface(island,x,y,w,h,levels,gfx,actions,soil,ground);
    return 0;
}
