#!/usr/bin/env python3
"""Fine line media, tuner, sound and voice control icons, plus the SD, TV, AV and phone tiles.

Green focus variants become ice blue; rating stars stay gold, delete/off marks and the tuner needle stay red.
Not redrawn here: brand and station logos, the speech dialog progress widget (animation and its states) and
the "function not available" prohibition sign.
"""
from math import cos, pi, sin

from fine_line_icons import ALERT, DIM, INK, NOTES, arc, bounds, closed, flag, line, place, rect
from phone_icons import ACCEPT, HANDSET, ICE, LOCK, MOBILE, PERSON, SPEAKER
from settings_icons import CAR, GOLD, MAGNIFIER, STAR, draw, one, window
from source_icons import FONT, GLYPHS, LABELS, REFERENCE_CARD, card, plate, text

FONT.setdefault('5', [line((10, 0), (0, 0), (0, 9), (7, 9), (10, 12), (10, 17), (7, 20), (0, 20))])
FONT.setdefault('M', [line((0, 20), (0, 0), (6, 10), (12, 0), (12, 20))])
FONT.setdefault('R', [line((0, 20), (0, 0), (7, 0), (10, 3), (10, 7), (7, 10), (0, 10)), line((5, 10), (10, 20))])
FONT.setdefault('E', [line((10, 0), (0, 0), (0, 20), (10, 20)), line((0, 10), (7, 10))])
FONT.setdefault('(', [line((5, -1), (1, 4), (0, 10), (1, 16), (5, 21))])
FONT.setdefault(')', [line((0, -1), (4, 4), (5, 10), (4, 16), (0, 21))])


def at(shapes, scale, x, y):
    return place(shapes, scale, x, y)


def word(value, scale, cx=24, cy=24):
    """Stroke lettering centred on a point of the 48 unit grid."""
    shapes = text(value, 0, 0, scale)
    return place(shapes, 1, cx-bounds(shapes)[2]/2, cy-10*scale)


def mirrored(shapes):
    return [line(*[(48-x, y) for x, y in points]) for _, points in shapes]


def dots(y, *xs):
    return [arc(x, y, 1.6, 1.6) for x in xs]


SLASH = [line((4, 40), (44, 8))]
PLUS = [line((5, 24), (43, 24)), line((24, 5), (24, 43))]
MINUS = [line((5, 24), (43, 24))]
PLAY = [closed((17, 12), (37, 24), (17, 36))]
PAUSE = [rect(15, 13, 21, 35, 2), rect(27, 13, 33, 35, 2)]
RING = [arc(24, 24, 21, 21)]
FOLDER = [closed((5, 40), (5, 12), (17, 12), (21, 17), (43, 17), (43, 40))]
FOLDERS = at(FOLDER, 0.82, -1, 11)+[line((11, 13), (11, 6), (21, 6), (25, 11), (45, 11), (45, 36), (39, 36))]
FILE = [closed((10, 4), (28, 4), (39, 15), (39, 44), (10, 44)), line((28, 4), (28, 15), (39, 15))]
HEART = [closed((24, 42), (7, 25), (5, 17), (9, 10), (16, 9), (21, 12), (24, 17), (27, 12), (32, 9), (39, 10),
                (43, 17), (41, 25))]
CLAPPER = [rect(7, 22, 41, 42, 3), closed((7, 16), (39, 8), (41, 14), (9, 22)), line((15, 14), (20, 19)),
           line((25, 12), (30, 17)), line((35, 9), (39, 14))]
ANTENNA = [line((24, 18), (24, 45)), arc(24, 14, 3, 3), arc(24, 14, 10, 11, 135, 225), arc(24, 14, 10, 11, -45, 45),
           arc(24, 14, 18, 18, 140, 220), arc(24, 14, 18, 18, -40, 40)]
SLIDES = [line((16, 17), (16, 9), (44, 9), (44, 31), (36, 31)), rect(4, 18, 34, 40, 2)]
RADIO = [rect(5, 17, 43, 41, 3), line((12, 17), (34, 6)), arc(32, 29, 6, 6), line((11, 25), (21, 25)),
         line((11, 33), (21, 33))]
