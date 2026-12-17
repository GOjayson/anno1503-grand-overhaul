"""Food 0.6 label and UI composition for the player's installed language packs.

This helper also runs inside the isolated Food worker. The package builder
binds each input to its reviewed stock digest before deriving the edit pins.
"""
from __future__ import annotations

import hashlib
import re


# Native goods slots, then 1310, 1313 and 1316 in the building name table.
_LABELS = {
    "Eng": ("Fish", "Game meat", "Potatoes", "Bread", "Butcher's meat",
            "Food market", "Jewelry stand", "Wine stand"),
    "Fra": ("Poisson", "Gibier", "Pommes de terre", "Pain", "Viande",
            "Marché alimentaire", "Étal de bijoux", "Étal de vin"),
    "Ger": ("Fisch", "Wildbret", "Kartoffeln", "Brot", "Fleisch",
            "Lebensmittelmarkt", "Schmuckstand", "Weinstand"),
    "Ita": ("Pesce", "Selvaggina", "Patate", "Pane", "Carne",
            "Mercato alimentare", "Banco dei gioielli", "Banco del vino"),
    "Nl": ("Vis", "Wildvlees", "Aardappelen", "Brood", "Vlees",
           "Voedselmarkt", "Juwelenkraam", "Wijnkraam"),
    "Spa": ("Pescado", "Carne de caza", "Patatas", "Pan", "Carne",
            "Mercado de alimentos", "Puesto de joyas", "Puesto de vino"),
}


def localized_food_text(locale: str, data: bytes) -> bytes:
    """Apply the stock-to-0.6 transformation to a verified local Texte.dat.

    Language-specific words are unsuitable as structural anchors. Use the
    internal section IDs and slot counts and keep unrelated bytes intact.
    """
    if locale not in _LABELS:
        raise ValueError("Unsupported Food text language: " + locale)
    fish, game, potatoes, bread, meat, market, jewelry, wine = (
        word.encode("cp1252") for word in _LABELS[locale]
    )
    for section, count, additions in (
        (b"WARE_ROHSTOFF", 21, [game, bread]),
        (b"WARE_BAUMAT", 4, [meat]),
        (b"WARE_BEDARF", 14, [potatoes]),
    ):
        pattern = rb"(?ms)^\[" + section + rb"\]\r?\n(.*?)(?=^\[|\Z)"
        matches = list(re.finditer(pattern, data))
        if len(matches) != 1:
            raise ValueError("Expected one Food label section: " + section.decode())
        block = matches[0]
        entries = [line for line in block[1].splitlines() if line.strip()]
        if len(entries) != count:
            raise ValueError("Unexpected Food label count in " + section.decode())
        if section == b"WARE_BEDARF":
            entries[0] = fish
        updated = b"\r\n".join(entries + additions) + b"\r\n\r\n"
        data = data[:block.start(1)] + updated + data[block.end(1):]
    for key, name in ((b"1310:", market), (b"1313:", jewelry), (b"1316:", wine)):
        data, matches = re.subn(rb"(?m)^" + key + rb"[^\r\n]*", key + name, data)
        if matches != 1:
            raise ValueError("Expected one Food market label for " + key.decode())
    return data


def build_edits(base, root, spec, progress, policy):
    """Keep the original Food 0.5 specification intact, including its hash.

    The preserved worker handles both shared text files and the Dutch text
    when installed. Its UI enumerator already visits every installed pair.
    """
    dutch = "Languages/Nl/Texte.dat"
    if dutch not in policy:
        files = dict(spec["files"])
        del files[dutch]
        spec = dict(spec, files=files, text_files=[n for n in spec["text_files"] if n != dutch])
    state, edits = base.build_edits(root, spec, progress)
    for name, record in policy.items():
        if name == dutch or not name.endswith("/Texte.dat"):
            continue
        path = base.fm.safe_path(root, name)
        if path.stat().st_size != record["before_size"]:
            raise ValueError("Unexpected stock Food label size: " + name)
        before = path.read_bytes()
        if hashlib.sha256(before).hexdigest() != record["before_sha256"]:
            raise ValueError("The installed Food text differs from the verified source: " + name)
        after = localized_food_text(name.split("/")[1], before)
        edits.append(base.tx.Edit(name, before, after, len(before)))
    return state, edits


def verify_edits(edits, policy):
    """Check all localized assets, including every localized 0.6 UI pair."""
    seen = set()
    for edit in edits:
        if not edit.name.startswith("Languages/") or edit.name == "Languages/Texte.dat":
            continue
        record = policy.get(edit.name)
        if not record or edit.name in seen or edit.offset is not None:
            raise ValueError("Unexpected localized Food edit: " + edit.name)
        seen.add(edit.name)
        for side, data in (("before", edit.before), ("after", edit.after)):
            if (len(data) != record[side + "_size"]
                    or hashlib.sha256(data).hexdigest() != record[side + "_sha256"]):
                raise ValueError("Unexpected localized Food " + side + " bytes: " + edit.name)
    if seen != set(policy):
        raise ValueError("A required language file is missing from the Food edits.")
