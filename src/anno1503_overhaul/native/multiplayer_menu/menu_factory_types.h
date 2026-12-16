#ifndef ANNO_MENU_FACTORY_TYPES_H
#define ANNO_MENU_FACTORY_TYPES_H

#include <stdbool.h>
#include <stdint.h>

typedef int32_t (*MenuNativeSceneFactory)(int32_t, const char *, void *, void **,
                                         void *, uint32_t, uint32_t);
typedef int32_t (*MenuWrappedSceneFactory)(int32_t, const char *, void *, void **,
                                          void *, uint32_t, uint32_t, MenuNativeSceneFactory);
typedef int32_t (*MenuSceneRouter)(int32_t, const char *, void *, void **, void *, uint32_t, uint32_t,
                                   MenuNativeSceneFactory, MenuWrappedSceneFactory);

/* These are pointers to the native active network objects. The Display
 * direct-transport option is also set during local single-player sessions. */
enum { MENU_CLIENT_GLOBAL = 0xc6c10, MENU_SERVER_GLOBAL = 0xc6c18 };

static inline bool menu_network_active(const unsigned char *frame)
{
    return frame && (*(void *const *)(frame + MENU_CLIENT_GLOBAL) ||
                     *(void *const *)(frame + MENU_SERVER_GLOBAL));
}

#endif
