"""Transparent Captain panel decorations in the native 220-wide page grid.

The paintings come from the player's own illustrated resource sheets. These small
indexed overlays supply the connections and distinguish state by shape.
"""

_IRON = (43, 28, 20)
_IVORY = (255, 246, 202)
_BRASS = (230, 172, 65)
_BROWN = (117, 78, 42)


def _tile(kind):
    """Keep the original illustration visible inside a bevel and a corner seal."""
    pixels = [None] * 2500
    lock = kind == 'locked'
    plus = kind == 'learn'
    base, light = {
        'locked': ((65, 53, 47), (134, 121, 102)),
        'learn': ((149, 83, 17), (244, 182, 59)),
        'learned': ((12, 88, 55), (89, 215, 124)),
        'unarmed': ((39, 72, 99), (123, 194, 215)),
    }[kind]
    border = (_IRON, _IVORY, _BRASS, _BROWN) if not lock else (_IRON, _BROWN)
    for y in range(50):
        for x in range(50):
            d = min(x, y, 49 - x, 49 - y)
            if d < len(border):
                pixels[y*50+x] = border[d]
            if not lock and not plus and 3 <= d <= 4:
                pixels[y*50+x] = light if d == 3 else _IRON
            # Brass rivets on learned and available tiles.
            if not lock and x in (2, 47) and y in (2, 47):
                pixels[y*50+x] = _IVORY
    for y in range(-10, 11):
        for x in range(-10, 11):
            radius = x*x + y*y
            if radius > 106:
                continue
            if radius >= 85:
                color = _IRON
            elif radius >= 64:
                color = _IVORY if x + y < 0 else _BRASS
            elif plus:
                color = light if y < 0 else _BRASS
            else:
                color = base
            if lock:
                if (-4 <= x <= 4 and -1 <= y <= 5 and (x != 0 or y < 1 or y > 3)) or (
                        -5 <= y < -1 and (abs(x) in (2, 3) or (y <= -4 and abs(x) <= 2))):
                    color = _IVORY
            elif plus:
                if abs(x) <= 5 and abs(y) <= 5 and (abs(x) <= 1 or abs(y) <= 1):
                    color = _IRON
            elif (-6 <= x <= -2 and abs(y - x - 5) <= 2) or (
                    -2 <= x <= 6 and abs(y + x - 1) <= 2):
                color = _IVORY
            pixels[(39+y)*50 + 39+x] = color
    return 50, 50, pixels


def _branch(shape, unlocked):
    """A shaft and tip spanning the exact space between two school tiles."""
    width, height = {'down': (15, 24), 'right': (20, 15), 'elbow': (85, 24)}[shape]
    base, mid, light = ((_BROWN, _BRASS, _IVORY) if unlocked else
                        (_IRON, (103, 78, 55), (196, 165, 121)))
    pixels = []
    for y in range(height):
        for x in range(width):
            # In arrow-local coordinates v is the distance from the tip.
            if shape == 'right':
                d, v = abs(y-7), width-1-x
            elif shape == 'down':
                d, v = abs(x-7), height-1-y
            else:
                d, v = abs(x-77), height-1-y
                if y < 9:
                    d = abs(x-7)
                if 7 <= x <= 77:
                    d = min(d, abs(y-9))
                elif y == 9:
                    d = min(d, abs(x-7))
            color = (light, mid, base)[d] if d <= 2 else None
            if v <= 8:
                wing = (v*7+4)//8
                if d > wing:
                    color = None
                elif v == 8 or d == wing:
                    color = base
                else:
                    color = light if d == 0 else mid
            pixels.append(color)
    return width, height, pixels


