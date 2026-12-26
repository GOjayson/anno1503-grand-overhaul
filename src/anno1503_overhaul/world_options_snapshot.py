"""Bounded read-only diagnostics for the expanded in-game settings ABI."""
import hashlib
import struct

SETTINGS_FIELDS = ['size', 'difficulty', 'islandSize', 'islandCount', 'spacing', 'aiCount',
    'cultures', 'factions', 'startingMoney', 'startingFleet', 'aiDifficulty',
    'plantFertility', 'mineralFertility', 'worldSize', 'mapSeed', 'startClimate', 'startIsland',
    'cargoMode', 'cargoTools', 'cargoWood', 'cargoFood', 'climateBalance', 'layoutStyle', 'disasters',
    'fairStarts', 'startSeparation', 'resourceDistribution', 'guaranteeBasics',
    'mapVisibility', 'enemyVisibility', 'pirateFrequency', 'pirateStrength', 'merchantFrequency',
    'islandVariety', 'minPolar', 'maxPolar', 'minTemperate', 'maxTemperate', 'minTropical', 'maxTropical',
    'disasterMask', 'disasterFrequency', 'disasterSeverity', 'islandRotation']
SETTINGS_FIELDS += [f'{name}{index}' for name, count in
                    (('climateMin', 6), ('climateMax', 6),
                     ('islandSizeMin', 18), ('islandSizeMax', 18))
                    for index in range(count)]
SETTINGS_FORMAT = '<I5i2I6iI25i3Ii48i'
CLIMATES = ('Polar', 'Tundra', 'Northern', 'Prairie', 'Jungle', 'Steppe')
ISLAND_FIELDS = ['id', 'x', 'y', 'width', 'height', 'templateIndex', 'cropMask', 'mineralMask', 'cultures', 'climate', 'rotation']
SETTINGS_SIZE = 368
ROWS_OFFSET = 16 + SETTINGS_SIZE
ISLAND_SIZE = 44
SNAPSHOT_SIZE = ROWS_OFFSET + 128 * ISLAND_SIZE
LEGACY_SNAPSHOT_SIZE = SNAPSHOT_SIZE
GEO_FIELDS = ['climatePlacement', *(f'climateRegion{i}' for i in range(6)),
              'groupCount', 'groupDistance', 'groupMin', 'groupMax', 'oceanSize', 'border', 'laneWidth']
GEO_FIELDS += [f'{name}{i}' for name, count in
               (('emptyMin', 6), ('emptyMax', 6), ('emptySizeMin', 18), ('emptySizeMax', 18))
               for i in range(count)]
GEO_FIELDS += ['mountain', 'river', 'coast', 'volcanoMin', 'volcanoMax', 'captainLevel']
GEO_FIELDS += [f'pin{i}_{name}' for i in range(128) for name in ('flags', 'templateIndex', 'x', 'y', 'rotation')]
GEO_SETTINGS_FORMAT = SETTINGS_FORMAT + f'{len(GEO_FIELDS)}i'
GEO_SETTINGS_SIZE = struct.calcsize(GEO_SETTINGS_FORMAT)
GEO_SNAPSHOT_SIZE = 16 + GEO_SETTINGS_SIZE + 128 * ISLAND_SIZE
ECON_FIELDS = ['resourceOverride']
ECON_FIELDS += [f'{name}{i}' for name in ('resourceRate', 'resourceMin', 'resourceMax') for i in range(15)]
ECON_FIELDS += ['cropCap', 'mineralCap', 'foodGuarantees', 'customFleet', 'individualCargo', 'customMoney']
ECON_FIELDS += [f'{name}{i}' for name in ('shipType', 'shipCannons', 'shipLevel', 'shipTools',
                                          'shipWood', 'shipFood', 'shipBricks') for i in range(3)]
