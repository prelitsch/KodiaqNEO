#!/usr/bin/env python3
"""Fine line phone icons: number types, calls, messages, contacts, call buttons and avatars.

Call colours keep their meaning (green accept, red hang up and missed). Deliberately not redrawn:
SOS and the emergency call family, battery levels, Qi and CarPlay marks, keypad letters.
"""
from fine_line_icons import ALERT, DIM, INK, RUNE, Canvas, arc, box, closed, fit, line, place, rect
from floating_glass import WHITE, blank, panel
from source_icons import FONT, digit, text

ICE = (119, 231, 244)
ACCEPT = (72, 222, 112)
AMBER = (246, 190, 60)

FONT.update({'0': [rect(0, 0, 10, 20, 4)], '+': [line((5, 6), (5, 16)), line((0, 11), (10, 11))],
             '.': [box(1, 18, 3, 20)], '/': [line((0, 20), (9, 0))]})

HANDSET = [closed((10, 8), (16, 5), (21, 15), (17, 19), (21, 26), (28, 31), (33, 27), (43, 32), (40, 40), (34, 43),
                  (26, 41), (18, 35), (11, 26), (7, 15))]
HANGUP = [closed((4, 29), (6, 22), (14, 18), (24, 16), (34, 18), (42, 22), (44, 29), (40, 33), (32, 30), (31, 24),
                 (24, 23), (17, 24), (16, 30), (8, 33))]
MOBILE = [rect(14, 3, 34, 45, 4), line((21, 8), (27, 8)), arc(24, 39, 1.5, 1.5)]
HOME = [line((5, 23), (24, 6), (43, 23)), line((10, 19), (10, 43), (38, 43), (38, 19)), rect(20, 30, 28, 43, 1)]
BUSINESS = [closed((6, 43), (6, 22), (17, 28), (17, 22), (28, 28), (29, 7), (39, 7), (42, 43))]
FAX = [rect(6, 20, 42, 42, 3), line((13, 20), (13, 6), (29, 6), (35, 12), (35, 20)), line((13, 30), (24, 30))]
PERSON = [arc(24, 15, 9, 10), arc(24, 45, 17, 17, 180, 360), line((7, 45), (41, 45))]
ENVELOPE = [rect(4, 11, 44, 37, 3), line((5, 13), (24, 27), (43, 13))]
LOCK = [rect(0, 9, 18, 22, 2), arc(9, 9, 6, 8, 180, 360)]
PENCIL = [closed((8, 40), (10, 31), (33, 8), (40, 15), (17, 38)), line((28, 13), (35, 20))]
ARROW_LEFT = [line((22, 6), (2, 6)), line((8, 0), (2, 6), (8, 12))]
ARROW_RIGHT = [line((0, 6), (20, 6)), line((14, 0), (20, 6), (14, 12))]
INFO = [rect(7, 6, 41, 42, 4), line((24, 21), (24, 34)), box(23, 13, 25, 15)]
MAILBOX = [arc(12, 23, 9, 9), arc(36, 23, 9, 9), line((12, 32), (36, 32))]
WRENCH = [arc(33, 15, 11, 11, -15, 112), arc(33, 15, 11, 11, 158, 285), line((43.6, 12.2), (35, 14), (35.8, 4.4)),
          line((28.9, 25.2), (12, 43), (5, 36), (22.8, 19.1))]
SPEAKER = [closed((8, 18), (16, 18), (28, 8), (28, 40), (16, 30), (8, 30)), arc(29, 24, 7, 9, -45, 45)]
MIC = [rect(17, 4, 31, 30, 7), arc(24, 24, 13, 13, 0, 180), line((24, 37), (24, 45)), line((16, 45), (32, 45))]
BOOK = [rect(8, 4, 40, 44, 4), line((14, 4), (14, 44))]


def at(shapes, scale, x, y):
    return place(shapes, scale, x, y)


def envelope_with(badge):
    return at(ENVELOPE, 0.82, 0, 0)+badge


