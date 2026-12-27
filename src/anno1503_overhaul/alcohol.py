"""Compose and verify Food's three Tavern drinks on the selected game files."""

from __future__ import annotations

import argparse
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from . import alcohol_data, alcohol_display, alcohol_resources, alcohol_tavern
from . import food06_package, food_locales, food_world_policy, vanilla
from .filesystem import safe_child

VERSION = "0.1.0-dev.8.1"
_FIRST_PRICED_VERSION = "0.1.0-dev.8"
PREVIOUS_VERSION = "0.1.0-dev.7.4"

# Prior release outputs, retained only for verifying an installed copy.
PREVIOUS_WELT_PINS = (
    "4931898b7a87f3fe1a8021a39202fbc14cd4aab61966fbe3e823d5d7eb34e8d2",
    "b6e889f4e467f5f41196d6b3d0b88ab0d1d7af73e45b5635217202cbd2d77505",
)
PREVIOUS_VIEW_PINS = (
    "5ad335dc064d3662fd0bc9e98157158f530c146c6455926d32b04fb19d52ee04",
    "6f36e780124775601343447a6a780753de81078569e3b6b7eb8cde0b388d99e9",
)

# The two standalone Tavern previews predate the expanded Culture housing
# catalogue. A matching panel requires the entire corresponding file set.
_PREVIEW_CULTURE_VIEWS = {
    _FIRST_PRICED_VERSION: "0f21d587fda702a079cdad1be918e6cde2d3ab570ef13c377f4999f2ea83825f",
    VERSION: "3c79f5696f188ecf3e3ab21e2efa9d51d1c73710c5544feed2bc6757cb531952",
}
_PREVIEW_CULTURE_FILES = {
    "Anlagen.dat": (199133261, "cfb63a9ad8b2ec5e4da6d141ab1be672fcaa95167aa77758621464c721b45282"),
    "Anlagen.addon": (206506049, "644bfb3ea16d3a96fb1125e3eb54fdc15c3a391aa5456c103089762482ffcdcd"),
    "Anlagen.classic": (193184387, "6a1ba1f91e278426f77de554816fc160752d32d25580a9ce03fd706ff6b43b9b"),
    "Texte.dat": (67643, "ed40ed801198a5d6b2cfb4f8f598e0183c9b4f5e88b655a7ce45708822639a9b"),
    "Languages/Texte.dat": (66901, "c22e7f5cad0cb03284e01295b284e39efad002a900f02923ed43b9edc5dccd5e"),
    "Languages/Nl/Texte.dat": (67309, "02925013fecae8a908b32c51ea024f433505991bdfe7025e366bd1d0d6930ab1"),
}


def _preview_culture(files, version):
    outputs = {**_PREVIEW_CULTURE_FILES, "View.dll": (1066496, _PREVIEW_CULTURE_VIEWS[version])}
    for name, (size, digest) in outputs.items():
        if name in files:
            files[name].update(after_size=size, after_sha256=digest)

