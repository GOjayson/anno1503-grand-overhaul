"""Synthetic single-player treasury and town records for new foundation plans."""

from hashlib import sha256
from pathlib import Path
from struct import pack
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import foundation
from anno1503_overhaul.culture_buildings.quay_payment import charge
from test_culture_foundation import field


GOODS = {mode: prefix + b"\x29\0WERKZEUG\0\x2a\0HOLZ\0\x2b\0ZIEGEL\0"
         for mode, prefix in ((False, b"stock"), (True, b"five foods"))}
ISLAND = pack("<4HI", 200, 80, 32, 32, 1)


def identity(coins=50000, profile=b"Harbour"):
    return (field(b"HEAD", pack("<Ii100s", 11, coins, profile)) +
            field(b"VOLK", b"SPIELER\0") + field(b"ALIAS", b"HUMAN\0") +
            field(b"PROFIL", profile + b"\0"))


def inventory(bricks=600, wood=600, tools=600):
    amounts = {41: tools, 42: wood, 43: bricks}
    stock = b"".join(pack("<HhI", i, amounts.get(i, i + 1), 0) for i in range(56))
    return field(b"HEAD2", bytes(64)) + field(b"WARE", stock)


def town(x, y, stock, extra=b""):
    return field(b"STADT2", pack("<3H", 0, x, y) + extra + stock +
                 field(b"BAUMAT", bytes([77]) * 40) + field(b"PROD", b""))


def rows(food=False, coins=50000, stock=None, extra=b""):
    treasury = bytes(8) + identity(coins)
    settlement = town(211, 92, inventory() if stock is None else stock, extra)
    elsewhere = town(20, 20, inventory(120, 80, 40))
    return [(b"WARETYPE", GOODS[food]), (b"SPIELER", treasury), (b"INSEL5", ISLAND),
            (b"INSEL5", pack("<4HI", 8, 8, 48, 48, 2)),
            (b"SPIELER", bytes(8) + elsewhere + settlement + field(b"EXTRA", b"unchanged")),
            (b"SPIELER", pack("<II", 0, 1) + town(300, 120, inventory()))]


class QuayPaymentTests(unittest.TestCase):
    def setUp(self):
        profiles = {food: sha256(value).hexdigest() for food, value in GOODS.items()}
        override = patch.dict(foundation.GOODS, profiles)
        override.start()
        self.addCleanup(override.stop)

    def test_exact_cost_only_in_selected_town_both_goods_profiles(self):
        for food in GOODS:
            for extra in (b"", field(b"EXTRA", bytes(65538))):
                with self.subTest(food=food, extended=bool(extra)):
                    original = rows(food, extra=extra)
                    result = charge(original, ISLAND, 4)
                    self.assertEqual(result, rows(food, 37200, inventory(408, 472, 536), extra))
                    self.assertEqual(original, rows(food, extra=extra))
                    self.assertEqual(charge(original, ISLAND, 4), result)

    def test_exact_balance_can_reach_zero(self):
        original = rows(coins=3200, stock=inventory(48, 32, 16))
        self.assertEqual(charge(original, ISLAND, 1), rows(coins=0, stock=inventory(0, 0, 0)))

    def test_shortages_report_needed_and_available_without_any_charge(self):
        for amount, stock, reason in (
            (6399, inventory(), "Need 6,400 coins, have 6,399"),
            (40000, inventory(bricks=95), "Need 96 bricks, have 95"),
            (40000, inventory(wood=63), "Need 64 wood, have 63"),
            (40000, inventory(tools=31), "Need 32 tools, have 31"),
            (-100, inventory(10, 4, 6), "coins.*bricks.*wood.*tools"),
        ):
            original = rows(coins=amount, stock=stock)
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                charge(original, ISLAND, 2)
            self.assertEqual(original, rows(coins=amount, stock=stock))

    def test_invalid_identity_ambiguous_or_foreign_settlement(self):
        source = rows()
        treasury, state = source[1][1], source[4][1]
        for index, value in (
            (1, treasury.replace(b"Harbour", b"Unknown", 1)),
            (1, treasury.replace(b"HUMAN", b"OTHER")),
            (1, treasury.replace(pack("<I", 11), pack("<I", 12), 1)),
            (1, treasury + field(b"PROFIL", b"Harbour\0")),
            (4, state + field(b"HEAD", bytes(108))),
            (4, state + town(200, 80, inventory())),
            (4, state.replace(pack("<HH", 211, 92), pack("<HH", 232, 92))),
            (5, source[5][1] + town(230, 100, inventory())),
            (5, source[5][1] + field(b"ALIAS", b"HUMAN\0")),
        ):
            invalid = list(source)
            invalid[index] = (b"SPIELER", value)
            with self.subTest(row=index), self.assertRaises(ValueError):
                charge(invalid, ISLAND, 1)
        for index in (0, 1, 2, 4):
            with self.assertRaises(ValueError):
                charge(source + [source[index]], ISLAND, 1)

    def test_unknown_goods_bad_stock_and_invalid_counts(self):
        stock = inventory()
        for invalid in (stock[:-1], stock + stock, field(b"WARE", bytes(448)),
                        stock.replace(pack("<HH", 41, 600), pack("<HH", 42, 600))):
            with self.assertRaises(ValueError):
                charge(rows(stock=invalid), ISLAND, 1)
        for count in (False, 1.5, 0, -1):
            with self.assertRaises(ValueError):
                charge(rows(), ISLAND, count)
        for data in (b"unknown", GOODS[False].replace(b"HOLZ", b"COAL")):
            with self.assertRaisesRegex(ValueError, "materials"):
                charge([(b"WARETYPE", data)] + rows()[1:], ISLAND, 1)
