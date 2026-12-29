"""Commission free and legacy foundation markers in synthetic stock-food saves."""

from hashlib import sha256
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from anno1503_overhaul.culture_buildings import foundation, quay_payment
from anno1503_overhaul.culture_buildings.fountain import _chunk
from anno1503_overhaul.culture_buildings.quay_edges import find_decks
from anno1503_overhaul.world_island_catalogue import _chunks
import test_culture_district as district
import test_culture_quay_payment as payment
from test_culture_foundation import BRIDGE, field, player
from test_culture_mooring import SIZES
from test_culture_quay_edges import _island
from test_culture_quay_extension import _place


def _accounts(paid, coins=50000):
    research = field(b"FORSCH", field(b"ENTRY", BRIDGE))
    stock = payment.inventory(600 - 48*paid, 600 - 32*paid, 600 - 16*paid)
    town = payment.town(203, 87, stock, field(b"ID3", district.TERRITORY))
    return player(0, payment.identity(coins - 3200*paid) + research) + player(0, town)


def _save(*markers, paid=0, coins=50000):
    island = _island(district.save(sites=(), buildings=markers))
    return _chunk(b"ANNOADDON1", _chunk(b"ALIASNAME", b"LastGame".ljust(128, b"\0")) +
                  _chunk(b"WARETYPE", payment.GOODS[False]) + _chunk(b"INSEL5", island) +
                  _accounts(paid, coins))


def _plan_on_deck(save, anchor, word=1479):
    return _chunk(b"ANNOADDON1", b"".join(
        _chunk(tag, _place(body, anchor, word) if tag == b"INSEL5" else body)
        for tag, body in _chunks(save, 16, len(save))))


def _build(save, *, multiple=False):
    return foundation.complete_survey(save, title="Port", dimensions={**SIZES, 1479: (4, 4)},
                                      food_overhaul=False, district=multiple, mooring=not multiple)


class QuayCommissionTests(unittest.TestCase):
    def setUp(self):
        profile = patch.dict(foundation.GOODS, {False: sha256(payment.GOODS[False]).hexdigest()})
        profile.start()
        self.addCleanup(profile.stop)

    def assert_completed(self, save, width, paid):
        rows = list(_chunks(save, 16, len(save)))
        self.assertEqual(foundation._sites(rows), [])
        self.assertEqual(b"".join(_chunk(k, v) for k, v in rows if k == b"SPIELER"), _accounts(paid))
        deck, = find_decks(_island(save))
        self.assertEqual(deck[:5], (10, 10, width, 4, "N"))

    def test_new_and_prepaid_markers_produce_identical_finished_saves(self):
        free = _save((1479, 10, 10))
        prepaid = _save((1478, 10, 10), paid=1)
        with patch.object(quay_payment, "charge", wraps=quay_payment.charge) as debit:
            result, site = _build(free)
            self.assertEqual(site, (10, 10, "N"))
            self.assert_completed(result, 4, 1)
            self.assertEqual(_build(prepaid), (result, site))
            with self.assertRaises(ValueError):
                _build(result)
            debit.assert_called_once()
            self.assertEqual(debit.call_args.args[2], 1)
        self.assertEqual(_build(free), (result, site))

    def test_mixed_district_pays_only_for_new_markers_in_one_transaction(self):
        source = _save((1479, 10, 10), (1478, 14, 10), (1479 | 0x8000, 18, 10), paid=1)
        with patch.object(quay_payment, "charge", wraps=quay_payment.charge) as debit:
            result, _ = _build(source, multiple=True)
            debit.assert_called_once()
            self.assertEqual(debit.call_args.args[2], 2)
        self.assert_completed(result, 12, 3)

    def test_invalid_geometry_never_attempts_payment_and_shortage_keeps_source(self):
        invalid = _save((1479, 10, 10), (1479, 14, 10), (1479, 10, 14), coins=0)
        with patch.object(quay_payment, "charge", wraps=quay_payment.charge) as debit:
            with self.assertRaisesRegex(ValueError, "rectangle"):
                _build(invalid, multiple=True)
            debit.assert_not_called()
        short = _save((1479, 10, 10), coins=3199)
        with self.assertRaisesRegex(ValueError, "3,200 coins"):
            _build(short)
        self.assertEqual(short, _save((1479, 10, 10), coins=3199))

    def test_extend_a_completed_bank_and_charge_only_the_new_strip(self):
        initial, _ = _build(_save((1479, 10, 10), (1479, 14, 10)), multiple=True)
        self.assert_completed(initial, 8, 2)
        with patch.object(quay_payment, "charge", wraps=quay_payment.charge) as debit:
            with self.assertRaisesRegex(ValueError, "entire"):
                _build(_plan_on_deck(initial, (10, 15)))
            debit.assert_not_called()
            expanded, site = _build(_plan_on_deck(initial, (19, 10)))
            debit.assert_called_once()
            self.assertEqual(debit.call_args.args[2], 1)
        self.assertEqual(site, (18, 10, "N"))
        self.assert_completed(expanded, 12, 3)

    def test_paving_over_a_wall_does_not_authorize_removing_a_player_pier(self):
        initial, _ = _build(_save((1479, 10, 10), (1479, 14, 10)), multiple=True)
        # A road drawn onto the east wall can replace its tip with player pier 2509.
        damaged = _plan_on_deck(initial, (18, 10), 2509 | 0x4000)
        self.assertFalse(find_decks(_island(damaged)))
        strip = _plan_on_deck(_plan_on_deck(damaged, (10, 15)), (14, 15))
        with patch.object(quay_payment, "charge") as debit:
            with self.assertRaisesRegex(ValueError, "original wall"):
                _build(strip, multiple=True)
            debit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
