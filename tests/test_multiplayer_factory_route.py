"""Compile the shared Frame factory rules without loading a game process."""

import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "src/anno1503_overhaul/native/multiplayer_menu"
FIXTURE = r"""
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <assert.h>
#include <string.h>

#include "menu_factory_route.h"

static unsigned int calls;
static int save, data, output;

static int32_t native_factory(int32_t mode, const char *path, void *save_list,
                              void **scene, void *metadata, uint32_t index, uint32_t flags)
{
    assert(mode == -9 && strcmp(path, "world") == 0 && save_list == &save);
    assert(scene && metadata == &data && index == 17 && flags == 0x80000001u);
    calls |= 1;
    *scene = &output;
    return 123;
}

static int32_t single_factory(int32_t mode, const char *path, void *save_list,
                              void **scene, void *metadata, uint32_t index, uint32_t flags,
                              MenuNativeSceneFactory original)
{
    assert(original == native_factory);
    calls |= 2;
    return original(mode, path, save_list, scene, metadata, index, flags);
}

static int32_t coop_factory(int32_t mode, const char *path, void *save_list,
                            void **scene, void *metadata, uint32_t index, uint32_t flags,
                            MenuNativeSceneFactory original)
{
    assert(original == native_factory);
    calls |= 4;
    return original(mode, path, save_list, scene, metadata, index, flags);
}

static void check_dispatch(MenuFactoryRoute route, int32_t result, unsigned int expected_calls)
{
    void *scene = &save;
    calls = 0;
    assert(menu_dispatch_scene_factory(route, native_factory, single_factory, coop_factory,
                                       -9, "world", &save, &scene, &data, 17, 0x80000001u) == result);
    assert(calls == expected_calls);
    assert(scene == (result < 0 ? 0 : &output));
}

int main(void)
{
    assert(menu_factory_route(false, false, false, false, false) == MENU_FACTORY_NATIVE);
    assert(menu_factory_route(true, false, false, false, false) == MENU_FACTORY_SINGLE_PLAYER);
    assert(menu_factory_route(true, true, false, false, false) == MENU_FACTORY_NATIVE);
    assert(menu_factory_route(true, true, true, true, false) == MENU_FACTORY_NATIVE);
    assert(menu_factory_route(true, true, true, true, true) == MENU_FACTORY_COOP);
    assert(menu_factory_route(true, true, true, false, true) == MENU_FACTORY_REJECT);
    assert(menu_factory_route(true, false, true, true, false) == MENU_FACTORY_REJECT);
    assert(menu_factory_route(true, false, false, true, false) == MENU_FACTORY_REJECT);
    assert(menu_factory_route(true, false, false, false, true) == MENU_FACTORY_REJECT);

    check_dispatch(MENU_FACTORY_NATIVE, 123, 1);
    check_dispatch(MENU_FACTORY_SINGLE_PLAYER, 123, 3);
    check_dispatch(MENU_FACTORY_COOP, 123, 5);
    check_dispatch(MENU_FACTORY_REJECT, -INT32_C(2147467259), 0);

    void *scene = &save;
    calls = 0;
    assert(menu_dispatch_scene_factory(MENU_FACTORY_SINGLE_PLAYER, native_factory, 0, coop_factory,
                                       -9, "world", &save, &scene, &data, 17, 0x80000001u) < 0);
    assert(!calls && !scene);
    return 0;
}
"""


class MenuFactoryRouteTests(unittest.TestCase):
    def test_native_modes_and_forwarded_factory_arguments(self):
        if os.name == "nt" and (zig := ROOT / ".local/toolchain/ziglang/zig.exe").is_file():
            command = [str(zig), "cc", "-target", "x86_64-windows-gnu"]
        else:
            compiler = shutil.which(os.environ.get("CC", "cc"))
            if not compiler:
                self.skipTest("Native compiler is unavailable.")
            command = [compiler]
        with TemporaryDirectory(prefix="anno-menu-factory-") as directory:
            folder = Path(directory)
            fixture = folder / "factory.c"
            executable = folder / ("factory.exe" if os.name == "nt" else "factory")
            fixture.write_text(FIXTURE, encoding="utf-8")
            environment = os.environ.copy()
            environment["ZIG_GLOBAL_CACHE_DIR"] = str(folder / "zig-global")
            environment["ZIG_LOCAL_CACHE_DIR"] = str(folder / "zig-local")
            built = subprocess.run(
                command + ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                           "-I", str(NATIVE), str(fixture), "-o", str(executable)],
                env=environment, capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(executable)], capture_output=True, text=True, timeout=10)
            self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)


if __name__ == "__main__":
    unittest.main()
