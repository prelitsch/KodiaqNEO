#!/usr/bin/env python3
"""Fine line navigation extras: trip data, route options, map controls, list markers and search.

Route type colours keep their meaning (orange shortest, red fastest, green economic), off/mute marks
stay red and formerly green states become ice blue. Not redrawn here: manoeuvre and direction arrows,
compass pictures, warnings and traffic events, cameras, road signs, pins and POI shown on the map,
scale bars, logos and the car position.
"""
from fine_line_icons import ALERT, DIM, INK, Canvas, arc, bounds, box, closed, flag, line, map_sheet, place, rect
from phone_icons import ICE
from source_icons import FONT
from settings_icons import CAR, CLOCK, GLOBE, MAGNIFIER, PIN, STAR

ORANGE = (245, 150, 30)
GREEN = (80, 205, 60)

LETTERS = dict(FONT)
LETTERS.update({
    '0': [rect(0, 0, 10, 20, 4)],
    '5': [line((10, 0), (1, 0), (0, 9), (7, 9), (10, 12), (10, 17), (7, 20), (2, 20), (0, 18))],
    '6': [line((9, 0), (4, 0), (0, 6), (0, 16), (3, 20), (7, 20), (10, 16), (10, 13), (7, 10), (0, 11))],
    '7': [line((0, 0), (10, 0), (3, 20))],
    '8': [rect(1, 0, 9, 9, 3), rect(0, 9, 10, 20, 4)],
    '9': [line((10, 9), (3, 10), (0, 7), (0, 4), (3, 0), (7, 0), (10, 4), (10, 14), (6, 20), (1, 20))],
    'E': [line((10, 0), (0, 0), (0, 20), (10, 20)), line((0, 10), (7, 10))],
    'G': [line((10, 3), (7, 0), (3, 0), (0, 4), (0, 16), (3, 20), (7, 20), (10, 17), (10, 11), (6, 11))],
    'M': [line((0, 20), (0, 0), (6, 10), (12, 0), (12, 20))],
    'T': [line((0, 0), (10, 0)), line((5, 0), (5, 20))],
    'u': [line((0, 8), (0, 17), (3, 20), (6, 20), (9, 17)), line((9, 8), (9, 20))],
    't': [line((3, 2), (3, 17), (6, 20), (8, 19)), line((0, 8), (8, 8))],
    '+': [line((5, 6), (5, 16)), line((0, 11), (10, 11))],
})


def word(value, x, y, scale):
    shapes = []
    for letter in value:
        strokes = LETTERS[letter]
        shapes += place(strokes, scale, x, y)
        x += (bounds(strokes)[2]+4)*scale
    return shapes


def centred(value, cx, cy, height):
    scale = height/20
    width = sum(bounds(LETTERS[c])[2]+4 for c in value)-4
    return word(value, cx-width*scale/2, cy-height/2, scale)


def at(shapes, scale, x, y):
    return place(shapes, scale, x, y)


def one(shapes, color=INK):
    return [(shapes, color)]


def disc(cx, cy, r):
    """Small filled dot."""
    return [arc(cx, cy, r*k/4, r*k/4) for k in (1, 2, 3, 4)]


def pin(letter=''):
    return [arc(24, 18, 14, 14, 145, 395), line((12.5, 26), (24, 46), (35.5, 26))]+(
        centred(letter, 24, 18, 12) if letter else [])


def marker(letter=''):
    return [arc(24, 24, 16, 16)]+(centred(letter, 24, 24, 14) if letter else disc(24, 24, 3))


# Route from the start dot to the chequered destination flag.
ROUTE = [arc(9, 41, 2.5, 2.5), line((12, 41), (22, 41), (26, 37), (22, 32), (18, 28), (21, 24), (28, 24))]
TRIP = ROUTE+flag(28, 5, 16, 11)

CLOCK_FACE = [arc(24, 24, 17, 17), line((24, 14), (24, 24), (31, 28))]
TARGET = [arc(24, 24, 14, 14), arc(24, 24, 4, 4), line((24, 3), (24, 15)), line((24, 33), (24, 45)),
          line((3, 24), (15, 24)), line((33, 24), (45, 24))]

