"""Headless entry used exclusively by the running native multiplayer menu."""
from __future__ import annotations

from collections.abc import Mapping
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import re
from struct import Struct, error as StructError
import sys

from .filesystem import checked_path, file_sha, read_copy_marker, relative_name, safe_child
from .lan_identity import load_player, set_player_name
from .lan_preflight import STOCK_INPUTS, game_fingerprint
from .lan_room import LanRoomError
from .multiplayer_menu_worker import LAN_PLAYER_LIMIT, NATIVE_PLAN_SIZE, MenuAction, MenuRequest, pair_menu_request
from .multiplayer_menu_world import (
    WORLD_MARKER, WORLD_RUNTIME, make_world, receive_world, require_runtime, select_world, start_resolver,
)
from .world_options_snapshot import (
    ECON_FIELDS, ECON_SNAPSHOT_SIZE, GEO_FIELDS, GEO_SNAPSHOT_SIZE, ROWS_OFFSET, SNAPSHOT_SIZE, decode,
    LIVING_FIELDS, LIVING_SNAPSHOT_SIZE,
)
from .world_settings_multiplayer_scene import multiplayer_disaster_guid
from .world_settings_multiplayer_faction_activity import MULTIPLAYER_FREQUENCY_AI_SHA256
from .world_settings_multiplayer_native import (
    supports_faction_frequency, supports_peaceful_ai, supports_populated_cultures, supports_populated_factions,
)
from .world_settings_multiplayer import FEATURE
from .world_runtime_build import STOCK_SHA256
from .vanilla import LOCALES


_REQUEST = Struct(f"<IIQQQ32s16s16sIIII{SNAPSHOT_SIZE}s")
_REPLY = Struct(f"<II{NATIVE_PLAN_SIZE}sQ32sII256s{SNAPSHOT_SIZE}s32s")
# The installed menu adapter echoes a fixed, opaque 6016-byte field between
# preview and host. Keep both seed words and the original settings verbatim.
# Geography values fit in signed shorts. Keep economy words full width,
# including custom gold up to 100000. Peers receive the native bytes.
_PREVIEW_HEADER = Struct("<8s32s")
_PREVIEW_FORMATS = {
    size: (tag, Struct(f"<{ROWS_OFFSET}s{len(GEO_FIELDS)}i{tail}" + "11I" * 128),
           Struct(f"<{ROWS_OFFSET}s{len(GEO_FIELDS)}h{tail}" + "6H3I2H" * 128))
    for size, tag, tail in ((GEO_SNAPSHOT_SIZE, b"WSGEO2\0\0", ""),
                            (ECON_SNAPSHOT_SIZE, b"WSECO3\0\0", f"{len(ECON_FIELDS)}i"),
                            (LIVING_SNAPSHOT_SIZE, b"WSLIV4\0\0", f"{len(ECON_FIELDS)+len(LIVING_FIELDS)}i"))
}
_DISASTER_SETTINGS = Struct("<4I16s")
_STOCK_DISPLAY = "3cfc150fde93b572dd06ff375454792b844f1d7aab62a65c034230df64356eb2"
MANAGED_CONFIG = "AnnoGrandMenuRuntime/profile.json"
_FEATURES = {"lan_multiplayer", "world_settings", "food_overhaul", "bug_fixes", "culture_buildings"}
_WORLD_OPTIONS = {"visibility", "huge", "stock_ai", "disasters", "factions", "cultures"}
_STOCK_ORIGINALS = {name.casefold(): digest for name, digest in STOCK_INPUTS.items()}
_STOCK_ORIGINALS["annodisplay.dll"] = _STOCK_DISPLAY
_LOCALIZED_DISPLAY = {
    f"languages/{locale.casefold()}/{asset}"
    for locale in LOCALES
    for asset in ("texte.dat", "toolgfx/fenster.inc", "toolgfx/fenster.tex")
}