def bubble():
    return [closed((5, 7), (43, 7), (43, 32), (21, 32), (12, 42), (12, 32), (5, 32)), line((12, 16), (36, 16)),
            line((12, 23), (30, 23))]


def trash():
    return at([line((0, 4), (16, 4)), line((5, 4), (5, 0), (11, 0), (11, 4)), line((2, 4), (3, 20), (13, 20), (14, 4))],
              1, 30, 26)


def people():
    return at(PERSON, 0.72, -1, 9)+at(PERSON, 0.6, 22, 4)


def handset_and(arrow, small=0.82):
    return at(HANDSET, small, 0, 9)+arrow


# Each entry: record id -> list of (shapes, colour) layers. The first layer sets the fit.
def layers(ident):
    ink = lambda *parts: [(sum(parts, []), INK)]
    mail = lambda badge, color=ICE: [(envelope_with([]), INK), (badge, color)]
    table = {
        113: ink(HANDSET), 114: ink(HOME), 115: ink(at(BUSINESS, 0.75, 0, 0), at(MOBILE, 0.55, 26, 22)),
        116: ink(BUSINESS),
        303: ink(HANDSET), 304: ink(MOBILE), 305: ink(FAX), 306: ink(HOME),
        307: ink(at(HOME, 0.75, 0, 0), at(FAX, 0.5, 25, 24)), 308: ink(BUSINESS),
        309: ink(at(BUSINESS, 0.75, 0, 0), at(FAX, 0.5, 25, 24)), 977: ink(at(HOME, 0.75, 0, 3), at(MOBILE, 0.6, 26, 19)),
        315: ink(at(MOBILE, 0.7, -5, 12), at(MOBILE, 0.7, 20, 0), at(ARROW_RIGHT, 0.6, 2, 0), at(ARROW_LEFT, 0.6, 30, 39)),
        316: ink([closed((11, 4), (30, 4), (39, 13), (39, 44), (11, 44)), rect(17, 22, 33, 37, 2),
                  line((17, 29.5), (33, 29.5))]),
        317: ink(MOBILE), 318: ink([rect(3, 11, 45, 37, 3), rect(11, 16, 37, 32, 1), box(6, 17, 7, 18)]),
        319: ink([closed((15, 9), (37, 24), (15, 39))]),
        320: ink(at(PERSON, 0.8, 11, 6), [line((2, 24), (14, 24)), line((8, 18), (8, 30))]),
        321: ink([arc(24, 26, 18, 20, 180, 360), rect(6, 26, 14, 41, 3), rect(34, 26, 42, 41, 3)]),
        322: ink(at(MOBILE, 1, -6, 0), digit('2', 38, 36, 15)), 323: ink(at(MOBILE, 1, -6, 0), digit('1', 38, 36, 15)),
        324: [(at(HANGUP, 1, 0, 8), INK), ([line((12, 8), (22, 18), (38, 4)), line((29, 4), (38, 4), (38, 13))], ALERT)],
        331: [([closed((8, 4), (26, 4), (34, 12), (34, 40), (8, 40)), rect(13, 19, 27, 31, 2)], INK),
              (at(LOCK, 0.9, 28, 24), INK)],
        332: ink([closed((11, 4), (30, 4), (39, 13), (39, 44), (11, 44)), rect(17, 22, 33, 37, 2)]),
        333: ink(at(RUNE, 0.9, -5, 0), at(LOCK, 0.85, 28, 22)),
        334: ink(at(RUNE, 0.9, -7, 0), at([arc(8, 8, 8, 8, 200, 20), arc(8, 8, 8, 8, 20, 200)], 1, 28, 26)),
        335: ink(RUNE), 336: ink(WRENCH), 338: ink(MAILBOX), 339: ink(INFO),
        340: ink(at(BOOK, 0.8, 0, 0), [arc(33, 31, 8, 8), line((39, 37), (46, 44))]),
        341: ink(BOOK, at(HANDSET, 0.4, 17, 14)),
        342: mail([line((35, 30), (46, 30)), line((31, 37), (46, 37)), line((38, 44), (46, 44))]),
        343: mail(at(ARROW_RIGHT, 1, 25, 29)),
        344: mail([closed((34, 24), (37, 31), (45, 32), (39, 37), (41, 45), (34, 41), (27, 45), (29, 37), (23, 32),
                          (31, 31))], INK),
        345: ink(ENVELOPE), 346: mail(at(ARROW_LEFT, 1, 24, 29)), 347: mail(at(PENCIL, 0.55, 24, 22), INK),
        348: mail(trash(), INK), 349: ink(BOOK, at(PENCIL, 0.62, 18, 10)),
        350: mail([line((35, 30), (46, 30)), line((31, 37), (46, 37)), line((38, 44), (46, 44))], ALERT),
        351: [([rect(10, 4, 34, 34, 3), line((15, 11), (29, 11)), line((15, 18), (29, 18))], INK),
              (at(ARROW_LEFT, 1, 20, 34), ICE)],
        352: mail(at(ARROW_LEFT, 1, 24, 29)), 353: ink(bubble()), 354: mail(at(PERSON, 0.45, 25, 24), INK),
        355: ink(ENVELOPE), 356: ink([arc(x, 24, 2.5, 2.5) for x in (9, 24, 39)]),
        357: mail([closed((28, 28), (41, 28), (45, 32), (45, 45), (28, 45)), rect(32, 37, 41, 45, 1)]),
        358: mail([arc(36, 36, 9, 9, -30, 250), line((29, 25), (33, 28), (30, 33))]),
        359: ink(PENCIL),
        360: [(at(HANGUP, 1, 0, 8), INK), ([line((10, 6), (24, 20), (38, 6)), line((10, 15), (10, 6), (19, 6))], ALERT)],
        365: [(at(HANGUP, 1, 0, 8), INK), ([line((10, 6), (24, 20), (38, 6)), line((10, 15), (10, 6), (19, 6))], INK)],
        361: ink(at(PERSON, 0.6, -5, 10), [line((23, 20), (28, 25), (23, 30))], at(people(), 0.55, 27, 11)),
        362: [(HANGUP, ALERT)],
        363: [(handset_and([]), INK), (at(ARROW_LEFT, 0.9, 25, 6), ICE)], 366: ink(handset_and(at(ARROW_LEFT, 0.9, 25, 6))),
        364: [(handset_and([]), INK), (at(ARROW_RIGHT, 0.9, 25, 6), AMBER)], 367: ink(handset_and(at(ARROW_RIGHT, 0.9, 25, 6))),
        368: [(HANDSET, ACCEPT)], 369: [(HANDSET, DIM)], 370: ink(RUNE), 371: [(RUNE, DIM)],
        372: ink([arc(12, 37, 6, 5), arc(33, 33, 6, 5), line((18, 37), (18, 11), (39, 7), (39, 33))]),
        373: [([arc(12, 37, 6, 5), arc(33, 33, 6, 5), line((18, 37), (18, 11), (39, 7), (39, 33))], DIM)],
        374: ink(PERSON),
        978: [(handset_and([]), INK), (at(ARROW_LEFT, 0.8, 25, 4), ICE), (at(ARROW_RIGHT, 0.8, 27, 16), AMBER)],
        979: ink(BOOK, at(HANDSET, 0.4, 17, 14)), 980: ink(ENVELOPE),
        982: ink([arc(x, y, 2.6, 2.6) for x in (12, 24, 36) for y in (8, 19, 30, 41)]),
        1177: ink(people()), 1178: [(HANGUP, ALERT)],
        1179: ink(at(HANDSET, 0.75, 0, 0), text('+0../', 18, 30, 0.55)),
        1180: ink(at(HANDSET, 0.75, 0, 0), text('+0..', 20, 30, 0.6)),
        1181: [(HANDSET, ACCEPT)],
        1395: ink(SPEAKER, [arc(29, 24, 13, 16, -45, 45)]),
        1396: [(SPEAKER, INK), ([line((6, 42), (42, 6))], ALERT)],
        1397: [(HANDSET, ACCEPT)],
        1398: ink(at(HANDSET, 0.8, 0, 9), at(HANDSET, 0.8, 11, 0)),
        1399: [(MIC, INK), ([line((8, 42), (40, 6))], ALERT)], 1400: ink(MIC),
        1401: [(people(), INK), ([line((20, 4), (20, 16)), line((14, 10), (26, 10))], ACCEPT)],
        1402: ink(at(HANDSET, 0.8, 0, 4), [line((32, 29), (44, 29), (32, 45), (44, 45), (32, 29))]),
        1403: [(HANGUP, ALERT)],
        1404: ink([arc(18, 16, 10, 11, 90, 340), line((27, 13), (31, 23), (27, 24), (27, 31), (20, 32), (20, 44)),
                   line((8, 27), (8, 44)), arc(31, 29, 6, 8, -40, 40), arc(31, 29, 12, 15, -40, 40)]),
        1405: ink(INFO),
    }
    return table.get(ident)


