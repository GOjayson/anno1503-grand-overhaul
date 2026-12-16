/* Share the reviewed Frame scene factory without letting a multiplayer start
 * consume single-player preview, save or AI state. */
#ifndef ANNO_MENU_FACTORY_ROUTE_H
#define ANNO_MENU_FACTORY_ROUTE_H

#include "menu_factory_types.h"

typedef enum {
    MENU_FACTORY_REJECT,
    MENU_FACTORY_NATIVE,
    MENU_FACTORY_SINGLE_PLAYER,
    MENU_FACTORY_COOP,
} MenuFactoryRoute;

/* The caller derives these facts at the native factory boundary. A managed
 * multiplayer plan is authoritative only while its live session is verified.
 * Stock network sessions keep the original factory even with World Settings. */
static inline MenuFactoryRoute menu_factory_route(bool single_ready, bool network_present,
                                                  bool plan_selected, bool plan_verified, bool coop)
{
    if (plan_selected) {
        if (!network_present || !plan_verified)
            return MENU_FACTORY_REJECT;
        return coop ? MENU_FACTORY_COOP : MENU_FACTORY_NATIVE;
    }
    if (plan_verified || coop)
        return MENU_FACTORY_REJECT;
    return single_ready && !network_present ? MENU_FACTORY_SINGLE_PLAYER : MENU_FACTORY_NATIVE;
}

static inline int32_t menu_dispatch_scene_factory(
    MenuFactoryRoute route, MenuNativeSceneFactory native_factory, MenuWrappedSceneFactory single_player,
    MenuWrappedSceneFactory coop, int32_t mode, const char *path, void *save_list, void **scene,
    void *metadata, uint32_t index, uint32_t flags)
{
    if (native_factory && scene) {
        if (route == MENU_FACTORY_NATIVE)
            return native_factory(mode, path, save_list, scene, metadata, index, flags);
        MenuWrappedSceneFactory wrapper = route == MENU_FACTORY_SINGLE_PLAYER ? single_player :
                                          route == MENU_FACTORY_COOP ? coop : 0;
        if (wrapper)
            return wrapper(mode, path, save_list, scene, metadata, index, flags, native_factory);
    }
    if (scene)
        *scene = 0;
    return -INT32_C(2147467259); /* E_FAIL */
}

#endif
