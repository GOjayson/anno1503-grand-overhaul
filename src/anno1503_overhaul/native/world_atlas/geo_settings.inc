/* Wire and in-process extension. All fields are fixed-width words. Never put
 * pointers, paths, or UI state into this structure. Pins use plan slot IDs. */
typedef struct WSGeoPin {
 uint32_t flags,templateIndex,x,y,rotation;
} WSGeoPin;
typedef struct WSGeoOptions {
 int32_t climatePlacement,climateRegion[6];
 int32_t groupCount,groupDistance,groupMin,groupMax,oceanSize,border,laneWidth;
 int32_t emptyMin[6],emptyMax[6],emptySizeMin[18],emptySizeMax[18];
 int32_t mountain,river,coast,volcanoMin,volcanoMax,captainLevel;
 WSGeoPin pins[128];
} WSGeoOptions;
_Static_assert(sizeof(WSGeoOptions)==2832,"Geography settings ABI differs");
#define wsGeoOptions(s) (&(s)->geo)
static inline void wsGeoDefaults(WSGeoOptions*g){
 *g=(WSGeoOptions){0};
 for(int i=0;i<6;i++)g->emptyMax[i]=128;
 for(int i=0;i<18;i++)g->emptySizeMax[i]=128;
 g->volcanoMax=128;
}
