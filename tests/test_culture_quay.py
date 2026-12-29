"""Check the two opt-in Venetian definitions and the separate water overlay."""

from hashlib import sha256
from pathlib import Path
from struct import pack, unpack_from
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from anno1503_overhaul.culture_buildings import compose, culture_menu, full_cultures, quay, reviewed
from anno1503_overhaul.culture_buildings.fountain import (
    _archive_catalogue, _catalogue_entries, _chunk, _entry_id, entry_fields, read_entries,
)
from test_culture_housing_native import hosts


def source(ident, side, kind, **overrides):
    """Minimal synthetic donor with distinguishable behavior and art fields."""
    head = bytearray(56)
    head[:2] = bytes([side, side])
    head[28:30] = pack("<H", 0x4087 if ident == 2509 else 0x2087)
    mask = bytes(side * 12)
    fields = dict(HEAD=bytes(head), INFRAMIN=b"INFRA_EVER\0", PRODTYPE=kind + b"\0",
                  PROD3=b"behavior", WALKMASK=mask, OWNMASK=mask, SHOTMASK=mask,
                  VERSION2=pack("<I", ident), HAEUSER=pack("<I", ident), COLORS=pack("<I", ident))
    fields.update(overrides)
    body = b"".join(_chunk(key.encode(), value) for key, value in fields.items())
    return _chunk(b"ENTRY", pack("<II", 0, ident) + body)


def fixtures():
    return {
        2509: source(2509, 1, b"PIER"),
        2516: source(2516, 1, b"BRUECKE", INFRAMIN=b"INFRA_STUFE_FORSCH\0",
                     FORSCHTYPE=b"STEIN_BRUECKE\0"),
        2564: source(2564, 1, b"ZIERDE"),
        3989: source(3989, 4, b"KONTOR", PROD3=b"trade"),
        3996: source(3996, 1, b"PIER"),
    }


