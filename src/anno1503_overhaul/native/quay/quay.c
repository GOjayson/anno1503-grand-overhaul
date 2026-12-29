/* Single-player History Edition, on the ordinary city construction thread.
 * No live object pointer crosses the connection, and every destination is
 * derived here from a bounded rectangle, never from an address in a reply. */
typedef unsigned char Byte;
typedef unsigned short U16;
typedef unsigned int U32;
typedef unsigned long long Size;
#define AT(type,obj,off) (*(type *)((Byte *)(obj)+(off)))
#define PTR(obj,off) AT(Byte *,obj,off)
#define METHOD(type,obj,off) AT(type,PTR(obj,0),off)

#include "guard.h"
#include "surface.h"

typedef Byte *(*Module)(const U16 *);
typedef U32 (*Pid)(void);
typedef void *(*Open)(const char *,U32,U32,void *,U32,U32,void *);
typedef int (*IO)(void *,void *,U32,U32 *,void *);
typedef int (*Close)(void *);
typedef void *(*Alloc)(Size);
typedef void (*Free)(void *);

typedef struct {
    U32 magic, size;
    U16 w,h,x,y,slot,angle,guard,flags;
    U32 reserved[2];
} Request;

/* Only the matching Frame build exposes this private preview record.
 * World coordinates are for drawing only, never for a construction job. */
typedef struct {
    U16 id, x, y, angle, state, tiles, blocked_x, blocked_y;
} Feedback;
_Static_assert(sizeof(Feedback)==16, "Unexpected Frame preview layout");

/* Preserve the original wire format for 1479, including older launchers.
 * All other sizes use the first extension word and never queue. */
static void footprint(Request *r, int *width, int *height) {
    U32 id=r->reserved[0];
    int w=id==1487 ? 1 : (id==1480 || id==1488) ? 2 : id==1489 ? 8 : 4;
    int h=(id==1487 || id==1480) ? 2 : (id==1481 || id==1489) ? 8 : 4;
#ifdef QUAY_ISLANDS
    if (id>=1491 && id<=1500) w=h=1;
#endif
    *width=(r->angle&1) ? h : w;
    *height=(r->angle&1) ? w : h;
}

static void *connect(Byte *welt, Byte *profile) {
    char name[80];
    const char prefix[] = "\\\\.\\pipe\\GO_QuayNow_";
    int off = sizeof(prefix)-1;
    U32 pid = AT(Pid,welt,0xea0f8)();
    for (int i=0; i<off; ++i) name[i]=prefix[i];
    for (int i=7; i>=0; --i) {
        name[off+i]="0123456789ABCDEF"[pid&15];
        pid >>= 4;
    }
    off+=8;
    name[off++]='_';
    for (int i=0; i<=31; ++i) {
        if (!(name[off+i]=profile[i])) break;
        if (i==31) return 0;
    }
    /* OPEN_EXISTING, SECURITY_SQOS_PRESENT | SECURITY_ANONYMOUS. */
    void *p=AT(Open,welt,0xea060)(name,0xc0000000,0,0,3,0x100000,0);
    return p==(void *)-1 ? 0 : p;
}

static int transfer(IO io,void *pipe,void *bytes,U32 remaining) {
    Byte *data=bytes;
    while (remaining) {
        U32 done=0;
        if (!io(pipe,data,remaining,&done,0) || !done || done>remaining) return 0;
        data+=done;
        remaining-=done;
    }
    return 1;
}

static int wall(unsigned id) {
    return id==3974 || id==3975 || id==3977 || id==3981 ||
           id==3982 || id==3983 || id==3988;
}

#ifdef QUAY_ISLANDS
/* The island snapshot is authoritative for unchanged tiles too. Permit
 * only the reviewed 1x1 streets, empty land and implicit terrain here.
 * Dry tiles keep their original four corners and object record. */
static int dry_ground(Byte *tile) {
    unsigned id=AT(U16,tile,0);
    return id==0 || id==2 || (id==11 && !tile[2] && !tile[3]) ||
           (!(tile[2]&63) && tile[4]==48 &&
            (id==1482 || id-2500<=3 || id-2505<=3 || id-2520<=8));
}

