#!/usr/bin/env python3
"""Fine line climate and seat icons: fan, air distribution, A/C, wheel and seat heating, level bars.

Heating stays red, cooling stays blue, amber states stay amber, the green climate dot becomes ice blue.
Deliberately not redrawn: every defrost / window heating picture (records 644-647, 659, 660, 1381,
1494, 1495, 1498), main menu tiles and saving tips art.
"""
from math import pi, sin

from fine_line_icons import ALERT, DIM, INK, Canvas, arc, bounds, box, closed, line, place, rect
from phone_icons import AMBER, ICE
from settings_icons import draw
from source_icons import FONT

BLUE = (74, 128, 255)
GREY = (101, 108, 116)

# Stroke letters on a 10 x 20 grid, in addition to the shared ones.
LETTERS = {
    **FONT,
    'E': [line((10, 0), (0, 0), (0, 20), (10, 20)), line((0, 10), (7, 10))],
    'I': [line((1, 0), (1, 20))],
    'L': [line((0, 0), (0, 20), (9, 20))],
    'M': [line((0, 20), (0, 0), (6, 11), (12, 0), (12, 20))],
    'N': [line((0, 20), (0, 0), (10, 20), (10, 0))],
    'O': [rect(0, 0, 10, 20, 4)],
    'R': [line((0, 20), (0, 0), (7, 0), (10, 3), (10, 8), (7, 11), (0, 11)), line((5, 11), (10, 20))],
    'Y': [line((0, 0), (5, 10), (10, 0)), line((5, 10), (5, 20))],
    '/': [line((0, 20), (8, 0))],
    'a': [arc(5, 14, 5, 6), line((10, 8), (10, 20))],
    'e': [line((0, 14), (10, 14)), arc(5, 14, 5, 6, 45, 360)],
    'r': [line((0, 8), (0, 20)), line((0, 13), (3, 8.5), (7, 9))],
}


def words(value, cx, top, scale):
    """A word centred on cx."""
    parts, at = [], 0
    for letter in value:
        if letter == ' ':
            at += 9
            continue
        strokes = LETTERS[letter]
        parts.append((strokes, at))
        at += bounds(strokes)[2]+5
    left = cx-(at-5)*scale/2
    return [s for strokes, x in parts for s in place(strokes, scale, left+x*scale, top)]


def smooth(points, steps=6):
    """Closed Catmull-Rom curve through the points."""
    n, out = len(points), []
    for i in range(n):
        p0, p1, p2, p3 = (points[(i+k-1) % n] for k in range(4))
        for s in range(steps):
            t = s/steps
            out.append(tuple(0.5*(2*p1[c]+(p2[c]-p0[c])*t+(2*p0[c]-5*p1[c]+4*p2[c]-p3[c])*t*t
                                  + (3*p1[c]-p0[c]-3*p2[c]+p3[c])*t*t*t) for c in (0, 1)))
    return closed(*out)


def fan(cx, cy, r):
    """Four rounded blades around a small hub."""
    blade = [(0.08, -0.18), (-0.14, -0.62), (0.08, -1.0), (0.52, -0.92), (0.56, -0.52), (0.18, -0.12)]
    shapes = []
    for turn in range(4):
        points = blade
        for _ in range(turn):
            points = [(-y, x) for x, y in points]
        shapes.append(smooth([(cx+x*r, cy+y*r) for x, y in points]))
    return shapes+[arc(cx, cy, r*0.1, r*0.1)]


def rising(x, top, bottom, sway=2.0, head=3.0):
    """One warm air arrow: a wavy line with its head on top."""
    start = top+2
    wave = [(x+sway*sin((bottom-start-i*(bottom-start)/12)/(bottom-start)*2*pi), start+i*(bottom-start)/12)
            for i in range(13)]
    return [line(*wave), line((x-head, top+head*1.5), (x, top), (x+head, top+head*1.5))]


def wheel(cx, cy, r):
    k = r/15
    return [arc(cx, cy, r, r, 3, 278), arc(cx, cy, 4*k, 4*k), line((cx-r, cy), (cx-4*k, cy)),
            line((cx+4*k, cy), (cx+r, cy)), line((cx, cy+4*k), (cx, cy+r))]


def wheel_heat(color, waves=INK):
    heat = [s for x in (29, 38, 47) for s in rising(x, 3, 24, 1.4, 2.6)]
    return [(wheel(17, 30, 15), color), (heat, waves)]


def wheel_level(level):
    heat = [s for x in (29, 38, 47) for s in rising(x, 1, 19, 1.4, 2.6)]
    bars = []
    for n in range(3):
        x = 2+n*16
        bars += [rect(x, 42, x+12, 47, 1)]
        if n < level:      # a lit bar is solid
            bars += [line((x+1, 43.7), (x+11, 43.7)), line((x+1, 45.3), (x+11, 45.3))]
    return [(wheel(17, 23, 14), INK), (heat, ALERT), (bars, INK)]


