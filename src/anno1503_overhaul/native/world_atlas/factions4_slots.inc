/* Only exchange an aligned pointer in the reviewed module's readonly
 * data section. Code pages remain untouched. Existing subscriptions remain
 * passive outside their matching committed custom world. */
typedef struct WS4Slot {void**slot;void*before,*after;int installed;} WS4Slot;
static int ws4Review(WS4Slot*row,void*module,void**slot,void*before,void*after){
 MEMORY_BASIC_INFORMATION m;
 if(!module||!before||!after||((uintptr_t)slot&7u)||!VirtualQuery(slot,&m,sizeof m)||
    m.Type!=MEM_IMAGE||m.AllocationBase!=module||m.State!=MEM_COMMIT||m.Protect!=PAGE_READONLY||
    !VirtualQuery(before,&m,sizeof m)||m.AllocationBase!=module||m.Type!=MEM_IMAGE||
    (m.Protect!=PAGE_EXECUTE_READ&&m.Protect!=PAGE_EXECUTE_WRITECOPY))return 0;
 if(*slot!=before&&*slot!=after)return 0;
 *row=(WS4Slot){slot,before,after,0};return 1;
}
static int ws4Exchange(WS4Slot*row,int install){
 void*expected=install?row->before:row->after,*next=install?row->after:row->before;
 DWORD previous=0,ignored=0;
 if(*row->slot==next)return 1;
 if(!VirtualProtect(row->slot,sizeof(void*),PAGE_READWRITE,&previous))return 0;
 int changed=InterlockedCompareExchangePointer((void*volatile*)row->slot,next,expected)==expected;
 if(changed)row->installed=install;
 return VirtualProtect(row->slot,sizeof(void*),previous,&ignored)&&changed;
}
int WorldSettingsPrepareFactions(void*world,const WSLiving*l,char*error,uint32_t cap){
 if(!ws4PirateControl(l)&&!l->merchantFleet&&!l->merchantPrices)return 1;
 unsigned char*w=(unsigned char*)WS_AI_WORLD_MODULE(),*a=(unsigned char*)WorldSettingsLoadedAIModule();
 WS4Slot rows[3]={0};unsigned count=0;HMODULE self;
 for(unsigned i=0;i<2;i++){
  if(i?(!l->merchantFleet&&!l->merchantPrices):!ws4PirateControl(l))continue;
  WSFactionActivityTarget found={0};
  if(!wsFactionActivityFind(world,a,15+i,2,&found,error,cap))return 0;
  if(!found.controller)continue;
  if(!i||l->merchantFleet){
   unsigned char*vt=wsAIPointer(found.controller,0);
   unsigned classic=vt==a+(i?ws4Families[1].merchant:ws4Families[1].pirate);
   const WS4Family*f=&ws4Families[classic];
   WS4Tick callback=i?(classic?ws4MerchantClassic:ws4MerchantAddon):(classic?ws4PirateClassic:ws4PirateAddon);
   if(vt!=a+(i?f->merchant:f->pirate)||
      !ws4Review(rows+count++,a,(void**)(vt+f->slot),a+(i?f->merchantTick:f->pirateTick),(void*)callback))
    return wsAIError(error,cap,"The selected faction's simulation handler differs from History Edition.");
  }
  if(i&&l->merchantPrices){
   if(!w||wsAIPointer(world,0)!=w+0xff650)
    return wsAIError(error,cap,"This scene has no supported Venetian trade handler.");
   void**slot=(void**)(w+0xff858);void*prior=wsAIPointer(slot,0);
   if(prior==(void*)ws4Trade)prior=(void*)ws4TradeOriginal;
   if(!ws4TradeVerified(w,prior)||!ws4Review(rows+count++,w,slot,prior,(void*)ws4Trade))
    return wsAIError(error,cap,"The selected world's trade handler could not be verified.");
   ws4TradeOriginal=(WS4Trade)prior;
  }
 }
 if(!count)return 1;
 /* The approved hooks live for the same process lifetime as the normal
  * World Settings runtime. Prevent a dangling callback during shutdown. */
 if(!GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_PIN,
                         (LPCSTR)WorldSettingsPrepareFactions,&self))
  return wsAIError(error,cap,"Unable to retain the selected World Settings handlers.");
 for(unsigned i=0;i<count;i++)if(!ws4Exchange(rows+i,1)){
  for(unsigned j=i+1;j;j--)if(rows[j-1].installed)ws4Exchange(rows+j-1,0);
  return wsAIError(error,cap,"Could not activate faction settings. Close Anno before trying again.");
 }
 return 1;
}
#undef WS4_AT
