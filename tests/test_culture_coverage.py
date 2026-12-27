"""Construction economics and coverage of the original cultural art sets."""

import os
from pathlib import Path
from struct import iter_unpack, pack, unpack_from
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from anno1503_overhaul.culture_buildings import compose, full_cultures as catalogue
from anno1503_overhaul.culture_buildings.fountain import _chunk, _chunks, _entry_id, entry_fields, read_entries
from anno1503_overhaul.culture_buildings.functional import EXTRA_JOBS, FUNCTIONAL, ICE_FISHING
from anno1503_overhaul.culture_buildings.specialists import SPECIALIST_JOBS


LARGE_STALLS = {3006, 3009, 3105, 3210, 3406, 3503, 3511, 3600, 3709, 3856}
WELLS = {3007, 3507, 3708, 3962, 3971}
WORKSHOPS = {1472: (3214, 1006), 1473: (3206, 1017), 1474: (3979, 1027)}
FORTS = {3005: 2223, 3106: 2220, 3209: 2220, 3301: 2220, 3402: 2221,
         3509: 2220, 3710: 2220, 3863: 2220, 3957: 2221}


def licensed_hosts():
    hosts = [Path(os.environ[name]) for name in ("ANNO_CULTURE_STOCK", "ANNO_CULTURE_FOOD")
             if os.environ.get(name)]
    if not hosts:
        raise unittest.SkipTest("Set ANNO_CULTURE_STOCK or ANNO_CULTURE_FOOD for licensed game data.")
    return hosts


def facade_frames(graphics):
    """Read the texture references independently of the remapped palette slots."""
    _, start, end = next(_chunks(graphics, 0, len(graphics)))
    return [unpack_from("<II", graphics, frame + 24)
            for tag, begin, stop in _chunks(graphics, start + 32, end) if tag == b"TEXTURES"
            for frame in range(begin + 24, stop, 36)]


def record(ident, **fields):
    return _chunk(b"ENTRY", pack("<II", 0, ident) +
                  b"".join(_chunk(name.encode("ascii"), value) for name, value in fields.items()))


def ornament_fields():
    return dict(HEAD=bytes((2, 2)) + bytes(54), PRODTYPE=b"ZIERDE\0", PROD3=bytes(60),
                INFRAMIN=b"INFRA_STUFE_4E\0", WARE=b"UNUSED\0UNUSED\0", ROHSTOFF=b"UNUSED\0UNUSED\0",
                WALKMASK=bytes(24), SHOTMASK=bytes(24), OWNMASK=bytes(24),
                COLORS=b"palette", HAEUSER=b"flowers", VERSION2=b"ornament")