_PREVIOUS_WELT = {
    "0.1.0-dev.1": "9135c8f97ea95652e578920bc31aeeaac72996347b25a75017d461d3cfdd983f",
    "0.1.0-dev.2": "45e2bfc7aa8de5247f74c82a181c09c5308492d66b6e4e987ba8eeeae8acd788",
    "0.1.0-dev.3": "8e8a4092bcc4e715315b9cb90ccd867e1de99026362c6275b8cae4ce28bed2a3",
    "0.1.0-dev.4": "8e8a4092bcc4e715315b9cb90ccd867e1de99026362c6275b8cae4ce28bed2a3",
    "0.1.0-dev.5": "4931898b7a87f3fe1a8021a39202fbc14cd4aab61966fbe3e823d5d7eb34e8d2",
    "0.1.0-dev.6": "4931898b7a87f3fe1a8021a39202fbc14cd4aab61966fbe3e823d5d7eb34e8d2",
    "0.1.0-dev.7": "4931898b7a87f3fe1a8021a39202fbc14cd4aab61966fbe3e823d5d7eb34e8d2",
    "0.1.0-dev.7.1": "4931898b7a87f3fe1a8021a39202fbc14cd4aab61966fbe3e823d5d7eb34e8d2",
    "0.1.0-dev.7.2": "4931898b7a87f3fe1a8021a39202fbc14cd4aab61966fbe3e823d5d7eb34e8d2",
    "0.1.0-dev.7.3": "4931898b7a87f3fe1a8021a39202fbc14cd4aab61966fbe3e823d5d7eb34e8d2",
}
_PREVIOUS_VIEW = (
    "896d6357c9ac8393a91551e7f0260e47900c5972c6c36789244db1f04c430e7b",
    "12d86ce33fdb738b28a1a2a4f7673f5da2c84fe71c923a6958d7da4704d11ca4",
)
_STOCK_PANEL_VIEW = (
    "e5fe15a5b912eb3f9bb93c67649a0c52d927ad6e5882df8f3feee666d9b94949",
    "36050f685179439277c94784a37ca69af68dcd5d49a41094efaf1f0a38e869ab",
)
_MIX_PANEL_VIEW = (
    "d4ee75ac60a45e659aab0e613f0eb71dedfe5b8c7177b3d54a3879de8d84f513",
    "2c30dbf7c7168112398035da7fd6e49cd64a1bf66d566c2c9ecc12935ca3d1fd",
)
_PREVIOUS_VIEWS = {
    "0.1.0-dev.1": _PREVIOUS_VIEW, "0.1.0-dev.2": _PREVIOUS_VIEW,
    "0.1.0-dev.3": _STOCK_PANEL_VIEW, "0.1.0-dev.4": _MIX_PANEL_VIEW,
    "0.1.0-dev.7.3": (
        "92503915ded02bd02ebd96e20cbf0e9068debd74f0f1efbe5c2ddad02d81d4f2",
        "f14e561c7cfd0ab4dcde9ab125a45730a5dfbeb72fc81bec0f35f59c602a5316",
    ),
    "0.1.0-dev.7.2": (
        "a0b4ad13cbb232af97650502618dba237ab2c7dc06a3dce96fe480a5f18df1a7",
        "2f09d3120ba5a26a15fee71fcaa73237e206462c3cb8330d83aae63e8186482b",
    ),
    "0.1.0-dev.7.1": (
        "3bef3653c50cecf2ec345f869d8d6bbfeb796abde6a3ecc5a19f53966cd75a14",
        "0d3965dd30e8f9c5e17abe6bc098496ff2416a0f615d3efa4d382017c70afa88",
    ),
    "0.1.0-dev.7": (
        "f6ce6decde203fb7eee73b4711e377baa47ecf0a008e659318c1b1c76b61da83",
        "7c98bd9858af2f62c7526b6bb87b5e94c9c5f66c02158eb86e64e14e63f92fd7",
    ),
    "0.1.0-dev.6": (
        "bb66804bae1f1ac6e78bd2d6a851a887b2ff5b18b8bfca21eea274d83e1df64c",
        "b526bdbba9a59f7552b5d3ed512b9eaf9f08d1ceb295416addac04058676f8c3",
    ),
    "0.1.0-dev.5": (
        "6756b29d6208a16cb44460afb9ac68db743d4d64a5fc7744dd1621089b2accbb",
        "8380d66107c554f87292e872ede149666e0d8f0a4c35337802b69ceda65680cf",
    ),
}

# Existing copies keep their original art and restore journal. These hashes
# are for launch verification only. New installs always use the current art.
_FIRST_TEXTURES = {
    "ToolGfx/fenster.tex": (
        "3b36c27bac2cbabc52a21597a1e11c6cf442fdc108335895a8d9e45697242002",
        "38eecf61f5e2e65093db6f166a2226f5298eb72db095639067d7a87abbdb3325",
    ),
    "ToolGfx/fenster8.tex": (
        "5cbfdfffd922307fb0fcdec954436804ba62e546a86fd0ae3e7c205229833ead",
        "e64fb16160e8b82f07741bfb89ecc210a1b6c5954e1670e6d4368a80cf35cb11",
    ),
    "Languages/Nl/ToolGfx/fenster.tex": (
        "87d10aacddd87114e8f94ac3d28b916af3e6e20d96d1041133703a46ffb5a022",
        "3f5e9ac053ecdbd3308f5165c1d6f5d09c9866af48efb14f0065acb37d722118",
    ),
}