# Repeat and shuffle for the 72 x 52 buttons; both reach past the square grid on purpose.
REPEAT = [line((9, 33), (5, 29), (4, 24), (5, 19), (9, 15), (15, 13), (31, 13)), line((26, 7), (33, 13), (26, 19)),
          line((39, 15), (43, 19), (44, 24), (43, 29), (39, 33), (33, 35), (17, 35)), line((22, 29), (15, 35), (22, 41))]
MIX = [line((1, 14), (11, 14), (18, 18), (29, 31), (36, 35), (45, 35)),
       line((1, 35), (11, 35), (18, 31), (29, 18), (36, 14), (45, 14)),
       line((40, 9), (46, 14), (40, 19)), line((40, 30), (46, 35), (40, 40))]
HEAD = [line((12, 45), (15, 36), (21, 35), (22, 30), (19, 28), (22, 25), (19, 23), (24, 17), (22, 9), (16, 4),
             (6, 4)), arc(23, 27, 7, 8, -45, 45), arc(23, 27, 13, 15, -45, 45), arc(23, 27, 19, 21, -40, 40)]
GUITAR = [arc(15, 33, 11, 11, 10, 320), arc(25, 23, 7, 7, 250, 440), arc(17, 31, 3, 3),
          line((22, 26), (39, 9)), line((37, 5), (43, 11))]
CLEF = [line((26, 44), (23, 46), (19, 43), (21, 40)), line((26, 44), (27, 38), (21, 9), (23, 3), (28, 5), (29, 11),
        (25, 17), (16, 25), (15, 32), (20, 37), (29, 37), (33, 32), (31, 27), (25, 26), (21, 29), (22, 33))]
BOOK_OPEN = [line((17, 17), (17, 9), (25, 7), (31, 11), (37, 7), (44, 9), (44, 37), (37, 35), (31, 39), (25, 35)),
             line((31, 11), (31, 39))]
NOTE = at(NOTES, 1, 0, 0)
DISC_NOTE = [arc(20, 29, 16, 16), arc(20, 29, 4, 4)]
BIG_NOTE = at(NOTES, 0.62, 21, -2)
PHONE_PLAY = [line((31, 27), (31, 42), (28, 45), (11, 45), (8, 42), (8, 9), (11, 6), (20, 6)),
              line((16, 39), (23, 39)), arc(32, 15, 11, 11), closed((29, 9), (38, 15), (29, 21))]
TURN = [arc(24, 24, 17, 17, 40, 360), line((35, 19), (41, 25), (47, 19))]
BALANCE = {'UP': closed((24, 9), (43, 37), (5, 37)), 'RIGHT': closed((39, 24), (11, 43), (11, 5)),
           'LEFT': closed((9, 24), (37, 5), (37, 43)), 'DOWN': closed((24, 39), (5, 11), (43, 11))}


def rating(number):
    star = at(STAR, 0.92, 5, -1)
    return [(star, GOLD), (word(str(number), 0.8, 9, 34), INK)]