static int flat(Byte *p,int stride) {
    return p[0]==48 && p[1]==48 && p[stride]==48 && p[stride+1]==48;
}

#include "trim.h"
#include "canals.h"
#include "crossing.h"
#include "walls.h"

/* Only an incomplete historical row may leave a free marker. Verify
 * the complete 4x4 is still unoccupied water before invoking stock. */
static int can_wait(Byte *island, Request *r) {
    if (r->reserved[0]) return 0;
    for (int j=0; j<4; ++j) for (int i=0; i<4; ++i) {
        int k=(r->y+j)*r->w+r->x+i;
        Byte *tile=PTR(island,0x10)+8*k;
        U16 id=AT(U16,tile,0);
        Byte *z=PTR(island,0x20)+k+r->y+j;
        if (((AT(U32,tile,4)>>25)&15)!=r->slot ||
            (id!=0 && id!=2 && !(id==11 && !tile[2] && !tile[3])) ||
            flat(z,r->w+1) || z[0]>48 || z[1]>48 || z[r->w+1]>48 || z[r->w+2]>48)
            return 0;
    }
    return 1;
}
#endif

/* This code cannot request a debit for a plan on an unrelated island.
 * Only the human's own 1479 anchors plus this verified click can count. */
static U32 complete(Byte *welt, Byte *city, Byte *island, Request *r, Byte *job,
                    U32 size, int preview, Feedback *hover) {
    int x=job[0], y=job[1], w=job[2], h=job[3], count=job[4], n=w*h;
    int sx,sy;
    footprint(r,&sx,&sy);
    /* A one-tile strip needs only deck, wall and the far vertex. */
    int minimum=r->reserved[0]==1487 ? 3 : 5;
    if (w<minimum || w>64 || h<minimum || h>64 || x+w>r->w || y+h>r->h ||
        !count || count>64 || size!=8+5*(U32)n ||
#ifdef QUAY_ISLANDS
        job[7] || job[5]>1 || job[6]>=sx*sy || (job[5] && job[6]) ||
        ((job[5] || job[6]) && count!=1) ||
        (job[6] && (x+w<=r->x+sx || y+h<=r->y+sy)) ||
#else
        job[5] || job[6] || job[7] ||
#endif
        (r->reserved[0] && count!=1) ||
        x>r->x || y>r->y || x+w<r->x+sx || y+h<r->y+sy) return 11;
    if (hover) hover->tiles=(U16)(sx*sy*count);
    U16 *actions=(U16 *)(job+8), *gfx=actions+n;
    Byte *levels=(Byte *)(gfx+n);
    int left=x+w, top=y+h, right=x, bottom=y, replaced=0;
    int anchors=1, deck=0, walls=0, clicked=0;
#ifdef QUAY_ISLANDS
    int kept=0;
#endif
    for (int j=0; j<h; ++j) for (int i=0; i<w; ++i) {
        int u=x+i, v=y+j, k=u+v*r->w, row=i+j*w;
        Byte *tile=PTR(island,0x10)+8*k;
        U16 old=AT(U16,tile,0), id=actions[row]&16383;
        Byte z=PTR(island,0x20)[u+v*(r->w+1)];
        U16 paint=AT(U16,PTR(island,0x18),2*k);
#ifdef QUAY_ISLANDS
        if (count==1 && u>=r->x && u<r->x+sx && v>=r->y && v<r->y+sy) {
            Byte *p=PTR(island,0x20)+u+v*(r->w+1);
            if (flat(p,r->w+1)) {
                if (!job[6] || id || !dry_ground(tile) || ((AT(U32,tile,4)>>25)&15)!=r->slot ||
                    !flat(levels+row,w)) return 13;
                ++kept;
            } else if (job[6] && id!=2) return 19;
        }
#endif
        if (!id) {
            if (actions[row] || levels[row]!=z || gfx[row]!=paint) return 12;
            continue;
        }
        /* Water populated by the terrain pass has no anchor or offsets.
         * Explicit scenery of type 11 cannot be replaced by a deck. */
        int water=old==11 && !tile[2] && !tile[3];
        if (((AT(U32,tile,4)>>25)&15)!=r->slot ||
            (old!=0 && old!=2 && !water && old!=1479 && !wall(old) &&
             !(id==1 && (old==11 || old==1477)))) {
            if (hover) {
                hover->blocked_x=(U16)(u+AT(U16,island,8));
                hover->blocked_y=(U16)(v+AT(U16,island,10));
            }
            return 13;
        }
        if (levels[row]<z || levels[row]>48 ||
            (levels[row]!=z && levels[row]!=8 && levels[row]!=16 &&
             levels[row]!=32 && levels[row]!=48)) return 14;
        if (id!=1 && id!=2 && !wall(id)) return 15;
        if (gfx[row]!=paint && (gfx[row]>>8)!=(id==2 ? 20 : 23)) return 16;
        if (id==1 && (wall(old) || old==1479)) return 17;
        if (old==1479 && r->reserved[0]) return 18;
        if (old==1479 && !(tile[2]&63)) {
            if (i+4>w || j+4>h) return 18;
            ++anchors;
        }
        if (id==2) {
            if (i+1>=w || j+1>=h || levels[row]!=48 || levels[row+w]!=48 ||
                levels[row+1]!=48 || levels[row+w+1]!=48 || (gfx[row]>>8)!=20) return 19;
            if (wall(old)) ++replaced;
            if (u<left) left=u;
            if (u>=right) right=u+1;
            if (v<top) top=v;
            if (v>=bottom) bottom=v+1;
            if (u>=r->x && u<r->x+sx && v>=r->y && v<r->y+sy) ++clicked;
            ++deck;
        } else if (wall(id)) {
#ifdef QUAY_ISLANDS
            /* Only an old opening backed by existing paving can wait.
             * Keep all four original vertices and the original paint. */
            if (vacant_face(island,r,u,v,actions[row],paint) &&
                !ships_clear(welt,island,u+AT(U16,island,8),v+AT(U16,island,10),1,1)) {
                if (i+1>=w || j+1>=h || gfx[row]!=paint) return 21;
                Byte *before=PTR(island,0x20)+k+v;
                int lo=48, hi=0;
                for (int d=0; d<4; ++d) {
                    int z0=before[(d/2)*(r->w+1)+(d&1)];
                    if (z0!=levels[row+(d/2)*w+(d&1)] || z0<32 || z0>48) return 21;
                    if (z0<lo) lo=z0;
                    if (z0>hi) hi=z0;
                }
                if (lo==48 || hi!=48) return 21;
                actions[row]=0;
                continue;
            }
#endif
            ++walls;
        }
    }
    /* A new strip can move inwards by one tile to replace a wall. */
#ifdef QUAY_ISLANDS
    if (anchors!=count || kept!=job[6] || deck+kept!=sx*sy*count || !walls ||
        (kept ? clicked!=deck : clicked<sx*sy-(sx>sy ? sx : sy))) return 20;
#else
    if (anchors!=count || deck!=sx*sy*count ||
        clicked<sx*sy-(sx>sy ? sx : sy) || !walls) return 20;
#endif
    /* A shifted 1x2 can lie entirely on the former wall. Require an
     * exact solid rectangle and proof of wall contact even in that case. */
#ifdef QUAY_ISLANDS
    if (count==1 && !kept) {
#else
    if (r->reserved[0]) {
#endif
        int dx=left-r->x, dy=top-r->y;
        if (right-left!=sx || bottom-top!=sy ||
            (dx<0 ? -dx : dx)+(dy<0 ? -dy : dy)>1 ||
            ((dx || dy) && !replaced)) return 20;
#ifdef QUAY_ISLANDS
        /* A fresh premium platform must have a complete four-sided wall
         * in open water. Coastal starts require a cardinal land contact.
         * A shifted extension inherits its price from the connected bank,
         * which only the planner can trace outside this bounded job. */
        if (!replaced) {
            int coast=0;
            for (int j=top-1; j<=bottom; ++j) for (int i=left-1; i<=right; ++i) {
                int along=i>=left && i<right, across=j>=top && j<bottom;
                if (along && across) continue;
                if (flat(PTR(island,0x20)+i+j*(r->w+1),r->w+1)) {
                    if (job[5]) return 20;
                    if (along || across) coast=1;
                }
                if (job[5] && (i<x || j<y || i>=x+w || j>=y+h ||
                               !wall(actions[i-x+(j-y)*w]&16383))) return 20;
            }
            if (!job[5] && !coast) return 20;
        }
#endif
    }
    /* Include the clicked edge, which becomes the shifted wall. */
    if (r->x<left) left=r->x;
    if (r->x+sx>right) right=r->x+sx;
    if (r->y<top) top=r->y;
    if (r->y+sy>bottom) bottom=r->y+sy;
    if (!ships_clear(welt,island,left+AT(U16,island,8),top+AT(U16,island,10),
                     right-left,bottom-top)) return 21;
#ifdef QUAY_ISLANDS
    /* Every plan has an even footprint. A new offshore job is priced
     * at 3/2 of the full footprint, including all material counters.
     * A mixed coast pays the base price including preserved dry cells. */
    deck+=kept;
    if (job[5]) deck+=deck/2;
#endif
    Byte *owner=PTR(city,0x28);
    if (AT(int,owner,0x98)<200*deck) return 22;
    for (int i=1; i<=3; ++i) {
        if (AT(U32,city,0x478+12*(40+i)) < (U32)(256*i*deck)) return 22+i;
    }
    /* The hover path never reaches a setter, expense counter or debit. */
    if (preview) return 0;
    /* Same fixed-point quantities, expense counters and 16-bit usage
     * arithmetic as the normal city construction at AA017..AA06F. */
    AT(int,owner,0x98)-=200*deck;
    for (int i=1; i<=3; ++i) {
        U32 units=256*i*deck;
        AT(U32,city,0x71c+8*(i-1))+=units;
        AT(U16,city,0x480+12*(40+i))+=(U16)units;
        AT(U32,city,0x478+12*(40+i))-=units;
    }
#ifdef QUAY_ISLANDS
    build_surface(island,x,y,w,h,levels,gfx,actions,0,0);
#else
    build_surface(island,x,y,w,h,levels,gfx,actions);
#endif
    return 0;
}

/* A preview has no city command, just a verified island and the
 * height method's result + 1 (zero for a rejected shore). The only
 * route to a map write still requires the exact Frame construction caller. */
int quay(Byte *welt,Byte *city,Byte *cmd,Byte *caller) {
    int preview=(Size)caller<=256;
    U32 id=AT(U16,cmd,0);
    Byte *frame=AT(Module,welt,0xea0b8)(L"AnnoFrame.dll");
    if (!frame || (!preview && caller!=frame+0x77142) ||
        PTR(frame,0xc6c10) || PTR(frame,0xc6c18) ||
#ifdef QUAY_ISLANDS
        (id-1479>2 && id-1487>2 && id-TRIM>9) ||
#else
        (id-1479>2 && id-1487>2) ||
#endif
        !quay_same_profile(frame+0xc6c90,frame+0xc6c90)) return 0;
    Byte *island;
    if (preview) {
        island=city;
        if (PTR(island,0)!=welt+0xf37a0) return 0;
        city=0;
        for (int i=0; i<15 && !city; ++i) city=PTR(island,0x68+8*i);
    } else {
        if (PTR(city,0)!=welt+0xfc678) return 0;
        island=PTR(city,0x20);
        if (!island) return 0;
    }
    Request r;
    r.magic=preview ? 0x32565051 : 0x324c5051;  /* QPV2 or QPL2 */
    r.w=AT(U16,island,12); r.h=AT(U16,island,14);
    r.x=AT(U16,cmd,2)-AT(U16,island,8);
    r.y=AT(U16,cmd,4)-AT(U16,island,10);
    r.slot=city ? city[8] : 15; r.angle=cmd[6]; r.flags=0;
#ifdef QUAY_ISLANDS
    r.flags=1;
#endif
    r.reserved[0]=id==1479 ? 0 : id;
    r.reserved[1]=0;
    int sx,sy;
    footprint(&r,&sx,&sy);
    Feedback *hover=0;
#ifdef QUAY_ISLANDS
    int districts=AT(U32,frame,0x9d450)==QF18;
    int custom=districts || AT(U32,frame,0x9d450)==QF14;
    if (id>CANAL && !districts) return 0;
    int modern=custom || AT(U32,frame,0x9d450)==QF12;
    if (id>TRIM && !custom) return 0;
    if (id==TRIM && !modern) return 0;
    if (preview && (modern || AT(U32,frame,0x9d450)==0x38374651)) {
#else
    if (preview && AT(U32,frame,0x9d450)==0x38374651) {  /* QF78 */
#endif
        hover=(Feedback *)(frame+0xc7d00);
        *hover=(Feedback){(U16)id,AT(U16,cmd,2),AT(U16,cmd,4),r.angle,
                          0,(U16)(sx*sy),0xffff,0xffff};
    }
#ifdef QUAY_ISLANDS
    if (hover && districts) AT(int,hover,32)=0;
    if (id>=TRIM && hover) trim_rect(hover,hover->x,hover->y);
    int margin=id>=TRIM && custom ? 3 : 4;
#endif
    void *pipe=connect(welt,frame+0xc6c90);
    if (!pipe) return 0;
    IO write=AT(IO,welt,0xea078), read=AT(IO,welt,0xea028);
    r.guard=0;
    if (!city) r.guard=6;
    else if (!single_player(welt,frame,city,island)) r.guard=1;
    else if (PTR(island,0)!=welt+0xf37a0 || !surface_ready(island)) r.guard=2;
    else if (r.w>256 || r.h>256 || r.w<13 || r.h<13 ||
#ifdef QUAY_ISLANDS
             r.x<margin || r.y<margin || r.x+sx+margin+1>r.w || r.y+sy+margin+1>r.h ||
#else
             r.x<4 || r.y<4 || r.x+sx+5>r.w || r.y+sy+5>r.h ||
#endif
             r.slot>=15 ||
             PTR(island,0x68+8*r.slot)!=city || r.angle>3) r.guard=3;
    else if (preview && !caller) {
        /* Rejected by the original wet-footprint and shore filter.
         * Send just the reason, never the island, for these frequent misses. */
        r.guard=4;
        int stride=r.w+1;
        Byte *z=PTR(island,0x20)+r.y*stride+r.x;
        for (int j=0; j<sy; ++j) for (int i=0; i<sx; ++i) {
            Byte *p=z+j*stride+i;
            if (p[0]>48 || p[1]>48 || p[stride]>48 || p[stride+1]>48 ||
                (p[0]==48 && p[1]==48 && p[stride]==48 && p[stride+1]==48)) {
                if (hover && r.guard!=5) {
                    hover->blocked_x=(U16)(hover->x+i);
                    hover->blocked_y=(U16)(hover->y+j);
                }
                r.guard=5;
            }
        }
    }
    int done=0;
    U32 n=(U32)r.w*r.h;
    r.size=r.guard ? 1 : 12*n+r.h;
    /* Offer the preview identity before uploading up to 768 KiB per
     * mouse poll. Coordinates distinguish islands of equal size. Only
     * an explicit QMAP request can trigger the optional transfer. */
    U32 reply[2];
    int offer=preview && !r.guard;
    if (offer) {
        r.magic=0x32485051; /* QPH2 */
        r.reserved[1]=AT(U32,island,8);
    }
#ifdef QUAY_ISLANDS
    if (preview && r.guard==5) r.reserved[1]=AT(U32,island,8);
#endif
#ifdef QUAY_ISLANDS
    /* QPH3 / QPL3 carry the native world's persistent GUID (the same
     * field used by chart saves), and island origin even on a click. */
    if (modern && !r.guard) {
        r.magic=offer ? 0x33485051 : 0x334c5051;
        r.reserved[1]=AT(U32,island,8);
    }
#endif
    if (!transfer(write,pipe,&r,32)) goto end;
#ifdef QUAY_ISLANDS
    if (modern && !r.guard && !transfer(write,pipe,PTR(island,0x38)+0x6e4c,16)) goto end;
#endif
    if (offer) {
        if (!transfer(read,pipe,reply,8)) goto end;
        if (reply[0]!=0x50414d51) goto received;
        if (reply[1]) goto end;
    }
    if (r.guard) {
        if (!transfer(write,pipe,&r.guard,1)) goto end;
    } else if (!transfer(write,pipe,PTR(island,0x20),n+r.h) ||
               !transfer(write,pipe,PTR(island,0x18),2*n) ||
               !transfer(write,pipe,PTR(island,0x28),n) ||
               !transfer(write,pipe,PTR(island,0x10),8*n)) goto end;
    if (!transfer(read,pipe,reply,8) || r.guard) goto end;
received:
    if (hover && reply[0]==0x324f4e51 && reply[1]) {  /* QNO2 */
        hover->blocked_x=(U16)reply[1];
        hover->blocked_y=(U16)(reply[1]>>16);
    }
    /* Only valid incomplete 4x4 rows may intentionally wait for more
     * plans. No job data or cost passes through this path. */
#ifdef QUAY_ISLANDS
    if (reply[0]==0x32545751 && !reply[1] && can_wait(island,&r)) {
        done=preview ? (int)(Size)caller : 2;
#else
    if (preview && !r.reserved[0] && reply[0]==0x32545751 && !reply[1]) {
        done=(int)(Size)caller;
#endif
        if (hover) hover->state=2;
        goto end;
    }
#ifdef QUAY_ISLANDS
    if (id>=TRIM) {
        if (reply[0]==QBLK && hover) {
            int a=reply[1]&65535, b=reply[1]>>16;
            if (id>TRIM) {
                int u=b&255, v=b>>8;
                b=a>>8; a&=255;
                if (u<r.w && v<r.h && (u!=255 || v!=255)) {
                    hover->blocked_x=(U16)(u+AT(U16,island,8));
                    hover->blocked_y=(U16)(v+AT(U16,island,10));
                }
            }
            if (a<r.w && b<r.h) draw_rect(hover,a+AT(U16,island,8),b+AT(U16,island,10));
            goto end;
        }
        if (reply[0]==QSEL && !reply[1]) {
            if (hover) hover->state=2;
            done=preview ? (int)(Size)caller : 1;
            goto end;
        }
        if (id==TRIM) {
            if (reply[0]!=QTRM || reply[1]<8 || reply[1]>8+64*64*7) goto end;
        } else if (id>=RESTYLE) {
            if (reply[0]!=QWAL || reply[1]<14 || reply[1]>12+64*64*2) goto end;
        } else if (id>=AUTO_RAISED) {
            if (reply[0]!=QBRG || reply[1]<14 || reply[1]>12+64*2) goto end;
        } else if (reply[0]!=(id==CANAL ? QCAN : QDRW) || reply[1]<12 || reply[1]>12+64*64*7) goto end;
    } else
#endif
    if (reply[0]!=0x324b4f51 ||
        reply[1]<8 || reply[1]>8+64*64*5) goto end;
    Byte *data=AT(Alloc,welt,0xea1b8)(reply[1]);
    if (data) {
        if (transfer(read,pipe,data,reply[1])) {
            U32 status=
#ifdef QUAY_ISLANDS
                id>=RESTYLE ? walls(welt,city,island,&r,data,reply[1],preview,hover) :
                id>=AUTO_RAISED ? crossing(welt,city,island,&r,data,reply[1],preview,hover) :
                id>TRIM ? reshape(welt,city,island,&r,data,reply[1],preview,hover) :
                id==TRIM ? cut(welt,island,&r,data,reply[1],preview,hover) :
#endif
                complete(welt,city,island,&r,data,reply[1],preview,hover);
            done=status==0 ? (preview ? (int)(Size)caller : 1) : 0;
            if (hover && done) hover->state=1;
            transfer(write,pipe,&status,4);
        }
        AT(Free,welt,0xea1c0)(data);
    }
end:
    AT(Close,welt,0xea050)(pipe);
    return done;
}