def mirrored(shapes):
    out = []
    for kind, data in shapes:
        if kind == 'box':
            out.append(box(48-data[2], data[1], 48-data[0], data[3]))
        else:
            out.append(line(*[(48-x, y) for x, y in data]))
    return out


SEAT = [rect(6, 3, 12, 9, 2),
        closed((6, 14), (9, 12), (13, 13), (20, 32), (19, 35), (15, 36), (12, 33)),
        closed((14, 39), (25, 38), (38, 37), (43, 39), (41, 43), (33, 45), (19, 45), (14, 43))]


def seat_heat(right):
    heat = [s for x in (26, 34, 42) for s in rising(x, 10, 33)]
    flip = (lambda s: s) if right else mirrored
    return [(flip(SEAT), INK), (flip(heat), ALERT)]


def seat_air(right):
    flip = (lambda s: s) if right else mirrored
    # the fan is point symmetric, mirroring only moves it
    return [(flip(SEAT), INK), (fan(35 if right else 13, 17, 13), BLUE)]


HEAD = [arc(38, 11, 5, 5)]
BODY = [line((36, 21), (31, 33), (28, 35), (17, 35), (8, 43))]
FEET_ARROW = [line((11, 15), (11, 30)), line((6, 25), (11, 30), (16, 25))]
BODY_ARROW = [line((9, 18), (26, 18)), line((21, 13), (26, 18), (21, 23))]
BOTH_ARROWS = [line((13, 12), (27, 12)), line((22, 7), (27, 12), (22, 17)),
               line((9, 18), (9, 30)), line((4, 25), (9, 30), (14, 25))]


def person(arrow, color):
    return [(HEAD+BODY+arrow, color)]


CAR = [line((5, 34), (3, 33), (3, 27), (5, 25), (11, 23), (18, 15), (31, 15), (39, 23), (44, 25), (45, 27),
            (45, 33), (43, 34)), arc(12, 34, 4, 4), arc(36, 34, 4, 4), line((16, 34), (32, 34)),
       line((31, 27), (19, 27)), arc(29, 24, 6, 4, -90, 90), line((23, 23), (19, 27), (23, 31))]


def recirculation(color):
    return [(CAR, color)]


def air_conditioning(color):
    return [(words('A/C', 24, 13, 1.15), color)]


def rear_lock(closed_lock, color):
    shackle = ([line((1, 33), (1, 28)), arc(5, 28, 4, 5, 180, 360), line((9, 28), (9, 33))] if closed_lock else
               [line((1, 33), (1, 28)), arc(5, 28, 4, 5, 180, 340)])
    return [(words('REAR', 35, 15, 0.8)+[rect(-2, 33, 12, 44, 2), arc(5, 38.5, 1, 1)]+shackle, color)]


def one(shapes, color=INK):
    return [(shapes, color)]


def shrunk(parts, k):
    """Scale around the grid centre, to keep the footprint of the original picture."""
    return [(place(shapes, k, 24*(1-k), 24*(1-k)), color) for shapes, color in parts]


# The wide popup and bottom bar pictures sit smaller inside their canvas than the square ones.
FOOTPRINT = {1382: 0.76, 1383: 0.76, 1384: 0.76, 1385: 0.76, 1499: 0.78, 1500: 0.78, 1501: 0.9, 1502: 0.9, 1503: 0.8}


def table():
    park = [s for x in (7, 17) for s in rising(x, 5, 35, 2.5)]
    return {
        638: wheel_level(3), 639: wheel_level(2), 640: wheel_level(1),
        648: one(fan(24, 24, 22)), 649: one(fan(24, 24, 14)),
        650: person(FEET_ARROW, AMBER), 651: person(FEET_ARROW, INK),
        652: person(BOTH_ARROWS, INK), 653: person(BODY_ARROW, AMBER), 654: person(BODY_ARROW, INK),
        655: recirculation(AMBER), 656: recirculation(INK),
        657: air_conditioning(AMBER), 658: air_conditioning(INK),
        661: wheel_heat(AMBER, AMBER), 662: wheel_heat(INK), 663: wheel_heat(INK, ALERT),
        664: wheel_heat(AMBER, AMBER), 665: wheel_heat(INK),
        950: one(words('OFF', 24, 13, 1.1)),
        965: one([line((10, 24), (38, 24)), line((24, 10), (24, 38))], ALERT),
        966: one([line((10, 24), (38, 24))], BLUE),
        1380: one(words('MAX', -7, 19, 0.72)+words('A/C', 41, 15, 0.95)),
        1382: seat_air(True), 1383: seat_air(False), 1384: seat_heat(True), 1385: seat_heat(False),
        1386: one(words('OFF', 24, 14, 1.0)),
        1496: one(words('SYNC', 24, 14, 1.0)), 1497: one(words('SYNC', 24, 14, 1.0), GREY),
        1499: wheel_heat(AMBER, AMBER), 1500: wheel_heat(INK),
        1501: rear_lock(True, AMBER), 1502: rear_lock(False, INK),
        1503: one(park+fan(35, 24, 12)+[line((2, 43), (47, 43))]),
        1504: one(words('ON', 24, 12, 1.2)), 1505: one(words('OFF', 24, 12, 1.2)),
        1506: one(words('CLEAN', 24, 8, 0.72)+words('AIR', 24, 27, 0.72)),
        1507: one(words('Air', 24, 7, 0.82)+words('Care', 24, 28, 0.82)),
    }


