"""Offline proof of the native images for a shared World Settings factory."""

from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from anno1503_overhaul import alcohol, food06_package
from anno1503_overhaul import multiplayer_native_images as multiplayer
from anno1503_overhaul import multiplayer_recipe as recipe, unified_world
from anno1503_overhaul import world_options_disasters as disasters
from anno1503_overhaul import world_options_visibility_calls as visibility_calls
from anno1503_overhaul import world_options_visibility_hooks as visibility_hooks
from anno1503_overhaul import world_runtime_build as runtime
from anno1503_overhaul.culture_buildings import compose, culture_menu
from anno1503_overhaul.food_world_runtime import derive_engine_plan
from anno1503_overhaul.multiplayer_menu_coop import MENU_COOP_CALLS


REPO = Path(__file__).resolve().parents[1]
LEGACY = REPO / "legacy/world_settings"
STANDALONE_STOCK = {
    multiplayer.FRAME: "88797c640b02b5610bcc25f0755c64fd9adcbe322b261f1fd658c8ae3dedcd80",
    multiplayer.WORLD: "9a45d92cfe16c3b25f14cb64461afb3d42303f666991b12308fec7e886238bea",
    multiplayer.SCENE: "e4e7c6eeb4a22af97aabccc026b202cc448e0ed9a215c2ae88a7c49e1ef29580",
    multiplayer.DISPLAY: "7a6e4413d86f223343bb71c512dcf7564485eae844b23531e27531351278d733",
}
STANDALONE_GUARDED_FOOD = {
    **STANDALONE_STOCK,
    multiplayer.FRAME: "25db856c7266e2401114ca755460ebd6b876875a9a24b53dc0b05f401e77a998",
    multiplayer.WORLD: "a66ec2907ac64b39aac9f092a91395baabb1cc35f25d91a5eab9ffd191e46de2",
}


