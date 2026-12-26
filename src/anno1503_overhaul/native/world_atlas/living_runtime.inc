/* Per-world, pointer-free v9 options. Chart checksum covers this entire
 * optional root chunk. The payload is copied, never cast from unaligned bytes. */
enum { WS_LIVING_SIZE=24u+sizeof(WSLiving)+64u*sizeof(uint32_t) };
static WSLiving wsLivingPending;
static const WSLiving wsLivingDefault={0};
static uint32_t wsLivingSize(const WSDisasterContext*c){
 static const uint32_t zero[64]={0};
 return memcmp(&c->living,&wsLivingDefault,sizeof(WSLiving))||memcmp(c->state,zero,sizeof zero)
        ?16u+WS_LIVING_SIZE:0;
}
static void wsLivingSave(unsigned char*p,const WSDisasterContext*c){
 memset(p,0,16u+WS_LIVING_SIZE);memcpy(p,"WSLIVING",8);
 uint32_t size=WS_LIVING_SIZE;
 memcpy(p+12,&size,4);memcpy(p+16,"WSLIV001",8);memcpy(p+24,c->guid,16);
 memcpy(p+40,&c->living,sizeof c->living);
 memcpy(p+40+sizeof c->living,c->state,sizeof c->state);
}
static int wsLivingCheck(const unsigned char*p,const unsigned char*guid){
 WSLiving l;
 if(memcmp(p,"WSLIV001",8)||memcmp(p+8,guid,16))return 0;
 memcpy(&l,p+24,sizeof l);
 return wsLivingValid(&l);
}
static void wsLivingRestore(WSDisasterContext*c,const unsigned char*p){
 memcpy(&c->living,p+24,sizeof c->living);
 c->living.reserved27=0;
 memcpy(c->state,p+24+sizeof c->living,sizeof c->state);
}
#ifdef WS_UNIFIED_WORLD
/* Paired menu and runtime, called after the agreed policy was installed.
 * This is the separate scene context, never the last solo editor draft. */
__declspec(dllexport) BOOL WINAPI WorldSettingsLivingMatch(const unsigned char*wire,uint32_t n){
 if(!wire||n!=sizeof(WSLiving)+16u)return FALSE;
 WSLiving l;memcpy(&l,wire+16,sizeof l);
 if(!wsLivingValid(&l))return FALSE;
 AcquireSRWLockExclusive(&wsDisasterLock);
 int ok=wsMpDisasterPolicy.active&&!memcmp(wsMpDisasterPolicy.guid,wire,16);
 if(ok)wsMpDisasterPolicy.living=l;
 ReleaseSRWLockExclusive(&wsDisasterLock);
 return ok;
}
#endif
static WSDisasterContext*wsLivingContext(void){
#ifdef WS_UNIFIED_WORLD
 if(wsMpDisasterPolicy.active)return &wsMpDisasterPolicy;
#endif
 return &wsDisasterCurrent;
}
const WSLiving*WorldSettingsLiving(void){
 WSDisasterContext*c=wsLivingContext();
 return c->active?&c->living:&wsLivingDefault;
}
const WSLiving*WorldSettingsLivingFor(void*world){
 WSDisasterContext*c=wsLivingContext();
 if(!world||!c->active||c->provisional||(c->world&&c->world!=world)||
    memcmp((unsigned char*)world+0x6e4c,c->guid,16))return NULL;
 return &c->living;
}
uint32_t*WorldSettingsLivingState(void){return wsLivingContext()->state;}
uint32_t wsLivingTeamMask(uint32_t viewer){
#ifdef WS_UNIFIED_WORLD
 /* Native New Earth HEAD owners, including the optional four extra seats.
  * The host clears groups for empty seats before the handoff. */
 if(wsMpDisasterPolicy.active){
  const WSLiving*l=&wsMpDisasterPolicy.living;
  const int groups[8]={l->seatTeam0,l->seatTeam1,l->seatTeam2,l->seatTeam3,
                       l->seatTeam4,l->seatTeam5,l->seatTeam6,l->seatTeam7};
  static const uint32_t owners[8]={0,7,8,9,1,2,3,4};
  uint32_t mask=0;
  for(int i=0;i<8;i++)if(viewer==owners[i]&&groups[i])
   for(int j=0;j<8;j++)if(groups[j]==groups[i])mask|=1u<<owners[j];
  return mask;
 }
#else
 (void)viewer;
#endif
 return 0;
}
