/* The route and manual trade methods share the world dispatch at +208.
 * Always forward to the original slot, including Navy's installed thunk.
 * Assess the resulting Venetian payment once, after partial fills. */
typedef int(*WS4Trade)(void*,const void*,void*,int,void*);
static WS4Trade ws4TradeOriginal;
static int ws4Trade(void*world,const void*order,void*ship,int sale,void*city){
 const WSLiving*l=WorldSettingsLivingFor(world);
 void*venice=NULL,*other=NULL;
 int32_t first=0,second=0;
 if(l&&l->merchantPrices&&order&&WS4_AT(uint8_t,order,6)!=1){
  unsigned char*w=(unsigned char*)WS_AI_WORLD_MODULE();
  if(w&&wsAIPointer(city,0)==w+0xfc678&&wsAIPointer(ship,0)==w+0xee000&&wsAIPointer(ship,0x20)==world){
   void*a=wsAIPointer(ship,0x270),*b=wsAIPointer(city,0x28);
   if(a!=b&&ws4Player(a,world,w)&&ws4Player(b,world,w)&&ws4Venice(a)!=ws4Venice(b)){
    venice=ws4Venice(a)?a:b;other=venice==a?b:a;
    first=WS4_AT(int32_t,venice,0x98);second=WS4_AT(int32_t,other,0x98);
   }
  }
 }
 int moved=ws4TradeOriginal(world,order,ship,sale,city);
 if(venice&&moved>=256&&wsAIWritable((unsigned char*)venice+0x98,4)&&wsAIWritable((unsigned char*)other+0x98,4))
  ws4Settle(l->merchantPrices,first,second,&WS4_AT(int32_t,venice,0x98),&WS4_AT(int32_t,other,0x98));
 return moved;
}
static int ws4TradeVerified(unsigned char*w,void*target){
#if WS_FACTIONS_NAVY
 /* The Navy build emits an FF25 import thunk. Validate the destination,
  * not a guessed offset shared between feature profiles. */
 unsigned char stub[6];int32_t displacement=0;
 HMODULE module=GetModuleHandleW(L"NavyOverhaul.dll");
 if(!module||!target||!wsAIRead(target,stub,6)||stub[0]!=0xff||stub[1]!=0x25)return 0;
 MEMORY_BASIC_INFORMATION m;
 if(!VirtualQuery(target,&m,sizeof m)||m.AllocationBase!=(void*)w)return 0;
 memcpy(&displacement,stub+2,4);
 void*slot=(unsigned char*)target+6+displacement;
 void*expected=(void*)GetProcAddress(module,"navy_trade");
 return expected&&VirtualQuery(slot,&m,sizeof m)&&m.AllocationBase==(void*)w&&wsAIPointer(slot,0)==expected;
#else
 return target==w+0xddd80;
#endif
}
