#!/usr/bin/env python3
"""Fine line phone mirroring and TV icons.

Green accents become ice blue; slashes and close marks stay red. Deliberately not redrawn:
MirrorLink, CarPlay, Android Auto and Dolby marks, the QR code, teletext colour keys, the
"not while driving" notice, main menu art and button or bar backgrounds.
"""
from fine_line_icons import ALERT, DIM, INK, arc, box, closed, line, rect
from floating_glass import WHITE, blank, panel
from phone_icons import ICE, INFO, LOCK, MOBILE, draw_layers, onto
from settings_icons import CHECK, CROSS, DOWN, LEFT, RIGHT, STAR, UP, at, draw, one
from source_icons import FONT, text

# Extra stroke letters on the shared 10 x 20 grid ('O' and 'K' come from settings_icons).
FONT.update({'E': [line((10, 0), (0, 0), (0, 20), (10, 20)), line((0, 10), (7, 10))],
             'G': [line((10, 3), (7, 0), (3, 0), (0, 4), (0, 16), (3, 20), (7, 20), (10, 17), (10, 11), (6, 11))],
             'I': [line((2, 0), (2, 20)), line((0, 0), (4, 0)), line((0, 20), (4, 20))],
             'R': [line((0, 20), (0, 0), (7, 0), (10, 3), (10, 8), (7, 11), (0, 11)), line((5, 11), (10, 20))],
             '-': [line((0, 11), (10, 11))]})

SCREEN = [rect(4, 9, 44, 37, 3), line((15, 43), (33, 43))]
TEXT_PAGE = [rect(5, 8, 43, 40, 4), line((13, 17), (35, 17)), line((13, 24), (35, 24)), line((13, 31), (35, 31))]
SUBTITLES = [closed((5, 7), (43, 7), (43, 32), (21, 32), (12, 42), (12, 32), (5, 32)), line((12, 16), (36, 16)),
             line((12, 23), (30, 23))]
ANTENNA = [line((24, 22), (24, 45)), arc(24, 17, 3, 3), arc(24, 17, 10, 10, 135, 225), arc(24, 17, 10, 10, -45, 45),
           arc(24, 17, 18, 17, 140, 220), arc(24, 17, 18, 17, -40, 40)]
SLASH = [line((6, 42), (42, 6))]
SPEAKER_ONLY = [closed((8, 17), (17, 17), (30, 6), (30, 42), (17, 31), (8, 31))]
EYE = [arc(24, 39, 25, 25, 229, 311), arc(24, 9, 25, 25, 49, 131), arc(24, 24, 6, 6)]
EAR = [line((15, 16), (16, 10), (21, 5), (29, 5), (35, 10), (36, 18), (33, 25), (28, 30), (27, 38), (23, 43),
            (18, 43), (15, 39)),
       line((21, 18), (23, 13), (28, 13), (30, 18), (26, 23), (23, 25))]
LENS = [arc(29, 19, 14, 14), line((19, 29), (6, 42))]
NUMBERS = [rect(10, 4, 38, 44, 4)]+[box(x-1.5, y-1.5, x+1.5, y+1.5) for x in (17, 24, 31) for y in (12, 20, 28, 36)]


def label(value, scale, cx=24, cy=24):
    """Stroke text centred on a point of the 48 unit grid."""
    shapes = text(value, 0, 0, scale)
    xs = [p[0] for kind, data in shapes if kind == 'line' for p in data]
    return at(shapes, 1, cx-(min(xs)+max(xs))/2, cy-10*scale)


def framed(inner):
    return [rect(3, 10, 45, 38, 4)]+inner


def struck(shapes):
    return [(shapes, INK), (SLASH, ALERT)]


def chevrons(shape, dx, dy):
    """Two of the shared arrows, one behind the other."""
    return one(at(shape, 1, -dx, -dy)+at(shape, 1, dx, dy))


def bar(edge):
    return one([rect(5, 8, 43, 40, 4), line(*edge)])


