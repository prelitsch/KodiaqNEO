#!/usr/bin/env python3
"""v5 fine line replacements for the remaining silver/chrome icons. Editable master.

Menu and start-up symbols, instrument cluster profile icons, car setup, climate airflow and window
heating, parking camera buttons. Every picture keeps its size, place, symbol and state; red, amber,
dim and the RGB dots keep their meaning. Run directly to write neoui_previews/v5/silver.png.

Not redrawn: third-party and brand marks (MirrorLink, CarPlay, Android Auto, Qi, GTE), SOS, warning
signs and telltales, route guidance arrows and pictures that were already flat.
"""
from math import cos, hypot, pi, sin
from pathlib import Path

from fine_line_icons import ALERT, DIM, INK, NOTES, Canvas, arc, box, closed, flag, line, place, rect
from phone_icons import AMBER, WRENCH
from car_icons import LEAF, MOUNTAIN, PUMP, ROAD, VEINS
from climate_icons import LETTERS, smooth, words
from mcf_inventory import parse, write_png

LETTERS.update({
    '0': [rect(0, 0, 10, 20, 4)],
    '5': [line((10, 0), (1, 0), (0, 9), (7, 9), (10, 12), (10, 17), (7, 20), (2, 20), (0, 18))],
    '6': [line((9, 1), (4, 1), (0, 7), (0, 16), (3, 20), (7, 20), (10, 17), (10, 13), (7, 10), (0, 10))],
    '7': [line((0, 0), (10, 0), (3, 20))],
    '8': [rect(1, 0, 9, 9, 4), rect(0, 9, 10, 20, 4)],
    '9': [line((1, 19), (6, 19), (10, 13), (10, 4), (7, 0), (3, 0), (0, 3), (0, 7), (3, 10), (10, 10))],
})

FAN_GREY = (145, 150, 158)        # camera field of view
RGB_RED, RGB_GREEN, RGB_BLUE = (240, 40, 40), (0, 205, 40), (30, 70, 240)


# A part is (shapes, colour, weight); weight multiplies the stroke of the icon.
def part(shapes, color=INK, weight=1.0):
    return (shapes, color, weight)


def dot(x, y, radius, color=INK):
    """Filled disc; radius is in the units of the drawing."""
    return (('disc', (x, y, radius)), color, 0)


def fill(points, color, alpha):
    """Soft filled polygon."""
    return (('poly', (points, alpha)), color, 0)


def polygon(canvas, points, color, alpha):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    edges = list(zip(points, points[1:]+points[:1]))
    coverage = {}
    for y in range(max(0, int(min(ys))), min(canvas.h, int(max(ys))+2)):
        for x in range(max(0, int(min(xs))), min(canvas.w, int(max(xs))+2)):
            inside = 0
            for sy in range(4):
                for sx in range(4):
                    px, py = x+(sx+0.5)/4, y+(sy+0.5)/4
                    odd = False
                    for (ax, ay), (bx, by) in edges:
                        if (ay > py) != (by > py) and px < ax+(py-ay)*(bx-ax)/(by-ay):
                            odd = not odd
                    inside += odd
            if inside:
                coverage[y*canvas.w+x] = alpha*inside/16
    canvas.paint(coverage, color)


def render(width, height, parts, half):
    """Parts in pixel coordinates, each stroke over a soft dark halo."""
    canvas = Canvas(width, height, (0, 0, 0))
    for data, _, weight in parts:
        if weight:
            canvas.paint(canvas.coverage(data, half*weight+1.2, 0.45), (0, 0, 0))
    for data, color, weight in parts:
        if weight:
            canvas.paint(canvas.coverage(data, half*weight), color)
        elif data[0] == 'disc':
            x, y, radius = data[1]
            canvas.paint(canvas.coverage([line((x, y), (x, y))], radius), color)
        else:
            polygon(canvas, data[1][0], color, data[1][1])
    return canvas.bytes((0, 0, 0))


def moved(parts, scale, ox, oy):
    def point(p):
        return (p[0]*scale+ox, p[1]*scale+oy)

    out = []
    for data, color, weight in parts:
        if weight:
            data = place(data, scale, ox, oy)
        elif data[0] == 'disc':
            x, y, radius = data[1]
            data = ('disc', (*point((x, y)), radius*scale))
        else:
            data = ('poly', ([point(p) for p in data[1][0]], data[1][1]))
        out.append((data, color, weight))
    return out