def _menu_preview(snapshot: bytes) -> bytes:
    """Keep the original adapter ABI, including legacy previews as-is."""
    if len(snapshot) == SNAPSHOT_SIZE:
        return snapshot
    if len(snapshot) not in _PREVIEW_FORMATS:
        raise ValueError("Unsupported multiplayer preview size.")
    tag, full, short = _PREVIEW_FORMATS[len(snapshot)]
    if _PREVIEW_HEADER.size + short.size > SNAPSHOT_SIZE:
        raise ValueError("World Settings preview exceeds the menu field limits.")
    try:
        body = short.pack(*full.unpack(snapshot))
    except StructError as exc:
        raise ValueError("World Settings preview exceeds the menu field limits.") from exc
    header = _PREVIEW_HEADER.pack(tag, sha256(snapshot).digest())
    return (header + body).ljust(SNAPSHOT_SIZE, b"\0")


def _full_preview(field: bytes) -> bytes:
    if len(field) != SNAPSHOT_SIZE:
        raise ValueError("Invalid multiplayer menu preview length.")
    tag, digest = _PREVIEW_HEADER.unpack_from(field)
    layout = next((entry for entry in _PREVIEW_FORMATS.values() if entry[0] == tag), None)
    if layout is None:
        return field
    _, full, short = layout
    end = _PREVIEW_HEADER.size + short.size
    if end > SNAPSHOT_SIZE or any(field[end:]):
        raise ValueError("Invalid multiplayer menu preview padding.")
    snapshot = full.pack(*short.unpack_from(field, _PREVIEW_HEADER.size))
    if sha256(snapshot).digest() != digest:
        raise ValueError("The chosen World Settings preview changed. Please select it again.")
    return snapshot


def _text(raw: bytes) -> str:
    word, end, padding = raw.partition(b"\0")
    if not end or any(padding) or any(not 32 <= char <= 126 for char in word):
        raise ValueError("Invalid multiplayer menu text.")
    return word.decode("ascii")


def _owner(pid: int, creation: int, window: int, dialog: int, executable: Path) -> None:
    """Use Windows-owned process identity and the exact modal owner each time."""
    import ctypes as c
    from ctypes import wintypes as w

    kernel = c.WinDLL("kernel32", use_last_error=True)
    user = c.WinDLL("user32", use_last_error=True)
    user.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
    user.GetWindowThreadProcessId.restype = w.DWORD
    user.IsWindowEnabled.argtypes = [w.HWND]
    user.IsWindowEnabled.restype = w.BOOL
    user.GetWindow.argtypes = [w.HWND, w.UINT]
    user.GetWindow.restype = w.HWND
    user.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
    user.GetClassNameW.restype = c.c_int
    kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    kernel.OpenProcess.restype = w.HANDLE
    kernel.GetProcessTimes.argtypes = [w.HANDLE, *([c.POINTER(w.FILETIME)] * 4)]
    kernel.GetProcessTimes.restype = w.BOOL
    kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]
    kernel.QueryFullProcessImageNameW.restype = w.BOOL
    kernel.CloseHandle.argtypes = [w.HANDLE]
    kernel.CloseHandle.restype = w.BOOL

    def owns_modal():
        owner_pid = w.DWORD()
        dialog_pid = w.DWORD()
        window_thread = user.GetWindowThreadProcessId(window, c.byref(owner_pid))
        dialog_thread = user.GetWindowThreadProcessId(dialog, c.byref(dialog_pid))
        dialog_class = c.create_unicode_buffer(32)
        return (window_thread and window_thread == dialog_thread
                and owner_pid.value == dialog_pid.value == pid
                and user.GetWindow(dialog, 4) == window
                and user.GetClassNameW(dialog, dialog_class, len(dialog_class))
                and dialog_class.value == "#32770" and not user.IsWindowEnabled(window))

    error = "The multiplayer menu is no longer awaiting this request."
    if not pid or not creation or not window or not dialog or not owns_modal():
        raise LanRoomError(error)
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        raise LanRoomError(error)
    try:
        started, exited, elapsed_kernel, elapsed_user = (w.FILETIME() for _ in range(4))
        name = c.create_unicode_buffer(32768)
        length = w.DWORD(len(name))
        if not (kernel.GetProcessTimes(handle, *(c.byref(item) for item in (
                started, exited, elapsed_kernel, elapsed_user)))
                and (started.dwHighDateTime << 32 | started.dwLowDateTime) == creation
                and kernel.QueryFullProcessImageNameW(handle, 0, name, c.byref(length))
                and checked_path(Path(name.value)) == executable
                and owns_modal()):
            raise LanRoomError(error)
    finally:
        kernel.CloseHandle(handle)