def table():
    repeat_one = REPEAT+word('1', 0.45, 24, 24)
    t = {
        107: one([rect(1, 12, 47, 36, 3)]+word('VBR', 0.7)),
        131: [([arc(24, 14, 9, 9)], (130, 62, 60)), ([arc(14, 32, 9, 9)], (70, 86, 140)),
              ([arc(34, 32, 9, 9)], (50, 120, 84))],
        809: [([arc(24, 14, 9, 9), arc(24, 14, 3, 3)], (240, 70, 70)),
              ([arc(14, 32, 9, 9), arc(14, 32, 3, 3)], (80, 120, 255)),
              ([arc(34, 32, 9, 9), arc(34, 32, 3, 3)], (70, 214, 100))],
        314: one([arc(24, 8, 4, 4), arc(9, 34, 4, 4), arc(39, 34, 4, 4), arc(24, 24, 17, 17, 160, 235),
                  arc(24, 24, 17, 17, -50, 15), arc(24, 24, 17, 17, 62, 118), line((8, 14), (14, 10), (15, 17)),
                  line((31, 6), (35, 11), (29, 14)), line((24, 36), (29, 41), (23, 45))]),
        391: one(MAGNIFIER), 957: one(MAGNIFIER),
        443: one([rect(4, 8, 39, 34, 3), line((9, 39), (44, 39), (44, 13)), closed((17, 14), (28, 21), (17, 28))]),
        454: one(at(CAR, 0.85, 7, 9)+[line((3, 27), (3, 20), (12, 20)), line((9, 20), (9, 13), (19, 13)),
                                      line((15, 13), (15, 6), (29, 6))]),
        465: one(PLUS), 466: one(at(PLUS, 0.85, 3.6, 3.6)), 467: one(MINUS), 468: one(at(MINUS, 0.85, 3.6, 3.6)),
        469: one(MOBILE), 470: one(PHONE_PLAY),
        471: one([rect(15, 7, 45, 31, 3), line((24, 25), (36, 14)), line((28, 13), (37, 13), (37, 22))]
                 + [rect(x, 33, x+9, 42, 2) for x in (3, 15, 27)]),
        # Voice command topics.
        493: one(RADIO), 494: one(HEAD), 495: one(HANDSET),
        496: one([closed((44, 5), (29, 44), (23, 26), (5, 20)), line((23, 26), (44, 5))]),
        497: one(NOTE),
        736: one(HEAD), 737: one(HANDSET, ACCEPT), 738: one(flag(11, 4, 29, 21)), 739: one(NOTE), 762: one(NOTE),
        741: one(CLAPPER), 740: [(CLAPPER, INK), (SLASH, ALERT)],
        770: one([line((17, 14), (44, 14)), line((23, 8), (17, 14), (23, 20)), arc(17, 14, 10, 11, 125, 235),
                  arc(17, 14, 17, 16, 130, 230), arc(28, 14, 8, 9, -45, 45), arc(28, 14, 15, 15, -45, 45)]
                 + word('AV', 0.75, 24, 37)),
        771: one([line((x, 5), (x, 20)) for x in (9, 24, 39)]+[line((x, 28), (x, 43)) for x in (9, 24, 39)]
                 + [rect(x-5, 20, x+5, 28, 2) for x in (9, 24, 39)]),
        772: one([line((x, 5), (x, y)) for x, y in ((9, 9), (24, 25), (39, 20))]
                 + [line((x, y+8), (x, 43)) for x, y in ((9, 9), (24, 25), (39, 20))]
                 + [rect(x-5, y, x+5, y+8, 2) for x, y in ((9, 9), (24, 25), (39, 20))]),
        773: one(word('SCAN', 0.72)),
        1033: [(word('SCAN', 0.72), INK), ([line((2, 41), (46, 7))], ALERT)],
        774: rating(5), 775: rating(4), 776: rating(3), 777: rating(2), 778: rating(1),
        779: [(STAR, GOLD), (SLASH, ALERT)],
        780: one([rect(5, 18, 43, 43, 3), line((5, 9), (10, 14)), line((15, 7), (20, 12)), line((26, 5), (31, 10)),
                  line((36, 4), (41, 9))]),
        781: window(True), 782: window(False),
        783: [(RING, INK), (PLAY, ICE)], 784: [(RING, INK), (PAUSE, ICE)],
        785: [(at(SPEAKER, 1, 5, 0), INK), (SLASH, ALERT)],
        786: one([rect(19, 16, 29, 31, 5), arc(24, 27, 10, 10, 20, 160), line((24, 37), (24, 44)),
                  line((17, 44), (31, 44)), arc(24, 20, 12, 12, 145, 395), arc(24, 20, 19, 18, 150, 390)]),
        787: [(FILE, INK), (at(NOTES, 0.52, 12, 12), ICE)],
        788: one(GUITAR), 789: one(NOTE), 790: one(CLEF),
        791: one(BOOK_OPEN+at(SPEAKER, 0.62, -3, 14)),
        792: one([arc(17, 13, 8, 9), arc(17, 44, 14, 16, 180, 360), line((3, 44), (31, 44)), arc(38, 24, 4, 4),
                  line((35, 27), (26, 37))]),
        793: [([rect(4, 9, 32, 39, 3), arc(32, 24, 13, 15, -90, 90), arc(32, 24, 4, 4, -90, 90)], INK),
              (at(NOTES, 0.5, 6, 12), ICE)],
        794: one(dots(26, 14, 24, 34)),
        795: [([rect(16, 5, 43, 43, 3), line((16, 12), (43, 12)), line((16, 36), (43, 36)),
                         line((2, 28), (17, 28)), line((11, 22), (17, 28), (11, 34))], INK),
              (at(NOTES, 0.48, 19, 12), ICE)],
        798: one(FOLDER), 802: one(FOLDER), 799: one(FOLDERS), 800: one(FOLDERS),
        801: one([closed((13, 40), (13, 17), (23, 17), (27, 21), (45, 21), (45, 40)),
                  line((13, 34), (5, 34), (5, 10)), line((1, 15), (5, 10), (10, 15))]),
        803: [(NOTE, INK), (SLASH, ALERT)],
        804: one(FILE), 805: one(FILE),
        806: one(at(FILE, 0.9, 7, -2)+at(HEART, 0.55, 3, 20)+dots(44, 4)),
        807: one([closed((8, 40), (7, 44), (11, 43), (31, 23), (27, 19)), line((23, 15), (35, 27)),
                  line((28, 18), (36, 8), (41, 7), (42, 12), (32, 22))]),
        808: one([arc(24, 24, 18, 18)]+[line((24+d, 24-h), (24+d, 24+h)) for d, h in
                                        ((0, 18), (4, 17.5), (8, 16), (12, 13.4), (15.5, 9))]),
        810: one([arc(24, 24, 9, 9)]+[line((24+14*cos(a*pi/4), 24+14*sin(a*pi/4)),
                                           (24+20*cos(a*pi/4), 24+20*sin(a*pi/4))) for a in range(8)]),
        811: one(at(SPEAKER, 1, 3, 0)+[arc(32, 24, 13, 16, -45, 45)]),
        812: one([rect(1, 3, 47, 25, 3)]+word('DRM', 0.7, 24, 14)+at(LOCK, 1.05, 14, 23)),
        813: [(SLIDES, INK), (SLASH, ALERT)],
        814: [(at(SLIDES, 0.85, -1, 0)+[arc(36, 36, 9, 9, 150, 390), line((36, 36), (31, 31))], INK),
              (SLASH, ALERT)],
        815: one(SLIDES),
        816: one(ANTENNA+word('?', 0.8, 10, 36)),
        818: [(ANTENNA, INK), (SLASH, ALERT)],
        817: one([line((17, 13), (33, 24), (17, 35))]),
        819: one(word('(FM)', 0.75)), 820: one(word('(DAB)', 0.68)),
        951: one([arc(12, 12, 3, 3), line((3, 35), (6, 38), (19, 34), (24, 39)), line((3, 35), (13, 31), (15, 20), (10, 19),
                  (3, 35)), arc(38, 18, 3, 3), line((29, 41), (32, 44), (45, 40), (48, 43)),
                  line((29, 41), (39, 37), (41, 26), (36, 25), (29, 41)), arc(17, 12, 5, 6, -50, 50),
                  arc(17, 12, 11, 11, -50, 50)]),
        952: one(repeat_one), 953: one(REPEAT), 954: one(REPEAT), 958: one(at(REPEAT, 1.1, -2.4, -2.4)),
        955: one(at(HEART, 0.8, 11, 2)+dots(36, 2, 9, 16)),
        956: one(MIX), 960: one(at(MIX, 1.1, -2.4, -2.4)),
        959: one([closed((13, 6), (40, 24), (13, 42))]),
        999: [([line((17, 20), (33, 20)), line((17, 29), (33, 29)), line((17, 38), (33, 38)),
                line((20, 13), (20, 6), (41, 6), (43, 9), (43, 36), (39, 39))], INK),
              (dots(20, 8)+dots(29, 8)+dots(38, 8), ICE)],
        1037: [(at(RADIO, 0.9, 6, 0), INK),
               ([arc(14, 45, 14, 14, 230, 310), arc(14, 25, 14, 14, 50, 130), arc(14, 35, 3.5, 3.5)], ICE)],
        1038: [([rect(-11, 12, 59, 36, 3)]+[line((x, 19), (x, 29)) for x in (-4, 3, 10, 17, 31, 38, 45, 52)], INK),
               ([line((24, 16), (24, 32))], ALERT)],
        1039: [([line((15, y), (43, y)) for y in (12, 24, 36)], INK),
               (dots(12, 5)+dots(24, 5)+dots(36, 5), ICE)],
        1057: one([arc(24, 24, 7, 7), line((18, 10), (24, 3), (30, 10)), line((18, 38), (24, 45), (30, 38)),
                   line((10, 18), (3, 24), (10, 30)), line((38, 18), (45, 24), (38, 30))]),
        1059: one(word('FM', 1.2)), 1060: one(word('DAB', 1.15)), 1061: one(word('AM', 1.2)),
        1249: one([rect(4, 18, 19, 45, 4), rect(29, 3, 44, 30, 4), arc(11.5, 39, 1.5, 1.5), arc(36.5, 24, 1.5, 1.5),
                   line((11, 13), (13, 8), (23, 7)), line((19, 3), (24, 7), (19, 12)),
                   line((37, 35), (35, 40), (25, 41)), line((29, 36), (24, 41), (29, 45))]),
        1321: one(word('AF', 0.8, 1, 24)+word('OFF', 0.8, 38, 24)),
        1509: one([rect(13, 15, 35, 33, 3)]+[shape for x, y, dx, dy in ((8, 11, -1, -1), (40, 11, 1, -1),
                                                                         (8, 37, -1, 1), (40, 37, 1, 1))
                                             for shape in (line((x+9*dx, y+7*dy), (x, y)),
                                                           line((x+7*dx, y), (x, y), (x, y+6*dy)))]),
        1510: one(TURN), 1511: one(mirrored(TURN)),
        1512: one(flag(12, 5, 27, 19)),
        1641: one([closed((13, 7), (41, 24), (13, 41))], ICE),
        1667: one([arc(24, 24, 9, 9), arc(24, 24, 3, 3)], ICE),
        1668: one([arc(24, 24, 9, 9), arc(24, 24, 3, 3)]),
    }
    t[796] = t[795]
    t[1058] = [(at(t[1057][0][0], 0.8, 4.8, 4.8), INK)]
    # Balance and fader arrows: the odd ids are the focused (formerly green) variant.
    for focus, plain, side in ((1659, 1660, 'UP'), (1661, 1662, 'RIGHT'), (1663, 1664, 'LEFT'), (1665, 1666, 'DOWN')):
        t[focus], t[plain] = one([BALANCE[side]], ICE), one([BALANCE[side]])
    return t


