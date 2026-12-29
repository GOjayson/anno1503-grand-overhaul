/* Native factors, HE CompLogic 7f529..7f609 and Classic 7c9e9..7cac9.
 * These are task-clock units. No wall clock, display frames or RNG draws. */
typedef struct WS4FleetPlan {uint32_t count,guns,interval,minimum,budget;} WS4FleetPlan;
static WS4FleetPlan ws4FleetPlan(const WSLiving*l,uint32_t level,uint32_t towns,uint32_t ships,
                               uint32_t frequency,uint32_t strength){
 static const uint32_t factors[8]={25,18,15,12,10,8,6,4};
 static const uint32_t thresholds[8]={UINT32_MAX,UINT32_MAX,16,14,12,9,7,6};
 static const uint32_t minimum[4]={3,0,1,6};
 WS4FleetPlan p={0};
 if(level>7)level=0;
 p.guns=4+level*2;
 if(strength==0)p.guns=p.guns>8?p.guns/2:4;
 if(strength==2){p.guns+=p.guns/2;if(p.guns>18)p.guns=18;}
 p.interval=factors[level]*(frequency==0?60000u:frequency==2?15000u:30000u);
 p.minimum=minimum[l->pirateArrival];
 p.count=1+(ships>thresholds[level]);
 if(level==6&&towns>5)p.count=2;
 if(level==7&&towns>5)p.count++;
 if(l->pirateFleet)p.count=l->pirateFleet==1?1:4;
 if(p.count<(uint32_t)l->piratePatrol)p.count=l->piratePatrol;
 p.budget=l->pirateRespawn==1?p.count:l->pirateRespawn==2?p.count*3:UINT32_MAX;
 return p;
}
static uint32_t ws4MerchantGoal(uint32_t size,uint32_t frequency){
 uint32_t base=size==1?1:5;
 return frequency==0?(base+1)/2:frequency==2?base*2:base;
}
/* Track successes, not spawn attempts. A blocked edge can be retried. The
 * opening group is separate from the player's reinforcement eligibility. */
static int ws4Due(const WSLiving*l,WS4FleetPlan p,uint32_t*state,uint32_t now,
                  uint32_t towns,uint32_t count){
 if(state[0]!=0x34524950u){state[0]=0x34524950u;state[1]=0;state[2]=0;state[3]=count;state[4]=0;}
 else{
  uint32_t delta=now-state[1]; /* preserve elapsed time across a reset clock */
  if(delta<=INT32_MAX)state[2]=delta>UINT32_MAX-state[2]?UINT32_MAX:state[2]+delta;
 }
 state[1]=now;
 if(count>=p.count||state[3]>=p.budget)return 0;
 if(state[4]&&state[2]<=15000)return 0;
 if(state[3]<(uint32_t)l->piratePatrol)return 1;
 return towns>=p.minimum&&((l->pirateArrival==1&&!state[3])||state[2]>p.interval);
}
static uint32_t ws4AggressionDelay(uint32_t choice){
 static const uint32_t delay[4]={8,24,4,0};return delay[choice];
}
static uint32_t ws4Distance(uint32_t x,uint32_t z,uint32_t a,uint32_t b){
 uint32_t dx=x>a?x-a:a-x,dz=z>b?z-b:b-z;
 return dx>=dz?dx+(dz>>2):dz+(dx>>2);
}
/* Adjust the actual paid amount after discounts and partial fills. An
 * unaffordable premium falls back to the original native transaction. */
static int ws4Settle(uint32_t mode,int32_t veniceBefore,int32_t otherBefore,
                      int32_t*venice,int32_t*other){
 int64_t delta=(int64_t)*venice-veniceBefore,received=(int64_t)*other-otherBefore;
 if(!mode||!delta||!received||(delta>0)==(received>0))return 0;
 int64_t fee=(delta<0?-delta:delta)/5;
 if(mode==2)fee=-fee;
 int64_t a=(int64_t)*venice-fee,b=(int64_t)*other+fee;
 if(!fee||a<0||b<0||a>INT32_MAX||b>INT32_MAX)return 0;
 *venice=(int32_t)a;*other=(int32_t)b;return 1;
}