class SharedFactorySelectionTests(unittest.TestCase):
    def test_requires_explicit_boolean(self):
        with self.assertRaisesRegex(ValueError, "Choose explicitly"):
            multiplayer.derive_multiplayer_modules(None, None, None, shared_factory=1)
        with self.assertRaisesRegex(ValueError, "Choose explicitly"):
            multiplayer.derive_multiplayer_modules(None, None, None, culture_buildings=1)
        with self.assertRaisesRegex(ValueError, "Choose explicitly"):
            multiplayer.derive_multiplayer_modules(None, None, None, alcohol=1)

    def test_three_drink_runtime_is_separate_for_each_food_variant(self):
        reviewed = {unified_world.runtime_pin(food, guard, culture)
                    for food in (False, True) for guard in (False, True) for culture in (False, True)}
        drinks = {unified_world.runtime_pin(True, guard, culture, alcohol=True)
                  for guard in (False, True) for culture in (False, True)}
        previous = {unified_world.runtime_pin(True, guard, culture, alcohol=True, version=alcohol.PREVIOUS_VERSION)
                    for guard in (False, True) for culture in (False, True)}
        self.assertEqual(len(drinks), 4)
        self.assertEqual(len(previous), 4)
        self.assertTrue(drinks.isdisjoint(previous))
        self.assertTrue((drinks | previous).isdisjoint(reviewed))
        for pin in drinks | previous:
            self.assertRegex(pin, "^[0-9a-f]{64}$")
        with self.assertRaisesRegex(ValueError, "requires Food"):
            unified_world.runtime_pin(False, False, False, alcohol=True)
        with self.assertRaisesRegex(ValueError, "version"):
            unified_world.runtime_pin(True, False, False, alcohol=True, version="unknown")
        with self.assertRaisesRegex(ValueError, "version"):
            unified_world.runtime_pin(True, False, False, version=alcohol.PREVIOUS_VERSION)

    def test_food_journal_binds_the_final_lan_modules_and_all_three_drink_assets(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "Languages/Nl").mkdir(parents=True)
            for version, worlds, sizes in (
                (alcohol.VERSION, recipe._DRINK_WORLDS, recipe._DRINK_SIZES),
                (alcohol.PREVIOUS_VERSION, recipe._PREVIOUS_DRINK_WORLDS, recipe._PREVIOUS_DRINK_SIZES),
            ):
                for guard, culture in product((False, True), repeat=2):
                    with self.subTest(guard=guard, culture=culture, version=version):
                        flags = dict(lan_multiplayer=True, world_settings=False, food_overhaul=True,
                                     culture_buildings=culture, bug_fixes=guard)
                        entries = alcohol.file_policy(root, culture_buildings=culture, city_statistics_guard=guard,
                                                      version=version)
                        pins = {name: pin["after_sha256"] for name, pin in entries.items() if name.endswith(".dll")}
                        previous = version == alcohol.PREVIOUS_VERSION
                        pins.update(recipe._PREVIOUS_LAN_FOOD if previous else recipe._LAN_FOOD)
                        pins[multiplayer.WORLD] = worlds[guard]
                        for name in (multiplayer.WORLD, multiplayer.FRAME):
                            entries[name].update(after_sha256=pins[name], after_size=sizes[name])
                        metadata = dict(native_sha256=pins, unified_world=False)
                        record = dict(food_version=food06_package.VERSION, alcohol_version=version,
                                      profile=dict(features=flags), multiplayer=metadata, city_statistics_guard=guard,
                                      copy_root=str(root), source_root=str(root))
                        edits = [dict(name=name, existed=True, **entry) for name, entry in entries.items()]
                        journal = dict(edits=edits)
                        recipe.verify_multiplayer_food(record, journal)
                        other = alcohol.VERSION if version == alcohol.PREVIOUS_VERSION else alcohol.PREVIOUS_VERSION
                        with self.assertRaisesRegex(ValueError, "LAN profile"):
                            recipe.verify_multiplayer_food(dict(record, alcohol_version=other), journal)
                        with self.assertRaisesRegex(ValueError, "version"):
                            recipe.verify_multiplayer_food(dict(record, alcohol_version="unknown"), journal)
                        if version == alcohol.VERSION:
                            # The first priced panel belongs to a different Food profile.
                            old = alcohol.file_policy(root, culture_buildings=culture,
                                                      city_statistics_guard=guard, version="0.1.0-dev.8")
                            stale = {**pins, "View.dll": old["View.dll"]["after_sha256"]}
                            old_record = dict(record, multiplayer=dict(metadata, native_sha256=stale))
                            with self.assertRaisesRegex(ValueError, "LAN profile"):
                                recipe.verify_multiplayer_food(old_record, journal)
                        with self.assertRaisesRegex(ValueError, "missing"):
                            recipe.verify_multiplayer_food({k: v for k, v in record.items()
                                                            if k != "alcohol_version"}, journal)
                        for name in ("Anlagen.dat", "Data/BGruppen.dat", "Languages/Nl/Texte.dat",
                                     "AnnoWelt.dll", "View.dll"):
                            damaged = [dict(edit, after_sha256="0" * 64) if edit["name"] == name else edit
                                       for edit in edits]
                            with self.assertRaisesRegex(ValueError, "Incompatible"):
                                recipe.verify_multiplayer_food(record, dict(edits=damaged))
                        pins[multiplayer.WORLD] = worlds[not guard]
                        with self.assertRaisesRegex(ValueError, "LAN profile"):
                            recipe.verify_multiplayer_food(record, journal)

    def test_unified_tavern_profiles_require_their_matching_adapter_and_version(self):
        from anno1503_overhaul.food_world_ai import OUTPUT_SHA256
        from anno1503_overhaul.food_world_runtime import expected_native_hashes

        flags = dict(lan_multiplayer=True, world_settings=True, food_overhaul=True,
                     culture_buildings=False, bug_fixes=False)
        # These adapters were compiled against the corresponding unguarded Food runtime.
        versions = {
            alcohol.PREVIOUS_VERSION: (recipe._PREVIOUS_DRINK_WORLDS[False],
                                       "15ceeee281dd37fd4214c1314964c29a3e0c2418207adf42a5d8da68cd99a368"),
            alcohol.VERSION: (recipe._DRINK_WORLDS[False],
                              "3eed518bef0b696baf5341d5398edba55ef3f97a3f0ded8679dd2e423a8886cd"),
        }
        for version, (world, adapter) in versions.items():
            with self.subTest(version=version):
                pins = expected_native_hashes(city_statistics_guard=False, alcohol=True, version=version)
                pins.pop("Anno1503.exe")
                pins.update(recipe._LAN_FOOD)
                pins.update(OUTPUT_SHA256)
                pins[multiplayer.FRAME] = (
                    "4a195a45bfc671992197af23bec77a3a78aebc1cad5da677b4a25ce35a5d9a98"
                    if version == alcohol.PREVIOUS_VERSION else
                    "1cff7253e2b355371db689a4918e40d3998e981d3712c237c8d0bcf1a4690112"
                )
                pins[multiplayer.WORLD] = world
                pins[recipe.ADAPTER_NAME] = adapter
                unified_world.verify_startup(pins, flags, alcohol=True, version=version)
                other = alcohol.VERSION if version == alcohol.PREVIOUS_VERSION else alcohol.PREVIOUS_VERSION
                with self.assertRaisesRegex(ValueError, "shared World Settings profile"):
                    unified_world.verify_startup(pins, flags, alcohol=True, version=other)
                pins[recipe.ADAPTER_NAME] = versions[other][1]
                with self.assertRaisesRegex(ValueError, "shared World Settings profile"):
                    unified_world.verify_startup(pins, flags, alcohol=True, version=version)


