/* v8 extends the v7 preview in place. Keep the field order in sync with
 * ECON_FIELDS. Presets encode the words by name, never by dumping the struct. */
typedef struct WSEconomy {
 int32_t resourceOverride,resourceRate[15],resourceMin[15],resourceMax[15];
 int32_t cropCap,mineralCap,foodGuarantees;
 int32_t customFleet,individualCargo,customMoney;
 int32_t shipType[3],shipCannons[3],shipLevel[3],shipTools[3],shipWood[3],shipFood[3],shipBricks[3];
} WSEconomy;
_Static_assert(sizeof(WSEconomy)==73*4,"Economy settings ABI differs");
/* Zero preserves the geography of imported automatic v7/early-v8 worlds.
 * New games balance uninhabited land even with manual controls switched off. */
enum { WS_ECON_LEGACY=0, WS_ECON_MANUAL=1, WS_ECON_BALANCED=2 };
static inline void wsEconDefaults(WSEconomy*e){
 *e=(WSEconomy){0};
 for(int i=0;i<15;i++)e->resourceMax[i]=128;
}
