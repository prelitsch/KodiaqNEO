#!/usr/bin/env python3
"""Fine line vehicle screen symbols: comfort consumers, car setup, drive profiles, trip data and Green Score.

Green sport timer focus variants become ice blue; eco leaves stay green.
Not redrawn here: warning, safety, assist, tyre, parking camera, service and fluid symbols,
vehicle renderings, logos and animations.
"""
from math import cos, hypot, pi, sin

from climate_icons import SEAT, fan, mirrored, rising, smooth
from fine_line_icons import INK, Canvas, arc, box, closed, eye, line, place, rect
from phone_icons import ICE
from settings_icons import draw
from source_icons import FONT, text

GREEN = (96, 224, 96)
SMALL = 0.78      # footprint of the second, smaller control bar variant

for letter, strokes_ in (('7', [line((0, 0), (10, 0), (3, 20))]), ('L', [line((0, 0), (0, 20), (9, 20))]),
                         ('G', [line((10, 3), (7, 0), (3, 0), (0, 4), (0, 16), (3, 20), (7, 20), (10, 17), (10, 11), (5, 11))])):
    FONT.setdefault(letter, strokes_)


def one(shapes, color=INK):
    return [(shapes, color)]


def at(shapes, scale, x, y):
    return place(shapes, scale, x, y)


def shrunk(parts, k):
    return [(at(shapes, k, 24*(1-k), 24*(1-k)), color) for shapes, color in parts]


def head(x, y, dx, dy, size=4.5):
    """Open arrow head with its tip at (x, y), pointing along the unit vector (dx, dy)."""
    bx, by = x-dx*size, y-dy*size
    return line((bx-dy*size, by+dx*size), (x, y), (bx+dy*size, by-dx*size))


def turn(shapes, degrees, cx=24, cy=24):
    """Rotate line shapes around a centre."""
    c, s = cos(degrees*pi/180), sin(degrees*pi/180)
    return [line(*[(cx+(x-cx)*c-(y-cy)*s, cy+(x-cx)*s+(y-cy)*c) for x, y in data]) for _, data in shapes]


def plus(x, y, r):
    return [line((x-r, y), (x+r, y)), line((x, y-r), (x, y+r))]


SIDE_CAR = [line((5, 33), (5, 27), (11, 25), (17, 18), (31, 18), (38, 25), (43, 27), (43, 33), (39, 33)),
            line((19, 33), (29, 33)), line((5, 33), (9, 33)), arc(14, 33, 4.5, 4.5), arc(34, 33, 4.5, 4.5)]
FRONT_CAR = [line((8, 36), (8, 26), (12, 22), (16, 13), (32, 13), (36, 22), (40, 26), (40, 36), (8, 36)),
             line((12, 22), (36, 22)), arc(14, 29, 2, 2), arc(34, 29, 2, 2), line((12, 36), (12, 41)),
             line((36, 36), (36, 41))]
PUMP = [line((8, 43), (8, 7), (11, 4), (25, 4), (28, 7), (28, 43)), line((5, 43), (31, 43)), rect(12, 10, 24, 20, 2),
        line((28, 22), (33, 24), (34, 35), (37, 38), (40, 35), (40, 16), (34, 10))]
BATTERY = [line((19, 9), (13, 9), (13, 43), (37, 43), (37, 9), (31, 9)), line((19, 9), (19, 4), (31, 4), (31, 9)),
           line((19, 9), (31, 9))]
FLAKE = [s for a in range(0, 360, 60) for s in turn([line((24, 24), (24, 4)), line((19, 6), (24, 11), (29, 6)),
                                                     line((20, 14), (24, 18), (28, 14))], a)]
GAUGE = [arc(24, 26, 19, 19, 130, 410), line((24, 26), (34, 17)), arc(24, 26, 2.5, 2.5)]
CLOCK = [arc(24, 24, 18, 18), line((24, 13), (24, 24), (32, 29))]
GEAR = [closed(*[(24+r*cos((a+d)*pi/180), 24+r*sin((a+d)*pi/180)) for a in range(0, 360, 45)
                 for d, r in ((-13, 14), (-9, 20), (9, 20), (13, 14))]), arc(24, 24, 6, 6)]
