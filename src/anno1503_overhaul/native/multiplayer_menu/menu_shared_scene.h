/* Only the verified World Settings bridge owns the Frame call site. The
 * adapter owns session facts and validates them again when a scene starts. */
#include "menu_factory_route.h"

_Static_assert((int)CLIENT_GLOBAL == MENU_CLIENT_GLOBAL && (int)SERVER_GLOBAL == MENU_SERVER_GLOBAL,
               "The two runtime components must use the same network identities");

static MenuFactoryRoute menu_scene_route(unsigned char *frame, MenuNativeSceneFactory factory)
{
    if (!frame || !factory || factory != *(const MenuNativeSceneFactory *)(frame + MENU_COOP_SCENE_FACTORY))
        return MENU_FACTORY_REJECT;
    const TrialSettings plan = *settings();
    const bool selected = plan.role != TRIAL_DEFAULT;
    const bool network = menu_network_active(frame);
    const TrialSettings *live = selected && network && menu_room_valid_plan(&plan)
        ? named_direct_session(frame) : NULL;
    return menu_factory_route(true, network, selected, live && !memcmp(&plan, live, sizeof plan),
                              menu_coop_plan(&plan));
}

__declspec(dllexport) int32_t AnnoMenuRouteScene(
    int32_t mode, const char *path, void *save_list, void **scene, void *metadata, uint32_t index,
    uint32_t flags, MenuNativeSceneFactory factory, MenuWrappedSceneFactory single_player)
{
    unsigned char *const frame = (unsigned char *)GetModuleHandleW(L"AnnoFrame.dll");
    const HMODULE module = GetModuleHandleW(L"AnnoScene.dll");
    const MenuNativeSceneFactory expected = module
        ? (MenuNativeSceneFactory)GetProcAddress(module, "CreateAnnoSceneInstance") : NULL;
    const MenuFactoryRoute route = factory == expected && single_player
        ? menu_scene_route(frame, factory) : MENU_FACTORY_REJECT;
#ifdef ANNO_NAVY_OVERHAUL
    const bool multiplayer = route == MENU_FACTORY_NATIVE || route == MENU_FACTORY_COOP;
    if (multiplayer && !navy_prepare_session(frame)) return E_FAIL;
#endif
    const int32_t result = menu_dispatch_scene_factory(route, factory, single_player, AnnoMenuCoopScene,
                                                       mode, path, save_list, scene, metadata, index, flags);
#ifdef ANNO_NAVY_OVERHAUL
    if (multiplayer && SUCCEEDED(result)) navy_snapshot_players(frame);
#endif
    return result;
}
