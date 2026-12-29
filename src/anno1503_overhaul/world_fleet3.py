"""Fit the reviewed single-player ship writer to individual fleet selections."""
from .world_atlas import atlas_source
from .world_captain import captain_record
from .world_options import PRIVATE, replace


def _fleet_helper():
    # All profiles share the same generator ID. Non-Navy compilation discards
    # these records and the validator refuses any nonzero captain selection.
    by_ship = []
    for escort in (1, 2):
        ranks = [b'{' + b','.join(str(v).encode() for v in captain_record(rank, escort=escort)) + b'}'
                 for rank in range(1, 11)]
        by_ship.append(b'{' + b',\n'.join(ranks) + b'}')
    return replace(atlas_source('econ_fleet.inc'), b'/* WS_ESCORT_RECORDS */',
                   b',\n'.join(by_ship), 'Navy escort career records')


def apply_fleet3(files, *, navy=False, unified=False):
    """Keep the original settings prefix and verify all edits before publishing."""
    staged = dict(files)
    staged[PRIVATE + 'econ_fleet.inc'] = _fleet_helper()

    def edit(file, before, after, label):
        key = PRIVATE + file
        staged[key] = replace(staged[key], before, after, label)

    # All templates still reserve the same area even for fewer than 3 ships.
    # Preserve the fixed +/-6 escort anchors in preferred and fair starts.
    reserves = 'world_ship_reserves.h'
    edit(reserves, b'!owner&&s->startingFleet?1503u:1502u',
         b'!owner?(uint32_t)wsEconShip(s,0):1502u', 'lead ship reserve identity')
    edit(reserves,
         b' if(s->startingFleet){float x,y;wsWorldShipPosition(0,&x,&y);uint32_t def=s->startingFleet==1?1504u:1502u;\n'
         b'  if(!wsAddSceneShip(0,def,x-6.0f,y+6.0f)||!wsAddSceneShip(0,def,x+6.0f,y+6.0f))return 0;\n }',
         b' for(int i=1;i<3;i++){\n'
         b'  int def=wsEconShip(s,i);if(!def)continue;\n'
         b'  float x,y;wsWorldShipPosition(0,&x,&y);\n'
         b'  if(!wsAddSceneShip(0,(uint32_t)def,x+(i==1?-6.0f:6.0f),y+6.0f))return 0;\n }',
         'independent escort identities and reservations')

    start = 'start_options.inc'
    edit(start, b'#include "start_cargo.inc"',
         b'#include "start_cargo.inc"\n#include "econ_fleet.inc"', 'fleet capacities and packing')
    edit(start,
         b' wsExpectedStartShipCount=s->startingFleet?3:1;\n'
         b' wsExpectedStartShips[0]=(WSStartShip){s->startingFleet?1503:1502,x,y};\n'
         b' wsExpectedStartShips[1]=(WSStartShip){s->startingFleet==1?1504:1502,x-6,y+6};\n'
         b' wsExpectedStartShips[2]=(WSStartShip){s->startingFleet==1?1504:1502,x+6,y+6};\n'
         b' if(!wsStartingCargoSelection(s)){wsMessage(error,cap,"Custom cargo exceeds the verified trade ship holds.");return 0;}',
         b' if(!wsEconPrepareFleet(s,x,y)){wsMessage(error,cap,"Check the ships, cannons, captains and cargo in your fleet.");return 0;}',
         'certified fleet selection for the stock human player')
    edit(start, b'wsPut32(head+4,(uint32_t)s->startingMoney);',
         b'wsPut32(head+4,wsExpectedStartingMoney);', 'chosen starting money')
    edit(start, b'if(s->startingFleet||s->cargoMode){',
         b'if(s->startingFleet||s->cargoMode||s->econ.customFleet||s->econ.individualCargo){',
         'rebuild the human ship when customising a single trader')
    edit(start, b'holds=definition==1503?8:(definition==1502?4:2);',
         b'holds=(uint32_t)wsEconHoldCount((int)definition);\n if(!holds||holds>8)return 0;',
         'use the pinned native hold count for each ship class')
    edit(start, b'head[8]=(unsigned char)(wsExpectedStartingFleet==1?6:0);',
         b'head[8]=wsEconGuns[index];', 'individual cannon counts')
    edit(start, b'unsigned char priv[64];', b'unsigned char priv[160];',
         'room for the optional 76-byte escort career')
    edit(start, b'  if(!wsStartAppendField(&p,"NAME",names[index-1],15)',
         b'  if(!wsEconEscortCaptain(&p,index)||!wsStartAppendField(&p,"NAME",names[index-1],15)',
         'escort career before NAME and VERK')
    if navy:
        edit('starting_captain.inc', b'(wsU16(ship.data+2)!=1502&&wsU16(ship.data+2)!=1503)',
             b'!wsEconTrader(wsU16(ship.data+2))', 'commission only one of the three lead trader classes')
        edit(start, b'if(s->geo.captainLevel&&!wsStartingCaptain(&b,lead,s->geo.captainLevel))',
             b'if(wsEconRank[0]&&!wsStartingCaptain(&b,lead,wsEconRank[0]))',
             'custom or preset lead captain')
    edit(start, b' if(!s->startingFleet||wsStartingExtrasEmitted||',
         b' if(!s||wsExpectedStartShipCount<2||wsStartingExtrasEmitted||',
         'optional escort block')
    edit(start, b' for(uint32_t i=1;i<3;i++)if(!wsStartingNewShip(',
         b' for(uint32_t i=1;i<wsExpectedStartShipCount;i++)if(!wsStartingNewShip(',
         'write only the selected escorts')
    edit('world_backend.c', b'if(s->startingFleet&&!wsStartingExtrasEmitted)',
         b'if(wsExpectedStartShipCount>1&&!wsStartingExtrasEmitted)', 'certify requested extra ships')
    cert = 'starting_fleet_certificate.inc'
    edit(cert, b'uint32_t holds=definition==1503?8:(definition==1502?4:2);',
         b'uint32_t holds=(uint32_t)wsEconHoldCount((int)definition);\n'
         b' if(!holds||holds>8){wsMessage(error,cap,"Unknown starting ship capacity.");return 0;}\n ',
         'reject unknown ships before checking their hold count')
    edit(cert, b'maxGuns!=(definition==1502?0:6)',
         b'maxGuns!=wsEconGunLimit((int)definition)', 'certify exact figure gun capacity')
    edit(cert, b'guns!=(wsExpectedStartingFleet==1?6:0)',
         b'guns!=wsEconGuns[index]', 'certify actual individual cannons')
    files.update(staged)
