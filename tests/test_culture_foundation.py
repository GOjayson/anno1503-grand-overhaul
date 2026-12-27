"""Synthetic Add-On save checks for the paid Venetian survey converter."""

from hashlib import sha256
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import foundation
from anno1503_overhaul.culture_buildings.fountain import _chunk
from anno1503_overhaul.world_island_catalogue import _chunks
from anno1503_overhaul.world_island_rotation import _grid
from test_culture_reclamation import DIMENSIONS, N, SITE, island, level_cells, parts


WARES = {False: b"test stock", True: b"test five foods"}
ALL = b"".join(pack("<HH", x, y//2) for y in range(0, N, 8) for x in range(0, N, 8))
BRIDGE = bytes((53, 3, 10, 0))
MARKER = pack("<HBBbb", 1478, 0, 48, 10, 10)


def field(tag, data):
    if len(data) >= 0xff00:
        return pack("<6sHH", tag, 0xff00 | (len(data) >> 16), len(data) & 65535) + data
    return pack("<6sH", tag, len(data)) + data


def city(ownership=ALL, orders=b"", origin=(203, 87)):
    data = pack("<3H", 0, *origin) + field(b"ID3", ownership)
    data += field(b"WARE", pack("<HHI", 43, 52, 0)) + field(b"PROD", orders)
    return field(b"STADT2", data)


def player(seat, data):
    return _chunk(b"SPIELER", pack("<II", 0, seat) + data)


def save(*, food=False, side="N", marker=MARKER, ownership=ALL, research=(BRIDGE,),
         orders=b"", extra=b"", origin=(203, 87), alias=b"HUMAN", boat=(120, 45)):
    # The independent quay is outside the work area but in the marker's sector.
    base = island(side, placements=[(b"PROD2", 1477, 2, 2)])
    site = bytearray(base[:12])
    for key, sector in parts(base):
        if key == b"PROD2" and sector[:4] == bytes(4):
            sector += marker
        site += _chunk(key, sector)
    technology = b"".join(field(b"ENTRY", v) for v in research)
    human = field(b"ALIAS", alias) + field(b"FORSCH", technology)
    human += field(b"SCHIFF", pack("<8xff", *boat)) + city(ownership, orders, origin)
    rows = _chunk(b"ALIASNAME", b"Original".ljust(128, b"\0")) + _chunk(b"WARETYPE", WARES[food])
    rows += _chunk(b"INSEL5", bytes(site)) + player(0, human) + extra
    return _chunk(b"ANNOADDON1", rows)


def convert(raw, *, food=False, title="Quai payé", side=None):
    return foundation.complete_survey(raw, dimensions=DIMENSIONS, food_overhaul=food, title=title, side=side)


def archive():
    definitions = b"".join(_chunk(b"ENTRY", pack("<II", 0, ident) +
                                  _chunk(b"HEAD", bytes(size) + bytes(54)))
                           for ident, size in DIMENSIONS.items())
    return _chunk(b"ANNO", _chunk(b"ANLAGEN", definitions))


class FoundationTests(unittest.TestCase):
    def setUp(self):
        # Keep the real profile check in the code path, using locally generated
        # test dictionaries in place of the two licensed game tables.
        profiles = {food: sha256(data).hexdigest() for food, data in WARES.items()}
        override = patch.dict(foundation.GOODS, profiles)
        override.start()
        self.addCleanup(override.stop)

    def test_consumes_only_the_marker_and_preserves_players_and_unrelated_islands(self):
        other = _chunk(b"INSEL5", pack("<4HI", 0, 0, N, N, 1) + island()[12:])
        other += player(1, field(b"ALIAS", b"AI") + field(b"EXTRA", bytes(65538)) + city(origin=(3, 5)))
        for mode in WARES:
            for edge in "NESW":
                with self.subTest(food=mode, side=edge):
                    src = save(food=mode, side=edge, extra=other)
                    out, site = convert(src, food=mode)
                    self.assertEqual(site, (10, 10, edge))
                    self.assertEqual(src, save(food=mode, side=edge, extra=other))
                    self.assertEqual(out, convert(src, food=mode, side=edge)[0])
                    before = list(_chunks(src, 16, len(src)))
                    after = list(_chunks(out, 16, len(out)))
                    self.assertEqual(after[0], (b"ALIASNAME", b"Quai pay\xe9".ljust(128, b"\0")))
                    self.assertEqual(before[1], after[1])
                    self.assertEqual(before[3:], after[3:])
                    old, new = (parts(rows[2][1]) for rows in (before, after))
                    self.assertEqual([v for k, v in new if k == b"PROD2"],
                                     [v.replace(MARKER, b"") for k, v in old if k == b"PROD2"])
                    original = _grid(old, b"HEIGHT", N, N, 1)
                    converted = _grid(new, b"HEIGHT", N, N, 1)
                    self.assertEqual(level_cells(converted) - level_cells(original), SITE)
                    with self.assertRaises(ValueError):
                        convert(out, food=mode)

    def test_rejects_nonmatching_food_wrong_container_and_invalid_title(self):
        for food in WARES:
            with self.assertRaises(ValueError):
                convert(save(food=food), food=not food)
        src = save()
        for candidate in (src[:-1], src + b"x", src.replace(b"ANNOADDON1", b"ANNO"+bytes(6)),
                          src.replace(WARES[False], b"x"*len(WARES[False]))):
            with self.assertRaises(ValueError):
                convert(candidate)
        for title in ("", "x"*32, "bad\0name", "a\tb"):
            with self.assertRaises(ValueError):
                convert(src, title=title)

    def test_requires_exactly_one_valid_paid_survey(self):
        for marker in (b"", MARKER*2, MARKER[:-1], pack("<HBBbb", 1478, 0, 32, 10, 10),
                       pack("<HBBbb", 1478, 1, 48, 10, 10), pack("<HBBbb", 1478, 0, 48, -1, 10)):
            with self.subTest(marker=marker), self.assertRaises(ValueError):
                convert(save(marker=marker))
        for research in ((), (BRIDGE, BRIDGE), (BRIDGE[:2],), (bytes((53, 2, 10, 0)),)):
            with self.subTest(research=research), self.assertRaises(ValueError):
                convert(save(research=research))

    def test_rejects_other_humans_foreign_cities_occupied_plots_and_nearby_ships(self):
        for change in (
            dict(alias=b"AI"), dict(origin=(3, 5)), dict(extra=player(1, city())),
            dict(extra=player(1, field(b"ALIAS", b"HUMAN"))),
            dict(orders=field(b"ENTRY", pack("<HH", 12, 12))),
            dict(boat=(210.5, 90.5)), dict(boat=(float("nan"), 14)),
            dict(extra=player(2, field(b"SCHIFF", pack("<8xff", 207, 97)))),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                convert(save(**change))

    def test_full_and_partial_territory_masks_and_bad_ownership(self):
        central = pack("<HH", 8, 4)
        header = pack("<HH", 8, 0x4004)
        mask = bytes([255])*8
        explicit = ALL.replace(central, header + mask)
        self.assertEqual(convert(save(ownership=explicit))[1], (10, 10, "N"))
        # Drop bit 2 of row 2. That excludes the survey corner at (10, 10).
        missing_corner = ALL.replace(central, header + bytes([255, 255, 251] + [255]*5))
        for invalid in (b"", ALL[:-1], ALL + central, ALL + pack("<HH", 24, 0),
                        missing_corner, ALL.replace(central, b""), header + bytes(7)):
            with self.subTest(ownership=invalid), self.assertRaises(ValueError):
                convert(save(ownership=invalid))

    def test_commission_writes_a_new_file_only(self):
        with TemporaryDirectory() as work:
            folder = Path(work)
            source, out, data = folder/"Source.sav", folder/"Raised.sav", folder/"Anlagen.addon"
            before = save()
            source.write_bytes(before)
            data.write_bytes(archive())
            options = dict(archive=data, food_overhaul=False, title="Island")
            self.assertEqual(foundation.commission(source, out, **options), (10, 10, "N"))
            expected = convert(before, title="Island")[0]
            self.assertEqual(out.read_bytes(), expected)
            for target in (source, out, folder/"Wrong.dat"):
                with self.assertRaises(ValueError):
                    foundation.commission(source, target, **options)
            self.assertFalse((folder/"Wrong.dat").exists())
            self.assertEqual(out.read_bytes(), expected)
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual(data.read_bytes(), archive())

    def test_failed_or_concurrent_conversion_creates_no_output(self):
        with TemporaryDirectory() as work:
            source, out = Path(work)/"Source.sav", Path(work)/"Raised.sav"
            options = dict(archive=Path(work)/"Anlagen.addon", food_overhaul=False, title="Island")
            options["archive"].write_bytes(archive())
            source.write_bytes(save(boat=(210, 90)))
            with self.assertRaises(ValueError):
                foundation.commission(source, out, **options)
            self.assertFalse(out.exists())

            source.write_bytes(save())
            original = foundation.complete_survey

            def concurrent_save(*args, **kwargs):
                source.write_bytes(save(food=True))
                return original(*args, **kwargs)

            with patch.object(foundation, "complete_survey", concurrent_save), self.assertRaises(ValueError):
                foundation.commission(source, out, **options)
            self.assertEqual(source.read_bytes(), save(food=True))
            self.assertFalse(out.exists())
