"""Three-drink selection, UI, and reversible installation with or without Culture Buildings."""

from hashlib import sha256
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anno1503_overhaul import alcohol, alcohol_resources as resources, filesystem
from anno1503_overhaul import food06_package, food_artwork as art, food_launch, food_world_policy
from anno1503_overhaul import installer, legacy_adapter, profile

FOOD = Path(os.environ.get("ANNO_ALCOHOL_FOOD", ROOT / ".local/game-copies/Food 0.6 Development"))
STOCK = FOOD / "GrandOverhaul_Backup_v1" / "before"


def selection():
    selected = profile.default_profile()
    selected["features"] = {key: key == "food_overhaul" for key in selected["features"]}
    return selected


class SelectionAndLabels(unittest.TestCase):
    def test_artwork_has_detailed_transparent_foregrounds_at_both_native_sizes(self):
        for width, side in ((50, 43), (39, 33)):
            sheet = resources._artwork(width)
            self.assertEqual(sheet["side"], side)
            for name in ("vodka", "beer", "rum"):
                with self.subTest(width=width, drink=name):
                    item = sheet[name]
                    palette = bytes.fromhex(item["palette_rgba"])
                    indices = bytes.fromhex(item["pixels"])
                    self.assertEqual(len(indices), side * side)
                    self.assertLess(max(indices), len(palette) // 4)
                    colors = {palette[i*4:i*4+4] for i in indices}
                    self.assertIn(0, {color[3] for color in colors})
                    self.assertGreater(len({c[:3] for c in colors if c[3] > 180}), 180)

    def test_only_matching_artwork_is_accepted_for_each_tavern_version(self):
        # Exact texture hashes from the two original dev.1 installation journals.
        original = {
            "ToolGfx/fenster.tex": ("3b36c27bac2cbabc52a21597a1e11c6cf442fdc108335895a8d9e45697242002",
                                    "38eecf61f5e2e65093db6f166a2226f5298eb72db095639067d7a87abbdb3325"),
            "ToolGfx/fenster8.tex": ("5cbfdfffd922307fb0fcdec954436804ba62e546a86fd0ae3e7c205229833ead",
                                     "e64fb16160e8b82f07741bfb89ecc210a1b6c5954e1670e6d4368a80cf35cb11"),
            "Languages/Nl/ToolGfx/fenster.tex": ("87d10aacddd87114e8f94ac3d28b916af3e6e20d96d1041133703a46ffb5a022",
                                                 "3f5e9ac053ecdbd3308f5165c1d6f5d09c9866af48efb14f0065acb37d722118"),
        }
        previous = {
            "ToolGfx/fenster.tex": (
                "35ed08d3e00c5d834f8375ed2000c1c7d0872b211379f67eff8379247107fc43",
                "e94ef465dd617c373cbf64d23b16eb049b5ef456d4325b5db55b32ad0cf37d62",
            ),
            "ToolGfx/fenster8.tex": (
                "be3026488f68da4c1a016d24b14ef0676aa80a7ac53e0827142bfdbb903fc3dc",
                "1d391b2b0f113b6d1b35f41cebfca95238c00c2f20021659b21e7b2ce7014140",
            ),
            "Languages/Nl/ToolGfx/fenster.tex": (
                "7a6e6fbe2b5806625ce7535dcfe37e89d43c0427d1d80b54790d5a0f65a51cef",
                "d62b2190d76ca5932d685f01a99115305b3f32f3d0b54c09d269d99dc8d2404d",
            ),
        }
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / "Languages/Nl").mkdir(parents=True)
            for culture in (False, True):
                chosen = selection()
                chosen["features"]["culture_buildings"] = culture
                inputs = alcohol.file_policy(root, culture_buildings=culture, version="0.1.0-dev.7.4")
                current = {name: pin["after_sha256"] for name, pin in inputs.items()}
                priced_inputs = alcohol.file_policy(root, culture_buildings=culture)
                priced = {name: pin["after_sha256"] for name, pin in priced_inputs.items()}
                earlier = alcohol.file_policy(root, culture_buildings=culture, version="0.1.0-dev.8")
                prior_panel = {name: pin["after_sha256"] for name, pin in earlier.items()}
                preview_changes = {"View.dll"}
                if culture:
                    preview_changes.update(alcohol._PREVIEW_CULTURE_FILES)
                self.assertEqual({name for name in priced if priced[name] != prior_panel[name]}, preview_changes)
                self.assertEqual({name for name in priced if priced[name] != current[name]},
                                 {"Data/BGruppen.dat", "View.dll", "AnnoWelt.dll"})
                first = current | {name: pins[int(culture)] for name, pins in original.items()}
                first["AnnoWelt.dll"] = "9135c8f97ea95652e578920bc31aeeaac72996347b25a75017d461d3cfdd983f"
                first["View.dll"] = ("12d86ce33fdb738b28a1a2a4f7673f5da2c84fe71c923a6958d7da4704d11ca4" if culture
                                     else "896d6357c9ac8393a91551e7f0260e47900c5972c6c36789244db1f04c430e7b")
                sixth = current | {name: pair[int(culture)] for name, pair in previous.items()}
                sixth["View.dll"] = ("b526bdbba9a59f7552b5d3ed512b9eaf9f08d1ceb295416addac04058676f8c3" if culture
                                     else "bb66804bae1f1ac6e78bd2d6a851a887b2ff5b18b8bfca21eea274d83e1df64c")
                second = sixth | {
                    "View.dll": first["View.dll"],
                    "AnnoWelt.dll": "45e2bfc7aa8de5247f74c82a181c09c5308492d66b6e4e987ba8eeeae8acd788",
                }
                third = sixth | {
                    "View.dll": ("36050f685179439277c94784a37ca69af68dcd5d49a41094efaf1f0a38e869ab" if culture
                                 else "e5fe15a5b912eb3f9bb93c67649a0c52d927ad6e5882df8f3feee666d9b94949"),
                    "AnnoWelt.dll": "8e8a4092bcc4e715315b9cb90ccd867e1de99026362c6275b8cae4ce28bed2a3",
                }
                fourth = third | {
                    "View.dll": ("2c30dbf7c7168112398035da7fd6e49cd64a1bf66d566c2c9ecc12935ca3d1fd" if culture
                                 else "d4ee75ac60a45e659aab0e613f0eb71dedfe5b8c7177b3d54a3879de8d84f513"),
                }
                fifth = sixth | {
                    "View.dll": ("8380d66107c554f87292e872ede149666e0d8f0a4c35337802b69ceda65680cf" if culture
                                 else "6756b29d6208a16cb44460afb9ac68db743d4d64a5fc7744dd1621089b2accbb"),
                    "AnnoWelt.dll": "4931898b7a87f3fe1a8021a39202fbc14cd4aab61966fbe3e823d5d7eb34e8d2",
                }
                seventh = current | {
                    "View.dll": ("7c98bd9858af2f62c7526b6bb87b5e94c9c5f66c02158eb86e64e14e63f92fd7" if culture
                                 else "f6ce6decde203fb7eee73b4711e377baa47ecf0a008e659318c1b1c76b61da83"),
                }
                first_fix = current | {
                    "View.dll": ("0d3965dd30e8f9c5e17abe6bc098496ff2416a0f615d3efa4d382017c70afa88" if culture
                                 else "3bef3653c50cecf2ec345f869d8d6bbfeb796abde6a3ecc5a19f53966cd75a14"),
                }
                second_fix = current | {
                    "View.dll": ("2f09d3120ba5a26a15fee71fcaa73237e206462c3cb8330d83aae63e8186482b" if culture
                                 else "a0b4ad13cbb232af97650502618dba237ab2c7dc06a3dce96fe480a5f18df1a7"),
                }
                third_fix = current | {
                    "View.dll": ("f14e561c7cfd0ab4dcde9ab125a45730a5dfbeb72fc81bec0f35f59c602a5316" if culture
                                 else "92503915ded02bd02ebd96e20cbf0e9068debd74f0f1efbe5c2ddad02d81d4f2"),
                }
                builds = {"0.1.0-dev.1": first, "0.1.0-dev.2": second,
                          "0.1.0-dev.3": third, "0.1.0-dev.4": fourth,
                          "0.1.0-dev.5": fifth, "0.1.0-dev.6": sixth, "0.1.0-dev.7": seventh,
                          "0.1.0-dev.7.1": first_fix, "0.1.0-dev.7.2": second_fix,
                          "0.1.0-dev.7.3": third_fix, "0.1.0-dev.7.4": current,
                          "0.1.0-dev.8": prior_panel, "0.1.0-dev.8.1": priced}
                self.assertEqual(alcohol.VERSION, "0.1.0-dev.8.1")
                self.assertEqual({name for name in current if current[name] != third_fix[name]}, {"View.dll"})
                self.assertEqual({name for name in current if current[name] != seventh[name]}, {"View.dll"})
                self.assertEqual({name for name in current if current[name] != sixth[name]},
                                 {"View.dll", *previous})
                self.assertEqual({name for name in sixth if sixth[name] != fifth[name]}, {"View.dll"})
                self.assertEqual({name for name in sixth if sixth[name] != fourth[name]},
                                 {"View.dll", "AnnoWelt.dll"})
                for version, accepted in builds.items():
                    record = dict(profile=chosen, food_version=food06_package.VERSION, alcohol_version=version)
                    pins = {alcohol.VERSION: priced_inputs, "0.1.0-dev.8": earlier}.get(version, inputs)
                    edits = {name: dict(pins[name], name=name, existed=True, after_sha256=digest)
                             for name, digest in accepted.items()}
                    journal = dict(edits=list(edits.values()))
                    self.assertEqual(alcohol.verify_installation(root, root, record, journal), accepted)
                    for name, digest in accepted.items():
                        for mismatch in {build[name] for build in builds.values()} - {digest}:
                            with self.subTest(culture=culture, version=version, name=name), \
                                    patch.dict(edits[name], after_sha256=mismatch), self.assertRaises(ValueError):
                                alcohol.verify_installation(root, root, record, journal)

    def test_pre_housing_tavern_preview_cannot_mix_old_and_new_culture_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / "Languages/Nl").mkdir(parents=True)
            chosen = selection()
            chosen["features"]["culture_buildings"] = True
            record = dict(profile=chosen, food_version=food06_package.VERSION, alcohol_version=alcohol.VERSION)
            latest = alcohol.file_policy(root, culture_buildings=True)
            prior = alcohol.file_policy(root, culture_buildings=True, version="0.1.0-dev.8")
            prior["View.dll"]["after_sha256"] = "3c79f5696f188ecf3e3ab21e2efa9d51d1c73710c5544feed2bc6757cb531952"
            edits = {name: dict(pin, name=name, existed=True) for name, pin in prior.items()}
            journal = dict(edits=list(edits.values()))
            self.assertEqual(alcohol.verify_installation(root, root, record, journal),
                             {name: pin["after_sha256"] for name, pin in prior.items()})
            for name in ("View.dll", "Anlagen.dat", "Languages/Nl/Texte.dat"):
                with self.subTest(name=name), patch.dict(edits[name], latest[name]), self.assertRaises(ValueError):
                    alcohol.verify_installation(root, root, record, journal)

    def test_combined_copy_uses_the_launcher_that_checks_both_features(self):
        chosen = selection()
        chosen["features"]["culture_buildings"] = True
        record = dict(status="installed", profile=chosen, food_version=food06_package.VERSION,
                      launch_mode="singleplayer")
        self.assertEqual(installer.installed_launch_kind(record), "culture")
        record["alcohol_version"] = alcohol.VERSION
        self.assertEqual(installer.installed_launch_kind(record), "food06")

    def test_old_source_command_uses_the_same_default_food_selection(self):
        for command in ("check_install", "install"):
            for culture in (False, True):
                argv = ["--source", "original", "--copy", "test"]
                if command == "install":
                    argv.append("--install")
                if culture:
                    argv.append("--culture-buildings")
                with self.subTest(command=command, culture=culture), patch.object(installer, command) as build, \
                        patch("builtins.print"):
                    self.assertEqual(alcohol.main(argv), 0)
                    self.assertNotIn("alcohol", build.call_args.kwargs)
                    features = build.call_args.args[2]["features"]
                    self.assertEqual(features, dict(selection()["features"], culture_buildings=culture))

    def test_frozen_food_verifier_requires_the_selected_guard_and_exact_journal(self):
        chosen = selection()
        record = dict(profile=chosen, food_version=food06_package.VERSION, alcohol_version=alcohol.VERSION)
        with patch.object(sys, "frozen", True, create=True), \
                patch.object(alcohol.vanilla, "installed_locales", return_value=("Nl",)):
            files = alcohol.file_policy(ROOT)
            guarded = alcohol.file_policy(ROOT, city_statistics_guard=True)
            self.assertEqual({name for name in files if files[name] != guarded[name]}, {"AnnoWelt.dll"})
            journal = dict(edits=[dict(entry, existed=True, name=name) for name, entry in files.items()])
            self.assertEqual(alcohol.verify_installation(ROOT, ROOT, record, journal)["AnnoWelt.dll"],
                             alcohol.alcohol_tavern.WELT_SHA256)
            for overrides in ({"food_version": installer.FOOD05_VERSION}, {"city_statistics_guard": True},
                              {"alcohol_version": "unknown"}, {"profile": {"features": {"food_overhaul": False}}}):
                with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                    alcohol.verify_installation(ROOT, ROOT, dict(record, **overrides), journal)
            with patch.dict(journal["edits"][0], after_size=1), self.assertRaises(ValueError):
                alcohol.verify_installation(ROOT, ROOT, record, journal)
            journal["edits"].append({"name": "unexpected"})
            with self.assertRaises(ValueError):
                alcohol.verify_installation(ROOT, ROOT, record, journal)

    def test_six_locales_keep_all_other_labels(self):
        for language, words in resources._NAMES.items():
            for newline in (b"\n", b"\r\n"):
                with self.subTest(language=language, newline=newline):
                    weapon = [str(n).encode() for n in range(46, 54)]
                    consumer = [str(n).encode() for n in range(26, 41)]
                    before = newline.join([b"[WARE_WAFFEN]", *weapon, b"[WARE_BEDARF]",
                                            *consumer, b"", b"[OTHER]", b"Alcohol", b""])
                    vodka, beer, rum = [word.encode("cp1252") for word in words]
                    after = resources.labels(language, before)
                    consumer[3] = vodka
                    self.assertEqual(after, newline.join(
                        [b"[WARE_WAFFEN]", *weapon, beer, rum, b"[WARE_BEDARF]",
                         *consumer, b"", b"[OTHER]", b"Alcohol", b""]))
                    for invalid in (before + before, after, before.replace(b"WARE_BEDARF", b"MISSING")):
                        with self.assertRaises(ValueError):
                            resources.labels(language, invalid)

    def test_incomplete_edits_refused(self):
        with patch.object(alcohol, "_policy", return_value=({"View.dll": {}}, {})):
            with self.assertRaisesRegex(ValueError, "complete Food"):
                alcohol.compose(ROOT, ROOT, (), compiler_path=ROOT)

    def test_unexpected_or_duplicate_sprite_groups_refused(self):
        entry = b'Access: "WARENICONS_BEDARF"\nSegments: 15, 1\n'
        complete = entry + entry.replace(b'BEDARF"', b'BEDARF_GREY"')
        self.assertEqual(resources.icon_definitions(complete), complete.replace(b"15", b"17"))
        for invalid in (entry, complete + entry, complete.replace(b"15", b"17")):
            with self.assertRaises(ValueError):
                resources.icon_definitions(invalid)