BULB = [arc(24, 20, 11, 11, 125, 415), line((18, 29), (19, 36), (29, 36), (30, 29)), line((20, 41), (28, 41))]
CUP = [closed((9, 8), (34, 8), (31, 43), (12, 43)), line((34, 14), (43, 14), (42, 27), (33, 30))]
PLUG = [rect(15, 17, 29, 29, 3), line((19, 17), (19, 10)), line((25, 17), (25, 10)),
        line((22, 29), (22, 34), (15, 37), (15, 45))]
MOUNTAIN = [line((4, 39), (18, 13), (27, 29), (32, 21), (44, 39), (4, 39)), line((13, 22), (18, 26), (23, 21))]
ROAD = [line((5, 42), (18, 6)), line((43, 42), (30, 6)), line((24, 9), (24, 15)), line((24, 22), (24, 28)),
        line((24, 35), (24, 42))]
STEERING = [arc(24, 24, 19, 19), arc(24, 24, 5, 5), line((5, 24), (19, 24)), line((29, 24), (43, 24)),
            line((24, 29), (24, 43))]
LEAF = [smooth([(24, 5), (34, 15), (38, 26), (34, 35), (24, 38), (14, 35), (10, 26), (14, 15)], 8)]
VEINS = [line((24, 13), (24, 45)), line((24, 22), (31, 17)), line((24, 22), (17, 17)), line((24, 30), (32, 24)),
         line((24, 30), (16, 24))]
CAMERA = [rect(5, 15, 32, 36, 3), line((32, 22), (43, 17), (43, 34), (32, 29)), line((12, 15), (12, 10), (24, 10), (24, 15))]
HEADLAMP = [line((24, 10), (32, 10), (40, 15), (44, 24), (40, 33), (32, 38), (24, 38), (24, 10))]
BEAMS = [line((5, y+3), (19, y)) for y in (13, 21, 29, 37)]


def seat_heater(right):
    heat = [s for x in (26, 34, 42) for s in rising(x, 18, 40)]
    return one(SEAT+heat if right else mirrored(SEAT+heat))


def seat_vent(right):
    # the fan is point symmetric, so only its position is mirrored
    return one((SEAT if right else mirrored(SEAT))+fan(35 if right else 13, 16, 13))


def neck_heater(right):
    flows = []
    for y in (8, 18):
        flows += [line((24, y), (29, y-2.5), (35, y+2), (43, y)), head(44, y, 1, -0.15, 4)]
    shapes = SEAT+flows
    return one(shapes if right else mirrored(shapes))


def lamp(front):
    """Fog lamp: front lamps with straight falling beams, the rear lamp with level ones."""
    ys = (15, 24, 33)
    beams = [line((5, y+(3 if front else 0)), (19, y-(1 if front else 0))) for y in ys]
    wave = line((13, 6), (9, 13), (15, 20), (9, 28), (14, 35), (11, 42))
    return one(HEADLAMP+beams+[wave])


def level(up):
    """Headlight range: lamp with beams and an up or down arrow."""
    arrow = [line((8, 41), (8, 7)), head(8, 6 if up else 42, 0, -1 if up else 1)]
    return one(at(HEADLAMP+BEAMS, 0.82, 10, 4)+arrow)


def station(label=None, plug=False):
    shapes = at(PUMP, 0.82, 4, 4)
    if plug:
        shapes = at(PUMP[:3], 0.82, 4, 4)+at(PLUG, 0.85, 14, 6)
    if label:
        return [(at(PUMP, 0.66, 27, 8), INK), (text(label, -10, 18, 0.62), GREEN)]
    return one(shapes)


def battery(mode):
    """High voltage battery with chevrons through its wall: out on the right (use), in from the
    left (charge), or one pointing out on each side (hold)."""
    top = [line((19, 9), (31, 9)), line((19, 9), (19, 4), (31, 4), (31, 9))]

    def wall(x, broken):
        inner = 19 if x == 13 else 31
        if broken:
            return [line((inner, 9), (x, 9), (x, 15)), line((x, 37), (x, 43), (25, 43))]
        return [line((inner, 9), (x, 9), (x, 43), (25, 43))]

    def chevron(x, way=1):
        return line((x, 19), (x+7*way, 26), (x, 33))

    if mode == 'use':
        return one(top+wall(13, False)+wall(37, True)+[chevron(27), chevron(37)])
    if mode == 'charge':
        return one(top+wall(13, True)+wall(37, False)+[chevron(7), chevron(17)])
    return one(top+wall(13, True)+wall(37, True)+[chevron(16, -1), chevron(34)])


