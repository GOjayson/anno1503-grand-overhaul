/* This is renderer state only. It never writes discovery or diplomacy flags. */
static float wsExploreSight(int kind){
 const WSLiving*o=WorldSettingsLiving();
 if(!o)return WS_VISIBILITY_SIGHT_RADIUS;
 int value=kind==0?o->shipSight:kind==1?o->militarySight:o->buildingSight;
 return value>=8&&value<=128?(float)value:WS_VISIBILITY_SIGHT_RADIUS;
}
#ifdef WS_UNIFIED_WORLD
/* Use only groups explicitly provided for a verified match. A local chart
 * can extend beyond the native 14-tile discovery flag, but its own tile
 * gate is still required. Never infer membership from a flag or faction. */
static int wsExploreTeamChart(const WSVisibilityWorld*v){
 if(!v->multiplayerPlayer||v->viewer>=16)return 0;
 const WSLiving*o=WorldSettingsLiving();
 return o&&(o->startCharts||((o->sharedSight||o->sharedCharts)&&
        (wsLivingTeamMask(v->viewer)&0xffffu&~(1u<<v->viewer))));
}
static void wsExploreShare(WSVisibilityDrawContext*c,void*table){
 if(!c->view.multiplayerPlayer||c->view.viewer>=16)return;
 const WSLiving*o=WorldSettingsLiving();
 if(!o||(!o->sharedSight&&!o->sharedCharts))return;
 uint32_t mask=wsLivingTeamMask(c->view.viewer)&0xffffu&~(1u<<c->view.viewer);
 if(!mask)return;
 unsigned char*original=c->human;
 uint32_t own=c->visionCount;
 for(uint32_t i=0;i<16;i++)if(mask&(1u<<i)){
  unsigned char*next=wsCertPointer(table,8u+(size_t)i*8u);
  uint32_t id=UINT32_MAX,keep=c->visionCount;
  if(!next||next==original||wsCertPointer(next,0)!=c->view.module+0xfabe0||
     wsCertPointer(next,0x10)!=c->view.world||!wsCertRead(next+8,&id,4)||id!=i)continue;
  c->human=next;
  if(!wsVisibilityObserverList(c,next,0x2e8,WS_VISIBILITY_SHIP_LIMIT,0)||
     !wsVisibilityObserverList(c,next,0x318,WS_VISIBILITY_CITY_LIMIT,1)||
     !wsVisibilityUnitObserversRead(c))c->visionCount=keep;
  c->human=original;
 }
 if(!o->sharedSight)c->chartOnly=c->visionCount-own;
}
#endif