@unittest.skipUnless((FOOD / "ToolGfx/fenster8.tex").is_file(), "Requires a local Food 0.6 fixture")
class InventorySprites(unittest.TestCase):
    def test_three_distinct_drinks_in_both_states_and_both_resolutions(self):
        for name in ("ToolGfx/fenster", "ToolGfx/fenster8", "Languages/Nl/ToolGfx/fenster"):
            original_index = (FOOD / (name+".inc")).read_bytes()
            original_texture = (FOOD / (name+".tex")).read_bytes()
            index, texture = resources.sprites(original_index, original_texture)
            self.assertEqual(sha256(index).hexdigest(), alcohol._RESOURCES[name+".inc"])
            self.assertEqual(sha256(texture).hexdigest(), alcohol._RESOURCES[name+".tex"])
            old_access, old_frames = dict(art._access(original_index)), art._frames(original_texture)
            access, frames = dict(art._access(index)), art._frames(texture)
            size = 39 if name.endswith("fenster8") else 50
            chroma = {}
            for key, summary in (("WARENICONS_BEDARF", art.SUMMARY_ACCESS),
                                 ("WARENICONS_BEDARF_GREY", art.SUMMARY_GREY_ACCESS)):
                first = access[key]
                pixels = [art._decode(frames[first+i])[2] for i in (0, 3, 15, 16)]
                self.assertEqual(len(set(map(tuple, pixels))), 4)
                native = old_frames[old_access[summary]]
                for slot, drink in ((3, "vodka"), (15, "beer"), (16, "rum")):
                    with self.subTest(atlas=name, row=key, drink=drink):
                        value = self.foreground_chroma(texture, frames[first+slot], native, size, drink)
                        if summary == art.SUMMARY_ACCESS:
                            chroma[drink] = value
                        else:
                            # The native disabled palette retains some color.
                            self.assertTrue(0.2 * chroma[drink] < value < 0.4 * chroma[drink])
            self.assertEqual(access["WARENICONS_BEDARF_GREY"]-access["WARENICONS_BEDARF"], 17)
            self.assertEqual(access["WARENICONS_BAUMATERIAL"]-access["WARENICONS_BEDARF_GREY"], 17)
            with self.assertRaises(ValueError):
                resources.sprites(index, texture)

    def foreground_chroma(self, texture, frame, native, size, drink):
        width, height, pixels = art._decode(frame)
        self.assertEqual((width, height), (size, size))
        original = art._decode(native)[2]
        border = 3 if size == 50 else 2
        edge = [i for i in range(size**2)
                if min(i % size, size - 1 - i % size, i // size, size - 1 - i // size) < border]
        self.assertEqual([pixels[i] for i in edge], [original[i] for i in edge])
        palette_id = art._parts(frame)["HEAD"][4:6]
        self.assertEqual(palette_id, art._parts(native)["HEAD"][4:6])
        _, palette = art._palette(texture, int.from_bytes(palette_id, "little"))
        # Count only the opaque foreground so the native plate, shadow and
        # beveled border cannot make a flat icon appear detailed.
        sheet = resources._artwork(size)
        side = sheet["side"]
        inset = (size - side) // 2
        alpha = bytes.fromhex(sheet[drink]["palette_rgba"])[3::4]
        positions = [(inset + i // side) * size + inset + i % side
                     for i, index in enumerate(bytes.fromhex(sheet[drink]["pixels"])) if alpha[index] > 175]
        colors = [palette[pixels[i]] for i in positions]
        self.assertGreaterEqual(len(set(colors)), 50)
        return sum(max(rgb) - min(rgb) for rgb in colors) / len(colors)


@unittest.skipUnless(os.environ.get("ANNO_TEST_TAVERN_INSTALL") == "1",
                     "Optional private installer transaction with a fresh temporary fixture")
class AlcoholTransaction(unittest.TestCase):
    def test_stock_to_three_drinks_and_back(self):
        self.install_round_trip(culture=False)

    def test_stock_to_three_drinks_and_both_culture_menus_and_back(self):
        try:
            import PIL
        except ImportError:
            self.skipTest("The optional Culture Buildings installer needs Pillow.")
        self.install_round_trip(culture=True)

    def test_stock_to_three_drinks_and_bug_fixes_and_back(self):
        self.install_round_trip(culture=False, fixes=True)

    def install_round_trip(self, *, culture, fixes=False):
        # Only the input files used by Food and the startup verifier are
        # copied. No live game or existing installation is touched.
        with tempfile.TemporaryDirectory(prefix="anno-alcohol-check-") as temp:
            folder = Path(temp).resolve()
            source, copy = folder/"stock", folder/"copy"
            shutil.copytree(STOCK, source)
            for name in ("Anno1503.exe", "AnnoScene.dll"):
                shutil.copyfile(FOOD / name, source / name)
            if fixes:
                from anno1503_overhaul import ambient_sound, bug_fixes
                quests = bug_fixes.king_of_ore_assets(FOOD)
                sounds = ambient_sound.ambient_sound_assets(FOOD, (q.locale for q in quests))
                for name in [*(q.quest_path for q in quests), *(q.scene_path for q in quests),
                             *(s.path for s in sounds)]:
                    (source/name).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(FOOD/name, source/name)
            chosen = selection()
            chosen["features"]["culture_buildings"] = culture
            chosen["features"]["bug_fixes"] = fixes
            # The temporary stock fixture has no running processes. Never
            # interact with live sessions or use an existing copy as a target.
            with patch.object(installer, "_workspace", return_value=folder), \
                    patch.object(installer, "require_game_closed"):
                plan = installer.check_install(source, copy, chosen)
                self.assertEqual(plan["alcohol_version"], alcohol.VERSION)
                self.assertFalse(copy.exists())
                record = installer.install(source, copy, chosen, package=Path(plan["package_root"]))
            self.assertEqual(record["alcohol_version"], alcohol.VERSION)
            journal = legacy_adapter.read_manifest(copy)
            policy = alcohol.verify_installation(source, copy, record, journal)
            self.assertEqual(len(policy), 21)
            for name, digest in policy.items():
                self.assertEqual(filesystem.file_sha(copy/name), digest)
            verified = food_launch.verify_food06_installation(copy)
            self.assertEqual(verified["copy_root"], copy)
            with patch.object(food_launch, "launch_food06") as launch:
                installer.launch_installed_game(copy)
                launch.assert_called_once_with(copy, progress=None)
            self.assertEqual(installer.installed_launch_kind(record), "food06")
            self.assertIs(record["profile"]["features"]["culture_buildings"], culture)
            other = selection()
            other["features"]["culture_buildings"] = not culture
            other["features"]["bug_fixes"] = fixes
            with self.assertRaises(ValueError):
                alcohol.verify_installation(source, copy, dict(record, profile=other), journal)
            if culture:
                for name in ("AnnoGame.dll", "View.dll", "AnnoWelt.dll"):
                    self.assertEqual(verified["copy_inputs"]["native_sha256"][name], policy[name])
                if os.name == "nt":
                    source_probe, copy_probe = food_launch._make_probes(verified)
                    source_probe.close()
                    copy_probe.close()
                # The overlap must be backed up once, using completed archives
                # rather than the smaller Food data regions.
                self.assertTrue(all(entry["offset"] is None for entry in journal["edits"]))
                self.assertTrue(all(policy[name] != alcohol.alcohol_data.OUTPUT_SHA256[name]
                                    for name in ("AnnoGame.dll", "Anlagen.dat", "Anlagen.classic", "Anlagen.addon")))
            with self.assertRaises(ValueError):
                alcohol.verify_installation(source, copy, record, dict(journal, edits=journal["edits"][:-1]))
            with patch.object(installer, "require_game_closed"):
                installer.restore(copy)
            self.assertEqual(filesystem.read_copy_marker(copy)["phase"], "restored")
            for entry in journal["edits"]:
                self.assertEqual(filesystem.file_sha(copy/entry["name"]), entry["before_sha256"])
            for name, pin in food_world_policy.FOOD_FILES.items():
                self.assertEqual(filesystem.file_sha(copy/name), pin["before_sha256"])
                self.assertEqual(filesystem.file_sha(source/name), pin["before_sha256"])
