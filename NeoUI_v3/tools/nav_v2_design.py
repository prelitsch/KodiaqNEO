#!/usr/bin/env python3
"""Navigation restyle, design preview only: new artwork in two badge variants and compare.html.

Original artwork in a calm, flat map-app manner. Renders a representative set of every restylable
family at the exact record size of the style ISO images.cff. Writes only neoui_previews/nav_v2/;
no images.cff, no package, nothing for the car.

  A  round balloons: discs, small tail on the map
  B  soft squares: rounded squares, small tail on the map
"""
import base64
import html
import struct
import sys
from math import atan2, cos, hypot, pi, sin, sqrt
from pathlib import Path

sys.dont_write_bytecode = True

from nav_v2_inventory import OUT, FAMILIES, decode, encode, family, load

WHITE = (255, 255, 255)
EDGE = (8, 10, 14)
INK = (32, 35, 42)
GRAPHITE = (58, 63, 74)
BLUE = (30, 128, 240)
RED = (232, 68, 58)
ORANGE = (240, 138, 36)
BROWN = (178, 122, 76)
AMBER = (226, 156, 8)
GREEN = (48, 170, 84)
TEAL = (16, 152, 172)
PINK = (226, 76, 144)
PURPLE = (146, 92, 214)
INDIGO = (102, 104, 214)
SLATE = (104, 116, 138)

COLOURS = dict.fromkeys(('Airport', 'Bus_Stop', 'Car_Parks', 'Car_Rental', 'Car_Transport', 'Train_Station',
                         'Motorway_Exit_Access', 'Rest_Area', 'Tourist_Information'), BLUE)
COLOURS.update(dict.fromkeys(('Gas_Station', 'LPG_Gas_Station', 'Natural_gas_filling_station'), TEAL))
COLOURS.update(dict.fromkeys(('Charging-Station', 'Charging-Station_Fast', 'Park', 'Golf', 'Sports_Complexes',
                              'Skiing', 'Boating'), GREEN))
COLOURS.update(dict.fromkeys(('Restaurants',), ORANGE))
COLOURS.update(dict.fromkeys(('Coffee_Shop',), BROWN))
COLOURS.update(dict.fromkeys(('Shopping_Centres', 'Clothing_Store', 'Consumer_Electronics_Store'), AMBER))
COLOURS.update(dict.fromkeys(('Hospital', 'Pharmacy', 'Medical_Servie'), RED))
COLOURS.update(dict.fromkeys(('Hotels_and_Motels',), INDIGO))
COLOURS.update(dict.fromkeys(('Cinema', 'Nightlife', 'Casino', 'Performing_Arts', 'Amusement_Parks',
                              'Wine_and_Spirits'), PINK))
COLOURS.update(dict.fromkeys(('Museums', 'Monuments', 'Tourist_Attractions'), PURPLE))
COLOURS.update(dict.fromkeys(('ATM', 'Bank', 'Cemetery', 'Companies', 'Convention_Center', 'Education',
                              'Embassy', 'Government', 'Place_of_Worship', 'Police', 'Post_Office'), SLATE))


