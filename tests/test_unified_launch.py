"""Verify the owned launch boundary and both planners without running Anno."""

import ctypes
import os
from pathlib import Path
from struct import unpack
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from anno1503_overhaul import installer, multiplayer_recipe as recipe, unified_launch as launch
from anno1503_overhaul import multiplayer_menu_world as menu_world
from anno1503_overhaul.frozen_runner import verify_retained_worker
from anno1503_overhaul.multiplayer_menu_entry import _managed_config
from anno1503_overhaul.multiplayer_menu_world import WORLD_RUNTIME
from anno1503_overhaul.world_options_snapshot import SETTINGS_FORMAT, SETTINGS_FIELDS, SNAPSHOT_SIZE, decode
from anno1503_overhaul.world_settings_multiplayer_native import _load_preview_runtime, build_start_plan
from test_world_options_planner import settings


class SharedLaunch(unittest.TestCase):
    def test_only_the_freshly_started_child_is_activated_and_never_retried(self):
        for fail in (True, False):
            with self.subTest(failed_activation=fail), TemporaryDirectory() as folder:
                root = Path(folder).resolve()
                inputs = {name: "expected" for name in recipe._GAME_MODULES | {recipe.ADAPTER_NAME}}
                metadata = dict(schema=1, native_sha256=inputs, profile_sha256="expected", unified_world=True)
                marker = dict(phase="installed", source_root=str(root))
                child = Mock(pid=503)
                probes = Mock(), Mock()
                activation = Mock(side_effect=RuntimeError("activation incomplete") if fail else None)
                with (patch.object(recipe.food_launch, "_require_source_host"),
                      patch.object(recipe, "require_game_closed"),
                      patch.object(recipe, "safe_child", return_value=root),
                      patch.object(recipe, "read_copy_marker", return_value=marker),
                      patch.object(recipe, "file_sha", return_value="expected"),
                      patch.object(recipe.beta_inputs, "verify_beta_source",
                                   return_value={"source_native_sha256": inputs}),
                      patch.object(recipe.food_launch, "_make_probes", return_value=probes),
                      patch.object(recipe.food_launch, "find_registered_uri", return_value="registered"),
                      patch.object(launch, "prepare_activation", return_value=activation),
                      patch.object(recipe, "start_game", return_value=child) as start):
                    if fail:
                        with self.assertRaisesRegex(RuntimeError, "activation incomplete"):
                            recipe.launch_multiplayer(root, metadata, "worker")
                    else:
                        self.assertIs(recipe.launch_multiplayer(root, metadata, "worker"), child)
                    start.assert_called_once()
                    self.assertEqual(start.call_args.kwargs["menu_worker"], "worker")
                    activation.assert_called_once_with(child, probes[1])
                    for probe in probes:
                        probe.close.assert_called_once()

    @unittest.skipUnless(os.name == "nt", "Windows activation dependencies")
    def test_legacy_activation_closure_uses_managed_identity(self):
        tx = launch._transaction()
        self.assertIn("WorldSettingsInstallTestHooks", tx["REQUIRED"])
        self.assertIn("confirm_menu", tx["main"].__code__.co_names)
        self.assertIn("managed_specification", tx["main"].__code__.co_names)


@unittest.skipUnless(os.name == "nt" and os.environ.get("ANNO_UNIFIED_GAME"),
                     "Set ANNO_UNIFIED_GAME to a prepared shared copy")