def recolour(raw, color):
    """Keep shape and transparency (tuner needle), change only the colour."""
    out = bytearray(raw)
    for i in range(0, len(out), 4):
        if out[i+3]:
            out[i:i+3] = bytes(color)
    return bytes(out)


def tiles(old):
    """Source tiles and covers that share the look of the other sources."""
    reference = old[REFERENCE_CARD]
    width, raw = reference['width'], reference['raw']
    visible = [(i//4 % width, i//4//width) for i in range(0, len(raw), 4) if raw[i+3] > 200]
    xs, ys = zip(*visible)
    frame = (min(xs)-2, min(ys)-2, max(xs)+3, max(ys)+3)
    GLYPHS.update(TV=[rect(5, 9, 43, 34, 3), line((15, 41), (33, 41))], PHONE_PLAY=PHONE_PLAY,
                  ALBUM=DISC_NOTE+BIG_NOTE, ALBUM_SMALL=NOTES)
    LABELS.update(SD_CARD='SD', SD_CARD_1='SD1', SD_CARD_2='SD2', AUX_1='AV1', PHONE_PLAY='')
    GLYPHS['AUX_1'] = GLYPHS['AUXILIARY']

    def size(ident):
        return old[ident]['width'], old[ident]['height']

    out = {}
    for ident, source, color in ((1617, 'TV', INK), (1767, 'SD_CARD_2', INK), (1768, 'SD_CARD', INK),
                                 (1777, 'TV', DIM), (1778, 'SD_CARD', DIM), (1784, 'AUXILIARY', DIM),
                                 (1669, 'ALBUM', INK), (846, 'ALBUM_SMALL', DIM), (2133, 'PHONE_PLAY', INK)):
        out[ident] = plate(*size(ident), source, color)
    for ident, source, color in ((2188, 'PHONE_PLAY', INK), (2195, 'SD_CARD_2', DIM), (2196, 'SD_CARD_1', DIM),
                                 (2197, 'SD_CARD', DIM), (2210, 'SD_CARD_2', INK), (2211, 'SD_CARD_1', INK),
                                 (2212, 'SD_CARD', INK), (2219, 'AUX_1', INK)):
        out[ident] = card(*size(ident), frame, source, color)
    return out


def icons(old):
    out = {ident: draw(old[ident]['width'], old[ident]['height'], parts) for ident, parts in table().items()}
    out.update(tiles(old))
    out[1392] = recolour(old[1392]['raw'], ICE)
    return out