ECON_SETTINGS_FORMAT = GEO_SETTINGS_FORMAT + f'{len(ECON_FIELDS)}i'
ECON_SETTINGS_SIZE = struct.calcsize(ECON_SETTINGS_FORMAT)
ECON_SNAPSHOT_SIZE = 16 + ECON_SETTINGS_SIZE + 128 * ISLAND_SIZE
# Version 9 appends zero-default values. The previous ABI remains readable.
# Order is shared by the C header, bounded preset codec and menu transport.
LIVING_LIMITS = {
    'pirateArrival': 3, 'piratePatrol': 2, 'pirateFleet': 2, 'pirateRespawn': 3,
    'pirateAggression': 3, 'pirateTerritory': 3, 'pirateTargets': 2,
    'merchantFleet': 2, 'merchantPrices': 2,
    'pirateRegion': 3, 'merchantRegion': 3, 'nativeSize': 2, 'nativeAbundance': 1,
    'disasterGrace': 120, 'disasterProgress': 2, 'disasterCooldown': 120,
    'disasterLimit': 5, 'disasterRegion': 1, 'disasterWarning': 1,
    'fireImpact': 2, 'plagueImpact': 2,
    'shipSight': 128, 'militarySight': 128, 'buildingSight': 128,
    'startCharts': 2, 'chartPercent': 90, 'fogPalette': 2,
    'reserved27': 1,  # Prior v9 snapshots can have 1 here. Keep later binary offsets stable.
    'sharedCharts': 1, 'sharedSight': 1,
    'groupStarts': 1, 'protectedStart': 128, 'reviewMap': 1,
    **{f'{name}{i}': limit for name, limit in
       (('seatGold', 100000), ('seatFleet', 3), ('seatStart', 8), ('seatTeam', 4)) for i in range(8)},
}
LIVING_FIELDS = list(LIVING_LIMITS)
LIVING_SETTINGS_FORMAT = ECON_SETTINGS_FORMAT + f'{len(LIVING_FIELDS)}i'
LIVING_SETTINGS_SIZE = struct.calcsize(LIVING_SETTINGS_FORMAT)
LIVING_SNAPSHOT_SIZE = 16 + LIVING_SETTINGS_SIZE + 128 * ISLAND_SIZE


def _living_limits(s):
    for field, limit in LIVING_LIMITS.items():
        if not 0 <= s[field] <= limit or (field.endswith('Sight') and limit == 128 and 0 < s[field] < 8):
            raise ValueError(f'Invalid Living World value for {field}.')
    slots = [s[f'seatStart{i}'] for i in range(8) if s[f'seatStart{i}']]
    if len(set(slots)) != len(slots):
        raise ValueError('Two players cannot use the same starting position.')


CATALOGUE_COUNT = 444
STATES = ['absent', 'ready', 'staged', 'committed', 'cancelled-or-failed']


def _quota_limits(settings, count):
    """Independently check the nested size/climate/legacy-group intervals."""
    lower, upper = [], []
    for climate in range(6):
        minimum, maximum = settings[f'climateMin{climate}'], settings[f'climateMax{climate}']
        if not 0 <= minimum <= maximum <= 128 or maximum < 1:
            raise ValueError('Each climate must permit an island for essential resources.')
        sizes = [(settings[f'islandSizeMin{climate*3+size}'],
                  settings[f'islandSizeMax{climate*3+size}']) for size in range(3)]
        if any(not 0 <= low <= high <= 128 for low, high in sizes):
            raise ValueError('Invalid per-climate island size limits.')
        low, high = max(1, minimum, sum(v[0] for v in sizes)), min(maximum, sum(v[1] for v in sizes))
        if low > high:
            raise ValueError('Island size limits do not fit their climate limits.')
        lower.append(low)
        upper.append(high)
    group_lower, group_upper = [], []
    for group, name in enumerate(('Polar', 'Temperate', 'Tropical')):
        minimum, maximum = settings['min'+name], settings['max'+name]
        if not 0 <= minimum <= maximum <= 128:
            raise ValueError('Invalid legacy climate group limits.')
        low = max(minimum, sum(lower[group*2:group*2+2]))
        high = min(maximum, sum(upper[group*2:group*2+2]))
        if low > high:
            raise ValueError('Independent climates conflict with legacy climate group limits.')
        group_lower.append(low)
        group_upper.append(high)
    if not sum(group_lower) <= count <= sum(group_upper):
        raise ValueError('Climate and size limits cannot accommodate the island count.')