class SharedFactoryLicensedTests(unittest.TestCase):
    def setUp(self):
        source = os.environ.get("ANNO_MULTIPLAYER_STOCK_GAME")
        food = os.environ.get("ANNO_MULTIPLAYER_COMPOSED_GAME")
        if not source or not food:
            self.skipTest("Reviewed stock and full-feature licensed inputs are unavailable.")
        self.source = Path(source)
        self.food = Path(food)

    def stock_image(self, name):
        return (self.source / name).read_bytes()

    def food_image(self, name):
        return (self.food / name).read_bytes()

    def test_three_drink_lan_and_shared_derivatives_preserve_tavern_and_huge_world_edits(self):
        from anno1503_overhaul.food_world_public import _drink_host
        from anno1503_overhaul.world_settings_multiplayer_huge import prove_huge_frame

        compiler = os.environ.get("ANNO_MULTIPLAYER_TEST_ZIG")
        if not compiler:
            self.skipTest("The reviewed native compiler is unavailable.")
        food = {name: self.food_image(name) for name in recipe._GAME_MODULES}
        for guard in (False, True):
            food[multiplayer.WORLD], _ = food06_package._build_welt_from_source(
                self.source, city_statistics_guard=guard)
            for culture in (False, True):
                inputs = _drink_host(food, Path(compiler), culture_buildings=culture, city_statistics_guard=guard)
                plan = derive_engine_plan(inputs[multiplayer.WORLD], (LEGACY / runtime.ENGINE_PLAN).read_bytes(),
                                          alcohol=True)
                with self.assertRaisesRegex(ValueError, "Culture Buildings selection"):
                    multiplayer.derive_multiplayer_modules(
                        self.source, inputs.__getitem__, self.stock_image, culture_buildings=culture)
                for shared in (False, True):
                    with self.subTest(guard=guard, culture=culture, shared=shared):
                        profile, images, calls = multiplayer.derive_multiplayer_modules(
                            self.source, inputs.__getitem__, self.stock_image, shared_factory=shared,
                            culture_buildings=culture, alcohol=True)
                        self.assertEqual(profile, "food06-city-statistics" if guard else "food06")
                        self.assertEqual(MENU_COOP_CALLS[0] in calls, not shared)
                        frame, world = images[multiplayer.FRAME], images[multiplayer.WORLD]
                        sizes = recipe._SHARED_DRINK_SIZES if shared else recipe._DRINK_SIZES
                        self.assertEqual(len(frame), sizes[multiplayer.FRAME])
                        self.assertEqual(sha256(world).hexdigest(), recipe._DRINK_WORLDS[guard])
                        self.assertEqual(len(world), recipe._DRINK_SIZES[multiplayer.WORLD])
                        before, after = runtime.PE(inputs[multiplayer.WORLD]), runtime.PE(world)
                        self.assertEqual(after.function_table(), before.function_table())
                        # The income hook, daily reset and both city save hooks must survive LAN composition.
                        for rva, size in ((0x1473C0, 5), (0xB8EEC, 6), (0xB70B0, 39), (0xB61AC, 22)):
                            self.assertEqual(after.read(rva, size), before.read(rva, size))
                        digest = sha256(frame).hexdigest()
                        self.assertEqual(prove_huge_frame(frame, digest, plan, world=world, alcohol=True)
                                         ["engine_edits"], 173)
                        with self.assertRaisesRegex(ValueError, "reviewed engine plan"):
                            prove_huge_frame(frame, digest, plan, world=world)

    def test_multiplayer_keeps_both_culture_routes_and_save_hooks(self):
        from anno1503_overhaul.culture_buildings import waterfront

        for food, read in ((False, self.stock_image), (True, self.food_image)):
            view = compose.derive_view(read("View.dll"), food_overhaul=food)
            game = waterfront.derive_game(read("AnnoGame.dll"), food_overhaul=food)
            culture_images = {"View.dll": view, "AnnoGame.dll": game}
            for shared in (False, True):
                with self.subTest(food=food, shared=shared):
                    def effective(name):
                        return culture_images[name] if name in culture_images else read(name)

                    _, overrides, calls = multiplayer.derive_multiplayer_modules(
                        self.source, effective, self.stock_image, shared_factory=shared, culture_buildings=True)
                    final = overrides.get("View.dll", view)
                    self.assertEqual(sha256(final).hexdigest(), compose.CULTURE_VIEW_SHA256[food])
                    final_game = overrides.get("AnnoGame.dll", game)
                    self.assertEqual((len(final_game), sha256(final_game).hexdigest()), waterfront.GAME_OUTPUTS[food])
                    for grid, slot in ((0xCB540, 18), (0xCB040, 30)):
                        self.assertEqual(int.from_bytes(runtime.PE(final).read(grid + 8 * slot, 4), "little"),
                                         culture_menu.SELECTOR_ID)
                    names = [name for _, _, name in calls]
                    self.assertEqual(names.count("AnnoTrialRosterPlayerName"), 5)
                    for name in ("AnnoTrialSaveProfile", "AnnoMenuReceiveSelection", "AnnoMenuResumeLocalId"):
                        self.assertEqual(names.count(name), 1)

    def test_culture_flag_requires_both_exact_derived_images(self):
        from anno1503_overhaul.culture_buildings import waterfront

        for food, read in ((False, self.stock_image), (True, self.food_image)):
            changed = {
                "View.dll": compose.derive_view(read("View.dll"), food_overhaul=food),
                "AnnoGame.dll": waterfront.derive_game(read("AnnoGame.dll"), food_overhaul=food),
            }
            for name in changed:
                with self.subTest(food=food, omitted=name):
                    def partial(module):
                        return changed[module] if module in changed and module != name else read(module)

                    with self.assertRaisesRegex(ValueError, "Culture Buildings selection"):
                        multiplayer.derive_multiplayer_modules(self.source, partial, self.stock_image,
                                                               culture_buildings=True)
            with self.subTest(food=food, culture_buildings=False):
                def effective(module):
                    return changed[module] if module in changed else read(module)

                with self.assertRaisesRegex(ValueError, "Culture Buildings selection"):
                    multiplayer.derive_multiplayer_modules(self.source, effective, self.stock_image)

    def test_default_native_derivatives_match_the_reviewed_standalone_images(self):
        for reader, expected, profile in (
            (self.stock_image, STANDALONE_STOCK, "stock"),
            (self.food_image, STANDALONE_GUARDED_FOOD, "food06-city-statistics"),
        ):
            with self.subTest(profile=profile):
                actual, images, calls = multiplayer.derive_multiplayer_modules(self.source, reader, self.stock_image)
                self.assertEqual(actual, profile)
                self.assertEqual({name: sha256(data).hexdigest() for name, data in images.items()}, expected)
                self.assertIn(MENU_COOP_CALLS[0], calls)

    def test_combined_profile_owns_factory_and_preserves_every_single_player_preimage(self):
        profile, images, calls = multiplayer.derive_multiplayer_modules(
            self.source, self.food_image, self.stock_image, shared_factory=True,
        )
        self.assertEqual(profile, "food06-city-statistics")
        self.assertNotIn(MENU_COOP_CALLS[0], calls)
        self.assertEqual(len(calls), 65)

        stock_frame, frame = runtime.PE(self.stock_image(multiplayer.FRAME)), runtime.PE(images[multiplayer.FRAME])
        site, before, _ = MENU_COOP_CALLS[0]
        self.assertEqual(frame.read(site, len(before)), before)
        self.assertEqual(frame.read(0x9E300, 8), stock_frame.read(0x9E300, 8))

        engine_plan = derive_engine_plan(self.food_image(multiplayer.WORLD), (LEGACY / runtime.ENGINE_PLAN).read_bytes())
        edits = [(row["module"], row["rva"], len(bytes.fromhex(row["before"])))
                 for row in json.loads(engine_plan)["edits"]]
        blobs = runtime.blob_metadata((LEGACY / runtime.BLOBS).read_bytes())
        edits += [(blob["module"], hook["rva"], len(hook["before"])) for blob in blobs for hook in blob["hooks"]]
        edits += [(module, rva, len(raw)) for module, _, rva, raw, _ in visibility_calls.CALLS + disasters.DISASTER_CALLS]
        edits += [(module, slot, 8) for module, hooks in (
            (multiplayer.WORLD, visibility_hooks.HOOKS), (multiplayer.DISPLAY, visibility_hooks.RENDER_HOOKS),
            (multiplayer.FRAME, visibility_hooks.CONTROL_HOOKS),
        ) for slot, _, _ in hooks]
        edits += [(module, slot, 8) for module, slot, *_ in visibility_hooks.IMPORT_HOOKS]
        self.assertEqual(len(edits), 218)

        original = {name: runtime.PE(self.food_image(name)) for name in {entry[0] for entry in edits}}
        derived = {name: runtime.PE(data) for name, data in images.items()}
        for module, rva, length in edits:
            with self.subTest(module=module, rva=hex(rva)):
                current = derived.get(module, original[module])
                self.assertEqual(current.read(rva, length), original[module].read(rva, length))

    def test_transcribed_factory_proof_rejects_a_changed_original_import_cell(self):
        frame = self.stock_image(multiplayer.FRAME)
        image = runtime.PE(frame)
        changed = bytearray(frame)
        changed[image.offset(0x9E300, 8)] ^= 1
        with self.assertRaisesRegex(ValueError, "reviewed call and IAT preimage"):
            multiplayer._prove_shared_factory(bytes(changed), MENU_COOP_CALLS[0], image.read(0x9E300, 8))