def _tab(index, selected):
    """Eight 26x28 brass tabs fit in a 208-unit strip on the ship panel."""
    width = 26
    pixels = [None] * (width*28)
    face, trim, shine = (((31, 70, 75), _BRASS, _IVORY) if selected else
                         ((101, 91, 73), (170, 152, 116), (222, 209, 171)))
    for y in range(28):
        for x in range(width):
            # Rounded shoulders, raised lips and a textured stone field.
            d = min(x, width-1-x, y, 27-y, x+y-4, width-1-x+y-4)
            if d < 0:
                continue
            if d == 0:
                color = _IRON
            elif d == 1:
                color = shine if x == 1 or y < 5 else trim
            elif d == 2:
                color = trim if selected else _BROWN
            else:
                grain = (x*5 + y*3 + x*y) % 8 - y//2
                color = tuple(c+grain for c in face)
            pixels[y*width+x] = color

    glyph = set()

    def stroke(x0, y0, x1, y1, thickness=1):
        steps = max(abs(x1-x0), abs(y1-y0), 1)
        for i in range(steps+1):
            x = x0+round(i*(x1-x0)/steps)
            y = y0+round(i*(y1-y0)/steps)
            for dx in range(thickness):
                for dy in range(thickness):
                    glyph.add((x+dx, y+dy))

    def ring(cx, cy, r):
        for y in range(-r, r+1):
            for x in range(-r, r+1):
                if (r-2)**2 < x*x+y*y <= r*r+1:
                    glyph.add((cx+x, cy+y))

    if index == 0:  # Cannon on a two-wheeled carriage
        stroke(6, 8, 20, 12, 4)
        stroke(6, 7, 5, 12, 2)
        stroke(10, 15, 21, 15, 2)
        ring(11, 19, 3)
        ring(19, 19, 3)
    elif index == 1:  # Gun sight
        ring(14, 14, 8)
        for a, b in ((5, 10), (18, 23)):
            stroke(a, 14, b, 14)
            stroke(14, a, 14, b)
        ring(14, 14, 2)
    elif index == 2:  # Crossed swords
        for a, b in ((6, 21), (22, 7)):
            stroke(a, 6, b, 21, 2)
            step = 1 if b < a else -1
            stroke(b, 15, b+6*step, 21, 2)
    elif index == 3:  # Heraldic shield
        stroke(7, 6, 21, 6, 2)
        for x in (7, 21):
            stroke(x, 7, x, 15, 2)
            stroke(x, 15, 14, 21, 2)
        stroke(14, 7, 14, 20, 2)
        stroke(8, 12, 20, 12, 2)
    elif index == 4:  # Cutter
        stroke(14, 5, 14, 19)
        for y in range(7, 18):
            stroke(12-(y-7)*2//3, y, 12, y)
            stroke(16, y, 16+(y-7)//2, y)
        for d in range(4):
            stroke(5+d, 19+d, 24-d, 19+d)
    elif index == 5:  # Merchant's balance
        stroke(14, 5, 14, 21, 2)
        stroke(10, 21, 19, 21, 2)
        stroke(7, 8, 22, 8, 2)
        for pivot in (8, 21):
            for offset in (-3, 3):
                stroke(pivot, 9, pivot+offset, 16)
            stroke(pivot-3, 16, pivot+2, 16, 2)
            stroke(pivot-1, 18, pivot+1, 18)
    elif index == 6:  # Compass
        ring(14, 14, 9)
        for d in range(-6, 7):
            half = (6-abs(d))//2
            stroke(14+d-half, 14-d-half, 14+d+half, 14-d+half)
    else:  # Crown
        for x in range(6, 24):
            dx = min(x-6, 23-x)
            top = min(9+dx, 6+(8-dx))
            stroke(x, top, x, 17)
        stroke(7, 20, 21, 20, 2)
        for x,y in ((6,7), (14,5), (22,7)):
            stroke(x,y,x,y,2)

    # Centre the original 30-unit glyph designs over the narrower stone.
    glyph = {(x - (30-width)//2, y) for x, y in glyph}
    # Relief on the field. The gilded edge of the selected tab stays visible
    # even when the player cannot distinguish the two background colours.
    for x, y in glyph:
        for i, j in ((-1,0), (1,0), (0,-1), (0,1), (1,1)):
            pixels[(y+j)*width+x+i] = _IRON
    for x, y in glyph:
        pixels[y*width+x] = shine if (x,y-1) not in glyph or (x-1,y) not in glyph else trim
    if selected:
        for x in range(2, width-2):
            pixels[26*width+x] = shine
    return width, 28, pixels


def frames():
    """NAVY_CAPTAIN offsets 0..26, in the order used by native/navy/panel.c."""
    return [
        *(_tile(k) for k in ('locked', 'learn', 'learned', 'unarmed')),
        *(_branch(k, ready) for k in ('down', 'right', 'elbow') for ready in (False, True)),
        *(_tab(i, selected) for i in range(8) for selected in (False, True)),
        # A tiny stone-coloured fleck clears a picture while keeping the
        # native drawing layer bound to a nonempty texture at both scales.
        (2, 2, [(138, 124, 101), None, None, None]),
    ]