def e_mode():
    body = [line((19, 9), (15, 9), (15, 17)), line((19, 9), (19, 4), (31, 4), (31, 9), (19, 9)),
            line((31, 9), (39, 9), (39, 43), (31, 43))]
    return one(body+[arc(18, 33, 13, 13, -50, 270), head(18, 20, 1, 0, 4)]+text('E', 15, 27, 0.62))


def charging_car():
    return one(at(SIDE_CAR, 0.85, 7, -10)+at(PLUG, 0.7, -2, 15)+[line((28, 30), (27, 40), (20, 45), (9, 46))])


def cycle(r=18):
    return [arc(24, 24, r, r, -20, 140), head(24+r*cos(140*pi/180), 24+r*sin(140*pi/180), -0.64, -0.77),
            arc(24, 24, r, r, 160, 320), head(24+r*cos(320*pi/180), 24+r*sin(320*pi/180), 0.64, 0.77)]


def vehicle_settings():
    return one(at(SIDE_CAR, 0.85, 8, 14)+at(GEAR, 0.55, 1, -1))


def hybrid():
    return one(cycle()+[line((13, 26), (20, 20), (25, 25)), line((23, 23), (28, 28), (35, 22))])


def timer_charge():
    thermometer = [line((21, 29), (21, 8), (24, 5), (27, 8), (27, 29)), arc(24, 36, 8, 8, -68, 248),
                   line((24, 18), (24, 36)), arc(24, 36, 3, 3)]
    return one(at(CLOCK, 0.62, 21, -2)+at(PLUG, 0.8, -8, 8)+at(thermometer, 0.62, 16, 18))


def air_lift():
    return one(at(SIDE_CAR, 1.0, 0, -3)+[line((24, 41), (24, 25)), head(24, 24, 0, -1)])


def pause(color):
    return one([rect(12, 8, 20, 40, 2), rect(28, 8, 36, 40, 2)], color)


def stopwatch(color):
    return one([arc(24, 27, 17, 17), line((24, 27), (31, 19)), line((19, 4), (29, 4)), line((24, 4), (24, 10)),
                line((37, 11), (41, 15))], color)