def _installed_profile(
    game: Path, marker: dict, config_digest: str, config_features: Mapping[str, bool], world_pin: str | None,
):
    from .installer import _read_install, _verify_journal, installed_launch_kind
    from .ingame_help import is_help_path
    from .multiplayer_recipe import verify_multiplayer_food

    record = _read_install(game)
    profile = record.get("profile") if record else None
    flags = profile.get("features") if isinstance(profile, dict) else None
    if (installed_launch_kind(record) not in ("multiplayer", "unified")
            or record.get("source_root") != marker["source_root"]
            or not isinstance(flags, dict) or flags.get("lan_multiplayer") is not True
            or any(type(value) is not bool or (value and name not in _FEATURES | {"ingame_help", "navy_overhaul"})
                   for name, value in flags.items())):
        raise LanRoomError("Install Multiplayer on this selected Grand Overhaul copy.")
    selection = {name: flags.get(name, False) for name in _FEATURES}
    if flags.get("navy_overhaul"):
        selection["navy_overhaul"] = True
    if selection != config_features:
        raise LanRoomError("The multiplayer configuration differs from the installed submod selections.")
    if selection["world_settings"] != (world_pin is not None):
        raise LanRoomError("The multiplayer companion differs from the installed World Settings selection.")

    metadata = record.get("multiplayer")
    if (not isinstance(metadata, dict) or type(metadata.get("schema")) is not int
            or metadata["schema"] != 1 or metadata.get("profile_sha256") != config_digest):
        raise LanRoomError("The installed multiplayer configuration has changed.")
    journal = _verify_journal(game)
    verify_multiplayer_food(record, journal)
    edits = {entry["name"].casefold(): entry for entry in journal["edits"]}
    config = edits.get(MANAGED_CONFIG.casefold())
    if "anno1503.exe" in edits:
        raise LanRoomError("Multiplayer requires the unchanged History Edition executable.")
    if config is None or config["after_sha256"] != config_digest:
        raise LanRoomError("The installed multiplayer configuration has changed.")
    if world_pin is not None:
        companion = edits.get(WORLD_RUNTIME.casefold())
        if companion is None or companion["after_sha256"] != world_pin:
            raise LanRoomError("The installed World Settings companion has changed.")
    for name, stock in _STOCK_ORIGINALS.items():
        if name in edits and edits[name]["before_sha256"] != stock:
            raise LanRoomError("An installed multiplayer module lacks the reviewed stock preimage: " + name)

    # Food/Culture labels and UI pairs, Bug Fixes quest text and audio were
    # verified locally above. Peers can have different sets of those files.
    # Keep shared data, native modules and all gameplay assets in the digest.
    gameplay_inputs = {
        entry["name"]: entry["after_sha256"]
        for name, entry in edits.items()
        if name not in _LOCALIZED_DISPLAY and not is_help_path(name) and not (name.startswith("languages/") and (
            "/samples/" in name or name.endswith("/scenes/0200single/singleplayer14.htm")
        ))
    }
    profile_id = dict(features=selection, food_version=record.get("food_version"),
                      bug_fixes_version=record.get("bug_fixes_version"))
    if "alcohol_version" in record:
        profile_id["alcohol_version"] = record["alcohol_version"]
    if selection.get("navy_overhaul"):
        profile_id["navy_version"] = record["navy_version"]
    return gameplay_inputs, profile_id


def _checked_managed_runtime(game: Path) -> str:
    if not getattr(sys, "frozen", False):
        return "source"
    from .frozen_runner import verify_retained_worker
    from .installer import _read_install

    record = _read_install(game)
    retained = record.get("launcher_runtime") if record else None
    if checked_path(Path(sys.executable)) != verify_retained_worker(retained):
        raise LanRoomError("Use the retained multiplayer worker from this installation.")
    return retained["release_sha256"]