AVATARS = {1182: (PERSON, False), 1723: (PERSON, True), 1758: (PERSON, True), 1722: (None, True),
           1757: (None, True), 1789: (MAILBOX, True)}
PLATES = {1992: None, 1993: HANDSET}
ANIMATION = range(1327, 1349)


def draw_layers(width, height, parts, margin, stroke):
    """Fit all layers together into the picture, then paint each in its own colour."""
    everything = [shape for shapes, _ in parts for shape in shapes]
    target = (margin, margin, width-margin, height-margin)
    fitted = fit(everything, target)
    canvas = Canvas(width, height, (0, 0, 0))
    canvas.paint(canvas.coverage(fitted, stroke+1.4, 0.45), (0, 0, 0))
    start = 0
    for shapes, color in parts:
        canvas.paint(canvas.coverage(fitted[start:start+len(shapes)], stroke), color)
        start += len(shapes)
    return canvas.bytes((0, 0, 0))


def onto(tile, top):
    for i in range(0, len(tile), 4):
        a = top[i+3]/255
        if a:
            below = tile[i+3]/255
            out = a+below*(1-a)
            for c in range(3):
                tile[i+c] = round((top[i+c]*a+tile[i+c]*below*(1-a))/out)
            tile[i+3] = round(out*255)
    return bytes(tile)


