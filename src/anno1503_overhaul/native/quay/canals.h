/* Phase 13/14. Only bounded island cells can change. Preview and commit
 * share the geometry, ownership and price checks on the city thread. */
#define DRAW 1492
#define CANAL 1493
#define L_CLOCKWISE 1494
#define L_ALTERNATE 1495
#define AUTO_RAISED 1496
#define AUTO_LOW 1497
#define REMOVE_BRIDGE 1498
#define RESTYLE 1499
#define BERTH 1500
#define QF18 0x38314651
#define QBRG 0x47524251
#define QWAL 0x4c415751
#define QF14 0x34314651
#define QDRW 0x57524451
#define QCAN 0x4e414351

/* QBLK carries the first click and optional obstruction, not the checked
 * footprint. Keep rejected crossings as wide as the successful preview. */
static void draw_rect(Feedback *hover, int x, int y) {
    trim_rect(hover,x,y);
    if (!hover) return;
    int *p=(int *)(hover+1), w=1+hover->angle;
    if (hover->id==AUTO_LOW || hover->id==AUTO_RAISED) {
        if (w==1 || (hover->id==AUTO_RAISED && w==4)) return; /* covered */
        int across=x!=hover->x, down=y!=hover->y;
        if (!across && !down && hover->id==AUTO_LOW && hover->blocked_x!=0xffff) {
            /* In a one-tile gap, only a blocker in another lane identifies
             * the axis. Leave an ambiguous selection at cursor size. */
            across=hover->blocked_x==x && hover->blocked_y>y && hover->blocked_y<y+w;
            down=hover->blocked_y==y && hover->blocked_x>x && hover->blocked_x<x+w;
        }
        if (across==down) return; /* no axis or diagonal */
        p[across ? 3 : 2]+=w-1;
        hover->tiles=(U16)((p[2]-p[0])*(p[3]-p[1]));
        return;
    }
    /* Only the district Frame has space for a second, disjoint L arm. */
    if (hover->id!=L_CLOCKWISE && hover->id!=L_ALTERNATE) return;
    if (p[2]-p[0]<=w || p[3]-p[1]<=w) return;
    int left=(hover->id==L_ALTERNATE ? x : hover->x)==p[0];
    int top=(hover->id==L_ALTERNATE ? hover->y : y)==p[1];
    p[4]=left ? p[0] : p[2]-w;
    p[6]=p[4]+w;
    p[5]=p[1]+(top?w:0);
    p[7]=p[3]-(top?0:w);
    if (top) p[3]=p[1]+w;
    else p[1]=p[3]-w;
}

static int arm(int u, int v, int l, int t, int right, int bottom, int col, int row, int width) {
    return u>=l && u<=right && v>=t && v<=bottom &&
        (!width || (u>col-width && u<col+width) || (v>row-width && v<row+width));
}

static int slope_paint(U16 p) {
    return p==0x1774 || p==0x1794 || p==0x17b4;
}

static int paved_bank(Byte *island, Request *r, int u, int v);

/* A dock can be narrower than its opening. Seal only a vacant straight
 * face over the untouched sloping apron of an existing owned bank. */
static int vacant_face(Byte *island, Request *r, int u, int v, U16 word, U16 paint) {
    int a=word>>14, k=u+v*r->w;
    Byte *tile=PTR(island,0x10)+8*k;
    int dx=(a==3)-(a==1), dy=(a==2)-(a==0);
    U16 old=AT(U16,tile,0);
    return wall(word&16383) && (word&16383)!=3981 && slope_paint(paint) &&
           (!old || old==2 || old==11) && !tile[2] && !tile[3] &&
           paved_bank(island,r,u+dx,v+dy);
}

static U32 charge_job(Byte *city, int count, int rate, int preview) {
    /* rate in half-units. Round each complete material order once. */
    Byte *owner=PTR(city,0x28);
    int coins=100*rate*count;
    if (AT(int,owner,0x98)<coins) return 22;
    U32 amount[3];
    for (int i=1;i<=3;i++) {
        amount[i-1]=((rate*count*i+1)/2)*256;
        if (AT(U32,city,0x478+12*(40+i))<amount[i-1]) return 22+i;
    }
    if (!preview) {
        AT(int,owner,0x98)-=coins;
        for (int i=1;i<=3;i++) {
            AT(U32,city,0x71c+8*(i-1))+=amount[i-1];
            AT(U16,city,0x480+12*(40+i))+=(U16)amount[i-1];
            AT(U32,city,0x478+12*(40+i))-=amount[i-1];
        }
    }
    return 0;
}