def table():
    t = {
        # Comfort consumers.
        660: one([line((5, 17), (13, 10), (24, 8), (35, 10), (43, 17), (37, 38), (24, 35), (11, 38), (5, 17))]
                 + [s for x in (16, 24, 32) for s in rising(x, 14, 30, 1.6, 2.6)]),
        707: one([line((8, 9), (40, 9), (43, 37), (5, 37), (8, 9)), line((13, 37), (13, 43)), line((35, 37), (35, 43))]
                 + [s for x in (16, 24, 32) for s in rising(x, 15, 31, 1.6, 2.6)]),
        708: one(CUP),
        709: seat_vent(False), 710: seat_vent(True), 711: seat_heater(False), 712: seat_heater(True),
        713: neck_heater(True), 714: neck_heater(False),
        715: one([closed((12, 8), (36, 7), (43, 12), (41, 28), (36, 34), (11, 34), (5, 29), (6, 14)),
                  line((35, 34), (41, 41)), head(43, 43, 0.7, 0.7, 4)]
                 + [s for x in (16, 24, 32) for s in rising(x, 13, 43, 1.6, 2.6)]),
        716: lamp(False), 717: lamp(True),
        718: one(FLAKE), 688: one(FLAKE), 694: one(FLAKE),
        719: one([s for x in (8, 17) for s in rising(x, 5, 37, 2.0, 3.5)]+fan(33, 29, 11)
                 + rising(33, 4, 15, 0, 3.5)+[line((4, 43), (45, 43))]),
        720: one([arc(24, 24, 20, 20, 122, 238), arc(24, 24, 20, 20, -58, 58), rect(14, 4, 34, 44, 4)]
                 + text('12', 18.5, 11, 0.5)+text('V', 21.5, 27, 0.5)),
        # Car setup menu.
        670: one(at(GAUGE, 0.55, -3, -2)+[rect(17, 29, 45, 41, 2)]+[line((x, 29), (x, 34)) for x in (23, 29, 35, 40)]),
        671: one([line((14, 32), (6, 32), (6, 12), (36, 12), (36, 32), (26, 32)), line((36, 32), (45, 32)),
                  arc(20, 33, 6, 6)]),
        673: one([rect(5, 12, 30, 43, 3), line((5, 20), (30, 20)), line((11, 8), (11, 14)), line((24, 8), (24, 14))]
                 + text('17', 11, 25, 0.62)+[arc(35, 14, 10, 10), line((35, 8), (35, 14), (40, 16))]),
        675: one([line((4, 18), (14, 11), (24, 9), (34, 11), (44, 18), (31, 37)), line((4, 18), (17, 37)),
                  arc(24, 46, 11, 11, 230, 310), line((24, 37), (13, 17))]),
        677: one(mirrored(SEAT)),
        678: one([arc(24, 15, 9, 10), arc(24, 44, 17, 17, 180, 360), line((7, 44), (41, 44))]),
        680: one([rect(19, 24, 41, 43, 3), arc(36, 14, 7, 9, 180, 360), line((29, 14), (29, 24)),
                  arc(30, 32, 2, 2), line((30, 34), (30, 37)), line((6, 22), (19, 9)), head(5, 23, -0.7, 0.7),
                  head(20, 8, 0.7, -0.7)]),
        681: one(at(GAUGE, 0.75, -4, -4)+at(PUMP, 0.55, 21, 19)),
        682: one(at(BULB, 0.85, 4, 4)+[line((24, 2), (24, 6)), line((6, 21), (10, 21)), line((38, 21), (42, 21)),
                                         line((11, 8), (14, 11)), line((37, 8), (34, 11)), line((11, 34), (14, 31)),
                                         line((37, 34), (34, 31))]),
        683: one([line((4, 16), (14, 10), (24, 8), (34, 10), (44, 16), (38, 29), (30, 25))]
                 + at(STEERING, 0.55, 3, 19)),
        684: level(True), 698: level(True), 699: level(False),
        685: one([closed((5, 34), (5, 21), (13, 27), (13, 21), (21, 27), (25, 27), (25, 5), (31, 5), (31, 34)),
                  line((37, 27), (41, 27), (44, 31), (44, 39), (40, 43), (14, 43)), head(12, 43, -1, 0)]),
        686: charging_car(),
        690: one([line((5, 18), (15, 11), (24, 9), (33, 11), (43, 18), (31, 36), (17, 36), (5, 18)),
                  line((24, 3), (24, 5)), line((8, 5), (11, 8)), line((40, 5), (37, 8)), line((24, 40), (24, 45)),
                  line((12, 40), (9, 44)), line((36, 40), (39, 44))]),
        692: one(FRONT_CAR),
        # Off-road, instrument and handbook.
        695: one(ROAD), 697: one(MOUNTAIN),
        696: one(at(MOUNTAIN, 0.85, 0, -3)+[closed((35, 29), (38, 36), (45, 36), (39, 40), (42, 47), (35, 43),
                                                    (28, 47), (31, 40), (25, 36), (32, 36))]),
        700: one([line((10, 30), (24, 17), (38, 30))], (176, 188, 198)),
        701: one([line((10, 18), (24, 31), (38, 18))], (176, 188, 198)),
        706: one([line((24, 11), (16, 8), (5, 9), (5, 39), (16, 38), (24, 42), (32, 38), (43, 39), (43, 9), (32, 8),
                       (24, 11), (24, 42)), box(13, 15, 15, 17), line((14, 23), (14, 32))]),
        # Hybrid, battery and charging.
        702: battery('use'), 705: battery('charge'), 704: battery('keep'), 734: battery('use'), 735: battery('charge'),
        703: e_mode(), 721: e_mode(),
        722: one([arc(22, 24, 18, 18, 40, 350), line((22, 13), (22, 24), (29, 28)), line((29, 36), (35, 42), (45, 29))]),
        723: one(cycle()+[line((24, 15), (24, 24), (30, 24))]),
        724: one([s for x in (13, 24, 35) for s in rising(x, 6, 37, 2.4, 3.5)]+[line((6, 43), (42, 43))]),
        725: one(at(PUMP[:3], 0.8, 8, 0)+at(PLUG, 0.8, 18, 0)+plus(8, 39, 6)),
        731: station(plug=True),
        730: one([arc(24, 24, 19, 19)]+text('1X', 14, 17, 0.7)),
        727: one([line((21, 29), (21, 8), (24, 5), (27, 8), (27, 29)), arc(24, 36, 7.5, 7.5, -65, 245),
                  line((24, 18), (24, 36)), line((31, 11), (36, 11)), line((31, 19), (36, 19))]),
        729: one(at(PLUG, 1.15, -1, -7)),
        # Trip data.
        1550: one(PUMP),
        1549: one(at(PUMP, 0.8, 13, -1)+at(PUMP, 0.8, -3, 10)),
        1555: [(LEAF+VEINS, GREEN)],
        945: station(), 947: station(plug=True), 946: station('LPG'), 948: station('CNG'),
        1535: one(GAUGE+[head(12, 12, -0.8, -0.3, 4)]),
        1538: one([line((5, 30), (19, 5)), line((43, 40), (29, 5)), line((24, 6), (24, 11)), line((24, 16), (24, 21))]
                  + eye(18, 36, 11)),
        # Drive profiles.
        1792: one([line((4, 41), (12, 33), (24, 29), (30, 24), (28, 19), (20, 16), (20, 11), (30, 6)),
                   line((22, 43), (36, 35), (44, 27), (43, 20), (34, 16), (33, 12), (37, 7))]),
        1793: one(FLAKE), 1794: one(MOUNTAIN), 1795: one(ROAD),
        1796: one(at(GEAR, 0.72, -1, 12)+at(GEAR, 0.5, 24, 0)),
        1797: one(LEAF+VEINS),
        1798: one([arc(14, 29, 9, 8, 90, 270), arc(24, 23, 11, 11, 195, 340), arc(35, 29, 9, 8, -90, 90),
                   line((14, 37), (35, 37))]),
        # Lap timer.
        1299: one([rect(9, 9, 39, 39, 3)], ICE), 1300: one([rect(9, 9, 39, 39, 3)]),
        1301: one([rect(6, 24, 13, 42, 1), rect(17, 14, 24, 42, 1), rect(28, 6, 35, 42, 1), rect(39, 30, 45, 42, 1)],
                  ICE),
        1302: one([rect(6, 24, 13, 42, 1), rect(17, 14, 24, 42, 1), rect(28, 6, 35, 42, 1), rect(39, 30, 45, 42, 1)]),
        1303: one([closed((12, 6), (41, 24), (12, 42))], ICE), 1304: one([closed((12, 6), (41, 24), (12, 42))]),
        1305: stopwatch(ICE), 1306: stopwatch(INK), 1307: pause(ICE), 1308: pause(INK),
        1311: one([arc(24, 24, 15, 15, -55, 235), head(24+15*cos(235*pi/180), 24+15*sin(235*pi/180), 0.82, -0.57, 6)],
                  (150, 162, 172)),
    }
    for ident, color in ((1309, ICE), (1310, INK)):
        t[ident] = one([arc(24, 24, 18, 18, -130, 180), head(6, 21, -0.15, -1, 7)]+plus(24, 24, 8), color)
    for ident, color in ((1312, ICE), (1313, INK)):
        t[ident] = one([closed((14, 6), (24, 16), (34, 6), (42, 14), (32, 24), (42, 34), (34, 42), (24, 32),
                               (14, 42), (6, 34), (16, 24), (6, 14))], color)
    # Control bar: full size variant and the smaller second variant.
    for big, small, parts in ((1012, 1013, vehicle_settings()), (1016, 1017, hybrid()), (1018, 1019, one(CAMERA)),
                              (1020, 1021, e_mode()), (1022, 1023, timer_charge()), (1025, 1026, battery('use')),
                              (1027, 1028, battery('keep')), (1029, 1030, battery('charge')),
                              (1031, 1032, air_lift())):
        t[big], t[small] = parts, shrunk(parts, SMALL)
    return t