def phone(old):
    out = {}
    for ident, record in old.items():
        width, height = record['width'], record['height']
        if ident in ANIMATION:
            raw = bytearray(record['raw'])
            for i in range(0, len(raw), 4):
                r, g, b = raw[i:i+3]
                if g > r+40 and g > b+40:
                    raw[i:i+3] = bytes(round(c*g/255) for c in ICE)
            if raw != record['raw']:      # the empty first frame has nothing green
                out[ident] = bytes(raw)
        elif ident in AVATARS:
            shapes, _ = AVATARS[ident]
            tile = blank(width, height)
            panel(tile, width, (3, 3, width-3, height-3, round(min(width, height)*0.15)), WHITE, 30, 18, border=70)
            top = draw_layers(width, height, [(shapes or people(), INK)], round(width*0.24), width/70)
            out[ident] = onto(tile, top)
        elif ident in PLATES:
            tile = blank(width, height)
            panel(tile, width, (3, 3, width-3, height-3, 30), WHITE, 30, 18, border=70)
            shapes = PLATES[ident]
            out[ident] = onto(tile, draw_layers(width, height, [(shapes, INK)], 78, 4.5)) if shapes else bytes(tile)
        else:
            parts = layers(ident)
            if not parts:
                continue
            small = min(width, height)
            stroke = max(1.2, small/42)*(1.6 if ident in (1178, 1181, 1397, 1403) else 1)
            out[ident] = draw_layers(width, height, parts, max(5, round(small*0.13)), stroke)
    return out