def clamp(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else v


def mix(a, b, t):
    return tuple(a[i]+(b[i]-a[i])*t for i in range(3))


# ---- signed distance shapes -------------------------------------------------------------------

def circle(cx, cy, r):
    return lambda x, y: hypot(x-cx, y-cy)-r


def ring(cx, cy, r, w):
    return lambda x, y: abs(hypot(x-cx, y-cy)-r)-w/2


def box(x0, y0, x1, y1, r=0.0):
    cx, cy, hw, hh = (x0+x1)/2, (y0+y1)/2, (x1-x0)/2, (y1-y0)/2

    def sd(x, y):
        qx, qy = abs(x-cx)-hw+r, abs(y-cy)-hh+r
        return hypot(max(qx, 0), max(qy, 0))+min(max(qx, qy), 0)-r
    return sd


def stroke(w, *pts):
    """Polyline with round caps and joins."""
    segments = list(zip(pts, pts[1:]))

    def sd(x, y):
        best = 1e9
        for (ax, ay), (bx, by) in segments:
            dx, dy = bx-ax, by-ay
            t = clamp(((x-ax)*dx+(y-ay)*dy)/((dx*dx+dy*dy) or 1))
            best = min(best, hypot(x-ax-t*dx, y-ay-t*dy))
        return best-w/2
    return sd


def poly(*pts, r=0.0):
    edges = list(zip(pts, pts[1:]+pts[:1]))

    def sd(x, y):
        best, inside = 1e9, False
        for (ax, ay), (bx, by) in edges:
            dx, dy = bx-ax, by-ay
            t = clamp(((x-ax)*dx+(y-ay)*dy)/((dx*dx+dy*dy) or 1))
            best = min(best, hypot(x-ax-t*dx, y-ay-t*dy))
            if (ay > y) != (by > y) and x < ax+(y-ay)*dx/dy:
                inside = not inside
        return (-best if inside else best)-r
    return sd


def arc(cx, cy, r, a0, a1, w):
    """Stroked arc, degrees clockwise from the positive x axis (y points down)."""
    n = max(6, int(abs(a1-a0)/10))
    return stroke(w, *[(cx+r*cos((a0+(a1-a0)*i/n)*pi/180), cy+r*sin((a0+(a1-a0)*i/n)*pi/180))
                       for i in range(n+1)])


def moved(sd, dx, dy):
    return lambda x, y: sd(x-dx, y-dy)


def union(*sds):
    return lambda x, y: min(s(x, y) for s in sds)


def smooth(a, b, k):
    def sd(x, y):
        da, db = a(x, y), b(x, y)
        h = clamp(0.5+0.5*(db-da)/k)
        return db+(da-db)*h-k*h*(1-h)
    return sd


# ---- painting ---------------------------------------------------------------------------------

class Art:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [[0.0, 0.0, 0.0, 0.0] for _ in range(w*h)]

    def cover(self, i, colour, a):
        if a <= 0:
            return
        p = self.px[i]
        out = a+p[3]*(1-a)
        for c in range(3):
            p[c] = (colour[c]*a+p[c]*p[3]*(1-a))/out
        p[3] = out

    def fill(self, sd, colour, alpha=1.0, grow=0.0, soft=1.0):
        """colour is a tuple or a function of y."""
        for y in range(self.h):
            c = colour(y+0.5) if callable(colour) else colour
            for x in range(self.w):
                a = clamp(0.5-(sd(x+0.5, y+0.5)-grow)/soft)*alpha
                if a > 0:
                    self.cover(y*self.w+x, c, a)

    def mask(self, mask, colour):
        for i, a in enumerate(mask):
            if a > 0:
                self.cover(i, colour, a)

    def png(self):
        out = bytearray()
        for r, g, b, a in self.px:
            v = round(a*255)
            out += bytes((round(r), round(g), round(b), v)) if v else b'\0\0\0\0'
        return encode(self.w, self.h, bytes(out))


def glyph_mask(w, h, ops, cx, cy, size):
    """ops: [(add?, sd)] on a 24 unit grid, applied in order."""
    s = size/24
    out = [0.0]*(w*h)
    for y in range(h):
        v = (y+0.5-cy)/s+12
        for x in range(w):
            u = (x+0.5-cx)/s+12
            if not (-2 < u < 26 and -2 < v < 26):
                continue
            a = 0.0
            for add, sd in ops:
                c = clamp(0.5-sd(u, v)*s)
                a = max(a, c) if add else a*(1-c)
            out[y*w+x] = a
    return out


def on(*sds):
    return [(True, s) for s in sds]


def cut(*sds):
    return [(False, s) for s in sds]


# ---- pictograms (24 unit grid) ----------------------------------------------------------------

def car(y=0.0):
    return (on(poly((6, 10+y), (8, 5.5+y), (16, 5.5+y), (18, 10+y), r=1.0), box(3, 9.5+y, 21, 17+y, 2.5),
               box(4.5, 15+y, 8, 20+y, 1.2), box(16, 15+y, 19.5, 20+y, 1.2))
            + cut(poly((8.3, 9.4+y), (9.4, 6.9+y), (14.6, 6.9+y), (15.7, 9.4+y), r=0.2),
                  circle(7, 13.3+y, 1.5), circle(17, 13.3+y, 1.5)))


def pump(dx=0.0):
    return (on(box(4+dx, 3, 14+dx, 21, 2), box(3+dx, 19.5, 15+dx, 22, 1),
               stroke(2, (14+dx, 11), (16.5+dx, 11.5), (17+dx, 17), (19+dx, 18.5), (20.5+dx, 17), (20.5+dx, 8),
                      (17.5+dx, 5)))
            + cut(box(6+dx, 5.5, 12+dx, 10.5, .7)))


def letters(text, x, y, height, width):
    """Tiny stroke capitals and digits, for LPG/CNG/pins/stopovers. Returns shapes."""
    table = {
        'A': [((0, 6), (2, 0), (4, 6)), ((.8, 4), (3.2, 4))],
        'B': [((0, 0), (0, 6), (2.8, 6), (4, 4.8), (4, 4.1), (2.8, 3), (0, 3)), ((2.8, 3), (3.7, 2.1), (3.7, 1),
              (2.6, 0), (0, 0))],
        'C': [((4, 1.2), (2.8, 0), (1.2, 0), (0, 1.4), (0, 4.6), (1.2, 6), (2.8, 6), (4, 4.8))],
        'D': [((0, 0), (0, 6), (2.2, 6), (4, 4.3), (4, 1.7), (2.2, 0), (0, 0))],
        'E': [((3.8, 0), (0, 0), (0, 6), (3.8, 6)), ((0, 3), (3, 3))],
        'F': [((3.8, 0), (0, 0), (0, 6)), ((0, 3), (3, 3))],
        'G': [((4, 1.2), (2.8, 0), (1.2, 0), (0, 1.4), (0, 4.6), (1.2, 6), (2.8, 6), (4, 4.8), (4, 3.2),
              (2.3, 3.2))],
        'H': [((0, 0), (0, 6)), ((4, 0), (4, 6)), ((0, 3), (4, 3))],
        'L': [((0, 0), (0, 6), (3.6, 6))],
        'N': [((0, 6), (0, 0), (4, 6), (4, 0))],
        'P': [((0, 6), (0, 0), (2.8, 0), (4, 1.2), (4, 2), (2.8, 3.2), (0, 3.2))],
        '0': [((1.3, 0), (2.7, 0), (4, 1.6), (4, 4.4), (2.7, 6), (1.3, 6), (0, 4.4), (0, 1.6), (1.3, 0))],
        '1': [((.8, 1.4), (2.6, 0), (2.6, 6))],
        '2': [((0, 1.4), (1.2, 0), (2.8, 0), (4, 1.2), (4, 2), (0, 6), (4, 6))],
        '3': [((0, 0), (4, 0), (1.8, 2.5), (2.8, 2.5), (4, 3.7), (4, 4.8), (2.8, 6), (1.2, 6), (0, 4.9))],
        '4': [((3, 6), (3, 0), (0, 4.2), (4, 4.2))],
        '5': [((3.8, 0), (.4, 0), (0, 2.8), (2.8, 2.6), (4, 3.8), (4, 4.8), (2.8, 6), (1, 6), (0, 5))],
        '6': [((3.4, 0), (1.6, 0), (0, 2.4), (0, 4.6), (1.3, 6), (2.7, 6), (4, 4.6), (4, 3.9), (2.8, 2.7),
              (.2, 2.9))],
        '7': [((0, 0), (4, 0), (1.4, 6))],
        '8': [((1.2, 0), (2.8, 0), (3.8, 1), (3.8, 1.9), (2.8, 2.8), (1.2, 2.8), (.2, 1.9), (.2, 1), (1.2, 0)),
              ((1.2, 2.8), (0, 3.9), (0, 4.9), (1.2, 6), (2.8, 6), (4, 4.9), (4, 3.9), (2.8, 2.8))],
        '9': [((3.8, 3.1), (1.2, 3.3), (0, 2.1), (0, 1.4), (1.3, 0), (2.7, 0), (4, 1.4), (4, 3.6), (2.4, 6),
              (.6, 6))],
    }
    w = height*4/6
    advance = w+width*1.9
    left = x-(len(text)*advance-width*1.9)/2
    shapes = []
    for n, char in enumerate(text):
        for points in table[char]:
            shapes.append(stroke(width, *[(left+n*advance+px*w/4, y-height/2+py*height/6) for px, py in points]))
    return shapes


def pumped(text):
    return pump(-1)+cut(box(0, 13, 24, 24))+on(box(3, 11.5, 13, 14, 0), *letters(text, 12, 19.5, 7, 1.7))


PLANE = on(stroke(3.2, (12, 3), (12, 19)), poly((12, 8.5), (22, 14), (22, 16), (12, 13.2), (2, 16), (2, 14), r=.4),
           poly((12, 16.5), (16.5, 20), (16.5, 21.5), (12, 20.4), (7.5, 21.5), (7.5, 20), r=.3))
BOLT = poly((13.6, 2.5), (6, 13.6), (11, 13.6), (10.2, 21.5), (18, 10.2), (12.9, 10.2), r=.3)
PLUG = on(box(6.5, 8, 17.5, 16, 2.5), stroke(2.4, (9.5, 3.5), (9.5, 8)), stroke(2.4, (14.5, 3.5), (14.5, 8)),
          poly((8, 15), (16, 15), (14, 18), (10, 18)), stroke(2.4, (12, 17), (12, 21.5)))


def flag_cloth(phase=None, dy=0.0):
    """Outline points of a waving flag; phase in turns, None for a still one."""
    def wave(x):
        return 1.3*sin((x-7)/13*2*pi+(phase or 0)*2*pi)*(x-7)/13 if phase is not None else 0
    top = [(x, 4+dy+wave(x)) for x in (7, 9, 11, 13, 15, 17, 19, 20)]
    return top+[(x, y+9) for x, y in reversed(top)], wave


def chequered(phase=None):
    points, wave = flag_cloth(phase)
    ops = on(poly(*points, r=.6), stroke(2, (6, 4), (6, 21.5)))
    for col in range(4):
        for row in range(3):
            if (col+row) % 2:
                x0, x1 = 7.2+col*3.2, 10.4+col*3.2
                y0 = 4+row*3
                ops += cut(poly((x0, y0+wave(x0)), (x1, y0+wave(x1)), (x1, y0+3+wave(x1)), (x0, y0+3+wave(x0))))
    return ops


FLAG = on(poly(*flag_cloth(.15)[0], r=.6), stroke(2, (6, 4), (6, 21.5)))
HOUSE = (on(poly((2.5, 11.5), (12, 3), (21.5, 11.5), (19, 11.5), (19, 20.5), (5, 20.5), (5, 11.5), r=.8))
         + cut(box(9.7, 14, 14.3, 22, .8)))
STAR = on(poly(*[(12+(10.5 if i % 2 == 0 else 4.6)*cos((-90+36*i)*pi/180),
                  12.8+(10.5 if i % 2 == 0 else 4.6)*sin((-90+36*i)*pi/180)) for i in range(10)], r=.5))

GLYPHS = {
    'Car_Parks': on(stroke(3.6, (8, 20), (8, 4), (13.5, 4), (16.5, 6), (17.5, 9), (16.5, 12), (13.5, 13.5), (8, 13.5))),
    'Gas_Station': pump(),
    'LPG_Gas_Station': pumped('LPG'),
    'Natural_gas_filling_station': pumped('CNG'),
    'Charging-Station': PLUG,
    'Charging-Station_Fast': on(BOLT),
    'Restaurants': (on(box(5.4, 3, 7, 10), box(8.2, 3, 9.8, 10), box(11, 3, 12.6, 10), box(5.4, 8, 12.6, 11.5, 2),
                       stroke(2.6, (9, 11), (9, 21)), stroke(2.6, (17, 13), (17, 21)),
                       poly((15.5, 14.5), (15.5, 8), (17, 4), (18.8, 2.8), (18.8, 14.5), r=.3))),
    'Coffee_Shop': (on(poly((4, 9.5), (16, 9.5), (15, 16.5), (12.5, 19), (7.5, 19), (5, 16.5), r=.8),
                       arc(16, 12.5, 3, -90, 90, 2), stroke(2, (3.5, 21.5), (17, 21.5)),
                       stroke(1.7, (8, 6.5), (9, 5), (8, 3.5), (8.6, 2.5)),
                       stroke(1.7, (12, 6.5), (13, 5), (12, 3.5), (12.6, 2.5)))),
    'Hotels_and_Motels': on(stroke(2.4, (3.5, 5), (3.5, 19)), box(3.5, 13, 21.5, 16.5, .8),
                            stroke(2.4, (20.5, 14), (20.5, 19)), circle(7.6, 9.8, 2.4), box(10.8, 8, 21.5, 12.5, 2.2)),
    'Hospital': on(box(9, 3, 15, 21, 1.2), box(3, 9, 21, 15, 1.2)),
    'Pharmacy': (on(stroke(9, (7.5, 16.5), (16.5, 7.5))) + cut(stroke(1.5, (8.6, 8.6), (15.4, 15.4)))),
    'Medical_Servie': (on(box(3, 7.5, 21, 20.5, 2.5), stroke(2, (9, 7), (9, 4), (15, 4), (15, 7)))
                       + cut(box(10.6, 10, 13.4, 18), box(8, 12.6, 16, 15.4))),
    'Airport': PLANE,
    'Train_Station': (on(box(5.5, 2.5, 18.5, 17.5, 4), stroke(2, (8.5, 17), (6, 21.5)),
                         stroke(2, (15.5, 17), (18, 21.5)))
                      + cut(box(7.6, 6, 16.4, 11, 1), circle(8.8, 14.4, 1.4), circle(15.2, 14.4, 1.4))),
    'Bus_Stop': (on(box(4.5, 3, 19.5, 18.5, 3), box(6, 17, 9, 21.5, 1), box(15, 17, 18, 21.5, 1),
                    box(2.6, 8, 4.5, 12, .8), box(19.5, 8, 21.4, 12, .8))
                 + cut(box(6.5, 6.5, 17.5, 12.5, .8), circle(7.8, 15.6, 1.3), circle(16.2, 15.6, 1.3))),
    'Car_Rental': (car(3.5)+on(ring(7, 5, 2.4, 1.8), stroke(1.8, (9.5, 5), (18, 5)), stroke(1.8, (15, 5), (15, 8)),
                               stroke(1.8, (18, 5), (18, 7.5)))),
    'Shopping_Centres': (on(stroke(2, (2, 4), (5, 4), (8, 16), (18, 16)), poly((6, 7), (21.5, 7), (19, 13.5),
                            (7.8, 13.5), r=.6), circle(9, 19.8, 1.9), circle(17, 19.8, 1.9))),
    'Clothing_Store': on(poly((8.5, 3.5), (10, 5.5), (14, 5.5), (15.5, 3.5), (22, 7.5), (19.8, 11.8), (17, 10.5),
                              (17, 20.5), (7, 20.5), (7, 10.5), (4.2, 11.8), (2, 7.5), r=.5)),
    'ATM': (on(box(2.5, 5.5, 21.5, 18.5, 2.5)) + cut(box(2, 8.3, 22, 11.2), box(5, 14, 11, 16, .5))),
    'Bank': (on(box(2.5, 6, 21.5, 18, 2)) + cut(circle(12, 12, 3.6), circle(5.8, 12, 1.1), circle(18.2, 12, 1.1))
             + on(circle(12, 12, 1.7))),
    'Museums': on(poly((2.5, 8), (12, 2.5), (21.5, 8), r=.6), box(3, 9.4, 21, 11), box(5, 11, 7.6, 18),
                  box(10.7, 11, 13.3, 18), box(16.4, 11, 19, 18), box(3, 18.5, 21, 21, .5)),
    'Post_Office': (on(box(2.5, 5.5, 21.5, 18.5, 2))
                    + cut(stroke(1.6, (3.5, 7), (12, 13.5), (20.5, 7)))),
    'Police': (on(poly((12, 2.5), (20, 5.5), (19.2, 13.5), (16.5, 18), (12, 21.5), (7.5, 18), (4.8, 13.5), (4, 5.5),
                       r=.6)) + [(False, s) for _, s in STAR for s in [lambda x, y, s=s: s(12+(x-12)/.52,
                                                                                         12+(y-12)/.52)*.52]]),
    'Cinema': (on(box(3, 9, 21, 20.5, 2), poly((3, 7.6), (4.2, 4.4), (20, 2.8), (20.6, 6), r=.4))
               + cut(stroke(1.5, (7.5, 3.4), (9.6, 7.4)), stroke(1.5, (13, 2.8), (15.1, 6.8)))),
    'Park': on(circle(12, 8, 5.6), circle(8, 11.5, 4.2), circle(16, 11.5, 4.2), stroke(2.6, (12, 11), (12, 21)),
               stroke(1.8, (6, 21.5), (18, 21.5))),
    'Golf': on(stroke(2, (10, 3), (10, 19)), poly((11, 3), (20, 6.5), (11, 10), r=.3),
               stroke(2, (4.5, 20), (7, 18.6), (13, 18.6), (15.5, 20), (13, 21.5), (7, 21.5), (4.5, 20))),
    'Tourist_Information': on(circle(12, 5, 2.6), stroke(3.6, (12, 11), (12, 20)), stroke(2.2, (9.5, 10.5), (12, 10.5)),
                              stroke(2.2, (9, 20.5), (15, 20.5))),
    'Tourist_Attractions': (on(box(2.5, 7, 21.5, 19.5, 3), poly((8, 7.5), (9.6, 4.5), (14.4, 4.5), (16, 7.5), r=.5))
                            + cut(circle(12, 13.2, 4.4)) + on(circle(12, 13.2, 2.4))),
    'Monuments': (on(box(5, 9, 19, 21, .6), box(4, 4, 7.6, 10, .4), box(10.2, 4, 13.8, 10, .4),
                     box(16.4, 4, 20, 10, .4))
                  + cut(box(10, 15, 14, 22, 2))),
    'Nightlife': on(poly((3, 4), (21, 4), (12, 13), r=.6), stroke(2, (12, 12), (12, 20)), stroke(2, (7.5, 20.8),
                    (16.5, 20.8))),
    'Wine_and_Spirits': (on(poly((6.5, 3), (17.5, 3), (18, 8.5), (16, 12), (12, 13.6), (8, 12), (6, 8.5), r=.6),
                            stroke(2, (12, 13), (12, 20)), stroke(2, (7.8, 20.8), (16.2, 20.8)))),
    'Casino': on(poly((12, 2.5), (20.5, 11.5), (12, 14), (3.5, 11.5), r=1), circle(7.6, 13.2, 4.2),
                 circle(16.4, 13.2, 4.2), poly((12, 13), (15, 21.5), (9, 21.5), r=.4)),
    'Education': on(poly((1.5, 8.5), (12, 3.5), (22.5, 8.5), (12, 13.5), r=.4),
                    poly((6, 12), (12, 15), (18, 12), (18, 17.5), (12, 20.5), (6, 17.5), r=.6),
                    stroke(1.6, (21, 9), (21, 17))),
    'Place_of_Worship': (on(stroke(1.8, (12, 2), (12, 7)), stroke(1.8, (10, 3.8), (14, 3.8)),
                            poly((7, 12), (12, 6.8), (17, 12), (17, 21), (7, 21), r=.4),
                            poly((2.5, 16), (7.5, 13), (7.5, 21), (2.5, 21), r=.4),
                            poly((16.5, 13), (21.5, 16), (21.5, 21), (16.5, 21), r=.4))
                         + cut(box(10.3, 15.5, 13.7, 23, 1.7))),
}

# ---- the 14 categories that the design preview still showed with the original line symbol ------

def _wheel(angle):
    return (12+7.4*cos(angle*pi/180), 9.6+7.4*sin(angle*pi/180))


GLYPHS.update({
    'Amusement_Parks': (on(ring(12, 9.6, 7.4, 1.6), *[stroke(1.1, (12, 9.6), _wheel(a)) for a in range(0, 360, 60)])
                        + on(*[circle(*_wheel(a), 1.9) for a in range(0, 360, 60)])
                        + on(circle(12, 9.6, 2.0), stroke(2.2, (12, 10), (7, 21.5)), stroke(2.2, (12, 10), (17, 21.5)),
                             stroke(1.8, (5, 21.6), (19, 21.6)))),
    'Boating': on(poly((11, 2.5), (11, 14.5), (3.5, 14.5), r=.5), poly((13.2, 5.5), (19.5, 14.5), (13.2, 14.5), r=.5),
                  poly((2.5, 16.5), (21.5, 16.5), (18, 20), (6, 20), r=.6),
                  stroke(1.5, (3, 22.3), (6, 21.3), (9, 22.3), (12, 21.3), (15, 22.3), (18, 21.3), (21, 22.3))),
    'Car_Transport': (on(poly((5.5, 8), (8, 4), (15, 4), (18, 8), r=.8), box(2.5, 7.5, 21.5, 13.5, 2),
                         box(1.5, 16.2, 22.5, 18.4, .6), circle(6, 20.4, 2), circle(18, 20.4, 2))
                      + cut(circle(6.5, 10.6, 1.2), circle(17.5, 10.6, 1.2))
                      + on(circle(7, 14, 1.9), circle(17, 14, 1.9))),
    'Cemetery': (on(box(5.5, 2.5, 18.5, 22, 6.5), box(2.5, 20, 21.5, 22.5, .8))
                 + cut(box(10.8, 6, 13.2, 16, .3), box(8, 8.6, 16, 11, .3))),
    'Companies': (on(poly((2.5, 21), (2.5, 11), (8.5, 14.5), (8.5, 11), (14.5, 14.5), (14.5, 11), (16, 11),
                          (16.8, 3), (20.6, 3), (21.5, 21), r=.5))
                  + cut(box(5, 16.5, 7.6, 18.8, .3), box(10.7, 16.5, 13.3, 18.8, .3), box(16.4, 16.5, 19, 18.8, .3))),
    'Consumer_Electronics_Store': on(arc(12, 12.5, 8.2, 180, 360, 2.4), stroke(2.4, (3.8, 12.5), (3.8, 15)),
                                     stroke(2.4, (20.2, 12.5), (20.2, 15)), box(2.6, 13, 8, 21, 2.2),
                                     box(16, 13, 21.4, 21, 2.2)),
    'Convention_Center': on(stroke(1.7, (4, 5), (4, 21.5)), stroke(1.7, (10.5, 3), (10.5, 21.5)),
                            stroke(1.7, (17, 5), (17, 21.5)), poly((4.4, 5), (9, 6.8), (4.4, 10), r=.3),
                            poly((10.9, 3), (16, 5), (10.9, 8.6), r=.3), poly((17.4, 5), (22, 6.8), (17.4, 10), r=.3),
                            stroke(1.8, (2.5, 21.5), (19.5, 21.5))),
    'Embassy': (on(stroke(1.5, (12, 2), (12, 9)), poly((12.5, 2), (19, 2), (19, 6.4), (12.5, 6.4), r=.3),
                   poly((3, 12.5), (12, 7.6), (21, 12.5), r=.6), box(4.5, 12.5, 19.5, 21, .4),
                   box(2.5, 20, 21.5, 22.4, .6))
                + cut(box(10.2, 15.5, 13.8, 20, 1.5), box(6.2, 14.6, 8.4, 17.6, .3),
                      box(15.6, 14.6, 17.8, 17.6, .3))),
    'Government': (on(stroke(1.5, (12, 2.2), (12, 5)), box(9.6, 4.4, 14.4, 6.4, .6),
                      lambda x, y: max(hypot(x-12, y-12.8)-6.4, y-12.4), box(4, 12, 20, 14, .3),
                      box(5, 14, 7.4, 19.4), box(9, 14, 10.8, 19.4), box(13.2, 14, 15, 19.4), box(16.6, 14, 19, 19.4),
                      box(2.5, 19, 21.5, 22, .6))),
    'Motorway_Exit_Access': (on(stroke(3.6, (7, 21.5), (7, 3.5)),
                                stroke(3.6, (7.5, 19), (8.5, 15), (11, 12), (16.5, 7.5)),
                                poly((12.6, 4.2), (20.8, 3.4), (20, 11.6), r=.6))),
    'Performing_Arts': (on(poly((2.5, 3), (13, 3), (12.6, 10), (10, 14), (7.8, 15), (5.4, 14), (3, 10), r=1))
                        + cut(circle(5.6, 7, 1.3), circle(10, 7, 1.3), arc(7.8, 9.2, 2.4, 20, 160, 1.4))
                        + cut(poly((9.8, 8.4), (22.4, 8.4), (22, 17), (18.8, 22), (16, 23), (13.2, 22), (10.2, 17),
                                   r=1))
                        + on(poly((11, 9.6), (21.5, 9.6), (21.1, 16.5), (18.5, 20.6), (16.2, 21.6), (14, 20.6),
                                  (11.4, 16.5), r=.8))
                        + cut(circle(14.1, 13.4, 1.3), circle(18.5, 13.4, 1.3), arc(16.3, 19.8, 2.5, 215, 325, 1.4))),
    'Rest_Area': on(box(2, 11.5, 14, 13.8, .7), stroke(1.9, (5.5, 12.5), (3, 21.5)),
                    stroke(1.9, (10.5, 12.5), (13, 21.5)), stroke(1.9, (1.8, 17.3), (14.2, 17.3)),
                    circle(18.5, 7.5, 4.4), circle(18.5, 11, 3.2), stroke(2.2, (18.5, 11), (18.5, 21.5))),
    'Skiing': on(circle(15.6, 4.2, 2.6), stroke(3.0, (13.4, 8), (9.8, 13), (14, 15.4), (12.2, 19.2)),
                 stroke(2.0, (13, 9), (17.6, 11.6), (20.4, 10.4)), stroke(1.5, (16.8, 11.4), (20.8, 19)),
                 stroke(2.0, (2.5, 15.6), (17, 22.3), (20, 21.6))),
    'Sports_Complexes': (on(circle(12, 12, 10))
                         + cut(poly((12, 8.3), (15.5, 10.9), (14.2, 15), (9.8, 15), (8.5, 10.9), r=.3),
                               *[stroke(1.3, (12+4*cos(a*pi/180), 12+4*sin(a*pi/180)),
                                        (12+10*cos(a*pi/180), 12+10*sin(a*pi/180))) for a in range(-90, 270, 72)])),
})


def original_glyph(png):
    """White pictogram of an original badge as a coverage mask (for categories not redrawn here)."""
    w, h, px = decode(png)
    lit = [clamp((min(px[i:i+3])-150)/90)*(px[i+3]/255) for i in range(0, len(px), 4)]
    inner = [a if 3 <= i % w < w-3 and 3 <= i//w < h-(9 if h == 58 else 4) else 0.0 for i, a in enumerate(lit)]
    return w, h, inner


def centred_mask(w, h, source, cx, cy, limit):
    """Move (and if needed shrink) an original pictogram into the new badge."""
    sw, sh, mask = source
    lit = [(i % sw, i//sw) for i, a in enumerate(mask) if a > .4]
    x0, x1 = min(p[0] for p in lit), max(p[0] for p in lit)+1
    y0, y1 = min(p[1] for p in lit), max(p[1] for p in lit)+1
    scale = min(1.0, limit/max(x1-x0, y1-y0))
    out = []
    for y in range(h):
        for x in range(w):
            total = 0.0
            for i in range(3):
                for j in range(3):
                    u = int((x+(i+.5)/3-cx)/scale+(x0+x1)/2)
                    v = int((y+(j+.5)/3-cy)/scale+(y0+y1)/2)
                    if 0 <= u < sw and 0 <= v < sh:
                        total += mask[v*sw+u]
            out.append(total/9)
    return out


# ---- outlines ---------------------------------------------------------------------------------

def head(style, cx, cy, r):
    """The body of a badge: disc (A) or soft square (B) of 'radius' r."""
    if style == 'A':
        return circle(cx, cy, r)
    k = r*.94
    return box(cx-k, cy-k, cx+k, cy+k, r*.52)


def balloon(style, cx, cy, r, tip):
    """Body with a short tail ending at (cx, tip)."""
    top = cy+r*.6
    tail = poly((cx-r*.36, top), (cx+r*.36, top), (cx+1.0, tip-1.2), (cx-1.0, tip-1.2), r=1.0)
    return smooth(head(style, cx, cy, r), tail, r*.16)


# category badge canvas -> (cx, cy, r, tip or None, glyph size, ring width)
BADGES = {
    (58, 58): (29, 24.5, 22.5, 57.6, 29, 2.0),
    (44, 39): (22, 17, 15.6, 38.8, 21, 1.5),
    (52, 52): (26, 26, 23, None, 31, 0),
    (39, 39): (19.5, 19.5, 17.5, None, 24.5, 0),
}


def shade(colour):
    """Barely there top-to-bottom light, as on flat map markers."""
    def at(y, top, bottom):
        return mix(mix(colour, WHITE, .14), mix(colour, EDGE, .06), clamp((y-top)/(bottom-top)))
    return at


def plate(art, sd, colour, top, bottom, ring_w, lift=True):
    """Soft lift, hairline, white ring and flat colour fill."""
    if lift:
        art.fill(moved(sd, 0, 1.1), EDGE, .38, grow=.6, soft=3.0)
    if ring_w:
        art.fill(sd, mix(WHITE, EDGE, .55), .55, grow=.6)
        art.fill(sd, WHITE)
    tone = shade(colour)
    art.fill(sd, lambda y: tone(y, top, bottom), grow=-ring_w)


def outline_for(style, size):
    cx, cy, r, tip, _, _ = BADGES[size]
    return balloon(style, cx, cy, r, tip) if tip else head(style, cx, cy, r)


def badge(style, size, category, original=None):
    w, h = size
    cx, cy, r, tip, glyph, ring_w = BADGES[size]
    art = Art(w, h)
    plate(art, outline_for(style, size), COLOURS[category], cy-r, cy+r, ring_w, lift=bool(tip))
    if category in GLYPHS:
        mask = glyph_mask(w, h, GLYPHS[category], cx, cy, glyph*(.94 if style == 'A' else 1.0))
    else:
        mask = centred_mask(w, h, original, cx, cy, glyph)
    art.mask(mask, WHITE)
    return art.png()


def cluster(style, size, light=False):
    """Two more bodies peeking out up and to the right of the badge drawn at (0, 8)."""
    badge_size, step = ((58, 58), 4) if size == (66, 66) else ((44, 39), 3)
    cx, cy, r, tip, _, ring_w = BADGES[badge_size]
    front = balloon(style, cx, cy+8, r, tip+8)
    art = Art(*size)
    for n in (2, 1):
        sd = head(style, cx+n*step, cy+8-n*step, r)
        clipped = (lambda s: lambda x, y: max(s(x, y), -front(x, y)+.4))(sd)
        base = (226, 228, 234) if light else (150, 158, 174)
        art.fill(clipped, mix(WHITE, EDGE, .1*n), grow=0)
        art.fill((lambda s: lambda x, y: max(s(x, y)+ring_w*.7, -front(x, y)+1.6))(sd), mix(base, EDGE, .14*(n-1)))
    return art.png()


def silhouette_shadow(size, sd, place, alpha, soft, hole=None):
    """2D map shadow: sd in badge coordinates, placed at 'place' on the shadow canvas."""
    art = Art(*size)
    art.fill(moved(sd, *place), EDGE, alpha, grow=.3, soft=soft)
    return art.png()


# ---- pins and markers -------------------------------------------------------------------------

def bbox(png):
    w, h, px = decode(png)
    lit = [(i % w, i//w) for i in range(w*h) if px[i*4+3] > 140]
    return min(p[0] for p in lit), min(p[1] for p in lit), max(p[0] for p in lit)+1, max(p[1] for p in lit)+1


def marker(style, png, colour, letter, ink=WHITE, ring_colour=WHITE):
    """A pin filling the footprint of the original one, so its tip stays where it was."""
    w, h, _ = decode(png)
    x0, y0, x1, y1 = bbox(png)
    cx, tip = (x0+x1)/2, y1-.2
    r = min((x1-x0)/2, (tip-y0)*.40)
    cy = y0+r+.3
    sd = balloon(style, cx, cy, r, tip)
    art = Art(w, h)
    art.fill(moved(sd, 0, 1), EDGE, .35, grow=.5, soft=2.6)
    art.fill(sd, mix(ring_colour, EDGE, .5), .5, grow=.7)
    art.fill(sd, ring_colour)
    ring_w = max(1.1, r*.12)
    art.fill(sd, colour, grow=-ring_w)
    if letter:
        height = r*1.05
        stroke_w = max(1.5, r*.20)
        art.fill(union(*letters(letter, cx, cy, height, stroke_w)), ink)
    else:
        art.fill(circle(cx, cy, r*.32), ink)
    return art.png()


def disc_marker(style, png, letter):
    """Traffic list marker: only the small lettered button, in its old place."""
    w, h, _ = decode(png)
    x0, y0, x1, y1 = bbox(png)
    cx, cy, r = (x0+x1)/2, (y0+y1)/2, min(x1-x0, y1-y0)/2
    r = min(r, min(cx, cy, w-cx, h-cy)-.5)
    sd = head(style, cx, cy, r)
    art = Art(w, h)
    art.fill(moved(sd, 0, 1), EDGE, .4, grow=.5, soft=2.6)
    art.fill(sd, WHITE)
    art.fill(sd, GRAPHITE, grow=-max(1.2, r*.14))
    if letter:
        art.fill(union(*letters(letter, cx, cy, r*.95, max(1.3, r*.18))), WHITE)
    return art.png()


# destination/stopover/home/misc: canvas -> (cx, cy, r, tip)
FLAGS = {
    (96, 120): (29, 45, 22, 80.6), (72, 90): (21, 34, 16.5, 61.6),
    (64, 70): (32, 23, 18.5, 48.0), (48, 52): (24, 17.5, 13.5, 35.6),
}


def flag_marker(style, size, kind, number=None, frame=None):
    cx, cy, r, tip = FLAGS[size]
    if kind == 'Misc' and size == (48, 52):   # this one record is anchored at its centre
        cy, tip = 22, None
    sd = balloon(style, cx, cy, r, tip) if tip else head(style, cx, cy, r)
    art = Art(*size)
    colour = {'Destination': RED, 'Stopover': GRAPHITE, 'Home': BLUE, 'Misc': AMBER}[kind]
    if frame is not None and kind == 'Stopover':   # calm pulse ring in place of the waving cloth
        t = frame/12
        grow = (1-cos(t*2*pi))/2
        art.fill((lambda s: lambda x, y: s(x, y)-1.0-3.0*grow)(head(style, cx, cy, r)), BLUE, .15+.3*(1-grow))
    plate(art, sd, colour, cy-r, cy+r, max(1.4, r*.11))
    phase = None if frame is None else frame/12
    if number:
        art.fill(union(*letters(number, cx, cy, r*.95, max(1.7, r*.17))), WHITE)
    else:
        ops = {'Destination': chequered(phase), 'Stopover': FLAG, 'Home': HOUSE, 'Misc': STAR}[kind]
        if kind == 'Stopover' and phase is not None:
            ops = on(poly(*flag_cloth(phase)[0], r=.6), stroke(2, (6, 4), (6, 21.5)))
        art.mask(glyph_mask(*size, ops, cx, cy, r*1.32), WHITE)
    return art.png()


def city(style, size, capital):
    w, h = size
    c, r = w/2, w/2-1
    art = Art(w, h)
    if capital:
        art.fill(head(style, c, c, r), EDGE, .55, grow=.8)
        art.fill(head(style, c, c, r), WHITE)
        art.fill(circle(c, c, r*.45), INK)
    else:
        art.fill(head(style, c, c, r*.82), EDGE, .55, grow=.9)
        art.fill(head(style, c, c, r*.82), (222, 225, 232))
    return art.png()


def rubberband(size, crosshair):
    w, h = size
    c = w/2
    r = 13.5 if w > 250 else 10.5
    art = Art(w, h)
    if crosshair:
        gap = r+7
        for a, b in (((c, 2), (c, c-gap)), ((c, c+gap), (c, h-2))):
            art.fill(stroke(3.2, a, b), EDGE, .45)
            art.fill(stroke(1.6, a, b), BLUE)
        for a, b in (((2, c), (c-gap, c)), ((c+gap, c), (w-2, c))):
            art.fill(stroke(3.2, a, b), EDGE, .45)
            art.fill(stroke(1.4, a, b), (170, 176, 188))
    art.fill(circle(c, c+1, r), EDGE, .4, grow=1, soft=3)
    art.fill(circle(c, c, r), WHITE)
    art.fill(circle(c, c, r*.68), BLUE)
    return art.png()


# ---- selection of records and rendering --------------------------------------------------------

def size_of(png):
    return struct.unpack('>II', png[16:24])


def render(files, style):
    """Record name -> new PNG, for the representative set."""
    big, small = 'poi\\1\\skoda\\', 'poi\\skoda\\'
    new = {}
    categories = sorted(n[len(big):-7] for n in files if family(n) == 'poi_map' and n.startswith(big))
    for category in categories:
        for root in (big, small):
            for suffix in ('-06.png', '-HMI.png'):
                name = root+category+suffix
                original = None if category in GLYPHS else original_glyph(files[name])
                new[name] = badge(style, size_of(files[name]), category, original)
    for root in (big, small):
        for stem in ('POI_Stack', 'POI_Stack_White'):
            name = '%sPOI_Stack\\%s-06.png' % (root, stem)
            new[name] = cluster(style, size_of(files[name]), stem.endswith('White'))
        name = root+'Shadow2D\\POI_Shadow2D-06.png'
        badge_size = (58, 58) if root == big else (44, 39)
        new[name] = silhouette_shadow(size_of(files[name]), outline_for(style, badge_size),
                                      (2.0, 1.5), .45, 3.0)
        name = root+'POI_Stack\\Shadow2D\\POI_Stack_Shadow2D-06.png'
        cx, cy, r, tip, _, _ = BADGES[badge_size]
        step = 4 if root == big else 3
        whole = union(balloon(style, cx, cy+8, r, tip+8), head(style, cx+2*step, cy+8-2*step, r))
        new[name] = silhouette_shadow(size_of(files[name]), whole, (2.0, 1.5), .45, 3.0)

        for letter in ('', 'A', 'B', 'C', 'H'):
            suffix = '_'+letter if letter else ''
            name = '%sGoogle\\Pin%s.png' % (root, suffix if letter else '_0')
            if name in files:
                new[name] = marker(style, files[name], RED, letter)
            name = '%sDual_List_View\\Marker%s.png' % (root, suffix)
            new[name] = marker(style, files[name], GRAPHITE, letter)
            name = '%sTraffic_List\\Map_List_Marker%s.png' % (root, suffix)
            new[name] = disc_marker(style, files[name], letter)
        for name in files:
            if name.startswith(root+'Google\\') and name.endswith('_HMI.png'):
                stem = name.rsplit('\\', 1)[-1][4:-8]
                letter = stem if stem.isalpha() else ''
                if letter in ('', 'A', 'B', 'C', 'H'):
                    new[name] = marker(style, files[name], RED, letter)

        flag = root+'Targets\\'
        for leaf, kind, number in [('Destination', 'Destination', None), ('Home_Destination', 'Home', None),
                                   ('Misc', 'Misc', None), ('Stopover_0', 'Stopover', None)] + [
                                       ('Stopover_%d' % n, 'Stopover', str(n)) for n in (1, 2, 3, 12, 19)]:
            name = flag+leaf+'.png'
            new[name] = flag_marker(style, size_of(files[name]), kind, number)
        for folder, kind, number in (('Destination', 'Destination', None), ('Stopover_1', 'Stopover', '1')):
            for frame in range(12):
                name = '%sTargets_animated\\%s\\%s_%02d.png' % (root, folder, folder, frame+1)
                new[name] = flag_marker(style, size_of(files[name]), kind, number, frame)
        for leaf, kind in (('Destination', 'Destination'), ('Stopover', 'Stopover'),
                           ('Home_Destination', 'Home'), ('Misc', 'Misc')):
            name = '%sTargets\\Shadow2D\\%s_Shadow2D.png' % (root, leaf)
            size = size_of(files[name])
            cx, cy, r, tip = FLAGS[size]
            sd = head(style, cx, cy, r) if kind == 'Misc' and size == (48, 52) else balloon(style, cx, cy, r, tip)
            new[name] = silhouette_shadow(size, sd, (2.0, 1.5), .4, 3.0)
        for leaf in ('City_Center', 'City_Center_Capitol', 'City_Center_Small', 'City_Center_Smaller'):
            name = root+'Cities\\'+leaf+'.png'
            new[name] = city(style, size_of(files[name]), leaf in ('City_Center', 'City_Center_Capitol'))
        for n, crosshair in (('06', False), ('07', True)):
            name = root+'Rubberband\\Rubberband_Via_Point-%s.png' % n
            x0, _, x1, _ = bbox(files[name])
            new[name] = rubberband(size_of(files[name]), x1-x0 > 100)
    for name, data in new.items():
        if size_of(data) != size_of(files[name]) or data[24:29] != files[name][24:29]:
            raise ValueError('geometry or format differs: '+name)
    return new


# ---- the comparison page ------------------------------------------------------------------------

def uri(png):
    return 'data:image/png;base64,'+base64.b64encode(png).decode()


def img(png, scale=1, title=''):
    w, h = size_of(png)
    return '<img src="%s" width="%d" height="%d" title="%s"%s>' % (
        uri(png), w*scale, h*scale, html.escape(title), ' class="px"' if scale > 1 else '')


VERSIONS = (('Now', None), ('A - round', 'A'), ('B - soft square', 'B'))


def strip(sets, names, scale):
    rows = []
    for label, key in VERSIONS:
        files = sets[key]
        rows.append('<div class="row"><span class="tag">%s</span>%s</div>' % (label, ''.join(
            img(files[n], scale, n.split('skoda\\')[-1]) for n in names)))
    return '<div class="strip">%s</div>' % ''.join(rows)


def block(title, note, sets, names, enlarge=3):
    w, h = size_of(sets[None][names[0]])
    return ('<h3>%s <small>%d&times;%d</small></h3><p>%s</p><h4>record size</h4>%s<h4>%d&times;</h4>%s'
            % (title, w, h, note, strip(sets, names, 1), enlarge, strip(sets, names, enlarge)))


def map_view(files, anchors):
    """A dark map sketch with the records placed at their resourceConfig anchors."""
    big = 'poi\\1\\skoda\\'
    out = ['<svg width="620" height="360" viewBox="0 0 620 360">', '<rect width="620" height="360" fill="#1d232c"/>',
           '<path d="M0 250C120 230 160 300 280 290S460 200 620 215V360H0Z" fill="#17324a"/>',
           '<path d="M380 0h140l30 90-120 40z" fill="#1e3529"/>']
    for d, w, c in (('M-10 120L190 140 330 90 630 130', 14, '#3a4352'), ('M150 -10L210 150 190 370', 10, '#3a4352'),
                    ('M330 90L370 240 480 370', 8, '#333b49'), ('M0 40L120 60 190 140', 5, '#333b49'),
                    ('M190 140L370 240 630 290', 5, '#333b49'), ('M460 -10L430 110 370 240', 5, '#333b49'),
                    ('M-10 200L150 190 330 90 420 -10', 7, '#2f7fd6')):
        out.append('<path d="%s" fill="none" stroke="%s" stroke-width="%d" stroke-linecap="round"/>' % (d, c, w))

    def place(name, x, y):
        w, h = size_of(files[name])
        dx, dy = anchors.get(name, (-w//2, -h//2))
        out.append('<image href="%s" x="%d" y="%d" width="%d" height="%d"/>' % (uri(files[name]), x+dx, y+dy, w, h))

    spots = (('Car_Parks', 60, 112), ('Gas_Station', 130, 196), ('Restaurants', 262, 108), ('Coffee_Shop', 318, 176),
             ('Hotels_and_Motels', 420, 112), ('Pharmacy', 516, 126), ('Airport', 560, 214), ('Park', 470, 70),
             ('Charging-Station', 402, 250), ('Shopping_Centres', 96, 70), ('Museums', 250, 260))
    for category, x, y in spots:
        place(big+'Shadow2D\\POI_Shadow2D-06.png', x, y)
        place(big+category+'-06.png', x, y)
    place(big+'POI_Stack\\Shadow2D\\POI_Stack_Shadow2D-06.png', 190, 74)
    place(big+'POI_Stack\\POI_Stack-06.png', 190, 74)
    place(big+'Restaurants-06.png', 190, 74)
    place(big+'Targets\\Shadow2D\\Destination_Shadow2D.png', 560, 334)
    place(big+'Targets\\Destination.png', 560, 334)
    place(big+'Targets\\Shadow2D\\Stopover_Shadow2D.png', 58, 318)
    place(big+'Targets\\Stopover_2.png', 58, 318)
    place(big+'Targets\\Home_Destination.png', 130, 336)
    place(big+'Google\\Pin_A.png', 345, 330)
    place(big+'Google\\Pin_B.png', 204, 340)
    place(big+'Cities\\City_Center.png', 240, 40)
    place(big+'Cities\\City_Center_Smaller.png', 590, 40)
    out.append('<text x="254" y="45" fill="#cfd6e2" font-size="14">Sarajevo</text></svg>')
    return ''.join(out)


def list_view(files, root, suffix_size):
    rows = []
    for icon, label, away in (('Car_Parks', 'Parkplatz', '250 m'), ('Gas_Station', 'Tankstelle', '600 m'),
                              ('Charging-Station', 'Ladestation', '900 m'), ('Restaurants', 'Restaurant', '1,2 km'),
                              ('Hotels_and_Motels', 'Hotel', '2,4 km'), ('Pharmacy', 'Apotheke', '3,0 km'),
                              ('Shopping_Centres', 'Einkaufszentrum', '3,8 km')):
        rows.append('<div class="item">%s<span>%s</span><em>%s</em></div>'
                    % (img(files[root+icon+'-HMI.png']), label, away))
    return '<div class="popup %s"><b>Sonderziele</b>%s</div>' % (suffix_size, ''.join(rows))


def anchors_of():
    import re
    from nav_v2_inventory import EXTRACT
    text = (EXTRACT/'resourceConfig.xml').read_text(encoding='utf-8-sig')
    return {n: (int(x), int(y)) for n, x, y in
            re.findall(r'name="images\.cff:([^",]+),\d+,\d+,\d+,\d+,(-?\d+),(-?\d+)"', text)}


def page(sets):
    big, small = 'poi\\1\\skoda\\', 'poi\\skoda\\'
    anchors = anchors_of()
    old = sets[None]
    out = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>Navigation restyle preview</title><style>',
           'body{background:#12151a;color:#e8ebf0;font:15px/1.4 Segoe UI,sans-serif;margin:24px}',
           'h2{margin:36px 0 8px}h3{margin:24px 0 4px}h4{margin:8px 0 2px;color:#8d96a6;font-weight:400}',
           'p,small{color:#9aa3b2}.strip{background:#1d232c;padding:8px 12px;border-radius:10px;overflow-x:auto}',
           '.row{display:flex;align-items:center;gap:8px;margin:4px 0;width:max-content}',
           '.tag{width:110px;color:#9aa3b2;font-size:13px}.px{image-rendering:pixelated}',
           '.cols{display:flex;flex-wrap:wrap;gap:16px}.cols>div>h4{color:#e8ebf0}',
           '.popup{background:#1c1d21;border:1px solid #34363d;border-radius:10px;width:320px;padding:8px 0}',
           '.popup b{display:block;padding:4px 16px 8px}.item{display:flex;align-items:center;gap:14px;',
           'padding:4px 16px;border-top:1px solid #2c2e35}.item span{flex:1;font-size:19px}',
           '.item em{font-style:normal;color:#8d96a6}svg{border-radius:10px}table{border-collapse:collapse}',
           'td,th{border-bottom:1px solid #2c2e35;padding:3px 10px;text-align:left;font-size:13px}</style>',
           '<h1>Navigation restyle: design preview</h1><p>Design only. Nothing here is built into images.cff or '
           'packaged for the car. Every new image has the exact size and PNG format of the record it would replace '
           '(images.cff of the style ISO). The map and list below are sketches, not screenshots.</p>']
    out.append('<h2>On a dark map</h2><div class="cols">')
    for label, key in VERSIONS:
        out.append('<div><h4>%s</h4>%s</div>' % (label, map_view(sets[key], anchors)))
    out.append('</div><h2>In a list like the Sonderziele popup</h2>')
    out.append('<p>Which screen draws the -HMI records on the unit is not verified.</p>')
    for root, label in ((big, '52&times;52 records'), (small, '39&times;39 records')):
        out.append('<h3>%s</h3><div class="cols">' % label)
        for version, key in VERSIONS:
            out.append('<div><h4>%s</h4>%s</div>' % (version, list_view(sets[key], root, '')))
        out.append('</div>')

    cats = sorted(n[len(big):-7] for n in old if family(n) == 'poi_map' and n.startswith(big))
    drawn = [c for c in cats if c in GLYPHS]
    kept = [c for c in cats if c not in GLYPHS]
    out.append('<h2>POI category badges</h2>')
    for title, root, suffix in (('Map, large', big, '-06.png'), ('Map, small', small, '-06.png'),
                                ('List, large', big, '-HMI.png'), ('List, small', small, '-HMI.png')):
        out.append(block(title, '%d categories with a new pictogram.' % len(drawn), sets,
                         [root+c+suffix for c in drawn], 2))
    if kept:
        out.append(block('Not yet redrawn', 'The remaining %d categories: new badge with the original line pictogram, '
                         'to show the whole set. New pictograms would follow with the build.' % len(kept), sets,
                         [big+c+'-06.png' for c in kept], 2))

    out.append('<h2>Clusters and shadows</h2>')
    for root in (big, small):
        out.append(block('Cluster stack', 'Drawn behind a badge; the normal and the white variant.', sets,
                         [root+'POI_Stack\\POI_Stack-06.png', root+'POI_Stack\\POI_Stack_White-06.png']))
        out.append(block('2D shadows', 'Follow the new outline. Tilted-map (3D) shadows are not previewed.', sets,
                         [root+'Shadow2D\\POI_Shadow2D-06.png', root+'POI_Stack\\Shadow2D\\POI_Stack_Shadow2D-06.png']))

    out.append('<h2>Destination, stopover, home and misc</h2><p>The flag pole becomes a marker whose tip is at the '
               'same anchor point. Stopover numbers stay.</p>')
    for root in (big, small):
        out.append(block('Markers', 'Destination, home, misc, stopover, stopovers 1, 2, 3, 12, 19.', sets,
                         [root+'Targets\\'+n+'.png' for n in ('Destination', 'Home_Destination', 'Misc', 'Stopover_0',
                          'Stopover_1', 'Stopover_2', 'Stopover_3', 'Stopover_12', 'Stopover_19')], 2))
    for folder, note in (('Destination', 'Chequered cloth waves.'), ('Stopover_1', 'A soft ring pulses once per loop.')):
        out.append(block('Animated '+folder, '12 frames, same count and order. '+note, sets,
                         ['%sTargets_animated\\%s\\%s_%02d.png' % (big, folder, folder, i) for i in range(1, 13)], 2))

    for title, folder, pattern, leaves, note in (
            ('Lettered pins, map', 'Google', 'Pin_%s.png', ('0', 'A', 'B', 'C', 'H'), 'Red stays red.'),
            ('Lettered pins, list', 'Google', 'Pin_%s_HMI.png', ('0', 'A', 'B', 'C', 'H'), ''),
            ('Dual list view markers', 'Dual_List_View', 'Marker%s.png', ('', '_A', '_B', '_C', '_H'), ''),
            ('Traffic list markers', 'Traffic_List', 'Map_List_Marker%s.png', ('', '_A', '_B', '_C', '_H'), '')):
        for root in (big, small):
            names = [root+folder+'\\'+(pattern % leaf) for leaf in leaves]
            names = [n for n in names if n in sets['A']]
            if names:
                out.append(block(title, note, sets, names))

    out.append('<h2>City dots and drag point</h2>')
    for root in (big, small):
        out.append(block('City dots', '', sets, [root+'Cities\\City_Center%s.png' % s
                                                for s in ('', '_Capitol', '_Small', '_Smaller')], 4))
        out.append(block('Rubber band via point', 'The red via point becomes blue.', sets,
                         [root+'Rubberband\\Rubberband_Via_Point-%s.png' % n for n in ('06', '07')], 1))

    out.append('<h2>Left as it is</h2><table><tr><th>Family<th>Records<th>Why<th>Sample</tr>')
    groups = {}
    for name in sorted(old):
        groups.setdefault(family(name), []).append(name)
    for key, (title, verdict, _, note) in FAMILIES.items():
        if verdict == 'leave':
            names = groups[key]
            sample = names[::max(1, len(names)//6)][:6]
            out.append('<tr><td>%s<td>%d<td>%s<td>%s' % (title, len(names), note,
                                                         ' '.join(img(old[n]) for n in sample)))
    out.append('</table></html>')
    return ''.join(out)


def main():
    old = load()
    sets = {None: old}
    for style in 'AB':
        new = render(old, style)
        sets[style] = {**old, **new}
        print(style, 'rendered', len(new))
    (OUT/'compare.html').write_text(page(sets), encoding='utf-8')
    # flat check sheets for eyeballing the artwork
    from nav_v2_inventory import sheet
    big = 'poi\\1\\skoda\\'
    names = [n for n in sorted(new) if n.startswith(big) and n.endswith('-06.png') and n.count('\\') == 3]
    for scale, label in ((1, 'x1'), (3, 'x3')):
        rows = [decode(sets[k][n]) for k in 'AB' for n in names]
        (OUT/('check_badges_%s.png' % label)).write_bytes(sheet(rows, scale=scale))
    others = [n for n in sorted(new) if not (n in names or 'animated' in n or 'Shadow' in n or n.endswith('-HMI.png')
              or n.endswith('-06.png'))]
    rows = [decode(sets[k][n]) for k in (None, 'A', 'B') for n in others]
    (OUT/'check_markers.png').write_bytes(sheet(rows, scale=2))
    small = [n for n in sorted(new) if n.startswith('poi\\skoda\\') and n.endswith('-HMI.png') and n.count('\\') == 2]
    (OUT/'check_small.png').write_bytes(sheet([decode(sets[k][n]) for k in 'AB' for n in small]))
    print('compare.html', (OUT/'compare.html').stat().st_size)


if __name__ == '__main__':
    main()