static U32 reshape(Byte *welt, Byte *city, Byte *island, Request *r,
                   Byte *job, U32 size, int preview, Feedback *hover) {
    int x=job[0], y=job[1], w=job[2], h=job[3], n=w*h;
    int a=job[4], b=job[5], c=job[6], d=job[7], count=AT(U16,job,8);
    int tool=r->reserved[0], draw=tool!=CANAL;
    int bend=tool==L_CLOCKWISE || tool==L_ALTERNATE;
    int col=tool==L_ALTERNATE?a:c, row=tool==L_ALTERNATE?d:b;
    int thick=bend ? r->angle+1 : 0;
    int l=a<c?a:c, t=b<d?b:d, right=a>c?a:c, bottom=b>d?b:d;
    if (w<2 || h<2 || w>64 || h>64 || x+w>r->w || y+h>r->h || size!=12+7*(U32)n ||
        l<x || t<y || right>=x+w-1 || bottom>=y+h-1 || c!=r->x || d!=r->y ||
        l<3 || t<3 || right+5>r->w || bottom+5>r->h ||
        count<1 || count>256 || job[10]>1 || job[11]>=count ||
        (job[11] && (!draw || (a==c && b==d))) ||
        (bend && (right-l<thick || bottom-t<thick))) return 11;
    int ox=AT(U16,island,8), oy=AT(U16,island,10);
    draw_rect(hover,ox+a,oy+b);
    if (hover) hover->tiles=(U16)count;
    U16 *actions=(U16 *)(job+12), *gfx=actions+n;
    Byte *levels=(Byte *)(gfx+n), *soil=levels+n, *ground=soil+n;
    int paid=0, snapped=0, lowered=0, decks=0, open=0;
    for (int j=0;j<h;j++) for (int i=0;i<w;i++) {
        int u=x+i, v=y+j, k=u+v*r->w, p=i+j*w, stride=r->w+1;
        int selected=arm(u,v,l,t,right,bottom,col,row,thick);
        int range=job[11]?5:4;
        int nearby=u>=l-range && u<=right+range && v>=t-range && v<=bottom+range;
        Byte *tile=PTR(island,0x10)+8*k, *z=PTR(island,0x20)+u+v*stride;
        U16 old=AT(U16,tile,0), paint=AT(U16,PTR(island,0x18),2*k);
        U16 action=actions[p], id=action&16383;
        if (hover) {
            hover->blocked_x=(U16)(u+ox);
            hover->blocked_y=(U16)(v+oy);
        }
        if ((selected || action) && ((AT(U32,tile,4)>>25)&15)!=r->slot) return 13;
        if (action==2 && !selected && job[11] && wall(old) && u>0 && v>0 &&
            u+1<r->w && v+1<r->h) {
            /* Only paid, intervening piers backed by existing paving. */
            for (int side=0;side<4;side++) {
                int dx=(side==0)-(side==1), dy=(side==2)-(side==3);
                if (arm(u+dx,v+dy,l,t,right,bottom,col,row,thick) &&
                    paving(AT(U16,PTR(island,0x18),2*(k-dx-dy*r->w)))) {
                    snapped++;
                    selected=1;
                    break;
                }
            }
        }
        if (selected) {
            if (draw && flat(z,stride)) {
                if ((action && action!=3) || (!paving(paint) && !dry_ground(tile)) ||
                    !flat(levels+p,w)) return 13;
            } else if (draw) {
                if (action!=2) return 19;
                paid++;
            } else {
                if (paving(paint)) {
                    if (!flat(z,stride) || !action || (old && old!=2)) return 13;
                    decks++;
                } else {
                    if (z[0]>32 || z[1]>32 || z[stride]>32 || z[stride+1]>32 ||
                        (old && old!=2 && !(old==11 && !tile[2] && !tile[3])) || action>1) return 13;
                    open++;
                }
                paid++;
            }
        }
        if (!action) {
            if (levels[p]!=*z || gfx[p]!=paint) return 12;
            continue;
        }
        if (i+1>=w || j+1>=h || (!wall(id) && action!=id)) return 12;
        int same=1, hi=0, lo=255;
        for (int dy=0;dy<=1;dy++) for (int dx=0;dx<=1;dx++) {
            int before=z[dy*stride+dx], after=levels[p+dy*w+dx];
            if (after!=before) same=0;
            if (after>hi) hi=after;
            if (after<lo) lo=after;
            if ((draw && after<before) || (!draw && after>before)) return 14;
        }
        if (action==3) {
            if (!draw || !same || !((paving(paint) && paving(gfx[p])) ||
                (slope_paint(paint) && slope_paint(gfx[p])))) return 16;
            continue;
        }
        int repair=draw && same && vacant_face(island,r,u,v,action,paint);
        if (!nearby && !repair && !(same && wall(old) && wall(id))) return 16;
        if (hi>48 || hi-lo>16 || soil[p]>15 || (tile[2]&63) ||
            (old && old!=2 && old!=11 && !wall(old))) return 13;
        if (*z!=levels[p]) {
            if (!i || !j || !actions[p-1] || !actions[p-w] || !actions[p-w-1]) return 14;
            if (levels[p]<*z) lowered++;
        }
        if (action==2) {
            if (!draw || !selected || hi!=48 || lo!=48 || !paving(gfx[p])) return 19;
        } else if (wall(id)) {
            if (hi!=48 || lo<32 || lo==48 || gfx[p]>>8!=23 || soil[p] || ground[p] ||
                (!draw && !selected && !wall(old))) return 15;
            /* Leave a busy berth open. A joined bank can still need its
             * slope texture aligned, without changing collision or soil. */
            if (repair && !ships_clear(welt,island,u+ox,v+oy,1,1)) {
                if (!slope_paint(gfx[p])) return 16;
                actions[p]=gfx[p]==paint ? 0 : 3;
            }
        } else if (action==1) {
            if (lo==48 || (draw && wall(old)) || (!selected && flat(z,stride)) ||
                (!draw && (ground[p]!=0 && ground[p]!=2 && ground[p]!=11))) return 15;
        } else return 15;
        if (old==11 && (tile[3]&128) && (action!=1 || (!draw && ground[p]!=11))) return 13;
        if (!draw && ground[p]==11 && (old!=11 || !(tile[3]&128))) return 15;
    }
    if (hover) hover->blocked_x=hover->blocked_y=0xffff;
    if (paid!=count || snapped!=job[11] || (decks && open) || (!draw && !lowered)) return 20;
    if (!ships_clear(welt,island,l+ox,t+oy,right-l+1,bottom-t+1)) return 21;
    if (!walkers_clear(welt,island,x+ox,y+oy,w,h,actions)) return 26;
    U32 status=charge_job(city,count,draw ? 2+job[10] : 4,preview);
    if (status || preview) return status;
    build_surface(island,x,y,w,h,levels,gfx,actions,draw ? 0 : soil,draw ? 0 : ground);
    return 0;
}