def fan_profile(size, radius, weight):
    """Soft, medium and intensive differ in fan size, line weight and number of dots."""
    dots = {12: 1, 15: 2, 18: 3}[radius]
    marks = [arc(24+(n-(dots-1)/2)*8, 46, 1.2, 1.2) for n in range(dots)]
    canvas = Canvas(size, size, (0, 0, 0))
    scale = size/48*0.9
    placed = place(fan(24, 20, radius)+marks, scale, size/2-24*scale, size/2-24*scale)
    stroke = size/40*weight
    canvas.paint(canvas.coverage(placed, stroke+1.3, 0.45), (0, 0, 0))
    canvas.paint(canvas.coverage(placed, stroke), INK)
    return canvas.bytes((0, 0, 0))


PROFILES = {641: (12, 0.85), 642: (15, 1.15), 643: (18, 1.55)}

# Climate dot: ring colour and strength from active (ice) down to disabled.
DOTS = {1295: (ICE, 1.0), 1296: (INK, 1.0), 1297: (INK, 0.6), 1298: (INK, 0.38)}


def dot(size, color, strength):
    canvas = Canvas(size, size, (0, 0, 0))
    mid = size/2
    ring = [arc(mid, mid, size*0.25, size*0.25)]
    core = [arc(mid, mid, size*0.04, size*0.04)]
    canvas.paint(canvas.coverage(ring, 3.4, 0.45*strength), (0, 0, 0))
    if color == ICE:      # soft glow marks the active dot
        canvas.paint(canvas.coverage(ring, 6.0, 0.25), color)
    canvas.paint(canvas.coverage(ring, 1.8, strength), color)
    canvas.paint(canvas.coverage(core, size*0.07, strength), color)
    return canvas.bytes((0, 0, 0))


# Popup level bars: record id -> (lit colour, lit segments). 1733 is "level 0" for both colours.
LEVELS = {1730: (ALERT, 3), 1731: (ALERT, 2), 1732: (ALERT, 1), 1733: (GREY, 0),
          1734: (BLUE, 3), 1735: (BLUE, 2), 1736: (BLUE, 1)}


def segments(record):
    """Column ranges and centre row of the three original bars, so the positions stay put."""
    w, h, raw = record['width'], record['height'], record['raw']
    alpha = raw[3::4]
    solid = [(x, y) for y in range(h) for x in range(w) if alpha[y*w+x] > 128]
    runs = []
    for x in sorted({x for x, _ in solid}):
        if runs and x == runs[-1][1]+1:
            runs[-1][1] = x
        else:
            runs.append([x, x])
    rows = [y for _, y in solid]
    if len(runs) != 3:
        raise ValueError(f'expected three level bars, found {len(runs)}')
    return [(x0, x1+1) for x0, x1 in runs], (min(rows)+max(rows)+1)/2


def level_bars(record, color, lit):
    canvas = Canvas(record['width'], record['height'], (0, 0, 0))
    runs, mid = segments(record)
    for n, (x0, x1) in enumerate(runs):
        bar = [line((x0+4, mid), (x1-4, mid))]
        canvas.paint(canvas.coverage(bar, 5.6, 0.45), (0, 0, 0))
        if n < lit:
            canvas.paint(canvas.coverage(bar, 8.0, 0.22), color)
        canvas.paint(canvas.coverage(bar, 4.0 if n < lit else 2.5), color if n < lit else DIM)
    return canvas.bytes((0, 0, 0))


def icons(old):
    out = {i: draw(old[i]['width'], old[i]['height'], shrunk(parts, FOOTPRINT.get(i, 1.0))) for i, parts in table().items()}
    out.update({i: fan_profile(old[i]['width'], *spec) for i, spec in PROFILES.items()})
    out.update({i: dot(old[i]['width'], *spec) for i, spec in DOTS.items()})
    out.update({i: level_bars(old[i], *spec) for i, spec in LEVELS.items()})
    return out
