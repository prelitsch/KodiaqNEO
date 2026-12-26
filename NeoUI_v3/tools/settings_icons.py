#!/usr/bin/env python3
"""Fine line settings, list and destination icons.

Green focus variants become ice blue; the favourite star stays gold and delete/off marks stay red.
Not redrawn here: status bar icons, language flags, loading and progress animations.
"""
from fine_line_icons import ALERT, DIM, INK, Canvas, arc, box, closed, flag, line, place, rect
from phone_icons import (ACCEPT, BOOK, HANDSET, HOME, ICE, INFO, LOCK, MOBILE, PENCIL, PERSON, SPEAKER)
from source_icons import FONT, text

GOLD = (250, 196, 64)
MASK = (225, 225, 225)      # tinted by the car

FONT.update({'O': [rect(0, 0, 10, 20, 4)], 'K': [line((0, 0), (0, 20)), line((10, 0), (0, 11)), line((3, 8), (10, 20))],
             'N': [line((0, 20), (0, 0), (10, 20), (10, 0))],
             '?': [line((0, 4), (3, 0), (7, 0), (10, 4), (10, 7), (5, 11), (5, 14)), box(4, 18, 6, 20)]})

LEFT = [line((31, 8), (15, 24), (31, 40))]
RIGHT = [line((17, 8), (33, 24), (17, 40))]
UP = [line((8, 31), (24, 15), (40, 31))]
DOWN = [line((8, 17), (24, 33), (40, 17))]
CROSS = [line((11, 11), (37, 37)), line((37, 11), (11, 37))]
CHECK = [line((9, 25), (20, 36), (40, 13))]
TRASH = [line((8, 12), (40, 12)), line((18, 12), (18, 6), (30, 6), (30, 12)), line((12, 12), (14, 43), (34, 43), (36, 12)),
         line((20, 19), (20, 36)), line((28, 19), (28, 36))]
STAR = [closed((24, 5), (29, 18), (43, 19), (32, 28), (36, 42), (24, 34), (12, 42), (16, 28), (5, 19), (19, 18))]
GLOBE = [arc(24, 24, 19, 19), arc(24, 24, 9, 19), line((5, 24), (43, 24)), line((8, 14), (40, 14)), line((8, 34), (40, 34))]
SHIFT = [closed((24, 4), (38, 19), (30, 19), (30, 33), (18, 33), (18, 19), (10, 19))]
BOX_ARROW = [rect(4, 14, 32, 34, 3), line((37, 16), (45, 24), (37, 32))]
CLOCK = [arc(24, 24, 18, 18), line((24, 13), (24, 24), (33, 29))]
WINDOW = [rect(6, 9, 42, 39, 4)]
CAR = [line((5, 33), (5, 27), (11, 25), (17, 17), (32, 17), (39, 25), (43, 27), (43, 33), (5, 33)),
       arc(14, 34, 4, 4), arc(34, 34, 4, 4)]
PIN = [arc(24, 18, 13, 13, 148, 392), line((13, 25), (24, 44), (35, 25)), arc(24, 18, 4, 4)]
CLOUD = [arc(15, 29, 9, 9, 90, 270), arc(25, 22, 11, 11, 195, 340), arc(34, 30, 8, 8, -80, 90), line((15, 38), (34, 38))]
MAGNIFIER = [arc(20, 20, 13, 13), line((30, 30), (43, 43))]
WLAN_ARCS = [arc(24, 39, 2, 2), arc(24, 40, 10, 10, 224, 316), arc(24, 40, 20, 19, 226, 314),
             arc(24, 40, 30, 28, 228, 312)]


def at(shapes, scale, x, y):
    return place(shapes, scale, x, y)


def one(shapes, color=INK):
    return [(shapes, color)]


def wlan(bars):
    """Signal strength: lit arcs in white, the rest dimmed."""
    lit = WLAN_ARCS[:bars+1]
    rest = WLAN_ARCS[bars+1:]
    return [(lit, INK)]+([(rest, DIM)] if rest else [])


