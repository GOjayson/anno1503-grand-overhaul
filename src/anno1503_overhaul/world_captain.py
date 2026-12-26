"""Navy starting officers use the ordinary ship career reader and save format."""
from struct import pack, pack_into, unpack_from

from .world_atlas import atlas_source
from .world_options import PRIVATE, replace


# The first officer for seat zero is the same Ensign as a first recruitment.
# The Navy decoder reserves these IDs in the world's serial sequence. The
# fixture checks the XP thresholds and encoding against actual Navy careers.
_RANK_XP = (0, 200, 500, 900, 1400, 2000, 2700, 3500, 4400, 5400)
_NAMES = (b'Mara', b'Pieter', b'Ines', b'Willem', b'Duarte', b'Lucia', b'Hendrik', b'Leonor',
          b'Mateo', b'Beatriz', b'Joris', b'Klara', b'Raffaele', b'Sabine', b'Tomas', b'Anne')


def captain_record(level: int, owner: int = 0, *, escort: int = 0) -> bytes:
    """Create one complete V3 NAVY child for a freshly generated ship."""
    if type(level) is not int or not 1 <= level <= len(_RANK_XP):
        raise ValueError('Choose a starting captain level from 1 to 10.')
    if type(owner) is not int or not 0 <= owner < len(_NAMES):
        raise ValueError('The starting captain needs a valid owner.')
    if type(escort) is not int or not 0 <= escort <= 2:
        raise ValueError('Choose a starting ship from the current fleet.')
    # Preserve all legacy lead IDs and give each escort a separate range.
    # Leave one number between ranges so sibling ships get different names
    # from the same 16-name rotation that the Navy module uses on recruitment.
    serial = owner + 1 + escort * (len(_NAMES) + 1)
    # No skills, partial sailing XP, active timers, salvo or combat grace.
    # All regular points and the Admiral's legendary choice derive from XP.
    body = pack('<6I20s', 3, serial, _RANK_XP[level - 1], 0, 0, 0, _NAMES[(serial - 1) % len(_NAMES)])
    body += b'\xff' * 18 + bytes(2)
    check = 2166136261
    for byte in body:
        check = ((check ^ byte) * 16777619) & 0xffffffff
    return pack('<6sH', b'NAVY', len(body) + 4) + body + pack('<I', check)


def apply_captain(files: dict[str, bytes]) -> None:
    """Stage after the starting cargo transform, only for a Navy host."""
    name = PRIVATE + 'start_options.inc'
    # Use one codec for the native solo start and the generated scenario.
    records = b',\n'.join(b' {' + b','.join(str(v).encode() for v in captain_record(level)) + b'}'
                         for level in range(1, len(_RANK_XP) + 1))
    helper = replace(atlas_source('starting_captain.inc'), b'/* WS_CAPTAIN_RECORDS */',
                     records, 'Navy starting captain records')
    source = replace(files[name], b'#include "start_cargo.inc"',
                     b'#include "start_cargo.inc"\n#include "starting_captain.inc"',
                     'starting captain after the cargo selection')
    ship = b'  else if(wsStartTag(p+f.at,"SCHIFF")){\n   if(s->startingFleet||s->cargoMode)'
    source = replace(source, ship, ship.replace(b'\n   if(', b'\n   uint32_t lead=b.size;\n   if('),
                     'remember the lead ship start before serializing its cargo')
    end = b'  }\n  else if(!wsAppend(&b,p+f.at,f.header+f.size))goto failure;'
    source = replace(source, end,
                     b'   if(s->geo.captainLevel&&!wsStartingCaptain(&b,lead,s->geo.captainLevel)){\n'
                     b'    wsMessage(error,cap,"Could not assign the starting captain to the lead ship.");return 0;\n'
                     b'   }\n' + end, 'commission the lead ship only')
    files.update({name: source, PRIVATE + 'starting_captain.inc': helper})


def commission_lead_ship(player: bytes, offset: int, owner: int, level: int) -> bytes:
    """Attach the same career to the reviewed lead SCHIFF after cargo is set.

    Both sides build a scenario independently. The officer depends only on
    its native player seat and the world option, never on a local player ID.
    """
    record = captain_record(level, owner)
    error = 'Cannot assign the starting captain to this ship.'
    start = offset + 8
    if (offset < 8 or start + 16 > len(player) or unpack_from('<II', player) != (0, owner)
            or player[offset:offset+6] != b'SCHIFF'
            or unpack_from('<H', player, start + 2)[0] not in (1502, 1503, 1505)
            or unpack_from('<I', player, start + 4)[0] != owner):
        raise ValueError(error)
    size, = unpack_from('<H', player, offset + 6)
    end = start + size
    if size < 16 or size + len(record) >= 0xff00 or end > len(player):
        raise ValueError(error)
    private = None
    cursor = start + 16
    while cursor < end:
        if end - cursor < 8:
            raise ValueError(error)
        tag, length = unpack_from('<6sH', player, cursor)
        if cursor + 8 + length > end:
            raise ValueError(error)
        if tag == b'PRIVAT':
            if private is not None:
                raise ValueError(error)
            private = cursor + 8, length
        cursor += 8 + length
    if not private:
        raise ValueError(error)
    position, length = private
    cursor = position
    while cursor < position + length:
        if position + length - cursor < 8:
            raise ValueError(error)
        tag, count = unpack_from('<6sH', player, cursor)
        if tag == b'NAVY\0\0' or cursor + 8 + count > position + length:
            raise ValueError(error)
        cursor += 8 + count
    if not length:
        raise ValueError(error)
    updated = bytearray(player)
    pack_into('<H', updated, offset + 6, size + len(record))
    pack_into('<H', updated, position - 2, length + len(record))
    updated[position:position] = record
    return bytes(updated)
