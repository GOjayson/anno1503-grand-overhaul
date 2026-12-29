"""Read-only Mercoli terrain, pier and road audit. Prints aggregate metadata only."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from struct import iter_unpack, unpack_from
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from anno1503_overhaul import world_island_catalogue as islands
from anno1503_overhaul.culture_buildings.compose import ARCHIVES
from anno1503_overhaul.culture_buildings.fountain import _chunks, entry_fields, read_entries
from anno1503_overhaul.culture_buildings.full_cultures import PIERS
from anno1503_overhaul.filesystem import file_sha, safe_child
from anno1503_overhaul.food_world_policy import FOOD_FILES


CATALOGUE = ROOT / "legacy/world_settings/developer/source/engine_resume/ai_food/experiment_runtime/world_catalogue.h"
MERCOLI = "WorldSettingsIslands/Nord/V_080x080_Easy_Mercoli.scp"
LEVEL = 48


def town_layout(data, entries):
    """Compare rotated production footprints with HEIGHT vertices, not just anchors."""
    shape = islands.coastal_shape(data)  # Validates extent, origin, tiling and full coverage.
    width, height = shape["width"], shape["height"]
    end = 16 + unpack_from("<I", data, 12)[0]
    island = next(p for tag, p in islands._chunks(data, 16, end) if tag == b"INSEL5")
    heights, anchors = {}, {}
    records = 0
    for tag, tile in islands._chunks(island, 12, len(island)):
        if tag not in (b"PROD2", b"HEIGHT"):
            continue
        if len(tile) < 6:
            raise ValueError("Incomplete production block")
        x0, y0, tw, th = unpack_from("<HHBB", tile)
        if tag == b"HEIGHT":
            for n, value in enumerate(tile[6:]):
                heights[x0 + n % tw, y0 + n // tw] = value
            continue
        if not tw or not th or (len(tile) - 6) % 6 or len(tile) > 6 + 65536 * 6:
            raise ValueError("Invalid production records")
        for packed, flags, stage, dx, dy in iter_unpack("<HBBbb", tile[6:]):
            records += 1
            pos = ((x0 + dx) & 0xFFFF, (y0 + dy) & 0xFFFF)
            definition = (packed & 0x3FFF, packed >> 14, flags & 63, stage)
            if anchors.setdefault(pos, definition) != definition:
                raise ValueError("Conflicting production anchors")

    counts, cells = defaultdict(Counter), defaultdict(set)
    for (x, y), (ident, rotation, _, _) in anchors.items():
        if ident not in entries:
            raise ValueError(f"Unknown production definition {ident}")
        fields = entry_fields(entries[ident])
        w, h = fields[b"HEAD"][:2]
        if rotation & 1:
            w, h = h, w
        if not w or not h or x + w >= width or y + h >= height:
            raise ValueError("Missing perimeter vertices for production plot")
        kind = fields[b"PRODTYPE"].rstrip(b"\0").decode("ascii")
        # Classic files the same 5×4 fish hall as HAUPT, Add-On as MARKT.
        if ident == 3950 and kind in ("HAUPT", "MARKT"):
            kind = "FISH_HALL"
        levels = [heights[i, j] for i in range(x, x + w + 1) for j in range(y, y + h + 1)]
        counts[kind]["plots"] += 1
        counts[kind]["all_48"] += min(levels) == max(levels) == LEVEL
        counts[kind]["any_below_48"] += min(levels) < LEVEL
        counts[kind]["all_below_48"] += max(levels) < LEVEL
        cells[kind].update((i, j) for i in range(x, x + w) for j in range(y, y + h))
    for kind in counts:
        counts[kind]["tiles"] = len(cells[kind])
        if kind != "PIER":
            counts[kind]["tiles_on_piers"] = len(cells[kind] & cells["PIER"])
    neighbours = [sum((x + dx, y + dy) in cells["PIER"]
                      for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                  for x, y in cells["STRASSE"]]
    return dict(records=records, unique_anchors=len(anchors), kinds=dict(counts),
                roads_beside_piers=sum(n > 0 for n in neighbours), road_pier_edges=sum(neighbours))


def definition_summary(entry):
    fields = entry_fields(entry)
    head, models = fields[b"HEAD"], fields[b"HAEUSER"]
    tag, start, end = next(_chunks(models, 0, len(models)))
    if len(head) != 56 or tag != b"ENTRY" or end - start < 32:
        raise ValueError("Unsupported waterfront definition")
    _, model_type, _, model_offset, _ = unpack_from("<HHfff", models, start + 16)
    return dict(kind=fields[b"PRODTYPE"].rstrip(b"\0").decode("ascii"), size=list(head[:2]),
                surface=hex(unpack_from("<H", head, 28)[0]), model_type=model_type,
                model_offset=round(model_offset, 3), selector=head[11],
                walk_mask_clear=not any(fields[b"WALKMASK"]), own_mask_clear=not any(fields[b"OWNMASK"]),
                unlock=fields.get(b"INFRAMIN", b"").rstrip(b"\0").decode("ascii"),
                research=fields.get(b"FORSCHTYPE", b"").rstrip(b"\0").decode("ascii"),
                coins=unpack_from("<H", head, 8)[0], bricks=head[3], wood=head[4])


def audit(world_root, food_root=None):
    """Require the reviewed town template and a coherent set of archive preimages."""
    town = next(row for row in islands.catalogue_rows(CATALOGUE.read_bytes()) if row["path"] == MERCOLI)
    data = islands.template_resolver(world_root)(MERCOLI)
    if sha256(data).hexdigest() != town["sha256"]:
        raise ValueError("Unrecognized Mercoli island")
    layout, definitions, checked = None, None, []
    selected = sorted(PIERS | {2500, 2509, 2516, 2518, 2520, 2529, 3964, 3965, 3966, 3987})
    for food, folder in ((False, world_root), (True, food_root)):
        if folder is None:
            continue
        for name in ARCHIVES:
            path = safe_child(folder, name, exists=True)
            if file_sha(path) != FOOD_FILES[name]["after_sha256" if food else "before_sha256"]:
                raise ValueError(f"Unrecognized building archive {name} for Food={food}")
            entries = read_entries(path)
            placement = town_layout(data, entries)
            summary = {i: definition_summary(entries[i]) for i in selected}
            if layout is not None and (layout != placement or definitions != summary):
                raise ValueError(f"Waterfront metadata changed across profiles at {name}")
            layout, definitions = placement, summary
            hall_type = entry_fields(entries[3950])[b"PRODTYPE"].rstrip(b"\0").decode("ascii")
            checked.append(dict(food=food, archive=name, venetian_hall_type=hall_type))
    return dict(template=MERCOLI, archives=checked, placement=layout, definitions=definitions,
                game_executed=False, original_files_modified=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--world-root", type=Path, required=True, help="Verified World Settings copy with stock archives")
    parser.add_argument("--food-root", type=Path, help="Optional verified Food 0.6 copy without Culture Buildings")
    args = parser.parse_args()
    print(json.dumps(audit(args.world_root, args.food_root), indent=2))