def window(inward):
    arrow = [line((18, 30), (31, 17)), line(*(((18, 21), (18, 30), (27, 30)) if inward else ((22, 17), (31, 17), (31, 26))))]
    return [(WINDOW, INK), (arrow, ALERT if inward else ACCEPT)]


def table():
    t = {
        1653: one(PERSON), 604: one(UP), 605: one(RIGHT), 606: one(LEFT), 607: one(DOWN),
        603: one([box(x, y, x+4, y+3) for x in (9, 21, 33) for y in (8, 17)]+[line((39, 32), (9, 32)),
                                                                              line((17, 24), (9, 32), (17, 40))]),
        602: one([closed((15, 11), (44, 11), (44, 37), (15, 37), (3, 24)), line((22, 17), (36, 31)), line((36, 17), (22, 31))]),
        601: one(CROSS), 1002: one(CROSS), 596: one(RIGHT), 597: one(LEFT),
        595: one([line((8, 24), (40, 24))]), 544: one([line((8, 24), (40, 24)), line((24, 8), (24, 40))]),
        593: one(TRASH), 594: one(TRASH), 592: one(at(RIGHT, 0.75, 6, 6)), 1001: one(at(DOWN, 0.8, 5, 5)),
        591: one(PENCIL), 590: one(STAR, GOLD), 547: one([arc(24, 24, 20, 20)]+text('?', 19, 13, 1.1)),
        543: one(INFO), 1493: one(INFO),
        1491: one(at(INFO, 0.62, -2, 2)+text('ON', 24, 30, 0.6)), 1492: one(at(INFO, 0.62, -2, 2)+text('OFF', 21, 30, 0.56)),
        541: one([line((13, y), (35, y)) for y in (11, 19, 27, 35)]),
        542: [([line((17, y), (42, y)) for y in (13, 24, 35)], INK), ([arc(8, y, 2, 2) for y in (13, 24, 35)], ICE)],
        949: one(text('OFF', 4, 14, 1.0)), 526: one(text('OK', 10, 13, 1.1)), 525: one(SPEAKER),
        492: one([closed((7, 7), (35, 7), (41, 13), (41, 41), (7, 41)), rect(15, 7, 31, 18, 1), rect(13, 25, 35, 41, 1)]),
        488: one(at(SHIFT, 0.85, 9, 2)+[line((3, 44), (9, 30), (15, 44)), line((5, 39), (13, 39))]),
        489: one(SHIFT+[line((18, 41), (30, 41))]), 490: one(SHIFT), 491: one(SHIFT),
        486: one(BOX_ARROW), 487: one([rect(16, 14, 44, 34, 3), line((11, 16), (3, 24), (11, 32))]),
        485: one([closed((8, 19), (24, 26), (40, 19), (40, 37), (24, 45), (8, 37)), line((24, 26), (24, 45)),
                  line((8, 19), (24, 11), (40, 19)), line((8, 19), (3, 9), (19, 3), (24, 11), (29, 3), (45, 9), (40, 19))]),
        484: one([line((7, 28), (7, 35), (41, 35), (41, 28))]),
        483: one(GLOBE),
        1256: one([line((30, 14), (30, 5), (5, 5), (5, 31), (15, 31)), line((11, 17), (22, 17)),
                   line((24, 44), (18, 31), (22, 29), (26, 33), (25, 18), (30, 17), (31, 29), (42, 32), (40, 44), (24, 44))]),
        11: one([closed((10, 38), (38, 38), (38, 10))]), 40: one(DOWN),
        482: one([arc(24, 24, 17, 17, 20, 160), arc(24, 24, 17, 17, 200, 340), line((34, 35), (40, 30), (43, 37)),
                  line((14, 13), (8, 18), (5, 11))]),
        480: one(at(DOWN, 0.8, 5, 5)), 481: one(at(UP, 0.8, 5, 5)),
        478: one(CHECK, ACCEPT), 479: one(RIGHT),
        1250: one(at(CLOCK, 0.75, -2, -2)+[rect(21, 22, 45, 44, 3), line((21, 29), (45, 29))]),
        1251: one([rect(5, 17, 43, 41, 3), line((12, 17), (34, 6)), arc(32, 29, 6, 6), line((11, 25), (21, 25)),
                   line((11, 33), (21, 33))]),
        1252: one(HANDSET), 1253: one(PERSON), 1254: one(at(LOCK, 1.9, 7, 1)), 1255: one(HOME),
        472: one(WLAN_ARCS),
        473: [(WLAN_ARCS, INK), ([line((7, 43), (41, 7))], ALERT)],
        474: wlan(3), 475: wlan(2), 476: wlan(1), 477: wlan(0),
        528: window(False), 527: window(True),
        1547: one(CHECK, MASK), 1548: one([rect(6, 6, 42, 42, 8)], (150, 165, 178)),
        # Destination and search types.
        386: [(at(PIN, 0.75, -2, 2), INK), (at(CLOUD, 0.5, 23, 22), ICE)],
        387: one(PIN+[arc(24, 40, 17, 6, -20, 200)]),
        388: one(at(GLOBE, 0.82, 0, 0)+at(MAGNIFIER, 0.5, 26, 26)),
        389: one(at(CAR, 0.6, -2, 16)+at(MAGNIFIER, 0.65, 18, 1)),
        390: one([line((6, 44), (6, 30), (30, 30), (30, 8)), arc(6, 44, 2, 2)]+at(PIN, 0.55, 29, 4)),
        440: one([rect(4, 9, 44, 39, 4), arc(15, 20, 4, 4), arc(15, 33, 7, 7, 180, 360), line((27, 18), (38, 18)),
                  line((27, 26), (38, 26))]),
        441: one(CLOCK), 442: one([arc(24, 24, 19, 19), line((24, 15), (24, 33)), line((15, 24), (33, 24))]),
        444: one(flag(10, 6, 30, 20)), 445: one(STAR, GOLD),
        446: one(at(PIN, 0.7, -3, 0)+at(STAR, 0.5, 23, 21)),
        447: one(at(CAR, 0.8, 4, 12)+at(CLOUD, 0.45, 13, -5)),
        448: one(BOOK+at(PERSON, 0.45, 15, 12)), 449: one(HOME),
        450: one([line((7, 13), (41, 13)), line((7, 24), (41, 24)), line((7, 35), (41, 35)), arc(30, 13, 4, 4),
                  arc(16, 24, 4, 4), arc(33, 35, 4, 4)]),
    }
    # Previous/next and list expand arrows: the odd ids are the focused (formerly green) variant.
    for focus, plain, shape in ((1518, 1519, LEFT), (1520, 1521, RIGHT), (1067, 1068, RIGHT), (1069, 1070, RIGHT),
                                (1071, 1072, LEFT), (1073, 1074, LEFT), (1075, 1076, UP), (1077, 1078, DOWN)):
        t[focus], t[plain] = one(shape, ICE), one(shape)
    return t


def draw(width, height, parts):
    """Every glyph shares one 48 unit grid, so related icons keep the same size and weight."""
    scale = min(width, height)/48*0.9
    ox, oy = width/2-24*scale, height/2-24*scale
    stroke = max(0.9, min(width, height)/40)
    canvas = Canvas(width, height, (0, 0, 0))
    placed = [(place(shapes, scale, ox, oy), color) for shapes, color in parts]
    canvas.paint(canvas.coverage([s for shapes, _ in placed for s in shapes], stroke+1.3, 0.45), (0, 0, 0))
    for shapes, color in placed:
        canvas.paint(canvas.coverage(shapes, stroke), color)
    return canvas.bytes((0, 0, 0))


def settings(old):
    return {ident: draw(old[ident]['width'], old[ident]['height'], parts) for ident, parts in table().items()}