class VenetianWaterTests(unittest.TestCase):
    def test_only_the_venetian_working_menu_changes(self):
        normal = full_cultures.categories()
        water = quay.water_categories()
        self.assertEqual(normal[1:], water[1:])
        self.assertEqual(normal[0].buildings, water[0].buildings)
        self.assertEqual(normal[0].functional, water[0].functional[:-2])
        extras = water[0].functional[-2:]
        self.assertEqual([(b.ident, b.art_source) for b in extras], [(1477, 3996), (1479, 3989)])
        self.assertFalse(set(quay.IDS) & full_cultures.save_targets().keys())
        selector = culture_menu._selector(water)
        base = culture_menu._selector(normal)
        self.assertEqual(selector.names, {**base.names, 1477: quay.QUAY_NAMES,
                                          1478: quay.SITE_NAMES, 1479: quay.SITE_NAMES})
        self.assertFalse(any(c.ident == 1478 for g in selector.grids for c in g.cells))
        self.assertTrue(set(quay.IDS).isdisjoint(selector.navigation_ids))
        for building, hint, size in zip(extras, (quay.BRIDGE, quay.COMMISSION), ("1x1", "4x4")):
            matches = [(g.key, c) for g in selector.grids for c in g.cells if c.ident == building.ident]
            self.assertEqual(len(matches), 1)
            key, cell = matches[0]
            self.assertTrue(key.startswith("VENETIANF"))
            self.assertEqual(cell.badge, "brick")
            self.assertEqual(set(cell.labels), {"en", "de", "nl", "fr", "it", "es"})
            for language, tooltip in cell.labels.items():
                self.assertIn(building.labels[language], tooltip)
                self.assertIn(hint[language], tooltip)
                self.assertIn(size, tooltip)
                tooltip.encode("cp1252")

    def check_entries(self, additions, original):
        self.assertEqual(tuple(map(_entry_id, additions)), (1477, 1478, 1479))
        pier, paid, survey = map(entry_fields, additions)
        self.assertEqual(paid[b"HAEUSER"], survey[b"HAEUSER"])
        for fields, side, art, template in ((pier, 1, 3996, 2509), (paid, 4, 3989, 2564),
                                             (survey, 4, 3989, 2564)):
            head = fields[b"HEAD"]
            self.assertEqual(head[:2], bytes([side, side]))
            tiles = 0 if fields is survey else side * side
            self.assertEqual(unpack_from("<6BHBB", head, 2),
                             (0, 3 * tiles, 2 * tiles, tiles, 0, 0, 200 * tiles, 0, 0))
            self.assertEqual(head[19], 0xFF)
            self.assertEqual(head[28:30], pack("<H", 0x4087))
            self.assertEqual(fields[b"INFRAMIN"], b"INFRA_STUFE_FORSCH\0")
            self.assertEqual(fields[b"FORSCHTYPE"], b"STEIN_BRUECKE\0")
            self.assertEqual(fields[b"OWNMASK"], bytes(side * 12))
            donor = entry_fields(original[art])
            self.assertEqual(fields[b"COLORS"], donor[b"COLORS"])
            if side == 4:
                self.assertNotEqual(fields[b"HAEUSER"], donor[b"HAEUSER"])
            else:
                self.assertEqual(fields[b"HAEUSER"], donor[b"HAEUSER"])
            self.assertEqual(fields[b"PROD3"], entry_fields(original[template])[b"PROD3"])
        self.assertEqual(pier[b"PRODTYPE"], b"PIER\0")
        self.assertEqual(survey[b"PRODTYPE"], b"ZIERDE\0")
        for key in (b"WALKMASK", b"SHOTMASK"):
            self.assertEqual(pier[key], bytes(12))
            self.assertEqual(survey[key], pack("<I", 0xFFF) * 12)

    def test_cost_research_masks_and_behavior(self):
        sources = fixtures()
        model = {b"HAEUSER": b"quay", b"COLORS": entry_fields(sources[3989])[b"COLORS"]}
        with patch.object(quay, "read_entries", return_value=sources), patch(
                "anno1503_overhaul.culture_buildings.survey_model.survey_model", return_value=model):
            self.check_entries(quay.water_entries(None), sources)
        self.assertEqual(sources, fixtures())

    def test_conflicting_ids_and_wrong_donors_rejected(self):
        for ident in quay.IDS:
            with patch.object(quay, "save_targets", return_value={ident: None}), self.assertRaises(ValueError):
                quay.water_categories()
        for ident, replacement in (
            (1477, b"occupied"), (1478, b"occupied"), (1479, b"occupied"),
            (2516, source(2516, 1, b"BRUECKE", FORSCHTYPE=b"OTHER\0")),
            (2516, source(2516, 1, b"BRUECKE", FORSCHTYPE=b"STEIN_BRUECKE\0")),
            (2509, source(2509, 1, b"STRASSE")),
            (3996, source(3996, 1, b"PIER", WALKMASK=b"\1" + bytes(11))),
            (3996, source(3996, 2, b"PIER")),
            (3989, source(3989, 3, b"KONTOR")),
        ):
            with self.subTest(donor=ident), patch.object(quay, "read_entries",
                                                          return_value={**fixtures(), ident: replacement}):
                with self.assertRaises(ValueError):
                    quay.water_entries(None)

    def test_licensed_overlay_preserves_npcs_and_decorations(self):
        for food, root in hosts():
            paths = {name: root / name for name in compose.OVERLAY_INPUTS}
            standard = reviewed.file_policy(food)
            policy = reviewed.file_policy(food, venetian_water=True)
            overlay = compose._build_overlay(paths, quay.water_categories(), food_overhaul=food,
                                             venetian_water=True)
            seen = set()
            for name, content in overlay:
                with self.subTest(food=food, name=name):
                    self.assertNotIn(name, seen)
                    seen.add(name)
                    self.assertEqual(len(content), policy[name]["after_size"])
                    self.assertEqual(sha256(content).hexdigest(), policy[name]["after_sha256"])
                    if name in compose.ARCHIVES:
                        self.assertNotEqual(policy[name], standard[name])
                        before = read_entries(paths[name])
                        after = _catalogue_entries(content, *_archive_catalogue(content))
                        self.assertEqual(after.keys() - before.keys(),
                                         set(full_cultures.save_targets()) | set(quay.IDS))
                        self.assertTrue(all(after[i] == data for i, data in before.items()))
                        self.check_entries(tuple(after[i] for i in quay.IDS), before)
                        for donor in (3996, 3989):
                            decoration = entry_fields(after[full_cultures.OBJECT_IDS[donor]])
                            self.assertEqual(decoration[b"PRODTYPE"], b"ZIERDE\0")
                            self.assertEqual(decoration[b"INFRAMIN"], b"INFRA_EVER\0")
                            self.assertEqual(decoration[b"HEAD"][2:8], bytes(6))
            self.assertEqual(seen, compose.OVERLAY_OUTPUTS)