# Route options, shared by the small list icons and the larger setup icons.
WINDSCREEN = [closed((5, 34), (10, 16), (16, 12), (32, 12), (38, 16), (43, 34), (38, 38), (10, 38))]
STICKER = [rect(11, 24, 18, 32, 1)]
TUNNEL = [arc(24, 26, 19, 20, 180, 360), line((5, 26), (5, 43)), line((43, 26), (43, 43)),
          arc(24, 27, 11, 12, 180, 360), line((13, 27), (13, 43)), line((35, 27), (35, 43)),
          line((24, 24), (24, 29)), line((24, 35), (24, 43))]
TRANSPORT = [closed((5, 19), (5, 7), (29, 7), (40, 13), (43, 19)), line((11, 13), (17, 13)), line((23, 13), (29, 13)),
             line((3, 24), (45, 24)),
             closed((7, 39), (7, 34), (15, 34), (19, 29), (30, 29), (34, 34), (42, 34), (40, 39)),
             line((4, 45), (10, 43), (17, 45), (24, 43), (31, 45), (38, 43), (44, 45))]
TOLL = [line((4, 41), (14, 6)), line((32, 41), (22, 6)), line((18, 10), (18, 16)), line((18, 24), (18, 32)),
        arc(36, 35, 9, 4), arc(36, 35, 9, 9, 0, 180), line((27, 35), (27, 40)), line((45, 35), (45, 40))]
HIGHWAY = [line((3, 17), (45, 17)), line((3, 11), (45, 11)), line((11, 17), (11, 28)), line((37, 17), (37, 28)),
           line((17, 17), (7, 43)), line((31, 17), (41, 43)), line((24, 22), (24, 28)), line((24, 35), (24, 42))]
CITY_TOLL = [line((4, 31), (4, 13), (13, 13), (13, 31)), line((13, 22), (13, 7), (25, 7), (25, 27)),
             line((25, 15), (35, 15), (35, 22)), line((4, 31), (19, 31)),
             arc(33, 32, 11, 5), arc(33, 38, 11, 5, 0, 180), line((22, 32), (22, 38)), line((44, 32), (44, 38))]

ROAD = [line((17, 45), (18, 37), (21, 30), (25, 24), (29, 19)), line((47, 45), (40, 41), (35, 36), (34, 29), (37, 19)),
        line((30, 45), (29, 40)), line((28, 35), (29, 31)), line((31, 26), (33, 22))]
SHORTEST = [line((8, 4), (8, 28)), line((3, 10), (8, 4), (13, 10)), line((3, 22), (8, 28), (13, 22))]
FASTEST = [arc(14, 15, 10, 10), line((14, 15), (19, 10)), line((11, 2), (17, 2)), line((14, 2), (14, 5))]
ECO = [arc(14, 11, 7, 7), arc(9, 15, 5, 5, 60, 300), arc(19, 15, 5, 5, -120, 120), line((14, 15), (14, 28))]

BUBBLES = [closed((4, 17), (34, 17), (34, 36), (23, 36), (19, 42), (15, 36), (4, 36)),
           line((10, 17), (10, 12), (39, 12), (39, 30), (34, 30)), line((16, 12), (16, 7), (44, 7), (44, 25), (39, 25))]
BUILDING = [closed((10, 14), (26, 7), (38, 14), (38, 38), (24, 45), (10, 38)), line((10, 14), (24, 20), (38, 14)),
            line((24, 20), (24, 45))]+[line((x, y), (x+6, y+2.6)) for x in (14,) for y in (23, 31)]+[
            line((x, y+2.6), (x+6, y)) for x in (28,) for y in (23, 31)]