def extent(parts):
    points = []
    for data, _, weight in parts:
        if weight:
            for kind, d in data:
                points += d if kind == 'line' else [d[:2], d[2:]]
        elif data[0] == 'disc':
            x, y, r = data[1]
            points += [(x-r, y-r), (x+r, y+r)]
        else:
            points += data[1][0]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def visible(record):
    """Box of the original symbol; its black shadow and soft halo do not count."""
    w, raw = record['width'], record['raw']
    at = [k//4 for k in range(0, len(raw), 4) if raw[k+3] > 150 and max(raw[k:k+3]) > 45]
    xs, ys = [i % w for i in at], [i//w for i in at]
    return min(xs), min(ys), max(xs)+1, max(ys)+1


def fitted(record, parts, half):
    """Centre the glyph on the original symbol and give it the same size."""
    x0, y0, x1, y1 = visible(record)
    gx0, gy0, gx1, gy1 = extent(parts)
    scale = min((x1-x0-2*half)/(gx1-gx0), (y1-y0-2*half)/(gy1-gy0))
    placed = moved(parts, scale, (x0+x1)/2-(gx0+gx1)/2*scale, (y0+y1)/2-(gy0+gy1)/2*scale)
    return render(record['width'], record['height'], placed, half)


def turned(shapes, degrees, cx=24, cy=24):
    c, s = cos(degrees*pi/180), sin(degrees*pi/180)
    return [line(*[(cx+(x-cx)*c-(y-cy)*s, cy+(x-cx)*s+(y-cy)*c) for x, y in data]) for _, data in shapes]


def waves(cx, cy, radii, start, end):
    return [arc(cx, cy, r, r, start, end) for r in radii]


# ---- Glyphs on a 48 unit grid ----

RADIO = [rect(4, 15, 44, 41, 3), line((10, 15), (30, 4)), line((9, 21), (39, 21)), arc(32, 31, 5.5, 5.5),
         line((10, 28), (20, 28)), line((10, 34), (20, 34))]
TV = [rect(5, 8, 43, 35, 3), line((15, 42), (33, 42))]
SCREEN = [rect(5, 8, 43, 35, 3), rect(10, 13, 38, 30, 1), line((15, 42), (33, 42))]
VIDEOS = [rect(3, 7, 37, 32, 2), closed((15, 13), (27, 19.5), (15, 26)), line((37, 13), (42, 13), (42, 37), (9, 37), (9, 32)),
          line((42, 18), (47, 18), (47, 42), (15, 42), (15, 37))]
PHOTO = [rect(5, 8, 43, 40, 2), arc(32, 17, 3.5, 3.5), line((9, 36), (19, 23), (27, 32), (31, 28), (39, 36))]
# Handset with the earpiece top right, as on the originals.
HANDPIECE = [closed((33, 5), (43, 12), (37, 20), (31, 18), (26, 21), (20, 28), (18, 33), (20, 37), (13, 44), (6, 38),
                    (7, 31), (14, 22), (23, 13), (28, 10))]
ARROW = [closed((4, 23), (44, 4), (28, 44), (22, 27)), line((22, 27), (44, 4))]
NOTE = NOTES
CAR = [line((11, 20), (15, 10), (18, 8), (30, 8), (33, 10), (37, 20)),
       closed((8, 22), (11, 20), (37, 20), (40, 22), (40, 36), (8, 36)), line((4, 19), (9, 19)), line((39, 19), (44, 19)),
       line((12, 26), (18, 28)), line((36, 26), (30, 28)), line((18, 32), (30, 32)), line((12, 36), (12, 42)),
       line((36, 36), (36, 42))]
# The front car with two more behind it; only the uncovered edges of those are drawn.
GHOST = [line((8, 34), (8, 22), (11, 20), (15, 10), (18, 8), (30, 8), (33, 10), (36, 17)), line((4, 19), (9, 19)),
         line((12, 27), (16, 28))]
QUEUE = place(CAR, 0.72, 23, 19)+place(GHOST, 0.72, 12, 9.5)+place(GHOST, 0.72, 1, 0)
APPS = [rect(10, 4, 23, 17, 2), rect(10, 26, 23, 39, 2), rect(29, 26, 42, 39, 2)]
BANNER = [line((10, 4), (10, 44)), line((10, 7), (17, 5), (25, 10), (32, 10), (41, 8), (41, 27), (32, 29), (25, 29), (17, 24), (10, 26))]

BACK = [closed((15, 5), (3, 13), (15, 21)), line((15, 13), (49, 13), (56, 16), (58, 23), (56, 30), (49, 33), (30, 33))]

FRONT_HEAT = [line((9, 34), (2, 11), (12, 6), (24, 4), (36, 6), (46, 11), (39, 34), (9, 34))]+[
    s for x in (16, 24, 32) for s in (line((x, 39), (x-2, 34), (x+2, 25), (x-1, 18), (x, 12)),
                                     line((x-3, 16), (x, 11), (x+3, 16)))]
REAR_HEAT = [closed((2, 14), (12, 8), (24, 6), (36, 8), (46, 14), (36, 36), (24, 33), (12, 36)),
             line((7, 23), (16, 23), (19, 17), (22, 29), (25, 17), (28, 29), (31, 23), (41, 23))]
WHEEL = [arc(24, 24, 18, 18), arc(24, 24, 5, 5), line((6, 24), (19, 24)), line((29, 24), (42, 24)),
         line((22, 29), (16, 40)), line((26, 29), (32, 40))]
WHEEL_HEAT = [line((7, 25), (2, 11), (14, 5), (28, 3), (40, 5), (46, 11), (40, 36), (33, 36))]+[
    s for x in (21, 28, 35) for s in (line((x, 30), (x+2, 24), (x-1, 17), (x, 11)), line((x-3, 14), (x, 9), (x+3, 14)))
]+place(WHEEL, 0.62, -3, 20)


def persons(lit, bags):
    """Four passengers and two pieces of luggage; the unused ones are dim."""
    out = []
    for n in range(4):
        x, color = 8+n*11, INK if n < lit else DIM
        out += [dot(x, 5, 2.8, color), part([rect(x-3, 11, x+3, 24, 2), line((x, 24), (x, 31))], color)]
    for n in range(2):
        x = 6+n*22
        out.append(part([rect(x, 39, x+14, 48, 2), line((x+4, 39), (x+4, 36), (x+10, 36), (x+10, 39))],
                        INK if n < bags else DIM))
    return out


TYRE_PRESSURE = [line((11, 6), (10, 12), (6, 22), (6, 30), (11, 38)), line((37, 6), (38, 12), (42, 22), (42, 30), (37, 38)),
                 line((11, 38), (37, 38)), line((13, 38), (13, 43)), line((21, 38), (21, 43)), line((29, 38), (29, 43)),
                 line((36, 38), (36, 43)), line((24, 7), (24, 25)), line((24, 31), (24, 32))]
RIM = [arc(24, 24, 20, 20), arc(24, 24, 13, 13), arc(24, 24, 3, 3)]+[
    line((24+6*cos(a*pi/180), 24+6*sin(a*pi/180)), (24+11*cos(a*pi/180), 24+11*sin(a*pi/180))) for a in range(-90, 270, 72)]
SKID = place(CAR, 0.68, 7.5, -4)+[line((17, 28), (21, 31), (13, 37), (12, 40), (19, 45)),
                                 line((33, 28), (37, 31), (29, 37), (28, 40), (35, 45))]
ASSIST = place(CAR, 0.58, 10, 11)+waves(24, 24, (13, 19), 247, 293)+waves(24, 27, (17, 22), 157, 203)+waves(
    24, 27, (17, 22), -23, 23)+[line((10, 4), (6, 14)), line((38, 4), (42, 14)), line((4, 36), (1, 45)), line((44, 36), (47, 45))]
PARK_ASSIST = [line((3, 27), (3, 3), (12, 3), (17, 7), (17, 12), (12, 16), (3, 16))]+place(WHEEL, 0.62, 16, 16)
OIL_CAN = [closed((13, 19), (25, 19), (29, 23), (39, 16), (44, 17), (31, 34), (13, 34)), line((13, 23), (4, 18), (3, 23), (13, 29)),
           line((19, 19), (19, 14)), line((15, 14), (23, 14)), closed((43, 24), (46, 29), (43, 32), (40, 29))]
THERMO = [line((21, 30), (21, 6), (23, 3), (25, 3), (27, 6), (27, 30)), arc(24, 37, 8, 8, -68, 248), line((24, 15), (24, 37)),
          arc(24, 37, 3, 3), line((30, 10), (33, 10)), line((30, 17), (33, 17)), line((30, 24), (33, 24))]
CABLE = [line((40, 6), (24, 6), (18, 10), (20, 15), (30, 17), (34, 21), (32, 27)),
         closed((24, 20), (36, 30), (30, 38), (23, 38), (17, 32), (17, 27)), line((19, 35), (12, 43)), line((24, 39), (19, 45))]
HDC = [arc(17, 15, 12, 12, 100, 360), line((17, 15), (10, 17)), arc(17, 15, 1.5, 1.5), line((17, 3), (17, 6)),
       line((8.5, 6.5), (10.5, 8.5)), line((25.5, 6.5), (23.5, 8.5)), line((0, 24), (7, 22)), line((3, 19), (7, 22), (4, 26)),
       line((18, 39), (15, 32), (20, 27), (28, 22), (33, 16), (40, 14), (46, 18), (47, 23), (43, 27)),
       line((27, 34), (36, 29)), arc(22.5, 37, 3.5, 3.5), arc(40, 28, 3.5, 3.5), line((18, 46), (48, 31))]
NO_DRIVING = [arc(24, 24, 21, 21), line((9, 9), (16, 16)), line((32, 32), (39, 39)),
              line((9, 29), (9, 25), (15, 23), (20, 18), (30, 18), (36, 23), (40, 25), (40, 29), (36, 29)),
              line((20, 29), (29, 29)), arc(16, 29, 3.5, 3.5), arc(33, 29, 3.5, 3.5)]

# Instrument cluster.
ECO_CAR = place(CAR, 0.68, 17, 0)+place(LEAF+VEINS, 0.72, -5, 12)
STOPWATCH = [arc(24, 28, 17, 17), line((24, 17), (24, 29), (31, 22)), line((21, 4), (27, 4)), line((24, 4), (24, 11)),
             line((9, 13), (13, 17))]
SIGNS = [arc(12, 14, 10, 10, 60, 330), line((12, 24), (12, 34)), arc(30, 24, 15, 15), line((30, 39), (30, 47))
         ]+words('50', 11, 10, 0.4)+words('90', 30, 19, 0.52)
GOAL = flag(11, 6, 30, 22)
TREAD = turned([rect(15, 2, 33, 46, 3)]+[line((18, y+3), (21, y), (24, y+3), (27, y), (30, y+3))
                                         for y in (7, 15, 23, 31, 39)], 30)
TURN_OFF = [line((5, 42), (15, 6), (26, 6), (28, 14)), line((31, 26), (35, 42), (5, 42)), line((20, 11), (20, 16)),
            line((20, 23), (20, 28)), line((20, 34), (20, 38)), line((27, 25), (29, 19), (40, 11)), line((32, 9), (41, 10), (40, 19))]
FUEL_RATE = place(PUMP, 0.92, 9, 0)+[arc(9, 38, 8, 8), line((2, 46), (16, 30))]
ENGINE = [closed((13, 16), (18, 11), (32, 11), (32, 17), (41, 17), (41, 37), (19, 37), (13, 31)), line((3, 17), (3, 31)),
          line((3, 24), (13, 24)), line((41, 24), (46, 24)), line((29, 5), (19, 26), (27, 25), (21, 43), (36, 21), (28, 22), (34, 5))]
SHIFTER = [arc(24, 24, 21, 21), line((15, 25), (33, 25)), line((15, 25), (15, 16)),
           line((21, 14), (21, 36)), line((27, 14), (27, 36)), line((33, 14), (33, 36))]
FLOW = [line((17, 12), (11, 12), (11, 18)), line((11, 34), (11, 40), (37, 40), (37, 34)), line((37, 18), (37, 12), (31, 12)),
        line((19, 12), (19, 7), (29, 7), (29, 12), (19, 12)), line((8, 19), (16, 26), (8, 33)), line((33, 19), (41, 26), (33, 33))]
ECO_ARROWS = place(CAR, 0.62, 9, 6)+[closed((19, 35), (29, 35), (29, 40), (34, 40), (24, 48), (14, 40), (19, 40)),
                                     closed((24, 2), (29, 7), (26, 7), (26, 10), (22, 10), (22, 7), (19, 7))]
SPEEDO = [arc(24, 26, 20, 20, 135, 405), line((10, 40), (38, 40)), line((24, 26), (13, 16)), arc(24, 26, 3, 3)]
TURBO = [line((3, 13), (29, 13), (38, 17), (43, 25), (43, 34)), line((3, 21), (13, 21)), line((13, 21), (16, 34), (24, 39), (43, 39)),
         line((28, 19), (28, 33)), line((21, 26), (35, 26)), line((23, 21), (33, 31)), line((33, 21), (23, 31))]


def cluster():
    car_roll = turned(CAR, 12)
    shifter = [part(SHIFTER), dot(14, 13, 3.2)]
    return {
        1890: [part(ECO_CAR)], 1891: [part(STOPWATCH)], 1892: [part(SIGNS)], 1893: [part(GOAL)], 1894: [part(TREAD)],
        1895: [part(ROAD+[line((18, 6), (30, 6)), line((5, 42), (43, 42))])], 1896: [part(PUMP)], 1897: [part(TURN_OFF)], 1898: [part(ENGINE)], 1899: [part(car_roll)],
        1900: [part(ARROW)], 1901: [part(MOUNTAIN+[line((4, 45), (44, 45))])], 1902: shifter, 1903: [part(FLOW[:4]), part(FLOW[4:], weight=1.7)],
        1904: [part(ECO_ARROWS)], 1905: [part(SPEEDO)], 1907: [part(FUEL_RATE)], 1908: [part(TURBO)], 1909: [part(NOTE)],
        1910: [part(ASSIST)],
    }


def menus():
    """Record id -> parts, every one fitted to the box of its original."""
    one = lambda shapes, color=INK: [part(shapes, color)]
    table = {
        # Small main menu icons, then the large ones, then start-up.
        1163: one(RADIO), 1164: one(QUEUE), 1165: one(TV), 1166: one(VIDEOS), 1167: one(HANDPIECE), 1168: one(ARROW),
        1170: one(NOTE), 1172: one(CAR), 1173: one(APPS),
        1628: one(RADIO), 1629: one(QUEUE), 1630: one(SCREEN), 1631: one(PHOTO), 1632: one(BANNER), 1633: one(NOTE),
        1634: one(CAR),
        1996: one(QUEUE), 1997: one(VIDEOS), 1998: one(HANDPIECE), 1999: one(ARROW), 2000: one(CAR), 2001: one(NOTE),
        453: one(QUEUE), 1003: one(BACK), 1004: one(BACK),
        # Car setup and status.
        666: persons(2, 1), 667: persons(4, 2), 668: persons(1, 0), 669: one(TYRE_PRESSURE), 672: one(RIM),
        674: one(SKID), 687: one(SKID), 676: one(WRENCH), 679: one(PARK_ASSIST), 689: one(ASSIST), 693: one(OIL_CAN),
        726: one(THERMO), 728: one(CABLE), 1010: one(HDC), 1011: one(HDC, DIM), 1248: one(NO_DRIVING),
        1912: one(WRENCH), 1916: one([rect(4, 4, 44, 44, 4), line((20, 21), (25, 21), (25, 37)), line((19, 37), (31, 37)),
                                      line((24, 12), (24, 13))]),
        # Window heating: amber is on.
        659: one(REAR_HEAT, AMBER), 1494: one(REAR_HEAT, AMBER), 1495: one(REAR_HEAT),
        1381: one(words('MAX', -17, 20, 0.85)+FRONT_HEAT), 1498: one(WHEEL_HEAT),
    }
    table.update(cluster())
    return table


# Dense or narrow symbols keep thinner strokes than their size would give.
THIN = {659: 1.15, 1494: 1.15, 1495: 1.15, 1498: 1.15, 1381: 1.05, 726: 1.0, 728: 1.05, 1010: 1.05, 1011: 1.05}


# Heavier strokes on the larger pictures.
def weight_for(record):
    x0, y0, x1, y1 = visible(record)
    return min(3.4, max(1.15, max(x1-x0, y1-y0)/44+0.45))


# ---- Drawings placed directly in the pixel grid ----

def zoomed(parts, factor, ox, oy):
    """Coordinates read from an enlarged copy of the original, mapped back to its pixels."""
    return moved(parts, 1/factor, -ox/factor, -oy/factor)


def front_screen(x, y):
    """Small windscreen with three heat arrows, top left at (x, y) on a 100 x 76 grid."""
    shapes = [closed((x, y+16), (x+20, y+4), (x+48, y), (x+76, y+4), (x+96, y+16), (x+74, y+54), (x+22, y+54))]
    for n in (32, 48, 64):
        shapes += [line((x+n, y+70), (x+n-3, y+56), (x+n+3, y+40), (x+n, y+22)), line((x+n-6, y+28), (x+n, y+20), (x+n+6, y+28))]
    return shapes


def block_arrow(x, y, way):
    """Outlined flow arrow starting at (x, y): way 'down' or 'right'."""
    points = [(-12, 0), (12, 0), (12, 34), (28, 34), (0, 66), (-28, 34), (-12, 34)]
    if way == 'right':
        points = [(dy, dx*0.8) for dx, dy in points]
    return closed(*[(x+dx, y+dy) for dx, dy in points])


def seated(x, y):
    """Head and seat of the airflow symbols; (x, y) is the centre of the head."""
    return [arc(x, y, 17, 17),
            line((x+12, y+38), (x-6, y+38), (x-22, y+90), (x-34, y+98), (x-66, y+94), (x-90, y+102), (x-132, y+130),
                 (x-132, y+142), (x-122, y+148), (x-86, y+124), (x-64, y+118), (x-30, y+122), (x-12, y+112), (x+12, y+38))]


def airflow():
    """644 feet, 645 body and feet, 646 and 647 windscreen only (amber is on). 4 times enlarged."""
    def cell(column):
        return column*322+57, 57

    out = {}
    ox, oy = cell(0)
    out[644] = [part(front_screen(ox+32, oy+6)+[block_arrow(ox+52, oy+78, 'down')]+seated(ox+180, oy+55))]
    ox, oy = cell(1)
    out[645] = [part(front_screen(ox+2, oy+4)+[block_arrow(ox+54, oy+90, 'down'), block_arrow(ox+86, oy+76, 'right')]
                     + seated(ox+178, oy+55))]
    for ident, column, color in ((646, 2, AMBER), (647, 3, INK)):
        ox, oy = cell(column)
        out[ident] = [part(front_screen(ox+28, oy+30)+seated(ox+164, oy+46), color)]
    return {i: zoomed(p, 4, *cell(i-644)) for i, p in out.items()}


def topcar(x0, y0, x1, y1):
    """Car seen from above, nose up."""
    w, h = x1-x0, y1-y0
    return [rect(x0, y0, x1, y1, w*0.36),
            closed((x0+w*0.14, y0+h*0.30), (x0+w*0.5, y0+h*0.25), (x1-w*0.14, y0+h*0.30), (x1-w*0.24, y0+h*0.43),
                   (x0+w*0.24, y0+h*0.43)),
            line((x0+w*0.24, y0+h*0.76), (x1-w*0.24, y0+h*0.76)),
            line((x0-w*0.12, y0+h*0.34), (x0, y0+h*0.31)), line((x1+w*0.12, y0+h*0.34), (x1, y0+h*0.31))]


def lying(x0, y0, x1, y1):
    """Car seen from above, lying along x."""
    cx, cy, w, h = (x0+x1)/2, (y0+y1)/2, y1-y0, x1-x0
    return turned(topcar(cx-w/2, cy-h/2, cx+w/2, cy+h/2), -90, cx, cy)


def nose(x0, y0, x1, y1):
    """Car seen from the front."""
    return place(CAR, (x1-x0)/40, x0-4*(x1-x0)/40, (y0+y1)/2-25*(x1-x0)/40)


def field(*points):
    """Grey field of view of a camera."""
    return [fill(list(points), FAN_GREY, 0.32), part([closed(*points)], FAN_GREY, 0.75)]


def camera(x, y, k=1.0):
    """Video camera, lens to the left; top left corner of its body at (x, y)."""
    return [rect(x+36*k, y, x+128*k, y+62*k, 6*k), line((x+56*k, y), (x+56*k, y-18*k), (x+108*k, y-18*k), (x+108*k, y)),
            closed((x+36*k, y+22*k), (x, y+4*k), (x, y+56*k), (x+36*k, y+40*k))]


def parking():
    """Camera and parking buttons, read from the 5 times enlarged originals."""
    def left(column, row):          # sheet of records 1350-1361
        return 5, column*450+5, row*340+17

    def right(column, row):         # sheet of records 1362-1369
        return 5, column*490+25, row*380+37

    out = {}

    def add(ident, where, parts):
        out[ident] = zoomed(parts, *where)

    add(1350, left(0, 0), [
        part([line((55, 130), (140, 130), (160, 150), (160, 195), (140, 215), (55, 215), (55, 130)), line((115, 158), (115, 188)),
              line((160, 172), (170, 172)), closed((272, 105), (385, 70), (385, 165), (300, 192)),
              line((272, 135), (245, 172), (292, 172))]),
        part(waves(120, 165, (50, 78, 108), -60, -10), ALERT), part(waves(120, 165, (58, 88, 120), 15, 60))])
    add(1351, left(1, 0), field((577, 92), (615, 70), (672, 62), (730, 70), (768, 92), (750, 145), (598, 145))+[
        part([line((598, 153), (598, 146), (750, 146), (750, 153))]),
        part([line((625, 314), (625, 195), (645, 175), (700, 175), (722, 195), (722, 314)),
              closed((636, 243), (672, 236), (710, 243), (702, 270), (644, 270)),
              line((612, 260), (625, 248)), line((735, 260), (722, 248))])])
    add(1352, left(2, 0), [
        part([line((1055, 222), (987, 222), (987, 102), (1065, 102), (1120, 118), (1185, 145), (1190, 222), (1132, 222)),
              arc(1093, 214, 34, 34)]),
        part(waves(1180, 188, (35, 62, 92), 5, 65), ALERT)])
    add(1353, left(3, 0), [
        part(topcar(1412, 95, 1474, 238)+topcar(1532, 72, 1616, 245)+topcar(1674, 95, 1742, 238)),
        part([line((x, a), (x, b)) for x in (1505, 1645) for a, b in ((68, 108), (133, 175), (200, 242))]
             + [line((1410, 270), (1740, 270))])])
    add(1354, left(0, 1), [
        part([line((52, 449), (385, 449))], weight=1.6),
        part([line((125, 470), (125, 492)), line((125, 510), (125, 535)), line((125, 553), (125, 578)),
              line((290, 470), (290, 492)), line((290, 510), (290, 535)), line((290, 553), (290, 578))]),
        part([line((55, 492), (90, 492), (105, 508), (105, 535), (90, 552), (55, 552)), line((74, 505), (74, 540))]
             + lying(147, 490, 270, 553)+[rect(312, 492, 384, 552, 16), line((357, 508), (357, 536))])])
    add(1355, left(1, 1), [
        part(lying(562, 480, 795, 566)), part(waves(625, 522, (58, 82, 108), 138, 222)),
        part(waves(730, 522, (78, 104), -44, -4), ALERT), part(waves(730, 522, (78, 104), 4, 44))])
    speaker = closed((1020, 480), (1062, 480), (1108, 442), (1108, 592), (1062, 550), (1020, 550))
    add(1356, left(2, 1), [
        part([line((985, 605), (1025, 568))], ALERT), part([line((1122, 468), (1165, 428))], ALERT),
        part([speaker, closed((1202, 497), (1180, 570), (1228, 570)), line((1162, 584), (1245, 584))])])
    add(1357, left(3, 1), [part(words('MENU', 1575, 465, 4.6))])
    add(1358, left(0, 2), [part(nose(58, 810, 236, 935)+camera(276, 838))])
    add(1359, left(1, 2), [
        part(nose(588, 878, 765, 1003)+turned([rect(758, 752, 852, 812, 6), line((780, 752), (780, 736), (830, 736), (830, 752)),
                                               closed((758, 772), (728, 756), (728, 808), (758, 792))], -45, 790, 790))])
    add(1360, left(2, 2), [
        part(nose(1038, 878, 1215, 1003)+[rect(1095, 718, 1158, 808, 6), line((1095, 735), (1078, 735), (1078, 788), (1095, 788)),
                                          closed((1112, 808), (1102, 850), (1154, 850), (1142, 808))])])
    add(1361, left(3, 2), [
        part([line((1468, 868), (1468, 802), (1638, 802), (1638, 915), (1488, 915)),
              line((1503, 802), (1503, 768), (1606, 768), (1606, 802)),
              closed((1646, 846), (1720, 812), (1720, 910), (1646, 874)), arc(1606, 843, 4, 4)]+words('AV', 1464, 892, 3.7))])
    add(1362, right(0, 0), [
        part([arc(245, 130, 45, 45), line((245, 85), (245, 175))]), fill(arc(245, 130, 45, 45, -90, 90)[1], INK, 1.0),
        dot(148, 243, 28), part([line((148+44*cos(a*pi/180), 243+44*sin(a*pi/180)),
                                       (148+56*cos(a*pi/180), 243+56*sin(a*pi/180))) for a in range(0, 360, 45)]),
        dot(330, 203, 31, RGB_RED), dot(290, 268, 31, RGB_BLUE), dot(370, 268, 31, RGB_GREEN)])
    bays = [line((x, 62), (x+62, 62)) for x in (566, 660, 750, 840)]
    add(1363, right(1, 0), [
        part(bays+[line((566, 172), (640, 172), (640, 322)), line((900, 172), (825, 172), (825, 322))]+topcar(708, 180, 765, 316)),
        part(waves(735, 208, (62, 90, 118), 215, 265)), part(waves(735, 208, (62, 90, 118), -85, -35), ALERT)])
    add(1364, right(2, 0), [
        part([line((1130, 68), (1130, 212), (1056, 212)), line((1315, 68), (1315, 212), (1390, 212))]
             + [line((x, 320), (x+62, 320)) for x in (1056, 1150, 1240, 1330)]+topcar(1196, 84, 1254, 220)),
        part(waves(1222, 204, (44, 71, 98), 95, 150)), part(waves(1222, 204, (44, 71, 98), 30, 85), ALERT)])
    side = topcar(1672, 84, 1768, 322)
    add(1365, right(3, 0), field((1803, 78), (1860, 60), (1885, 105), (1890, 155), (1882, 215), (1860, 250), (1803, 232))+[
        part([line((1803, 80), (1803, 228))], weight=1.4), part(side)])

    def view(ox, oy, mirrored):
        points = [(160, 458), (103, 440), (80, 485), (75, 535), (83, 595), (105, 632), (160, 612)]
        if mirrored:
            points = [(495-x, y) for x, y in points]
        points = [(x+ox, y+oy) for x, y in points]
        post = 335 if mirrored else 160
        return field(*points)+[part([line((post+ox, 462+oy), (post+ox, 608+oy))], weight=1.4)]

    add(1366, right(0, 1), view(0, 0, False)+[part(topcar(202, 464, 296, 702))])
    add(1367, right(1, 1), view(490, 0, False)+view(490, 0, True)+[part(topcar(692, 464, 786, 702))])
    add(1368, right(2, 1), [
        part([line((1072, 688), (1112, 650))], ALERT), part([line((1262, 500), (1308, 458))], ALERT),
        part([arc(1173, 566, 70, 70), arc(1173, 566, 96, 82, 130, 230), arc(1173, 566, 96, 82, -50, 50),
              line((1142, 602), (1173, 522), (1204, 602)), line((1154, 576), (1192, 576)),
              closed((1338, 540), (1308, 630), (1368, 630)), line((1288, 652), (1390, 652))])])
    grid = [line((1540, 605), (1540, 462), (1896, 462), (1896, 697), (1682, 697)),
            line((1570, 605), (1570, 481), (1866, 481), (1866, 676), (1682, 676))]
    grid += [line((x, 462), (x, 481)) for x in (1600, 1635, 1670, 1705, 1740, 1775, 1810, 1840)]
    grid += [line((x, 676), (x, 697)) for x in (1705, 1740, 1775, 1810, 1840)]
    grid += [line((1866, y), (1896, y)) for y in (540, 580, 620, 655)]+[line((1540, y), (1570, y)) for y in (540, 580)]
    add(1369, right(3, 1), [part(grid, FAN_GREY, 0.7), part(lying(1605, 530, 1842, 627)+words('3D', 1596, 637, 3.6))])
    add(1508, (5, 5, 2*380+17), [
        part(words('360', 245, 815, 5.0)+[arc(400, 832, 17, 17), arc(248, 1033, 128, 45, -55, 255),
                                          line((292, 968), (256, 988), (296, 1014))])])
    return out


def ambient(width, height, record, color):
    """Ambient light slider handle: a dark disc with a ring and a small sun."""
    x0, y0, x1, y1 = visible(record)
    if color == DIM:
        x0, y0, x1, y1 = 18, 18, width-18, height-18
    cx, cy, r = (x0+x1)/2, (y0+y1)/2, (x1-x0)/2-1.2
    canvas = Canvas(width, height, (0, 0, 0))
    canvas.paint(canvas.coverage([line((cx, cy), (cx, cy))], r+3, 0.3), (0, 0, 0))
    canvas.paint(canvas.coverage([line((cx, cy), (cx, cy))], r, 0.9), (23, 32, 44))
    rays = [line((cx+r*0.42*cos(a*pi/180), cy+r*0.42*sin(a*pi/180)), (cx+r*0.62*cos(a*pi/180), cy+r*0.62*sin(a*pi/180)))
            for a in range(0, 360, 45)]
    canvas.paint(canvas.coverage([arc(cx, cy, r, r)], 1.3), color)
    canvas.paint(canvas.coverage(rays+[arc(cx, cy, r*0.22, r*0.22)], 1.1), color)
    return canvas.bytes((0, 0, 0))


def icons(old):
    """old: id -> record. Returns id -> new RGBA pixels of the same size."""
    out = {i: fitted(old[i], parts, THIN.get(i) or weight_for(old[i])) for i, parts in menus().items()}
    for i, parts in {**airflow(), **parking()}.items():
        out[i] = render(old[i]['width'], old[i]['height'], parts, 1.15 if i in (1350, 1351, 1352) else 1.05)
    for i, color in ((1318, DIM), (1319, INK)):
        out[i] = ambient(old[i]['width'], old[i]['height'], old[i], color)
    return out


def preview(old, new, path):
    """Before and after pairs on the car's dark background, small pictures doubled."""
    width = 1600
    cells, x, y, row = [], 0, 0, 0
    for ident in sorted(new):
        w, h = old[ident]['width'], old[ident]['height']
        if w > 300:      # start-up pictures: the empty surround is cropped
            crop, k = ((w-120)//2, (h-110)//2, 120, 110), 1
        else:
            crop, k = (0, 0, w, h), 2 if max(w, h) <= 116 else 1
        cw, ch = crop[2]*k*2+22, crop[3]*k+18
        if x+cw > width:
            x, y, row = 0, y+row, 0
        cells.append((ident, x, y, crop, k))
        x, row = x+cw, max(row, ch)
    height = y+row
    page = bytearray(bytes((14, 20, 29, 255))*(width*height))

    def put(px, py, rgb, a):
        i = (py*width+px)*4
        for c in range(3):
            page[i+c] = round(rgb[c]*a+page[i+c]*(1-a))

    for ident, cx, cy, crop, k in cells:
        w = old[ident]['width']
        for column, raw in enumerate((old[ident]['raw'], new[ident])):
            left = cx+4+column*(crop[2]*k+6)
            for py in range(crop[3]*k):
                for px in range(crop[2]*k):
                    s = ((crop[1]+py//k)*w+crop[0]+px//k)*4
                    if raw[s+3]:
                        put(left+px, cy+14+py, raw[s:s+3], raw[s+3]/255)
        label = Canvas(60, 12, (0, 0, 0))
        shapes, at = [], 2
        for letter in str(ident):
            shapes += place(LETTERS[letter], 0.4, at, 2)
            at += 7
        label.paint(label.coverage(shapes, 0.7), (250, 196, 64))
        for i, (r, g, b, a) in enumerate(label.px):
            if a:
                put(cx+4+i % 60, cy+1+i//60, (r, g, b), a)
    write_png(path, width, height, bytes(page), 'RGBA')


def main():
    project = Path(__file__).resolve().parents[1]
    _, rows = parse(project/'neoui_build/v4/NeoUI_v4_skin3.mcf')
    old = {r['id']: r for r in rows}
    new = icons(old)
    for ident, raw in new.items():
        if len(raw) != len(old[ident]['raw']):
            raise ValueError(f'size differs: {ident}')
    preview(old, new, project/'neoui_previews/v5/silver.png')
    print(len(new), sorted(new))


if __name__ == '__main__':
    main()
