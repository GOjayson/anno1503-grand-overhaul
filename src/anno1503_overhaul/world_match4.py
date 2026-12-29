"""Deterministic start assignment for generated New Earth scenarios.

Only permute the certified anchors so reservations, island spacing and fleet
clearance survive. These are native scenario seats, independent of join order.
"""
from itertools import permutations
from struct import pack

from .world_options_snapshot import LIVING_FIELDS, LIVING_SNAPSHOT_SIZE, decode


def verify_match(plan, seats):
    s = plan['settings']
    if 'seatStart0' not in s:
        return
    if any(s[k] for k in ('pirateArrival', 'piratePatrol', 'pirateFleet', 'pirateRespawn',
                          'pirateTerritory', 'pirateTargets', 'pirateAggression', 'merchantFleet', 'merchantPrices')):
        raise ValueError('Custom fleet behaviour and Venetian prices are single-player rules.')
    if any(s[f'seat{field}{i}'] for i in range(seats, 8) for field in ('Start', 'Gold', 'Fleet', 'Team')):
        raise ValueError('Clear seats 5 to 8 or choose the larger room.')
    if any(s[f'seatStart{i}'] > seats for i in range(seats)):
        raise ValueError('Choose a start within this room’s four or eight scenario slots.')
    if (s['sharedCharts'] or s['sharedSight'] or s['groupStarts']) and not any(
            s[f'seatTeam{i}'] and s[f'seatTeam{i}'] == s[f'seatTeam{j}']
            for i in range(seats) for j in range(i)):
        raise ValueError('Assign at least two seats to one group before sharing or grouping starts.')


def seat_rules(s, index):
    """World uses the full tuned fleet. A preset gets its own supplies and guns."""
    if not s.get(f'seatFleet{index}'):
        return s
    return dict(s, startingFleet=s[f'seatFleet{index}'] - 1, cargoMode=0,
                customFleet=0, individualCargo=0)


def assign_starts(plan, starts, pirates):
    s = plan['settings']
    if 'seatStart0' not in s:
        return starts
    n = len(starts)
    requested = [s[f'seatStart{i}']-1 for i in range(n)]
    if not s['groupStarts'] and max(requested) < 0:
        order = range(n)
    else:
        groups = [s[f'seatTeam{i}'] for i in range(n)]
        pairs = [(i, j) for i in range(n) for j in range(i) if s['groupStarts'] and groups[i] and groups[i] == groups[j]]
        free = [i for i in range(n) if i not in requested]
        movable = [i for i, spot in enumerate(requested) if spot < 0]
        if len(free) != len(movable):
            raise ValueError('Starting places must be unique and available in this room.')
        distances = [[(x-u)**2 + (y-v)**2 for u, v, _ in starts] for x, y, _ in starts]
        def possible():
            for perm in permutations(free):
                row = requested.copy()
                for seat, pos in zip(movable, perm):
                    row[seat] = pos
                yield (sum(distances[row[i]][row[j]] for i, j in pairs),
                       sum(i != pos for i, pos in enumerate(row)), row)
        order = min(possible())[2]
    assigned = tuple(starts[pos] for pos in order)
    radius = s['protectedStart']
    if radius:
        for p in pirates:
            for x, y, _ in assigned:
                dx = max(0, p['x']-x, x-p['x']-p['width']+1)
                dy = max(0, p['y']-y, y-p['y']-p['height']+1)
                if dx*dx+dy*dy < radius*radius:
                    raise ValueError('A pirate island is inside the starting clearance. Regenerate or reduce the radius.')
    return assigned


def match_record(snapshot, guid):
    """Use only the final response's spare preview field. Never send new pointers."""
    if len(snapshot) != LIVING_SNAPSHOT_SIZE:
        return b''
    values = decode(snapshot)['settings']
    if len(guid) != 16:
        raise ValueError('The selected rules need an agreed scenario identifier.')
    block = guid + pack(f'<{len(LIVING_FIELDS)}i', *(values[k] for k in LIVING_FIELDS))
    return b'WSRULES4'+pack('<I', len(block))+block