MOUNTAINS = [line((3, 39), (17, 14), (25, 28), (31, 20), (45, 39), (3, 39)), line((12, 23), (17, 26), (22, 23))]
SATELLITE = [arc(19, 25, 15, 15, 45, 225), line((8.4, 14.4), (29.6, 35.6)), line((19, 25), (28, 16)),
             arc(28, 16, 1.5, 1.5), arc(28, 16, 9, 9, -80, -10), arc(28, 16, 15, 15, -80, -10),
             line((14, 38), (10, 45), (25, 45), (21, 40))]
STAND = [arc(24, 39, 13, 6, 30, 150), line((24, 45), (24, 41)), line((17, 45), (31, 45))]
MERIDIANS = [arc(24, 20, 17, 17), arc(24, 20, 7, 17), line((24, 3), (24, 37))]+STAND
PARALLELS = [arc(24, 20, 17, 17), line((7, 20), (41, 20)), line((10, 11), (38, 11)), line((10, 29), (38, 29))]+STAND

GLOBE_SMALL = [arc(22, 21, 17, 17), arc(22, 21, 8, 17), line((5, 21), (39, 21)), line((9, 11), (35, 11))]
SWAP = [line((18, 34), (44, 34)), line((38, 29), (44, 34), (38, 39)), line((44, 43), (18, 43)),
        line((24, 39), (18, 43), (24, 47))]
CROSS_MARK = [line((27, 30), (43, 46)), line((43, 30), (27, 46))]
SPEAKER = [closed((6, 18), (14, 18), (26, 8), (26, 40), (14, 30), (6, 30))]
INFO_BADGE = [arc(37, 36, 9, 9), line((37, 34), (37, 41)), line((37, 30), (37, 31))]

PERSPECTIVE = [closed((13, 6), (41, 6), (46, 30), (6, 30)), line((10, 18), (22, 19), (34, 15), (44, 18)),
               line((28, 6), (24, 18), (27, 30))]
FLAT = [rect(8, 4, 44, 30, 3), line((8, 18), (22, 19), (34, 14), (44, 16)), line((27, 4), (23, 18), (28, 30))]


def map_mode(sheet, label):
    return [(sheet, INK), (word(label, 3, 31, 0.75), ICE)]


def overview(color):
    """Whole route on a map, looked at from above."""
    sheet = [line((29, 14), (6, 14), (6, 44), (42, 44), (42, 24))]
    route = [line((12, 36), (15, 29), (19, 31), (21, 37), (26, 37), (28, 30)),
             line((31, 24), (37, 30)), line((37, 24), (31, 30))]
    eye = [arc(38, 16, 11, 11, 225, 315), arc(38, 0, 11, 11, 45, 135), arc(38, 8, 2, 2)]
    return [(sheet+route+eye, color)]


def zoom(badge, color=INK):
    return [([arc(29, 19, 15, 15), line((18, 30), (5, 43))]+badge, color)]


def route_stop(width, height, label):
    """Route progress list: the line runs through the whole row, the stop is a ring on it."""
    canvas = Canvas(width, height, (0, 0, 0))
    cx, cy = 29, 41
    if label is None:           # destination: the line ends here
        shapes = [line((cx, 4), (cx, cy-11)), arc(cx, cy, 11, 11)]+disc(cx, cy, 3)
    else:
        shapes = [line((cx, 3), (cx, cy-8)), arc(cx, cy, 8, 8), line((cx, cy+8), (cx, height-1))]
        # The firmware puts 13 and 14 to the right of the line; keep them there.
        label_x = 46 if label in ('13', '14') else 12 if len(label) > 1 else 14
        shapes += centred(label, label_x, 59, 17)
    canvas.paint(canvas.coverage(shapes, 2.8, 0.45), (0, 0, 0))
    canvas.paint(canvas.coverage(shapes, 1.5), INK)
    return canvas.bytes((0, 0, 0))


def draw(width, height, parts, factor=0.9):
    """The shared 48 unit grid, with a minimum line weight for the small trip icons."""
    scale = min(width, height)/48*factor
    ox, oy = width/2-24*scale, height/2-24*scale
    stroke = max(1.15, min(width, height)/44)
    canvas = Canvas(width, height, (0, 0, 0))
    placed = [(place(shapes, scale, ox, oy), color) for shapes, color in parts]
    canvas.paint(canvas.coverage([s for shapes, _ in placed for s in shapes], stroke+1.3, 0.45), (0, 0, 0))
    for shapes, color in placed:
        canvas.paint(canvas.coverage(shapes, stroke), color)
    return canvas.bytes((0, 0, 0))