def table():
    audio = one(label('I/II', 1.15))
    return {
        # TV status symbols.
        137: one(TEXT_PAGE), 138: one(SUBTITLES), 139: struck(ANTENNA),
        140: struck(SPEAKER_ONLY+[arc(31, 24, 8, 10, -50, 50)]), 141: audio, 142: one(STAR),
        143: one(framed(label('EPG', 0.7))), 144: one(at(LOCK, 2, 6, 1)+[line((24, 30), (24, 37))]),
        # Phone mirroring soft keys.
        457: one(LENS+[line((22, 19), (36, 19))]), 458: one(LENS+[line((22, 19), (36, 19)), line((29, 12), (29, 26))]),
        459: one(RIGHT),
        460: one([line((10, 17), (34, 17), (40, 21), (42, 27), (40, 34), (34, 37), (18, 37)),
                  line((18, 9), (10, 17), (18, 25))]),
        461: bar(((13, 16), (35, 16))), 462: bar(((35, 16), (35, 32))), 463: bar(((13, 32), (35, 32))),
        464: [([rect(x, y, x+11, y+11, 2) for x, y in ((7, 6), (26, 6), (7, 23))], INK),
              ([line((21, 42), (37, 42), (42, 37), (42, 31), (37, 27), (24, 27)),
                line((30, 21), (23, 27), (30, 33))], ICE)],
        # TV controls.
        608: one([rect(16, 7, 44, 31, 3), line((22, 15), (38, 15)), line((22, 22), (32, 22)),
                  arc(14, 45, 14, 14, 232, 308), arc(14, 27, 14, 14, 52, 128), arc(14, 36, 2.5, 2.5)]),
        609: chevrons(UP, 0, 6), 610: chevrons(RIGHT, 7, 0), 611: chevrons(LEFT, 7, 0), 612: chevrons(DOWN, 0, 6),
        613: one(NUMBERS),
        614: one([line((17, 11), (24, 4), (31, 11)), line((17, 37), (24, 44), (31, 37)), line((11, 17), (4, 24), (11, 31)),
                  line((37, 17), (44, 24), (37, 31))]),
        619: one([arc(17, 24, 13, 13), arc(31, 24, 13, 13)]), 620: one(SUBTITLES), 621: audio,
        622: one(label('OK', 1.4)),
        623: one([rect(4, 10, 44, 38, 4), line((11, 19), (23, 19)), line((11, 24), (23, 24)), line((11, 29), (23, 29)),
                  closed((29, 16), (37, 16), (33, 22)), closed((29, 32), (37, 32), (33, 26))]),
        624: one([closed((5, 9), (43, 9), (43, 39), (5, 39)), line((5, 17), (30, 17)), line((5, 25), (22, 25)),
                  line((17, 39), (43, 17)), line((27, 39), (43, 25))]),
        625: one([rect(7, 6, 41, 15, 3), line((24, 43), (24, 23)), line((16, 31), (24, 22), (32, 31))]),
        626: one([rect(7, 6, 41, 42, 4), line((24, 13), (24, 33)), line((16, 26), (24, 34), (32, 26))]),
        627: struck(EYE), 628: struck(EAR), 630: one(label('OK', 1.4)),
        631: one(UP), 632: one(RIGHT), 633: one(LEFT), 634: one(DOWN),
        635: one([closed((14, 9), (39, 24), (14, 39))]),
        636: one(label('24+', 0.95)), 637: one(label('24-', 0.95)),
        # Mirroring control bar.
        994: [([rect(4, 16, 20, 43, 3), line((9, 38), (15, 38)), line((12, 16), (12, 8), (44, 8), (44, 30), (20, 30))],
               INK), ([line((20, 19), (36, 19)), line((30, 13), (36, 19), (30, 25))], ICE)],
        995: one(at(INFO, 1, 0, 0)),
        996: [([arc(24, 24, 19, 19)], INK), (at(CROSS, 0.55, 11, 11), ALERT)],
        997: [([line((38, 23), (38, 37), (34, 41), (10, 41), (6, 37), (6, 17), (10, 13), (24, 13)),
                arc(36, 12, 10, 10)], INK), (at(CROSS, 0.3, 29, 5), ALERT)],
        998: one([rect(9, 6, 22, 19, 2), rect(9, 27, 22, 40, 2), rect(28, 27, 41, 40, 2)]),
        # TV control bar.
        1005: one(SCREEN), 1006: one(STAR),
        1007: one([rect(10, 6, 44, 31, 3), line((20, 37), (36, 37))]+[arc(x, 41, 1.5, 1.5) for x in (4, 11, 18)]),
        1008: one([line((24, 2), (24, 7)), rect(21, 7, 27, 20, 2), line((21, 12), (27, 12)), rect(18, 20, 30, 37, 3),
                   line((24, 37), (24, 46))]),
        1009: one(CROSS),
        # Large mirroring app symbols.
        1726: one([rect(5, 5, 43, 43, 8)]+label('APP', 0.66)),
        1727: one(at([arc(24, 24, 19, 19), line((16, 16), (32, 32)), line((32, 16), (16, 32))], 0.55, 10.8, 10.8)),
    }


def radio_plate(width, height):
    """Placeholder cover for a TV radio station."""
    tile = blank(width, height)
    panel(tile, width, (3, 3, width-3, height-3, 30), WHITE, 30, 18, border=70)
    shapes = at(ANTENNA, 1, 0, -6)+label('RADIO', 0.6, 24, 52)
    return onto(tile, draw_layers(width, height, [(shapes, DIM)], round(height*0.2), width/90))


def icons(old):
    out = {ident: draw(old[ident]['width'], old[ident]['height'], parts) for ident, parts in table().items()}
    out[1994] = radio_plate(old[1994]['width'], old[1994]['height'])
    return out
