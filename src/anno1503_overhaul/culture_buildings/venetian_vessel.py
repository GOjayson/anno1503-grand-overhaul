"""Refit an owned small merchant as an Add-On houseboat in a new save.

The merchant is the payment. Both stock hulls cost 1,500 gold, 15 timber,
8 cloth and 5 rope. They share four 50 t holds and two passenger berths.
The houseboat trades speed for its appearance (0.030 versus 0.036).
All six normal shipyard options remain available.
"""

import argparse
from math import isfinite
from pathlib import Path
from struct import error as StructError
from struct import pack, unpack_from

from ..filesystem import checked_path, relative_name
from .foundation import _fields, _one
from .fountain import _chunk
from .freight import _read
from .freight_routes import _field, _ports, _single_player


_TRIAL = Path(__file__).resolve().parents[3] / ".local" / "phase22b23"
_VENETIAN = {2805, 1470, 1471}
MERCHANT, HOUSEBOAT = 1502, 1509
REFIT_RADIUS = 16


def _merchant(body, ports):
    """Keep the original ship number, name, position and damage."""
    _, hull, _, x, y = unpack_from("<HHIff", body)
    if hull != MERCHANT or not all(isfinite(n) and n >= 0 for n in (x, y)):
        raise ValueError("Select an owned small merchant in the Add-On world")
    if not any((x-a)**2 + (y-b)**2 <= REFIT_RADIUS**2 for a, b in ports):
        raise ValueError("Move the merchant within 16 tiles of your Venetian warehouse")
    fields = list(_fields(body, 16))
    head = _one(fields, b"HEAD")
    if len(head) != 16 or head[8] or _one(fields, b"WAREN") != bytes(32):
        raise ValueError("Unload all goods and cannons before commissioning a houseboat")
    private = list(_fields(_one(fields, b"PRIVAT"), 0))
    name = _one(private, b"NAME")
    if not name.endswith(b"\0") or b"\0" in name[:-1]:
        raise ValueError("Invalid ship name")
    if (any(tag not in (b"HEAD", b"WAREN", b"PRIVAT") for tag, _ in fields)
            or any(tag not in (b"NAME", b"VERK") for tag, _ in private)
            or _one(private, b"VERK") != b"\xff\xff"):
        raise ValueError("Select an idle merchant with no assigned orders or route")
    return body[:2] + pack("<H", HOUSEBOAT) + body[4:]


def commission(raw, number):
    """Refit one vessel in the first human player's fleet with no global changes."""
    if type(number) is not int or not 0 <= number < 65535:
        raise ValueError("Invalid ship number")
    try:
        rows, player = _single_player(raw)
        head, profile = _one(player, b"HEAD"), _one(player, b"PROFIL")
        if (_one(player, b"VOLK") != b"SPIELER\0" or len(head) != 108
                or not 2 <= len(profile) <= 32 or profile[-1] or b"\0" in profile[:-1]
                or head[8:8+len(profile)].lower() != profile.lower()):
            raise ValueError("Cannot verify the human player and profile")
        ports = {p for p, port in _ports(rows, player).items() if port["building"] in _VENETIAN}
        if not ports:
            raise ValueError("Build a working Venetian warehouse first")
        ships = [value for tag, value in player
                 if tag == b"SCHIFF" and unpack_from("<H", value)[0] == number]
        if len(ships) != 1:
            raise ValueError("Select one uniquely numbered ship in your fleet")
        ship, = ships
        refit = _merchant(ship, ports)
    except StructError as exc:
        raise ValueError("Incomplete vessel or settlement record") from exc
    before = _field(b"SCHIFF", ship)
    title = _one(rows, b"ALIASNAME")
    alias = _chunk(b"ALIASNAME", title)
    if len(title) != 128 or raw.count(alias) != 1 or raw.count(before) != 1:
        raise ValueError("Ambiguous ship record or game title")
    label = f"Venetian cargo boat {number}".encode("ascii").ljust(128, b"\0")
    return raw.replace(before, _field(b"SCHIFF", refit), 1).replace(alias, _chunk(b"ALIASNAME", label), 1)


def create(source, number, output):
    """Write a separate private trial once. Never open an existing save for writing."""
    if "/" in relative_name(output) or Path(output).suffix.lower() != ".sav":
        raise ValueError("Choose a new .sav filename without a directory")
    result = commission(_read(source), number)
    target = checked_path(_TRIAL / output, exists=False)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as stream:
        stream.write(result)
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Food Overhaul off single-player Add-On save")
    parser.add_argument("--ship", type=int, required=True, help="merchant number from freight inspect")
    parser.add_argument("--output", required=True, help="new .sav name in .local/phase22b23/")
    args = parser.parse_args(argv)
    try:
        print(create(args.source, args.ship, args.output))
    except (ValueError, RuntimeError, OSError, StructError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