def start_stop_info(width, height):
    """The Start-Stop information button: the word beside the A in its turning arrow."""
    ring = [arc(46, 24, 21, 21, -185, 45), head(46+21*cos(45*pi/180), 24+21*sin(45*pi/180), -0.7, 0.7, 6),
            line((39, 32), (46, 11), (53, 32)), line((42, 25), (50, 25))]
    info = [line((4, 27), (4, 46)), line((10, 46), (10, 33)), line((10, 36), (14, 33), (17, 36), (17, 46)),
            line((25, 46), (25, 29), (28, 27), (30, 27)), line((22, 33), (29, 33)), arc(37, 39.5, 5.5, 6.5)]
    scale = min(width/72, height/50)
    return strokes(width, height, at(ring+info, scale, (width-72*scale)/2, (height-50*scale)/2), scale*2.6/2)


def hand(width, height):
    """Gesture control indicator."""
    shape = [smooth([(17, 43), (8, 32), (7, 26), (11, 25), (16, 31), (13, 14), (16, 11), (19, 14), (22, 25),
                     (22, 8), (25, 5), (28, 8), (29, 24), (31, 10), (34, 8), (37, 11), (35, 26), (39, 17),
                     (42, 17), (43, 20), (39, 36), (32, 43), (24, 45)], 6)]
    scale = min(width, height)/48*0.9
    return strokes(width, height, at(shape, scale, width/2-24*scale, height/2-24*scale), 0.95)