def split_dots(active, count):
    """Split screen page indicator, at the positions of the original dots."""
    canvas = Canvas(52, 52, (0, 0, 0))
    xs = (14, 27, 40) if count == 3 else (20, 33)
    for index, x in enumerate(xs):
        on = index == active
        shapes = disc(x, 27, 5 if on else 2.2)
        canvas.paint(canvas.coverage(shapes, 2.4, 0.45), (0, 0, 0))
        canvas.paint(canvas.coverage(shapes, 1.0), ICE if on else INK)
    return canvas.bytes((0, 0, 0))


def table():
    """Record id -> list of (shapes, colour) layers on the 48 unit grid."""
    tmc = one(centred('TMC', 24, 24, 19))
    t = {
        # Trip data on the map.
        87: one([arc(24, 24, 18, 18), line((24, 6), (24, 24), (39, 15))]+[
            line((24, 24), (24+x, 24+y)) for x, y in ((6, -15), (11, -12))]),
        88: one(at(TARGET, 0.82, 0, 8)+[line((37, 3), (37, 17)), line((30, 10), (44, 10))]),
        89: one(TARGET),
        90: one(at(CLOCK_FACE, 0.82, 9, -1)+word('+d', 1, 29, 0.8)),
        91: one(CLOCK_FACE),
        # Route options.
        132: [(WINDSCREEN, INK), (STICKER, ICE)], 1098: [(WINDSCREEN, INK), (STICKER, ICE)],
        133: one(TUNNEL), 1099: one(TUNNEL), 134: one(TRANSPORT), 1100: one(TRANSPORT),
        135: one(TOLL), 1101: one(TOLL), 136: one(HIGHWAY), 1102: one(HIGHWAY), 1103: one(CITY_TOLL),
        # Route alternatives.
        1245: [(SHORTEST+ROAD, ORANGE)], 1246: [(FASTEST+ROAD, ALERT)], 1247: [(ECO+ROAD, GREEN)],
        # GPS data and altitude.
        310: one(SATELLITE), 311: one(MERIDIANS), 312: one(PARALLELS), 313: one(MOUNTAINS), 456: one(MOUNTAINS),
        # Waypoint mode, traffic sources.
        375: one([arc(24, 24, 18, 18)]+disc(24, 24, 6)),
        376: one([closed((15, 9), (38, 24), (15, 39))]),
        377: tmc,
        378: one(centred('TMC', 24, 13, 15)+[rect(8, 26, 30, 38, 2), arc(36, 36, 9, 4), arc(36, 36, 9, 8, 0, 180),
                                             line((27, 36), (27, 40)), line((45, 36), (45, 40))]),
        380: tmc+[([line((7, 43), (41, 5))], ALERT)],
        379: one(GLOBE),
        404: [(GLOBE_SMALL, INK), (SWAP, ICE)],
        405: [(GLOBE_SMALL, INK), (CROSS_MARK, ALERT)],
        # Search, guidance, map and long press menu.
        391: one(MAGNIFIER),
        392: one([line((2, 34), (18, 34)), line((12, 28), (18, 34), (12, 40))]+flag(25, 7, 19, 14)),
        406: one(TRIP),
        407: one([rect(5, 9, 43, 39, 4)]+at(STAR, 0.55, 11, 11)),
        408: one(BUBBLES),
        410: one([line((13, 45), (13, 5)), closed((13, 7), (37, 7), (37, 24), (13, 24))]),
        411: one(BUILDING),
        430: one(ROUTE+flag(28, 3, 16, 11)+INFO_BADGE), 431: one(ROUTE+flag(28, 3, 16, 11)+INFO_BADGE),
        443: one([rect(4, 15, 37, 41, 3), line((10, 15), (10, 9), (44, 9), (44, 34), (37, 34)),
                  closed((16, 21), (27, 28), (16, 35))]),
        452: one(flag(23, 3, 17, 12)+[line((23, 28), (23, 32))]+[
            line((23+x*4, 38+y*3), (23+x*15, 38+y*9)) for x, y in ((-1, -1), (1, -1), (-1, 1), (1, 1))]),
        455: one([arc(24, 24, 18, 18), arc(24, 24, 9, 9)]+disc(24, 24, 2)),
        428: map_mode(PERSPECTIVE, '3D'), 429: map_mode(FLAT, '2D'),
        # Map buttons.
        1406: one([line((18, 33), (18, 17), (21, 8), (24, 3), (27, 8), (30, 17), (30, 33), (18, 33)),
                   line((18, 24), (11, 32), (11, 38), (18, 34)), line((30, 24), (37, 32), (37, 38), (30, 34)),
                   arc(24, 18, 3, 3), line((21, 39), (21, 43)), line((27, 39), (27, 43)), line((24, 39), (24, 47))]),
        1407: one([rect(16, 11, 32, 37, 6), line((19, 20), (29, 20)), line((19, 30), (29, 30)),
                   line((20, 4), (24, -1), (28, 4)), line((20, 44), (24, 49), (28, 44)),
                   line((8, 20), (3, 24), (8, 28)), line((40, 20), (45, 24), (40, 28))]),
        1408: one([rect(3, 9, 45, 39, 5),
                   closed((11, 26), (13, 19), (20, 15), (29, 14), (36, 19), (37, 27), (31, 33), (22, 31), (15, 33)),
                   arc(25, 24, 5, 4, 20, 330)]),
        1409: overview(ICE), 1410: overview(INK),
        1411: zoom([line((22, 19), (36, 19))]),
        1414: zoom([line((22, 19), (36, 19)), line((29, 12), (29, 26))]),
        1412: map_mode(PERSPECTIVE, '3D'), 1413: map_mode(FLAT, '2D'),
        1415: [([arc(17, 18, 14, 14, 40, 320), line((8, 29), (2, 42))], ICE), (word('Auto', 18, 12, 0.56), ICE)],
        1416: [([arc(17, 18, 14, 14, 40, 320), line((8, 29), (2, 42))], INK), (word('Auto', 18, 12, 0.56), INK)],
        1417: one(flag(3, 13, 17, 12)+[line((25, 14), (43, 14), (43, 33), (25, 33)), line((37, 8), (43, 14), (37, 20)),
                                      line((31, 27), (25, 33), (31, 39))]),
        1418: [(SPEAKER, INK), ([line((10, 44), (40, 6))], ALERT)],
        1490: one([line((5, 3), (5, 45)), line((13, 3), (13, 45)), line((27, 24), (18, 24)), line((23, 19), (18, 24), (23, 29)),
                   arc(38, 24, 9, 9), closed((38, 19), (42, 28), (38, 26), (34, 28)), line((38, 3), (38, 15)),
                   line((38, 33), (38, 45))]),
    }
    # Numbered markers and pins of the map list (the red pins drawn on the map stay as they are).
    for ident, letter in zip(range(419, 428), 'HGFEDCBA '):
        t[ident] = one(marker(letter.strip()))
    for ident, letter in zip(range(412, 417), 'FEDCB'):
        t[ident] = one(pin(letter))
    t[417], t[418] = one(pin('A')), one(pin())
    return t


def icons(old):
    out = {ident: draw(old[ident]['width'], old[ident]['height'], parts) for ident, parts in table().items()}
    for ident, active, count in ((381, 2, 3), (382, 1, 3), (383, 1, 2), (384, 0, 3), (385, 0, 2)):
        out[ident] = split_dots(active, count)
    # Records 1188..1206 count down from stop 19 to stop 1.
    for ident in range(1188, 1207):
        out[ident] = route_stop(old[ident]['width'], old[ident]['height'], str(1207-ident))
    out[1207] = route_stop(old[1207]['width'], old[1207]['height'], None)
    return out
