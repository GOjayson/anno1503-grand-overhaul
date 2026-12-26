"""Use the preserved World Settings activation transaction on one fresh managed menu."""

from pathlib import Path
from tempfile import TemporaryDirectory

from . import beta_inputs, food_launch, world_options_snapshot
from .client_context import _menu_identity
from .filesystem import file_sha, safe_child
from .food_world_ai import OUTPUT_SHA256
from .food_world_runtime import engine_plan_hash
from .multiplayer_menu_world import WORLD_RUNTIME
from .multiplayer_native_images import ADAPTER_NAME
from .unified_world import ENGINE_PLAN, runtime_pin, verify_startup
from .world_options import replace
from .world_preview_package import current_food_preview
from .world_runtime_build import STOCK_SHA256, WORLD_ONLY_ENGINE_PLAN_SHA256
from .world_settings_multiplayer_faction_activity import MULTIPLAYER_FREQUENCY_AI_SHA256


_LEGACY = "legacy/world_settings/activation/"


def _transaction(*, geography=False):
    """Bind the original installer to the managed inputs without changing sys.path or argv."""
    namespace = {"__name__": "_verified_world_activation", "__file__": __file__,
                 "SNAPSHOT_SIZE": (world_options_snapshot.LIVING_SNAPSHOT_SIZE if geography
                                   else world_options_snapshot.LEGACY_SNAPSHOT_SIZE),
                 "decode_preview_snapshot": world_options_snapshot.decode}
    for name in ("module_checks.py", "pe_exports.py"):
        source = food_launch._imported_source(_LEGACY + name)
        exec(compile(source, _LEGACY + name, "exec"), namespace)
    name = _LEGACY + "activate_world_settings.py"
    source = food_launch._imported_source(name)
    source = replace(source,
        b"from preflight import verify\nfrom pe_exports import exports\n"
        b"from module_checks import verify_modules,profile_status\n"
        b"from preview_snapshot import SNAPSHOT_SIZE,decode as decode_preview_snapshot",
        b"", "verified activation dependencies")
    source = replace(source, b"args=ap.parse_args()", b"args=ap.parse_args(['--install'])",
                     "one installation on the owned menu")
    source = replace(source, b"specification=json.loads((PACKAGE/'world_patch.json').read_bytes())",
                     b"specification=managed_specification", "managed engine specification")
    source = replace(source, b"        b=C.create_unicode_buffer(260);n=W.DWORD(len(b))",
                     b"        confirm_menu(s.pid,creation_time(s.handle))\n"
                     b"        b=C.create_unicode_buffer(260);n=W.DWORD(len(b))",
                     "bind the process handle to this launch")
    source = replace(source, b"        print(json.dumps(result,indent=2))",
                     b"        return result", "return the verified readiness report")
    exec(compile(source, name, "exec"), namespace)
    return namespace


def prepare_activation(game, metadata):
    """Reject changed profiles and DLLs before requesting the normal client launch."""
    from .installer import _read_install, installed_launch_kind
    from .multiplayer_menu_entry import _managed_config, _WORLD_OPTIONS

    record = _read_install(game)
    config, digest = _managed_config(game)
    flags = config["config_features"]
    if (installed_launch_kind(record) != "unified" or record.get("multiplayer") != metadata
            or digest != metadata["profile_sha256"] or not all(config[key] for key in _WORLD_OPTIONS)
            or flags.get("world_settings") is not True or flags.get("lan_multiplayer") is not True
            or any(value is not record["profile"]["features"].get(key) for key, value in flags.items())):
        raise ValueError("World Settings and Multiplayer must belong to this installed profile.")
    food = flags["food_overhaul"]
    drinks = dict(alcohol="alcohol_version" in record, version=record.get("alcohol_version"))
    navy = flags.get("navy_overhaul", False)
    if config["world_pin"] != runtime_pin(food, flags["bug_fixes"], flags["culture_buildings"],
                                          **drinks, **({"navy": True} if navy else {})):
        raise ValueError("The installed runtime does not support both modes for this selection.")
    engine_pin = engine_plan_hash(flags["bug_fixes"], **drinks) if food else WORLD_ONLY_ENGINE_PLAN_SHA256
    private = OUTPUT_SHA256 if food else beta_inputs._CURRENT_AI
    controllers = OUTPUT_SHA256 if food else MULTIPLAYER_FREQUENCY_AI_SHA256
    pins = metadata["native_sha256"]
    verify_startup(pins, flags, **drinks)
    if any(pins.get(name) != value for name, value in config["pins"].items() if name != "Anlagen.dat"):
        raise ValueError("The launch and menu worker expect different game modules.")
    if config["faction_ai_pins"] != controllers or any(pins[name] != pin for name, pin in controllers.items()):
        raise ValueError("The installed network AI differs from the selected profile.")
    runtime = safe_child(game, WORLD_RUNTIME, exists=True)
    plan = safe_child(game, ENGINE_PLAN, exists=True)
    private_paths = {"WorldSettingsAI/" + name: digest for name, digest in private.items()}
    if (file_sha(runtime) != config["world_pin"] or file_sha(plan) != engine_pin
            or any(file_sha(safe_child(game, name, exists=True)) != value for name, value in private_paths.items())):
        raise ValueError("The installed World Settings library, AI or map engine was changed.")
    inputs = dict(source=game, copy=game, exe_sha256=STOCK_SHA256["Anno1503.exe"],
                  native_sha256=pins, private_native_sha256=private_paths,
                  runtime_sha256=config["world_pin"], spec_sha256=metadata["profile_sha256"])
    transaction = _transaction(geography=not food or current_food_preview(**drinks))
    transaction["REQUIRED_NATIVE"].update({ADAPTER_NAME.lower(), "annodisplay.dll"})
    if navy:
        from .navy_native import LIBRARY
        transaction["REQUIRED_NATIVE"].add(LIBRARY.lower())
    transaction.update(DLL=runtime, ENGINE_PLAN=plan,
                       managed_specification=dict(expanded_engine_plan_sha256=engine_pin,
                                                  expanded_engine_patch_count=173))
    transaction["exported_rvas"]()
    return _bind_transaction(transaction, inputs)


def _bind_transaction(transaction, inputs):
    """Apply the validated profile to its own fresh game menu exactly once."""
    def activate(child, probe):
        if child.poll() is not None or probe.processes() != [child.pid]:
            raise RuntimeError("The selected game process changed before World Settings activation.")
        identity = _menu_identity(probe.inspect(child.pid), child.pid, 1)
        if identity is None:
            raise RuntimeError("The modded copy left its verified main menu. Close and restart Anno.")

        def confirm_menu(pid, created):
            if (child.poll() is not None or (pid, created) != identity[:2]
                    or _menu_identity(probe.inspect(pid), pid, created) != identity):
                raise RuntimeError("The verified game menu changed. Close and restart Anno.")

        # A fresh transaction has no retry path. A partial result requires a
        # new game process, even if the existing menu still looks responsive.
        with TemporaryDirectory(prefix="anno-world-") as directory:
            transaction.update(SESSION=Path(directory) / "activation_session.json",
                               verify=lambda _: inputs, confirm_menu=confirm_menu)
            result = transaction["main"]()
        if (result.get("hooks_installed") is not True or result.get("engine_patch_status") != 173
                or result.get("all_engine_instruction_bytes_verified") is not True
                or (result.get("pid"), result.get("process_creation_time")) != identity[:2]):
            raise RuntimeError("World Settings activation was incomplete. Close and restart Anno.")
        return result

    return activate