def strokes(width, height, shapes, stroke, color=INK):
    canvas = Canvas(width, height, (0, 0, 0))
    canvas.paint(canvas.coverage(shapes, stroke+1.3, 0.45), (0, 0, 0))
    canvas.paint(canvas.coverage(shapes, stroke), color)
    return canvas.bytes((0, 0, 0))


def green_leaf(record):
    """Green Score leaf level. Outline and brightness come from the original, so every level keeps its
    size, position and meaning; the stacked bands become a crisp edge, a soft fill and fine veins."""
    w, h, raw = record['width'], record['height'], record['raw']
    solid = [raw[i] > 110 for i in range(3, len(raw), 4)]
    inside = [i for i, on in enumerate(solid) if on]
    if not inside:
        return raw
    edge = [(i % w, i//w) for i in inside
            if not (solid[i-1] and solid[i+1] and solid[i-w] and solid[i+w])]
    # level colour: the brightest pixels of the original picture
    bright = sorted((tuple(raw[i*4:i*4+3]) for i in inside), key=sum)[-max(1, len(inside)//25):]
    color = tuple(sum(p[c] for p in bright)//len(bright) for c in range(3))
    xs, ys = [i % w for i in inside], [i//w for i in inside]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    cx, bw, bh = (x0+x1+1)/2, x1-x0, y1-y0

    canvas = Canvas(w, h, (0, 0, 0))
    canvas.paint({i: 0.13+0.17*((i//w-y0)/bh) for i in inside}, color)

    def band(half, strength):
        out = {}
        reach = int(half)+2
        for ex, ey in edge:
            for y in range(max(0, ey-reach), min(h, ey+reach+1)):
                for x in range(max(0, ex-reach), min(w, ex+reach+1)):
                    a = min(1.0, max(0.0, half+0.5-hypot(x-ex, y-ey)))*strength
                    if a > 0 and a > out.get(y*w+x, 0):
                        out[y*w+x] = a
        return out

    canvas.paint({i: a for i, a in band(9, 0.22).items() if solid[i]}, color)
    canvas.paint(band(2.2, 1.0), color)
    mid = [line((cx, y0+bh*0.17), (cx, y1-2))]
    for f, reach in ((0.34, 0.20), (0.47, 0.28), (0.60, 0.27)):
        y = y0+bh*f
        mid += [line((cx, y+bh*0.07), (cx-bw*reach, y-bh*0.03)), line((cx, y+bh*0.07), (cx+bw*reach, y-bh*0.03))]
    canvas.paint(canvas.coverage(mid, 1.3, 0.9), color)
    return canvas.bytes((0, 0, 0))


LEAVES = range(2096, 2106)


def icons(old):
    out = {i: draw(old[i]['width'], old[i]['height'], parts) for i, parts in table().items()}
    out[967] = start_stop_info(old[967]['width'], old[967]['height'])
    out[824] = hand(old[824]['width'], old[824]['height'])
    for i in LEAVES:
        out[i] = green_leaf(old[i])
    return out