class InstalledSharedWorld(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ["ANNO_UNIFIED_GAME"]).resolve(strict=True)
        record = installer._read_install(self.root)
        self.assertEqual(installer.installed_launch_kind(record), "unified")
        self.worker = record.get("launcher_runtime")
        installer._verify_journal(self.root)
        self.activate = launch.prepare_activation(self.root, record["multiplayer"])
        self.runtime = self.root / WORLD_RUNTIME
        self.pin = _managed_config(self.root)[0]["world_pin"]

    def test_owned_menu_rejects_extra_process_and_changed_creation_time(self):
        child, probe = Mock(pid=1503), Mock()
        child.poll.return_value = None
        probe.processes.return_value = [1503, 1504]
        with self.assertRaisesRegex(RuntimeError, "process changed"):
            self.activate(child, probe)
        probe.processes.return_value = [1503]
        probe.inspect.return_value = dict(pid=1503, process_creation_time=708, state="menu",
                                          menu_proof_verified=True, hwnd=45, frame_pointer=900)
        # Substitute the guarded transaction, never open any process in the fixture.
        config = _managed_config(self.root)[0]
        tx = launch._transaction()
        tx["main"] = lambda: tx["confirm_menu"](1503, 709)
        with patch.object(launch, "_transaction", return_value=tx):
            start = launch.prepare_activation(self.root, installer._read_install(self.root)["multiplayer"])
            with self.assertRaisesRegex(RuntimeError, "verified game menu changed"):
                start(child, probe)
        self.assertEqual(tx["verify"](None)["runtime_sha256"], config["world_pin"])

    def test_single_player_multiplayer_and_back_in_one_library(self):
        library = _load_preview_runtime(self.runtime, self.pin)

        def single():
            options = settings(worldSize=1024, mapSeed=3719, cultures=0, factions=0)
            error, snapshot = ctypes.create_string_buffer(512), ctypes.create_string_buffer(SNAPSHOT_SIZE)
            self.assertEqual(library.WorldSettingsBuildPlan(ctypes.byref(options), options.mapSeed,
                                                           error, len(error)), 1, error.value)
            self.assertEqual(library.WorldSettingsCopyPreviewSnapshot(snapshot), SNAPSHOT_SIZE)
            self.assertEqual(decode(snapshot.raw)["state_name"], "ready")
            return snapshot.raw

        baseline = single()
        for width in (1024, 2048):
            options = settings(worldSize=width, mapSeed=3829, cultures=0, factions=0, aiCount=1, mapVisibility=2)
            values = dict(zip(SETTINGS_FIELDS, unpack(SETTINGS_FORMAT, bytes(options)), strict=True))
            network = build_start_plan(self.runtime, self.pin, values, allow_huge=True)
            self.assertEqual(len(network[1]), 4)
            self.assertEqual(single(), baseline)
            self.assertEqual(build_start_plan(self.runtime, self.pin, values, allow_huge=True), network)
            self.assertEqual(single(), baseline)

    # Match the packaged worker when it imports its verified catalogue helpers.
    @patch("sys.dont_write_bytecode", True)
    def test_installed_host_and_guest_rebuild_the_same_populated_world(self):
        if not self.worker:
            self.skipTest("Requires a packaged installation with its retained worker")
        options = dict(
            catalogue_root=verify_retained_worker(self.worker).parent,
            resolve_starts=menu_world.start_resolver(self.root, self.pin, allow_huge=True),
            allow_huge=True, allow_unexplored=True, allow_reveal_activity=True,
            allow_ai=True, allow_peaceful_ai=True, allow_disasters=True, allow_cultures=True,
            allow_factions=True, allow_faction_activity=True,
        )
        # Use the installed sources, but publish both peers' match files only
        # in temporary directories, even if the managed game is running.
        publish = menu_world._generated

        def files(root):
            return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}

        for width in (1024, 2048):
            with self.subTest(width=width), TemporaryDirectory() as folder:
                host, guest = (Path(folder).resolve() / seat for seat in ("host", "guest"))
                for root in (host, guest):
                    (root / "Scenes").mkdir(parents=True)
                plan = settings(worldSize=width, mapSeed=3829, aiCount=1, mapVisibility=2)
                values = dict(zip(SETTINGS_FIELDS, unpack(SETTINGS_FORMAT, bytes(plan)), strict=True))
                snapshot, _ = options["resolve_starts"](values)
                with patch.object(menu_world, "_generated", lambda _, *args: publish(host, *args)):
                    sent = menu_world.make_world(self.root, snapshot, **options)
                with patch.object(menu_world, "_generated", lambda _, *args: publish(guest, *args)):
                    altered = dict(sent.offer, artifact_sha256="0" * 64)
                    with self.assertRaisesRegex(ValueError, "differs from the host"):
                        menu_world.receive_world(self.root, altered, **options)
                    self.assertFalse(files(guest))
                    received = menu_world.receive_world(self.root, sent.offer, **options)
                self.assertEqual(sent, received)
                output = files(host)
                self.assertEqual({p.suffix for p in output}, {".sze", ".scp"})
                self.assertEqual(output, files(guest))