def _geo_limits(s, count):
    world = s['worldSize']
    if (not 0 <= s['captainLevel'] <= 10 or not 0 <= s['climatePlacement'] <= 6
            or any(not 0 <= s[f'climateRegion{i}'] <= 9 for i in range(6))
            or any(not 0 <= s[field] <= 3 for field in ('mountain', 'river', 'coast'))
            or not 0 <= s['volcanoMin'] <= min(count, s['volcanoMax']) or s['volcanoMax'] > 128
            or not 0 <= s['groupCount'] <= 16 or not 0 <= s['groupDistance'] <= world
            or not 0 <= s['border'] < world // 2 or not 0 <= s['laneWidth'] < world
            or not 0 <= s['oceanSize'] < world or not 0 <= s['groupMin'] <= 128
            or not 0 <= s['groupMax'] <= 128):
        raise ValueError('Invalid climate placement, fleet or layout controls.')
    for family, total in (('empty', 6), ('emptySize', 18)):
        if any(not 0 <= s[f'{family}Min{i}'] <= s[f'{family}Max{i}'] <= 128 for i in range(total)):
            raise ValueError('Invalid uninhabited island limits.')
    for i in range(128):
        flags, template, x, y, rotation = (s[f'pin{i}_{k}'] for k in ('flags', 'templateIndex', 'x', 'y', 'rotation'))
        if not flags:
            if template or x or y or rotation:
                raise ValueError('Inactive island lock contains data.')
        elif (flags not in (1, 3, 4, 6, 11) or i >= count or not s['mapVisibility']
              or not 0 <= template < CATALOGUE_COUNT or not 0 <= rotation <= 3
              or min(x, y) < 0 or max(x, y) >= world or (x | y) & 7):
            raise ValueError('Invalid island lock or position.')


