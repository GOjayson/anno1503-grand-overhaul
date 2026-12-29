/* Only straight Venetian wall pieces can be changed here. A berth
 * exposes the existing taper, and closing it replaces the exact wall.
 * Neither operation rewrites terrain, roads, paving or city balances. */
static int paved_bank(Byte *island, Request *r, int u, int v) {
    if (u<0 || v<0 || u+1>=r->w || v+1>=r->h) return 0;
    int k=v*r->w+u;
    return ((AT(U32,PTR(island,0x10),8*k+4)>>25)&15)==r->slot &&
           paving(AT(U16,PTR(island,0x18),2*k)) &&
           flat(PTR(island,0x20)+k+v,r->w+1);
}

static U32 walls(Byte *welt, Byte *city, Byte *island, Request *r,
                 Byte *job, U32 size, int preview, Feedback *hover) {
    (void)city;
    U32 tool=r->reserved[0];
    if (size<14 || (tool!=RESTYLE && tool!=BERTH)) return 11;
    int x=job[0], y=job[1], w=job[2], h=job[3], n=w*h;
    int a=job[4], b=job[5], c=job[6], d=job[7], count=AT(U16,job,8);
    int style=tool==RESTYLE, mode=job[10], section=job[11], opening=!style && mode;
    if (!w || !h || w>64 || h>64 || x<1 || y<1 || x+w>=r->w || y+h>=r->h ||
        size!=12+2*(U32)n || count<1 || count>n || section>style || c!=r->x || d!=r->y) return 11;
    if (style && !section) {
        if (mode>3 || a!=c || b!=d || a<x || a>=x+w || b<y || b>=y+h ||
            !paved_bank(island,r,a,b)) return 11;
    } else if ((section ? mode!=r->angle || n>=64 : mode>1 || count!=n) || (w!=1 && h!=1) ||
               (a<c?a:c)!=x || (a>c?a:c)!=x+w-1 ||
               (b<d?b:d)!=y || (b>d?b:d)!=y+h-1) return 11;
    U16 *words=(U16 *)(job+12);
    int ox=AT(U16,island,8), oy=AT(U16,island,10), seen=0;
    if (hover) {
        int *rect=(int *)(hover+1);
        rect[0]=ox+x; rect[1]=oy+y; rect[2]=ox+x+w; rect[3]=oy+y+h;
        hover->tiles=(U16)count;
    }
    for (int i=0; i<n; ++i) {
        U16 word=words[i];
        if (!word && !section) continue;
        if (word) ++seen;
        int u=x+i%w, v=y+i/w, k=v*r->w+u, stride=r->w+1;
        Byte *tile=PTR(island,0x10)+8*k, *z=PTR(island,0x20)+k+v;
        /* An already matching pier stays untouched, but must be a real,
         * aligned part of the continuous selection on this fresh map. */
        U16 old=AT(U16,tile,0), id=word ? word&16383 : old;
        int angle=word ? word>>14 : tile[2]>>6, dx=angle==3 ? 1 : angle==1 ? -1 : 0;
        int dy=angle==2 ? 1 : angle==0 ? -1 : 0;
        if (hover) {
            hover->blocked_x=(U16)(ox+u);
            hover->blocked_y=(U16)(oy+v);
        }
        if (!wall(id) || id==3981 || ((AT(U32,tile,4)>>25)&15)!=r->slot ||
            !paved_bank(island,r,u+dx,v+dy) || flat(z,stride) ||
            !slope_paint(AT(U16,PTR(island,0x18),2*k))) return 13;
        for (int j=0; j<4; ++j) {
            int height=z[(j/2)*stride+(j&1)];
            if (height<32 || height>48) return 14;
        }
        if (style) {
            if ((word && id==old) || (section && !mode && id!=3975) ||
                (mode==1 && id!=3974) || (mode==2 && id!=3982+((u+v)&1)) ||
                (mode==3 && id!=3977)) return 15;
        }
        if (!style || section) {
            int first=section ? PTR(island,0x10)[8*(y*r->w+x)+2]>>6 : words[0]>>14;
            if (angle!=first || (n>1 && (w==1)!=(angle&1))) return 15;
        }
        if (style || opening) {
            if (!wall(old) || old==3981 || (opening && old!=id) || tile[2]!=(angle<<6) ||
                (tile[3]&63) || tile[4]!=48) return 13;
        } else if ((old && old!=2 && old!=11) || tile[2] || tile[3]) return 13;
        /* Never release a pier under a bridge landing. */
        for (int j=0; j<4; ++j) {
            int delta=(j&1) ? 1 : r->w;
            U16 neighbour=AT(U16,tile,8*((j&2) ? delta : -delta));
            if (arch_piece(neighbour) || neighbour==1477 || (neighbour>=1483 && neighbour<=1486) ||
                neighbour==1490 || (neighbour>=2509 && neighbour<=2519) ||
                neighbour==2529 || (neighbour>=2534 && neighbour<=2537) ||
                neighbour==3955 || neighbour==3956 || neighbour==3961 || neighbour==3976 ||
                (neighbour>=3990 && neighbour<=3998)) return 13;
        }
    }
    if (seen!=count) return 11;
    if (hover) hover->blocked_x=hover->blocked_y=0xffff;
    if (!ships_clear(welt,island,x+ox,y+oy,w,h)) return 21;
    if (!walkers_clear(welt,island,x+ox,y+oy,w,h,words)) return 26;
    if (preview) return 0;
    for (int i=0; i<n; ++i) if (words[i]) {
        int u=x+i%w, v=y+i/w;
        if (style || opening) clear_span(island,u,v);
        if (!opening) surface_place(island,words[i],ox+u,oy+v);
    }
    if (opening) span_water(island,ox+x,oy+y,w,h);
    return 0;
}