def _handle(raw: bytes, game: Path, pins: Mapping[str, str], world_pin: str | None = None,
            *, visibility: bool = False, huge: bool = False, stock_ai: bool = False, disasters: bool = False,
            factions: bool = False, cultures: bool = False, faction_ai_pins: Mapping[str, str] | None = None,
            config_digest: str | None = None, config_features: Mapping[str, bool] | None = None,
            runtime_id: str | None = None) -> bytes:
    if len(raw) != _REQUEST.size:
        raise ValueError("Open multiplayer from the running Anno game.")
    (action, pid, creation, window, dialog, name, address, bind,
     preview_only, use_world, preview_length, session_mode, snapshot) = _REQUEST.unpack(raw)
    action = MenuAction(action)
    if session_mode not in (0, 1) and not 3 <= session_mode <= LAN_PLAYER_LIMIT:
        raise ValueError("Invalid multiplayer session mode.")
    co_op = session_mode == 1
    count = max(2, session_mode)
    request = MenuRequest(action, _text(address), _text(bind), co_op, count)
    name = _text(name)
    hosting = request.action in (MenuAction.LAN_HOST, MenuAction.INTERNET_HOST)
    if (preview_only not in (0, 1) or use_world not in (0, 1)
            or session_mode and preview_only
            or preview_length not in (0, SNAPSHOT_SIZE) or any(snapshot[preview_length:])
            or bool(preview_length) != bool(hosting and use_world and not preview_only)
            or preview_only and not (hosting and use_world)):
        raise ValueError("Invalid World Settings menu request.")
    if count > 4 and not use_world:
        raise ValueError("Five to eight players require a generated World Settings map.")
    managed = config_digest is not None
    if faction_ai_pins is not None and (
        not factions or faction_ai_pins.keys() != MULTIPLAYER_FREQUENCY_AI_SHA256.keys()
        or (not managed and faction_ai_pins != MULTIPLAYER_FREQUENCY_AI_SHA256)
    ):
        raise ValueError("This multiplayer build has unexpected faction frequency modules.")
    executable = safe_child(game, "Anno1503.exe", exists=True)

    def verify() -> None:
        _owner(pid, creation, window, dialog, executable)

    def verified_game():
        marker = read_copy_marker(game)
        phase = "installed" if managed else "vanilla"
        if marker["phase"] != phase or file_sha(executable) != marker.get("source_exe_sha256"):
            raise LanRoomError("Use the verified isolated Anno multiplayer copy.")
        installed_profile = (
            _installed_profile(game, marker, config_digest, config_features, world_pin) if managed else None
        )
        for relative, expected in pins.items():
            if file_sha(safe_child(game, relative, exists=True)) != expected:
                raise LanRoomError("The isolated multiplayer build has changed.")
        world_selected = world_pin is not None if managed else marker.get(WORLD_MARKER) is True
        if use_world and (managed or faction_ai_pins is not None) and not world_selected:
            raise LanRoomError("Enable the verified World Settings multiplayer companion first.")
        if faction_ai_pins is not None:
            expected_pins = faction_ai_pins if world_selected else STOCK_SHA256
            for name in faction_ai_pins:
                if file_sha(safe_child(game, name, exists=True)) != expected_pins[name]:
                    raise LanRoomError("The multiplayer faction frequency modules differ from this install.")
        return installed_profile

    def verify_frequency_runtime() -> None:
        if faction_ai_pins is not None and not supports_faction_frequency(require_runtime(game, world_pin), world_pin):
            raise ValueError("This World Settings companion cannot apply faction frequency.")

    def fingerprint() -> str:
        installed_profile = verified_game()
        if installed_profile is None:
            native = {name: (pins[name], STOCK_SHA256[name])
                      for name in ("AnnoFrame.dll", "AnnoScene.dll", "AnnoWelt.dll") if name in pins}
            native["AnnoDisplay.dll"] = pins["AnnoDisplay.dll"], _STOCK_DISPLAY
            if faction_ai_pins is not None:
                native.update({name: (digest, STOCK_SHA256[name]) for name, digest in faction_ai_pins.items()})
            stock = game_fingerprint(game, native_baselines=native)
            payload = b"".join(map(bytes.fromhex, [stock, *(pins[name] for name in sorted(pins))]))
        else:
            installed_inputs, profile_id = installed_profile
            digest = game_fingerprint(game, installed_inputs=installed_inputs)
            payload = json.dumps(
                dict(schema=1, game=digest, profile=profile_id, runtime=runtime_id),
                sort_keys=True, separators=(",", ":"),
            ).encode("ascii")
        if use_world:
            require_runtime(game, world_pin)
            payload += bytes.fromhex(world_pin)
            if faction_ai_pins is not None:
                payload += b"".join(bytes.fromhex(faction_ai_pins[name]) for name in sorted(faction_ai_pins))
        if co_op:
            payload += b"ANNOCOOP" if action in (MenuAction.LAN_HOST, MenuAction.LAN_JOIN) else b"ANNOCNET"
        elif count > 2:
            mode = b"ANNOROOM" if action in (MenuAction.LAN_HOST, MenuAction.LAN_JOIN) else b"ANNONETR"
            payload += mode + bytes((count,))
        return sha256(payload).hexdigest()

    verify()
    if preview_only:
        verified_game()
        verify_frequency_runtime()
        selection = select_world(game, world_pin, dialog, **({"installed": True} if managed else {}))
        verify()
        field = _menu_preview(selection) if selection else b""
        return _REPLY.pack(0 if selection else 2, len(field), b"", 0, b"", 0, 0, b"", field, b"")

    generated = None
    pair_options = {}
    if use_world:
        from .world_match_review import review_map

        def consent(selected):
            if len(selected) != LIVING_SNAPSHOT_SIZE:
                return
            if not disasters or not visibility:
                raise ValueError("The chosen rules require the matching World Settings adapter.")
            if co_op and any(decode(selected)["settings"][k] for k in ("sharedCharts", "sharedSight", "groupStarts")):
                raise ValueError("A shared flag has one chart. Turn off separate group rules for co-op.")
            verify()
            review_map(dialog, selected, count)
            verify()

        verified_game()
        verify_frequency_runtime()
        world_options = dict(allow_unexplored=visibility, resolve_starts=start_resolver(game, world_pin, allow_huge=huge))
        if managed and getattr(sys, "frozen", False):
            world_options["catalogue_root"] = checked_path(Path(sys.executable)).parent
        if visibility:
            world_options["allow_reveal_activity"] = True
        if huge:
            world_options["allow_huge"] = True
        if stock_ai:
            world_options["allow_ai"] = True
            if visibility and supports_peaceful_ai(require_runtime(game, world_pin), world_pin):
                world_options["allow_peaceful_ai"] = True
        if disasters:
            world_options["allow_disasters"] = True
        if factions:
            if not supports_populated_factions(require_runtime(game, world_pin), world_pin):
                raise ValueError("This World Settings companion cannot load populated faction islands.")
            world_options["allow_factions"] = True
            if faction_ai_pins is not None:
                world_options["allow_faction_activity"] = True
        if cultures:
            if not supports_populated_cultures(require_runtime(game, world_pin), world_pin):
                raise ValueError("This World Settings companion cannot load native culture towns.")
            world_options["allow_cultures"] = True
        if count > 4:
            world_options["human_slots"] = 8
        if hosting:
            generated = make_world(game, _full_preview(snapshot), **world_options)
            consent(generated.offer["payload"])
            pair_options["addon_offer"] = generated.offer
        else:
            def prepare(received):
                nonlocal generated
                verify()
                generated = receive_world(game, received, **world_options)
                consent(generated.offer["payload"])
                verify()
                return generated.offer["artifact_sha256"]

            pair_options.update(addon_id=FEATURE, prepare_addon=prepare)
    verify()
    player = set_player_name(name) if name else load_player() or set_player_name("LAN Player")
    timeout = 180 if count > 2 else 60 if use_world else 75 if hosting else 20
    paired = pair_menu_request(request, player, verify_request=verify, game_fingerprint=fingerprint,
                               timeout=timeout, **pair_options)
    plan = paired.native_plan(verify_request=verify, game_fingerprint=fingerprint)
    if generated is None:
        if use_world:
            raise LanRoomError("The agreed World Settings map is missing.")
        return _REPLY.pack(0, 0, plan, 0, b"", 0, 0, b"", b"", b"")
    disaster_policy = b""
    agreed_rules = b""
    if disasters:
        from .world_match4 import match_record
        selected = generated.offer["payload"]
        settings = decode(selected)["settings"]
        peaceful_ai = bool(settings["aiCount"] and settings["aiDifficulty"] == 0)
        disaster_policy = _DISASTER_SETTINGS.pack(
            settings["disasters"], settings["disasterMask"], settings["disasterFrequency"],
            settings["disasterSeverity"], multiplayer_disaster_guid(selected, peaceful_ai=peaceful_ai),
        )
        agreed_rules = match_record(selected, disaster_policy[16:])
    return _REPLY.pack(0, 0, plan, generated.scene_size, generated.digest,
                       generated.map_visibility, generated.enemy_visibility, b"", agreed_rules, disaster_policy)