# Builds 2 through 6 have the original three-row goods plate.
_THREE_ROW_TEXTURES = {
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

# The same three UI pairs are present across supported installations. Each
# language pack has its own text file and a byte-identical localized UI pair.
_RESOURCES = {
    "Texte.dat": "bd18c3cc72d430f8005d00ee7ab4e0fcd6b370e2185adacc5e7880b3d7995fb2",
    "Languages/Texte.dat": "da5cda92061419328691c2866b0eca99ae0cc4475417e56acd509dc45728ce73",
    "Languages/Nl/Texte.dat": "6d2193307a77760c2f5280fbc3017fcc5b64b3156bfe4b414f31cc597f33adff",
    "Data/Fenster.dat": "bd24447d86b547e44619dc2eae1c9323c099d457356bfda4eb67906bb9c441c9",
    "Data/FensterAddOn.dat": "9bf690e5ccbc7cf10c598414e6c520d906a4ebdea1841b6066c216657fad531f",
    "ToolGfx/fenster.inc": "4fca0474a9623a9bdf475995466dd867365db49828bf4e402da576fcdf55e6af",
    "ToolGfx/fenster.tex": "0a681168e5a9073699c5e8819e0ed1d853dafa3d6e1e5c797896cc5e159bd553",
    "ToolGfx/fenster8.inc": "90a251165356f3be8eee9c10922e799a5a27c3c687f4ab2780075e81436d5aba",
    "ToolGfx/fenster8.tex": "dd6a72a96da72de6a9ac943719a168a7ae5ccb631d0970f5bb728a32f900c833",
    "Languages/Nl/ToolGfx/fenster.inc": "90a251165356f3be8eee9c10922e799a5a27c3c687f4ab2780075e81436d5aba",
    "Languages/Nl/ToolGfx/fenster.tex": "fa5321dce023c4460db3f7cc58d62d53dd1e4120f7cc3e4688bf8b81f99c85fb",
}


def _digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def _culture_policy(source: Path, sizes: dict) -> tuple[dict, dict]:
    """Resolve the shared files after the full Culture-on-Food recipe."""
    from . import alcohol_culture_archives, alcohol_culture_art, alcohol_culture_native
    from .culture_buildings import culture_menu, full_cultures, menu, reviewed

    inputs = reviewed.file_policy(True, source=source)
    outputs = {
        **alcohol_culture_native.OUTPUT_SHA256,
        **alcohol_culture_archives.OUTPUT_SHA256,
        "Texte.dat": "0cba4f853be973282ff6f46140c8864b6dea24de6c4ca33df4fe3833f0579dcb",
        "Languages/Texte.dat": "01b7ed44f1f6898c2be5432be8d657175bddebbc391bddab38f4d352c0258735",
    }
    locales = vanilla.installed_locales(source)
    if "Nl" in locales:
        outputs["Languages/Nl/Texte.dat"] = "60988f4b9b41e1523c9ae9febedc9fc99c39b45119b0ed124aa279984590a32f"
    for path, template in menu.atlas_paths(locales):
        for suffix in (".inc", ".tex"):
            outputs[path.with_suffix(suffix).as_posix()] = (
                alcohol_culture_art.OUTPUT_SHA256[template.with_suffix(suffix).as_posix()])
    selector = culture_menu._selector(full_cultures.categories())
    for path, _, food in reviewed.locale_texts(source, locales, True):
        cultural = culture_menu._insert_labels(food, path, selector)
        if _digest(cultural) != inputs[path.as_posix()]["after_sha256"]:
            raise ValueError("Culture language files changed during preparation.")
        labeled = alcohol_resources.labels(path.parts[1], cultural)
        sizes[path.as_posix()] = len(labeled)
        outputs[path.as_posix()] = _digest(labeled)
    if outputs.keys() != inputs.keys():
        raise ValueError("Incomplete Culture Buildings and Tavern inventory.")
    return inputs, outputs


def _policy(source: Path, *, culture_buildings=False, city_statistics_guard=False) -> tuple[dict, dict]:
    """Bind the final game to the reviewed Food inputs and exact compiled outputs."""
    inputs = food_world_policy.food_files()
    inputs["AnnoWelt.dll"]["after_sha256"] = food06_package._welt_policy(
        city_statistics_guard=city_statistics_guard)
    welt = alcohol_tavern.GUARDED_WELT_SHA256 if city_statistics_guard else alcohol_tavern.WELT_SHA256
    outputs = {**_RESOURCES, **alcohol_data.OUTPUT_SHA256,
               "AnnoWelt.dll": welt, "View.dll": alcohol_display.VIEW_SHA256}
    view_size = 1029120
    if culture_buildings:
        from .alcohol_culture_native import OUTPUT_SIZES
        view_size = OUTPUT_SIZES["View.dll"]
    sizes = {"AnnoWelt.dll": 1465344, "View.dll": view_size,
             "Data/BGruppen.dat": 14566}
    localized = food06_package._locale_policy(source)
    if localized:
        for name in list(inputs):
            if name.startswith("Languages/Nl/"):
                del inputs[name], outputs[name]
        inputs.update(localized)
        for name, entry in localized.items():
            locale = name.split("/")[1]
            if name.endswith("/Texte.dat") and locale != "Nl":
                original = safe_child(source, name, exists=True).read_bytes()
                food = food_locales.localized_food_text(locale, original)
                if _digest(original) != entry["before_sha256"] or _digest(food) != entry["after_sha256"]:
                    raise ValueError("The localized game changed during preparation.")
                labeled = alcohol_resources.labels(locale, food)
                sizes[name] = len(labeled)
                outputs[name] = _digest(labeled)
            else:
                outputs[name] = _RESOURCES[name.replace(f"/{locale}/", "/Nl/")]
    for name in ("AnnoFrame.dll", "CompLogic.dll", "CompLogicClassic.dll"):
        outputs[name] = inputs[name]["after_sha256"]
    if culture_buildings:
        culture_inputs, culture_outputs = _culture_policy(source, sizes)
        if not culture_inputs.keys() <= inputs.keys():
            raise ValueError("Culture Buildings requires a matching Food file set.")
        inputs.update(culture_inputs)
        outputs.update(culture_outputs)
    if inputs.keys() != outputs.keys():
        raise ValueError("Incomplete Food alcohol inventory.")
    # Text tables in other language packs have variable length. The three
    # pinned tables and sprite groups grow by the same amount with Culture on.
    growth = {"Texte.dat": 9, "Languages/Texte.dat": 9, "Languages/Nl/Texte.dat": 9,
              "ToolGfx/fenster.inc": 2, "ToolGfx/fenster.tex": 10968,
              "ToolGfx/fenster8.tex": 6920, "Languages/Nl/ToolGfx/fenster.tex": 10968}
    files = {}
    for name, entry in inputs.items():
        template = "Languages/Nl/ToolGfx/fenster.tex" if name.startswith("Languages/") and name.endswith(".tex") else name
        size = sizes.get(name, entry["after_size"] + growth.get(template, 0))
        files[name] = dict(entry, after_size=size, after_sha256=outputs[name])
    return inputs, files


def file_policy(source: Path, *, culture_buildings=False, city_statistics_guard=False, version=VERSION) -> dict:
    """Expected complete Food journal before any World or multiplayer additions."""
    if version not in (VERSION, _FIRST_PRICED_VERSION, PREVIOUS_VERSION):
        raise ValueError("Unknown Food drink recipe.")
    _, files = _policy(source, culture_buildings=culture_buildings, city_statistics_guard=city_statistics_guard)
    if version == _FIRST_PRICED_VERSION:
        if culture_buildings:
            _preview_culture(files, version)
        else:
            files["View.dll"]["after_sha256"] = "9a54cc307541c7b9c30537d0b2d17491a8610df80c93fbcd1efad12a9c6d38ff"
    if version == PREVIOUS_VERSION:
        files["Data/BGruppen.dat"]["after_sha256"] = "101924afd56887ac498561a1f19aad65f2b7e05d77e515d7828352455b92238c"
        files["AnnoWelt.dll"].update(after_size=1461248, after_sha256=PREVIOUS_WELT_PINS[city_statistics_guard])
        files["View.dll"].update(after_size=1070080 if culture_buildings else 1029120,
                                 after_sha256=PREVIOUS_VIEW_PINS[culture_buildings])
    return files


def _archive_digest(path: Path, edit) -> str:
    """Check the complete would-be archive, including bytes outside the region."""
    digest = sha256()
    with path.open("rb") as stream:
        digest.update(stream.read(edit.offset))
        if stream.read(len(edit.before)) != edit.before:
            raise ValueError("The building catalogue changed during preparation.")
        digest.update(edit.after)
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compose(source: Path, root: Path, edits, *, compiler_path: Path, culture_buildings=False,
            city_statistics_guard=False) -> tuple:
    """Replace only the after-images. Keep every vanilla backup and offset."""
    inputs, files = _policy(source, culture_buildings=culture_buildings, city_statistics_guard=city_statistics_guard)
    by_name = {edit.name: edit for edit in edits}
    if len(by_name) != len(edits) or by_name.keys() != inputs.keys():
        raise ValueError("Expected the complete Food 0.6 transaction.")
    for name, edit in by_name.items():
        pin = inputs[name]
        if edit.offset != pin["offset"] or edit.file_size != pin["before_size"]:
            raise ValueError("Unexpected Food edit boundary for " + name)
        if edit.offset is None and (_digest(edit.before) != pin["before_sha256"]
                                    or _digest(edit.after) != pin["after_sha256"]):
            raise ValueError("Unexpected Food inputs for " + name)

    if culture_buildings:
        from . import alcohol_culture_archives, alcohol_culture_art, alcohol_culture_native
    changed = {}
    for name, edit in by_name.items():
        if culture_buildings and name in alcohol_culture_archives.OUTPUT_SHA256:
            changed[name] = alcohol_culture_archives.transform_archive(name, edit.after)
        elif culture_buildings and name == "AnnoGame.dll":
            changed[name] = alcohol_culture_native.transform_game(edit.after)
        elif name in alcohol_data.OUTPUT_REGION_SHA256:
            changed[name] = alcohol_data.transform_region(name, edit.offset, edit.after)
        elif name in alcohol_data.OUTPUT_SHA256:
            changed[name] = alcohol_data.transform(name, edit.after)
        elif name == "View.dll":
            display = alcohol_culture_native if culture_buildings else alcohol_display
            changed[name] = display.transform_view(edit.after, compiler_path=compiler_path)
        elif name == "AnnoWelt.dll":
            changed[name] = alcohol_tavern.transform_welt(edit.after, compiler_path=compiler_path,
                                                         city_statistics_guard=city_statistics_guard)
        elif name.endswith("Texte.dat"):
            locale = {"Texte.dat": "Ger", "Languages/Texte.dat": "Eng"}.get(name)
            changed[name] = alcohol_resources.labels(locale or name.split("/")[1], edit.after)
        elif name.startswith("Data/Fenster"):
            changed[name] = alcohol_resources.icon_definitions(edit.after)
        elif name.endswith(".inc"):
            texture = name[:-4] + ".tex"
            pair = (edit.after, by_name[texture].after)
            changed[name], changed[texture] = (alcohol_culture_art.sprites(name, *pair) if culture_buildings
                                               else alcohol_resources.sprites(*pair))

    result = []
    for name, edit in by_name.items():
        updated = replace(edit, after=changed.get(name, edit.after))
        digest = (_digest(updated.after) if edit.offset is None else
                  _archive_digest(safe_child(root, name, exists=True), updated))
        size = len(updated.after) if edit.offset is None else edit.file_size - len(edit.before) + len(updated.after)
        if digest != files[name]["after_sha256"] or size != files[name]["after_size"]:
            raise ValueError("Unexpected three-drink output for " + name)
        result.append(updated)
    return tuple(result)


def verify_installation(source: Path, root: Path, record: dict, journal: dict) -> dict:
    """Verify every file against source pins after the normal disk and backup checks."""
    features = record["profile"]["features"]
    version = record.get("alcohol_version")
    guarded = features.get("bug_fixes", False)
    if (record.get("food_version") != food06_package.VERSION or features.get("food_overhaul") is not True
            or any(type(value) is not bool for value in features.values())
            or any(enabled and key not in {"food_overhaul", "culture_buildings", "bug_fixes", "ingame_help"}
                   for key, enabled in features.items())
            or guarded is not record.get("city_statistics_guard", False)
            or (guarded and version in _PREVIOUS_WELT)
            or version not in (VERSION, _FIRST_PRICED_VERSION, PREVIOUS_VERSION, *_PREVIOUS_WELT)
            or vanilla.installed_locales(root) != vanilla.installed_locales(source)):
        raise ValueError("The Tavern version or language selection differs.")
    culture = features.get("culture_buildings", False)
    files = file_policy(source, culture_buildings=culture, city_statistics_guard=guarded,
                        version=PREVIOUS_VERSION if version in _PREVIOUS_WELT else version)
    entries = {item["name"]: item for item in journal["edits"]}
    if (culture and version == VERSION and not guarded
            and entries.get("View.dll", {}).get("after_sha256") == _PREVIEW_CULTURE_VIEWS[version]):
        _preview_culture(files, version)
    if features.get("ingame_help"):
        from .ingame_help import file_policy as help_policy
        if version not in (VERSION, _FIRST_PRICED_VERSION):
            raise ValueError("In-game help requires the current Food and Tavern recipe.")
        files = {**files, **help_policy(source, features)}
    outputs = {name: pin["after_sha256"] for name, pin in files.items()}
    if version in _PREVIOUS_WELT:
        outputs["AnnoWelt.dll"] = _PREVIOUS_WELT[version]
        outputs["View.dll"] = _PREVIOUS_VIEWS[version][int(culture)]
    if version in {f"0.1.0-dev.{i}" for i in range(1, 7)}:
        textures = _FIRST_TEXTURES if version == "0.1.0-dev.1" else _THREE_ROW_TEXTURES
        for name in outputs:
            if name.endswith(".tex"):
                template = "Languages/Nl/ToolGfx/fenster.tex" if name.startswith("Languages/") else name
                outputs[name] = textures[template][int(culture)]
    # The launcher separately rebuilds and checks these exact quest and sound assets.
    fixes = set()
    if guarded:
        for group in ("bug_fix_quests", "bug_fix_sounds"):
            if not isinstance(record.get(group), list):
                raise ValueError("Missing Food Bug Fixes inventory.")
            for asset in record[group]:
                if not isinstance(asset, dict) or not isinstance(asset.get("path"), str):
                    raise ValueError("Invalid Food Bug Fixes asset.")
                fixes.add(asset["path"])
    if len(entries) != len(journal["edits"]) or entries.keys() != outputs.keys() | fixes:
        raise ValueError("Incomplete installed Food alcohol inventory.")
    for name, pin in files.items():
        entry = entries[name]
        if (entry.get("existed") is not True or entry.get("after_sha256") != outputs[name]
                or (version not in _PREVIOUS_WELT and entry.get("after_size") != pin["after_size"])
                or any(entry.get(k) != pin[k] for k in ("before_size", "before_sha256", "offset"))):
            raise ValueError("Incompatible Food alcohol installation for " + name)
    return outputs


def main(argv=None):
    """Use the ordinary managed-copy and restoration workflow for a new world."""
    from . import installer, profile

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--copy", type=Path, required=True)
    parser.add_argument("--culture-buildings", action="store_true", help="Include both Culture Buildings menus.")
    parser.add_argument("--install", action="store_true", help="Install after checking the game and copy.")
    args = parser.parse_args(argv)
    selected = profile.default_profile(name="Food and Taverns")
    selected["features"] = {key: key == "food_overhaul" for key in selected["features"]}
    selected["features"]["culture_buildings"] = args.culture_buildings
    action = installer.install if args.install else installer.check_install
    action(args.source, args.copy, selected, progress=print)
    print("Installed. Start a new endless world." if args.install else "Base game and package checked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