def _economy_limits(s, count):
    """Validate untrusted presets and cached plans independently of the DLL."""
    if (any(s[name] not in (0, 1) for name in ('customFleet', 'individualCargo'))
            or s['resourceOverride'] not in (0, 1, 2)
            or not 0 <= s['cropCap'] <= 10 or not 0 <= s['mineralCap'] <= 5
            or s['foodGuarantees'] & ~63 or not 0 <= s['customMoney'] <= 100000):
        raise ValueError('Invalid economy controls.')
    for i in range(15):
        lo, hi = s[f'resourceMin{i}'], s[f'resourceMax{i}']
        if (not 0 <= s[f'resourceRate{i}'] <= 4 or not 0 <= lo <= 128 or not 0 <= hi <= 128
                or s['resourceOverride'] == 1 and lo > min(count, hi)):
            raise ValueError('Invalid resource availability or island range.')
    types = tuple(s[f'shipType{i}'] for i in range(3))
    stock = ((1502, 0, 0), (1503, 1504, 1504), (1503, 1502, 1502))
    fleet = types if s['customFleet'] else stock[s['startingFleet']]
    traders = (1502, 1503, 1505)
    holds = {1501: 4, 1502: 4, 1503: 8, 1504: 2, 1505: 6, 1506: 3}
    gun_limits = {1501: 12, 1502: 0, 1503: 6, 1504: 6, 1505: 4, 1506: 8}
    if fleet[0] not in traders or fleet[2] and not fleet[1]:
        raise ValueError('A fleet needs a lead trade ship and contiguous slots.')
    for i, ship in enumerate(fleet):
        guns = s[f'shipCannons{i}']
        amounts = [s[f'ship{kind}{i}'] for kind in ('Tools', 'Wood', 'Food', 'Bricks')]
        if (types[i] and types[i] not in holds or not 0 <= guns <= 12
                or s['customFleet'] and ship and guns > gun_limits[ship]
                or not 0 <= s[f'shipLevel{i}'] <= 10 or any(not 0 <= a <= 400 for a in amounts)):
            raise ValueError('Invalid ship, armament, captain or cargo.')
        if not ship:
            continue
        if not s['individualCargo']:
            if not s['cargoMode'] or ship not in traders:
                continue
            amounts = [s[k] for k in ('cargoTools', 'cargoWood', 'cargoFood')]
        if sum((a+49)//50 for a in amounts) > holds[ship]:
            raise ValueError(f'Ship {i+1} cargo exceeds its holds.')


def decode(data):
    living = len(data) == LIVING_SNAPSHOT_SIZE
    economy = living or len(data) == ECON_SNAPSHOT_SIZE
    geo = economy or len(data) == GEO_SNAPSHOT_SIZE
    settings_size = (LIVING_SETTINGS_SIZE if living else ECON_SETTINGS_SIZE if economy
                     else GEO_SETTINGS_SIZE if geo else SETTINGS_SIZE)
    rows = 16 + settings_size
    if not geo and len(data) != LEGACY_SNAPSHOT_SIZE:
        raise ValueError('World options snapshot differs from the inspected ABI.')
    size, state, seed, count = struct.unpack_from('<4I', data)
    if size != len(data) or state >= len(STATES) or count > 128:
        raise ValueError('Invalid World options snapshot envelope.')
    settings = dict(zip(SETTINGS_FIELDS, struct.unpack_from(SETTINGS_FORMAT, data, 16)))
    if geo:
        settings.update(zip(GEO_FIELDS, struct.unpack_from(f'<{len(GEO_FIELDS)}i', data, ROWS_OFFSET)))
    if economy:
        settings.update(zip(ECON_FIELDS, struct.unpack_from(f'<{len(ECON_FIELDS)}i', data, 16+GEO_SETTINGS_SIZE)))
    if living:
        settings.update(zip(LIVING_FIELDS, struct.unpack_from(f'<{len(LIVING_FIELDS)}i', data, 16+ECON_SETTINGS_SIZE)))
        _living_limits(settings)
    if state == 0:
        if count or seed or any(settings.values()) or any(data[rows:]):
            raise ValueError('An absent preview contains data.')
    elif (not 1 <= count <= 128 or settings['size'] != settings_size
          or settings['mapSeed'] != seed or settings['islandCount'] != count
          or settings['worldSize'] not in (256, 512, 1024, 2048)
          or not 0 <= settings['difficulty'] <= 2 or not 0 <= settings['islandSize'] <= 4
          or not 0 <= settings['spacing'] <= 256 or not 0 <= settings['aiCount'] <= 3
          or settings['cultures'] & ~255 or settings['factions'] & ~3
          or settings['startingMoney'] not in (10000, 30000, 50000, 80000, 100000)
          or not 0 <= settings['startingFleet'] <= 2 or not 0 <= settings['aiDifficulty'] <= 3
          or not 0 <= settings['plantFertility'] <= 3 or not 0 <= settings['mineralFertility'] <= 3
          or not -1 <= settings['startClimate'] <= 5 or not -1 <= settings['startIsland'] < count
          or settings['cargoMode'] not in (0, 1) or settings['disasters'] not in (0, 1)
          or not 0 <= settings['climateBalance'] <= 3 or not 0 <= settings['layoutStyle'] <= (12 if geo else 2)
          or settings['fairStarts'] not in (0, 1) or settings['guaranteeBasics'] not in (0, 1)
          or not 0 <= settings['startSeparation'] <= 2 or not 0 <= settings['resourceDistribution'] <= 2
          or not 0 <= settings['mapVisibility'] <= 2 or settings['enemyVisibility'] not in (0, 1)
          or any(not 0 <= settings[key] <= 2 for key in ('pirateFrequency', 'pirateStrength', 'merchantFrequency'))
          or not 0 <= settings['islandVariety'] <= 2
          or settings['disasterMask'] & ~31 or settings['disasterFrequency'] & ~1023 or settings['disasterSeverity'] & ~1023
          or any((settings[key] >> (i*2) & 3) > 2 for key in ('disasterFrequency', 'disasterSeverity') for i in range(5))
          or settings['disasterSeverity'] & 15 != 5
          or settings['islandRotation'] not in (0, 1)
          or settings['mapVisibility'] == 0 and settings['startIsland'] >= 0
          or any(not 0 <= settings[key] <= 400 for key in ('cargoTools', 'cargoWood', 'cargoFood'))):
        raise ValueError('World options settings and preview disagree.')
    if state:
        _quota_limits(settings, count)
        if geo:
            _geo_limits(settings, count)
        if economy:
            _economy_limits(settings, count)
    if state and settings['cargoMode'] and not economy:
        used = sum((settings[key] + 49) // 50 for key in ('cargoTools', 'cargoWood', 'cargoFood'))
        if used > (8 if settings['startingFleet'] == 1 else 4):
            raise ValueError('Preview cargo exceeds trade-ship holds.')
    islands = []
    for index in range(count):
        row = dict(zip(ISLAND_FIELDS, struct.unpack_from('<11I', data, rows + index * ISLAND_SIZE)))
        pin = f'pin{index}_'
        flags = settings.get(pin+'flags', 0)
        if flags & 1 and (row['templateIndex'] != settings[pin+'templateIndex'] or row['rotation'] != settings[pin+'rotation']):
            raise ValueError('A locked island was changed.')
        if flags & 2 and (row['x'], row['y']) != (settings[pin+'x'], settings[pin+'y']):
            raise ValueError('An island moved from its locked position.')
        gap, world = settings['spacing'], settings['worldSize']
        if (row['id'] != index or row['templateIndex'] >= CATALOGUE_COUNT or row['climate'] >= 6
                or row['rotation'] > 3 or not settings['islandRotation'] and not (flags & 1) and row['rotation']
                or not 0 < row['width'] <= 256 or not 0 < row['height'] <= 256
                or row['x'] % 8 or row['y'] % 8 or row['x'] < gap or row['y'] < gap
                or row['x'] + row['width'] + gap > world or row['y'] + row['height'] + gap > world):
            raise ValueError('Invalid preview island identity, grid or bounds.')
        for other in islands:
            if not (row['x'] + row['width'] + gap <= other['x'] or other['x'] + other['width'] + gap <= row['x']
                    or row['y'] + row['height'] + gap <= other['y'] or other['y'] + other['height'] + gap <= row['y']):
                raise ValueError('Preview islands overlap or violate spacing.')
        islands.append(row)
    if any(data[rows + count * ISLAND_SIZE:]):
        raise ValueError('Unexpected data beyond the preview island count.')
    if state:
        climate_counts = [sum(row['climate'] // 2 == group for row in islands) for group in range(3)]
        if any(not settings['min'+group] <= climate_counts[i] <= settings['max'+group]
               for i, group in enumerate(('Polar', 'Temperate', 'Tropical'))):
            raise ValueError('Preview island climates violate the selected limits.')
        counts = [sum(row['climate'] == climate for row in islands) for climate in range(6)]
        sizes = [0] * 18
        for row in islands:
            width = max(row['width'], row['height'])
            size = 0 if width < 128 else 1 if width == 128 else 2
            sizes[row['climate']*3+size] += 1
        if any(not max(1, settings[f'climateMin{climate}']) <= counts[climate] <= settings[f'climateMax{climate}']
               for climate in range(6)):
            raise ValueError('Preview islands violate the independent climate limits.')
        if any(not settings[f'islandSizeMin{cell}'] <= sizes[cell] <= settings[f'islandSizeMax{cell}']
               for cell in range(18)):
            raise ValueError('Preview islands violate the per-climate size limits.')
    return dict(state=state, state_name=STATES[state], seed=seed, count=count, settings=settings,
                islands=islands, plan_sha256=hashlib.sha256(data[rows:rows + count * ISLAND_SIZE]).hexdigest(),
                snapshot_sha256=hashlib.sha256(data).hexdigest(),
                scope='Exact cached preview; loaded-world and save evidence remain separate.')