def _respond(game: Path, handle) -> None:
    try:
        reply = handle(sys.stdin.buffer.read(_REQUEST.size + 1), checked_path(game))
    except (OSError, ValueError, RuntimeError) as error:
        message = str(error).encode("utf-8")[:255].decode("utf-8", errors="ignore").encode("utf-8")
        reply = _REPLY.pack(1, 0, b"", 0, b"", 0, 0, message, b"", b"")
    sys.stdout.buffer.write(reply)
    sys.stdout.buffer.flush()


def run(pins: Mapping[str, str], world_pin: str | None = None, *,
        visibility: bool = False, huge: bool = False, stock_ai: bool = False,
        disasters: bool = False, factions: bool = False, cultures: bool = False,
        faction_ai_pins: Mapping[str, str] | None = None) -> None:
    """Read one request from the existing isolated research copy."""
    _respond(Path(sys.executable).parent, partial(
        _handle, pins=pins, world_pin=world_pin, visibility=visibility, huge=huge,
        stock_ai=stock_ai, disasters=disasters, factions=factions, cultures=cultures,
        faction_ai_pins=faction_ai_pins,
    ))


def _managed_config(game: Path) -> tuple[dict, str]:
    path = safe_child(game, MANAGED_CONFIG, exists=True)
    with path.open("rb") as stream:
        raw = stream.read(16 * 1024 + 1)
    if len(raw) > 16 * 1024:
        raise ValueError("The installed multiplayer configuration is too large.")
    config = json.loads(raw)
    required = {"schema", "features", "pins", "world_pin", "faction_ai_pins", *_WORLD_OPTIONS}
    if (not isinstance(config, dict) or config.keys() != required
            or type(config["schema"]) is not int or config["schema"] != 1
            or any(type(config[name]) is not bool for name in _WORLD_OPTIONS)):
        raise ValueError("The installed multiplayer configuration has unsupported fields.")

    def is_digest(value):
        return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None

    def valid_pins(pins):
        return (isinstance(pins, dict) and bool(pins)
                and len({name.casefold() for name in pins}) == len(pins)
                and all(relative_name(name) == name and is_digest(digest) for name, digest in pins.items()))

    features = config["features"]
    if (not isinstance(features, dict)
            or features.keys() != (_FEATURES | ({"navy_overhaul"} if features.get("navy_overhaul") else set()))
            or any(type(value) is not bool for value in features.values())
            or not features["lan_multiplayer"]):
        raise ValueError("The installed multiplayer configuration has invalid submod selections.")
    pins, world, faction_ai = config["pins"], config["world_pin"], config["faction_ai_pins"]
    if features.get("navy_overhaul"):
        from .navy_install import expected_host
        expected = expected_host(features)
        if not isinstance(pins, dict) or any(pins.get(name) != expected[name]
                                             for name in ("NavyOverhaul.dll", "View.dll")):
            raise ValueError("The installed Navy multiplayer inputs do not match this profile.")
    if (not valid_pins(pins) or "AnnoDisplay.dll" not in pins
            or features["world_settings"] != (world is not None)
            or (world is not None and not is_digest(world))
            or (world is None and (any(config[name] for name in _WORLD_OPTIONS) or faction_ai is not None))
            or (faction_ai is not None and not valid_pins(faction_ai))):
        raise ValueError("The installed multiplayer configuration has invalid fingerprints.")
    options = {name: value for name, value in config.items() if name not in {"schema", "features"}}
    return dict(options, config_features=features), sha256(raw).hexdigest()


def run_managed(game: Path | None = None) -> int:
    """Answer one request from an installed profile using its retained worker."""
    def handle(raw, root):
        if len(raw) != _REQUEST.size:
            raise ValueError("Open multiplayer from the running Anno game.")
        options, digest = _managed_config(root)
        return _handle(raw, root, **options, config_digest=digest, runtime_id=_checked_managed_runtime(root))

    _respond(Path.cwd() if game is None else game, handle)
    return 0
