/* Appended to the staged SP factory. The bridge's eighth argument is the
 * resolved native import. The adapter verifies its identity before dispatch.
 * The offline multiplayer map planner never calls this boundary. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>

int WorldSettingsNetworkActive(void)
{
    return menu_network_active((const unsigned char *)GetModuleHandleW(L"AnnoFrame.dll"));
}

__declspec(dllexport) int32_t WorldSettingsCreateScene(
    int32_t mode, const char *path, void *save_list, void **scene, void *metadata, uint32_t index,
    uint32_t flags, WSNativeFactory original)
{
    const HMODULE adapter = GetModuleHandleW(L"AnnoGrandLoopbackProbe.dll");
    const MenuSceneRouter route = adapter
        ? (MenuSceneRouter)GetProcAddress(adapter, "AnnoMenuRouteScene") : NULL;
    lastFactoryError[0] = 0;
    if (!route || (WorldSettingsNetworkActive() && WorldSettingsIsActive())) {
        if (scene)
            *scene = NULL;
        snprintf(lastFactoryError, sizeof lastFactoryError, "%s",
                 "World Settings could not confirm the selected game mode.");
        return E_FAIL;
    }
    return route(mode, path, save_list, scene, metadata, index, flags, original, wsSinglePlayerCreateScene);
}