class WorkingRecipeTests(unittest.TestCase):
    def test_house_variants_keep_one_footprint_through_merchant(self):
        sizes = {}
        for style in catalogue.STYLES:
            for tier, base in enumerate(style.houses):
                large = style.key == "POLYNESIAN" or (style.key == "MONGOLIAN" and tier == 4)
                expected = (4, 4) if large else (3, 3)
                for ident in (base, base + 1):
                    with self.subTest(style=style.key, tier=tier, ident=ident):
                        sizes[ident] = catalogue.residence_footprint(ident)
                        self.assertEqual(sizes[ident], expected)
                        if tier < 4:
                            self.assertEqual(sizes[ident], sizes[style.first])
        self.assertEqual(len(sizes), 100)
        self.assertEqual(sum(size == (3, 3) for size in sizes.values()), 88)

    def test_compact_residence_rejects_missing_connections_or_wrong_plot_size(self):
        source = record(1620, HEAD=bytes((4, 4)) + bytes(54), OBJECTPOS=b"FIRE\0\0CONPO2old")
        compact = {b"HEAD": bytes((3, 3)) + bytes(54), b"OBJECTPOS": b"CONPO2new"}
        missing = record(1620, HEAD=bytes((4, 4)) + bytes(54), OBJECTPOS=b"FIRE\0\0")
        for house, plot in ((missing, compact), (source, {**compact, b"OBJECTPOS": b"CONPO2"}),
                            (source, {**compact, b"HEAD": bytes((3, 4)) + bytes(54)})):
            with self.assertRaisesRegex(ValueError, "compact residence geometry"):
                catalogue._residence_plot(house, plot, {})

    def test_two_distinct_local_designs_at_every_residential_tier(self):
        used = set()
        for style in catalogue.STYLES:
            for primary, other in zip(style.housing, style.alternate_housing, strict=True):
                self.assertNotEqual(primary, other)
                self.assertIn(primary, style.source_ids)
                self.assertIn(other, style.source_ids)
                used.update((primary, other))
        existing = {art for style in catalogue.STYLES for art in style.housing}
        self.assertEqual(used - existing, {3951, 3969, 3972})
        self.assertEqual(len(used), 40)

    def test_venetian_terrace_stays_with_citizens_and_workshops_keep_their_jobs(self):
        venice = next(style for style in catalogue.STYLES if style.key == "VENETIAN")
        pairs = dict(zip(venice.houses, zip(venice.housing, venice.alternate_housing, strict=True), strict=True))
        self.assertEqual(pairs, {
            1620: (3952, 3951),
            1640: (3954, 3972),
            1660: (3953, 3969),  # House III and Terrace house
            1680: (3979, 3960),  # Shoemaker's house and Palazzo
            1700: (3960, 3953),  # Palazzo and House III
        })
        self.assertEqual(FUNCTIONAL[3979], 1027)
        self.assertEqual(EXTRA_JOBS[1474], (3979, 1027))

    def test_residential_selector_rejects_repeated_or_mismatched_art(self):
        head = b"\x04\x04" + bytes(54)
        settings = dict(HEAD=head, PRODTYPE=b"PIONIER\0", HAEUSER=b"house", COLORS=b"a", VERSION2=b"b")
        base = record(1620, **settings)
        with self.assertRaisesRegex(ValueError, "Repeated residence"):
            catalogue._residence_pair(base, record(3952, **settings), b"PIONIER")
        with self.assertRaisesRegex(ValueError, "façade"):
            wrong = record(3971, **dict(settings, PRODTYPE=b"BRUNNEN\0", HAEUSER=b"fountain"))
            catalogue._residence_pair(base, wrong, b"PIONIER")
        with self.assertRaisesRegex(ValueError, "residence settings"):
            catalogue._residence_pair(base, record(3951, **settings), b"SIEDLER")

    def test_keep_recipe_tooltips_when_shortening_native_panel_titles(self):
        from anno1503_overhaul.culture_buildings import culture_menu

        pages = culture_menu._selector(catalogue.categories())
        tooltips = {cell.ident: cell.labels for grid in pages.grids for cell in grid.cells}
        self.assertEqual(pages.names[1472]["nl"], "Bogenmaker")
        self.assertEqual(tooltips[1472]["nl"], "Bogenmaker · Hout + touw > bogen/kruisbogen · 4x4 · Onderzoek")
        self.assertEqual(pages.names[1474]["en"], "Shoemaker")
        self.assertEqual(tooltips[1474]["en"], "Shoemaker · Leather + cloth > clothing · 3x3 · 1100 Citizens")
        self.assertIn("Tobacco farm", tooltips[catalogue.WORK_IDS[3409]]["en"])

    def test_services_and_alternate_jobs_have_independent_menu_and_save_ids(self):
        self.assertEqual({i for i, t in FUNCTIONAL.items() if t == 1310}, LARGE_STALLS | {3311, 3980})
        self.assertEqual({i for i, t in FUNCTIONAL.items() if t == 1341}, WELLS)
        self.assertEqual({i: t for i, t in FUNCTIONAL.items() if t in (2220, 2221, 2223)}, FORTS)
        self.assertEqual(FUNCTIONAL[3865], 1326)
        self.assertEqual(EXTRA_JOBS, {**WORKSHOPS, **SPECIALIST_JOBS})
        buttons = {item.ident: item for group in catalogue.categories() for item in group.functional}
        saves = catalogue.save_targets()
        for extra, primary, recipe in ((1472, 2874, 1037), (1473, 2866, 804), (1474, 2770, 1027)):
            with self.subTest(extra=extra):
                source = EXTRA_JOBS[extra][0]
                self.assertEqual((catalogue.WORK_IDS[source], FUNCTIONAL[source]), (primary, recipe))
                self.assertEqual(buttons[primary].art_source, source)
                self.assertEqual(buttons[extra].art_source, source)
                self.assertEqual(saves[primary][0], saves[extra][0])
                self.assertFalse(saves[extra][2])
                for lang, label in buttons[primary].labels.items():
                    self.assertNotEqual(label, buttons[extra].labels[lang])

    def assert_service_geometry(self, work, art, classic):
        head = work[b"HEAD"]
        frames = facade_frames(art[b"HAEUSER"])
        if len(frames) == 3 * 48:  # Snow well and water hole use twelve frames per angle.
            frames = frames[::12]
        self.assertEqual(facade_frames(work[b"HAEUSER"]), frames)
        self.assertEqual(head[:2], art[b"HEAD"][:2])
        self.assertEqual(head[20:24], art[b"HEAD"][20:24])
        width, height = head[:2]
        # Customer coordinates are in tiles. Masks and CONPO2 use thirds of a tile.
        last = 3 * height - 1
        blocked = (1 << (3 * width)) - 1
        rows = [blocked] * (last + 1)
        if work[b"PRODTYPE"] == b"MARKTSTAND\0":
            left = {2: 0, 3: 3}[width]
            columns = (left + 1,) if classic else (left + 1, left + 2, left)
            customers = [(x, last) for x in columns]
            connections = bytes((min(columns), last, 1))
            rows[-1] &= ~(7 << left)
            self.assertEqual(head[32:37], bytes((0, 0, 1 << (left // 3), 0, 1)))
        else:
            self.assertEqual(work[b"PRODTYPE"], b"BRUNNEN\0")
            right = 3 * width - 1
            customers = [(right, last), (right, 0), (0, last)]
            connections = bytes((right, 0, 3, 0, last, 1))
        entrances = list(iter_unpack("<ff", work[b"ENTRANCE"]))
        for (x, y), (cx, cy) in zip(entrances, customers, strict=True):
            self.assertAlmostEqual(x, (cx + 0.5) / 3, places=5)
            self.assertAlmostEqual(y, (cy + 0.5) / 3, places=5)
        self.assertTrue(work[b"OBJECTPOS"].endswith(b"CONPO2" + pack("<H", len(connections)) + connections))
        self.assertEqual([row for row, in iter_unpack("<I", work[b"WALKMASK"])], rows)
        self.assertEqual(work[b"SHOTMASK"], work[b"WALKMASK"])
        self.assertEqual(work[b"OWNMASK"], bytes(12 * height))

    def test_reject_incomplete_service_entrances_and_unknown_connections(self):
        from anno1503_overhaul.culture_buildings.functional import _service_footprint

        head = b"\x01\x01" + bytes(54)
        art = {b"HEAD": b"\x03\x03" + bytes(54)}
        for recipe in (1310, 1341):
            with self.subTest(recipe=recipe):
                with self.assertRaisesRegex(ValueError, "geometry"):
                    _service_footprint(bytearray(head), {b"ENTRANCE": bytes(16)}, art, recipe)
                stock = {b"ENTRANCE": bytes(24), b"OBJECTPOS": b"CONPO2" + bytes(8)}
                with self.assertRaisesRegex(ValueError, "connection"):
                    _service_footprint(bytearray(head), stock, art, recipe)

    def test_licensed_service_access_fort_exits_and_workshop_registrations(self):
        for root in licensed_hosts():
            for name in compose.ARCHIVES:
                entries = read_entries(root / name)
                added = {_entry_id(e): entry_fields(e) for e in catalogue.archive_entries(root / name)}
                for source in sorted(LARGE_STALLS | WELLS):
                    with self.subTest(root=root.name, archive=name, source=source):
                        work = added[catalogue.WORK_IDS[source]]
                        self.assertTrue(work[b"HEAD"][12] & 2)
                        art = entry_fields(entries[source])
                        self.assert_service_geometry(work, art, name == "Anlagen.classic")
                # The player recipes supply the garrison size, exits, optional
                # research gates and the producer registration bit in HEAD.
                roles = {catalogue.WORK_IDS[i]: (i, t) for i, t in {**FORTS, 3865: 1326}.items()}
                for ident, (source, recipe) in {**roles, **WORKSHOPS}.items():
                    with self.subTest(root=root.name, archive=name, ident=ident):
                        work = added[ident]
                        player = entry_fields(entries[recipe])
                        art = entry_fields(entries[source])
                        head = player[b"HEAD"]
                        expected_head = bytearray(head)
                        expected_head[11] = 0
                        geometry = set()
                        if source == 3214:
                            expected_head[:2] = bytes((4, 4))
                            expected_head[20:24] = art[b"HEAD"][20:24]
                            expected_head[32:36] = bytes((0, 6, 7, 8))
                            geometry = {b"ENTRANCE", b"OBJECTPOS", b"WALKMASK", b"OWNMASK", b"SHOTMASK"}
                        self.assertEqual(work[b"HEAD"], expected_head)
                        self.assertTrue(work[b"HEAD"][12] & 2)
                        if source in FORTS:
                            for size, limit in zip(art[b"HEAD"][:2], head[:2], strict=True):
                                self.assertLessEqual(size, limit)
                        frames = facade_frames(work[b"HAEUSER"])
                        self.assertEqual(len(frames), 12)
                        self.assertEqual(frames, facade_frames(art[b"HAEUSER"]))
                        for tag in player.keys() - {b"HEAD", b"HAEUSER", b"COLORS"} - geometry:
                            expected = b"LEDER\0STOFFE\0" if ident == 1474 and tag == b"ROHSTOFF" else player[tag]
                            self.assertEqual(work[tag], expected, tag)


class DecorativeRecipeTests(unittest.TestCase):
    def test_only_waterfront_ornaments_change_surface_rules(self):
        coast = {3018, 3314, 3510, 3513, 3712, 3855, 3978, 3989}
        piers = {3974, 3975, 3976, 3977, 3981, 3982, 3983, 3988, 3994, 3995, 3996}
        bridges = {3955, 3956, 3961, 3990, 3991, 3992, 3993, 3997, 3998}
        extras = {3701, 3706, 3959, 3984}
        waterfront = coast | piers | bridges | extras
        self.assertEqual(len(waterfront), 32)
        self.assertLessEqual(waterfront, catalogue.ASSETS.keys())
        fields = ornament_fields()
        fields["HEAD"] = fields["HEAD"][:28] + pack("<H", 0x84) + fields["HEAD"][30:]
        original = record(2564, **fields)
        for source in catalogue.ASSETS:
            with self.subTest(source=source):
                result = catalogue._ornament(original, record(source, **fields), catalogue.OBJECT_IDS[source])
                head = entry_fields(result)[b"HEAD"]
                word = 0x2087 if source in coast else 0x4087 if source in waterfront else 0x84
                self.assertEqual(head[24:], bytes(4) + pack("<H", word) + bytes(26))

    def test_strip_work_cost_workers_goods_and_requirements_from_fishery(self):
        template = ornament_fields()
        template["HEAD"] = bytes((2, 2)) + bytes([1]) * 54
        original = record(2564, **template)
        donor = dict(ornament_fields(), PRODTYPE=b"FISCHER\0", PROD3=b"worker",
                     WARE=b"NAHRUNG\0UNUSED\0", ROHSTOFF=b"FISCH\0UNUSED\0",
                     ENTRANCE=b"dock", OBJECTPOS=b"worker position", HAEUSER=b"fishery",
                     HEAD=bytes((3, 4)) + bytes(18) + pack("<f", 3.0) + bytes(32),
                     WALKMASK=bytes(48), SHOTMASK=bytes(48), OWNMASK=bytes(48))
        art = record(3978, **donor)
        fields = entry_fields(catalogue._ornament(original, art, 2314))
        self.assertEqual(set(fields), {key.encode() for key in template})
        self.assertEqual(fields[b"HEAD"][:12], bytes((3, 4)) + bytes(6) + pack("<H", 5) + bytes(2))
        self.assertEqual(fields[b"INFRAMIN"], b"INFRA_EVER\0")
        for key in ("PRODTYPE", "PROD3", "WARE", "ROHSTOFF"):
            self.assertEqual(fields[key.encode()], template[key])
        self.assertEqual(fields[b"HAEUSER"], b"fishery")
        with self.assertRaisesRegex(ValueError, "footprint"):
            catalogue._ornament(original, record(3978, **dict(donor, OWNMASK=bytes(36))), 2314)

    def test_actual_stock_and_food_archives_cover_all_models_with_separate_economies(self):
        for root in licensed_hosts():
            for name in compose.ARCHIVES:
                with self.subTest(root=root.name, archive=name):
                    entries = read_entries(root / name)
                    additions = {_entry_id(entry): entry_fields(entry)
                                 for entry in catalogue.archive_entries(root / name)}
                    self.assertSetEqual(set(additions), set(catalogue.save_targets()))
                    self.assertFalse(additions.keys() & entries.keys())
                    # 3800–3805 belong to a separate cave-dweller set. Classic
                    # has placeholder records where Add-On stores rocks.
                    # 3215 reuses the 3202 monastery as a scenario resource.
                    arts = {i for i in entries if i >= 3000 and i != 3215 and i not in range(3800, 3806)}
                    self.assertSetEqual(arts, set(catalogue.ASSETS))
                    for ident, building in additions.items():
                        # AnnoDisplay resolves each angle's palette while
                        # loading the archive, even for an unbuilt design.
                        count = len(building[b"COLORS"]) // 4
                        self.assertIn(count, (1, 2, 3), ident)
                        graphics = building[b"HAEUSER"]
                        for tag, start, end in _chunks(graphics, 0, len(graphics)):
                            self.assertEqual(tag, b"ENTRY")
                            for kind, begin, stop in _chunks(graphics, start + 32, end):
                                if kind != b"TEXTURES":
                                    continue
                                _, frames = unpack_from("<II", graphics, begin + 16)
                                self.assertEqual(stop - begin, 24 + 36 * frames)
                                for pos in range(begin + 24, stop, 36):
                                    slot, = unpack_from("<H", graphics, pos + 4)
                                    self.assertLess(slot, count, (ident, slot, count))
                    for source in arts:
                        dec = additions[catalogue.OBJECT_IDS[source]]
                        art = entry_fields(entries[source])
                        native_surface = unpack_from("<H", art[b"HEAD"], 28)[0]
                        self.assertEqual(source in catalogue.COASTAL, native_surface == 0x2087)
                        self.assertEqual(source in catalogue.VENETIAN_BRIDGES, native_surface == 0x4386)
                        self.assertEqual(dec[b"HEAD"][:2], art[b"HEAD"][:2])
                        for tag in (b"WALKMASK", b"SHOTMASK", b"OWNMASK"):
                            self.assertEqual(dec[tag], art[tag])
                        self.assertEqual(dec[b"PRODTYPE"], b"ZIERDE\0")
                        self.assertEqual(dec[b"INFRAMIN"], b"INFRA_EVER\0")
                        self.assertEqual(dec[b"HAEUSER"], entry_fields(entries[source])[b"HAEUSER"])
                        self.assertEqual(dec[b"HEAD"][2:12], bytes(6) + pack("<H", 5) + bytes(2))
                        for tag in (b"WARE", b"ROHSTOFF"):
                            self.assertEqual(dec[tag], b"UNUSED\0UNUSED\0")
                        self.assertFalse({b"OBJECTPOS", b"ENTRANCE"} & dec.keys())
                    for source, stock in FUNCTIONAL.items():
                        work = additions[catalogue.WORK_IDS[source]]
                        player = entry_fields(entries[stock])
                        if source in ICE_FISHING:
                            self.assertGreater(unpack_from("<H", work[b"HEAD"], 8)[0], 5)
                            self.assertIn(b"EISFISCH", work[b"WARE"] + work[b"ROHSTOFF"])
                            continue
                        if stock == 2558:
                            # The three-segment barricades have a player's
                            # fence behavior with the city wall's unlock.
                            self.assertEqual(work[b"HEAD"][2:11], pack("<6BHB", 0, 3, 0, 0, 0, 0, 150, 0))
                            self.assertEqual(work[b"INFRAMIN"], entry_fields(entries[2240])[b"INFRAMIN"])
                            for tag in (b"PRODTYPE", b"PROD3", b"WARE", b"ROHSTOFF"):
                                self.assertEqual(work[tag], player[tag])
                            continue
                        for tag in (b"PRODTYPE", b"INFRAMIN", b"PROD3", b"WARE", b"ROHSTOFF"):
                            self.assertEqual(work.get(tag), player.get(tag))
                        self.assertEqual(work[b"HEAD"][2:11], player[b"HEAD"][2:11])
                        self.assertGreater(unpack_from("<H", work[b"HEAD"], 8)[0], 5)
                    compact = entry_fields(entries[1350])
                    self.assertEqual(compact[b"HEAD"][:2], bytes((3, 3)))
                    # Check all four road approaches independently, in thirds of a tile.
                    _, access = compact[b"OBJECTPOS"].split(b"CONPO2")
                    self.assertEqual(unpack_from("<H", access)[0], len(access) - 2)
                    connections = list(iter_unpack("<BBB", access[2:]))
                    self.assertCountEqual(connections, [(0, 4, 0), (4, 8, 1), (8, 4, 2), (4, 0, 3)])
                    rows = [row for row, in iter_unpack("<I", compact[b"WALKMASK"])]
                    self.assertEqual(len(rows), 9)
                    for x, y, _ in connections:
                        self.assertEqual(rows[y] & (1 << x), 0)
                    for style in catalogue.STYLES:
                        for base, (_, stock, _), gold, first, second in zip(
                                style.houses, catalogue.TIER_SOURCES, (25, 0, 0, 0, 250),
                                style.housing, style.alternate_housing, strict=True):
                            player = entry_fields(entries[stock])
                            for ident, source, selector in ((base, first, 0x42), (base + 1, second, 0)):
                                # Keep player rules and scale. Both appearances
                                # use the same lot, but only the base ID can select a variant.
                                expected = player.copy()
                                art = entry_fields(entries[source])
                                for tag in (b"HAEUSER", b"COLORS", b"VERSION2"):
                                    expected[tag] = art[tag]
                                head = bytearray(player[b"HEAD"])
                                if catalogue.residence_footprint(ident) == (3, 3):
                                    head[:2] = compact[b"HEAD"][:2]
                                    head[32:36] = compact[b"HEAD"][32:36]
                                    for tag in (b"WALKMASK", b"SHOTMASK", b"OWNMASK", b"ENTRANCE"):
                                        expected[tag] = compact[tag]
                                fire, exits = player[b"OBJECTPOS"].split(b"CONPO2")
                                donor_fire = art.get(b"OBJECTPOS", b"").partition(b"CONPO2")[0]
                                if not donor_fire:
                                    self.assertIn(source, (3501, 3505, 3508))
                                expected[b"OBJECTPOS"] = ((donor_fire or fire) + b"CONPO2"
                                                          + (access if head[0] == 3 else exits))
                                head[8:10] = pack("<H", gold)
                                head[11] = selector
                                expected[b"HEAD"] = bytes(head)
                                self.assertEqual(additions[ident], expected, ident)
                            self.assertNotEqual(facade_frames(additions[base][b"HAEUSER"]),
                                                facade_frames(additions[base + 1][b"HAEUSER"]))
