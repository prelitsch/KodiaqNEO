#!/usr/bin/env python3
"""Fine line status bar icons, drawn in the pixel grid of each original bitmap.

Every state keeps its own colour, level and position. Not redrawn: text labels (PIN, PUK, 3G, LTE,
4G LTE, WLAN, TP, noTP) and the market or brand marks (VICS, ETC, GTE).
"""
from fine_line_icons import Canvas, arc, box, closed, line, place, rect
from phone_icons import HANDSET
from source_icons import RUNE

WHITE = (239, 246, 250)
RED = (232, 24, 24)
GREEN = (160, 255, 0)       # battery charge and active call, as on the originals
BLUE = (32, 160, 192)
GREY = (78, 80, 84)         # inactive wireless charging
SILVER = (214, 220, 226)

STROKE = 1.3


def part(shapes, color=WHITE, half=STROKE):
    return (shapes, color, half)


def filled(x0, y0, x1, y1, color=WHITE):
    # A box is only fully opaque when it grows by half a pixel, so draw it that much smaller.
    return part([box(x0+0.5, y0+0.5, x1-0.5, y1-0.5)], color, 1.7)


def disc(x, y, radius, color=WHITE):
    return part([line((x, y), (x, y))], color, radius)


def draw(width, height, parts, halo=True):
    canvas = Canvas(width, height, (0, 0, 0))
    if halo:
        for shapes, _, half in parts:
            canvas.paint(canvas.coverage(shapes, half+1.0, 0.4), (0, 0, 0))
    for shapes, color, half in parts:
        canvas.paint(canvas.coverage(shapes, half), color)
    return canvas.bytes((0, 0, 0))


def wheel_heater(level):
    """level None: no level marks; 1..3: that many of three marks are solid."""
    dx, dy = (1, 1) if level is None else (0, 0)
    wheel = [arc(14+dx, 19+dy, 8.5, 8.5, 2, 288), line((6+dx, 18+dy), (11+dx, 19+dy)),
             line((17+dx, 19+dy), (22+dx, 18+dy)), line((14+dx, 21+dy), (14+dx, 27+dy))]
    waves = []
    for x in (19+dx, 25+dx, 31):
        waves += [line((x, 15), (x+1.2, 13), (x-1.2, 9), (x, 5)), line((x-1.8, 5.5), (x, 3), (x+1.8, 5.5))]
    parts = [part(wheel, half=1.3), disc(14+dx, 19+dy, 2.6), part(waves, half=0.85)]
    if level is not None:
        for n, x in enumerate((5, 14, 23)):
            if n < level:
                parts.append(filled(x, 31, x+7, 34.5))
            else:
                parts.append(part([closed((x+0.5, 31.5), (x+6.5, 31.5), (x+6.5, 34), (x+0.5, 34))], half=0.5))
    return parts


def qi(color):
    return [part([arc(14.5, 18, 6.5, 8), line((21, 9), (21, 31.5)), arc(21, 18, 5.5, 7.5, -68, 68)], color, 1.7),
            disc(24.5, 3.8, 2.2, color)]


def battery(x0, y0, x1, y1, level, color):
    """Cell outline from (x0, y0) to (x1, y1) with its pole on the right; level 0..1."""
    middle = (y0+y1)/2
    shell = WHITE if level else RED
    parts = [part([rect(x0, y0, x1, y1, 3)], shell), filled(x1+1.5, middle-2.5, x1+3, middle+2.5, shell)]
    if level:
        parts.append(filled(x0+3, y0+3.5, x0+3+(x1-x0-6)*level, y1-3.5, color))
    return parts


def signal(bars):
    parts = []
    for n in range(5):
        x = 5.5+11*n
        if n < bars:
            parts.append(part([line((x, 22.5-3.1*n), (x, 24.5))], half=2.8))
        else:
            parts.append(part([line((x-1.8, 25.3), (x+1.8, 25.3))], half=1.2))
    return parts


def globe(x, y, radius, color):
    return [part([arc(x, y, radius, radius)], color, 1.3),
            part([arc(x, y, radius*0.45, radius), line((x-radius, y), (x+radius, y))], color, 0.75)]


def key():
    return [part([arc(55, 27.5, 3, 3), line((52, 27.5), (41, 27.5)), line((42, 27.5), (42, 31)),
                  line((46, 27.5), (46, 30.5))], half=1.2)]


def car_and_pin():
    car = [line((57, 22), (59.5, 18), (68, 18), (70.5, 22)), rect(55, 22, 73, 27, 1.5)]
    pin = [arc(67.5, 7.5, 3.6, 3.6), line((67.5, 11), (67.5, 15))]
    return [part(car, half=1.2), filled(57, 27.5, 60, 29.5), filled(68, 27.5, 71, 29.5), part(pin, half=1.1)]


def parts_table():
    bluetooth = place(RUNE, 0.46, 18-23.5*0.46, 18-24*0.46)
    handset = place(HANDSET, 0.67, 0, 0)
    handset = [(kind, [(36-x, y+1.5) for x, y in points]) for kind, points in handset]
    antenna = [line((26, 12), (26, 26)), line((23, 26), (29, 26)), arc(26, 11, 4.5, 4.5, 135, 225),
               arc(26, 11, 4.5, 4.5, -45, 45), arc(26, 11, 9, 7, 142, 218), arc(26, 11, 9, 7, -38, 38)]
    windscreen = [line((10, 11), (17, 7.5), (26, 6), (35, 7.5), (42, 11), (35, 24), (26, 22.5), (17, 24), (10, 11))]
    heat = [line((17, 15), (21, 15), (23, 12), (26, 18), (29, 12), (31, 15), (35, 15))]
    table = {
        92: wheel_heater(3), 93: wheel_heater(2), 94: wheel_heater(1), 95: wheel_heater(None),
        96: qi(GREY), 97: qi(RED), 98: qi(WHITE),
        99: [part([line((8, 18), (11, 10.5), (24, 10.5), (27, 18)), rect(6, 18, 29, 24, 2),
                   line((3, 16), (6, 16.5)), line((29, 16.5), (32, 16))], half=1.25),
             filled(7, 24.5, 11, 27), filled(24, 24.5, 28, 27), disc(10.5, 21, 1.3), disc(24.5, 21, 1.3)],
        100: [part([closed((7, 13), (12, 13), (20, 6), (20, 29), (12, 22), (7, 22))], half=1.6),
              part([line((4.5, 31.5), (31.5, 4.5))], RED, 1.6)],
        101: [part([line((8, 9.5), (20, 9.5), (23, 11), (23.5, 13.5), (23, 16), (20, 17), (13, 17)),
                    line((11.5, 6), (7.5, 9.5), (11.5, 13))], RED, 1.4),
              part([line((5, 26), (5.5, 23.5), (11, 21.5), (18, 21), (25, 21.5), (30.5, 23.5), (31, 26))], half=1.9)],
        102: [part([rect(6, 11, 30, 26, 2), line((7, 12.5), (18, 20), (29, 12.5))], half=1.3)],
        103: [part([arc(17.5, 17.5, 13.5, 13.5)], SILVER, 1.3),
              part([closed((17.5, 9), (23.5, 25), (17.5, 21.5), (11.5, 25))], SILVER, 1.2),
              part([line((17.5, 12), (17.5, 20))], SILVER, 1.3)],
        104: [part(handset, GREEN, 1.6)],
        105: [part([line((18, 14.5), (18, 21.5))], BLUE, 9.0), part(bluetooth, half=1.15)],
        153: [part(windscreen), part(heat, half=1.15)],
        154: [part(antenna, half=1.0), disc(26, 11, 2.0),
              part([line((14, 23), (21, 18.5)), line((34, 10), (40.5, 6))], RED, 1.5)],
        155: battery(12, 10, 39, 25, 1.0, GREEN), 156: battery(12, 10, 39, 25, 0.75, GREEN),
        157: battery(12, 10, 39, 25, 0.5, GREEN), 158: battery(12, 10, 39, 25, 0.25, RED),
        159: battery(12, 10, 39, 25, 0, RED),
        325: battery(6.5, 24.5, 39, 42, 1.0, GREEN), 326: battery(6.5, 24.5, 39, 42, 0.75, GREEN),
        327: battery(6.5, 24.5, 39, 42, 0.5, GREEN), 328: battery(6.5, 24.5, 39, 42, 0.25, GREEN),
        329: battery(6.5, 24.5, 39, 42, 0, RED),
        330: [
            part([rect(6.5, 24.5, 39, 42, 3)]), filled(40.5, 30.75, 42, 35.75),
            part([line((26, 27.5), (18, 34), (27, 32.5), (19, 39))], GREEN, 1.4)],
        825: signal(0)+[part([line((5, 11.5), (11, 17.5)), line((11, 11.5), (5, 17.5))], half=1.3)],
        827: [part([closed((4.5, 5), (10, 10), (4.5, 15))], half=1.5), disc(6.3, 10, 2.2)],
        838: globe(48, 15, 9.5, RED)+car_and_pin(), 839: globe(48, 15, 9.5, WHITE)+car_and_pin(),
        840: globe(48.5, 15, 9.5, WHITE)+key(), 841: globe(48.5, 15, 9.5, RED)+key(),
        842: globe(48.5, 15.5, 9.5, RED), 843: globe(48.5, 15.5, 9.5, WHITE),
        845: globe(66.5, 11.5, 7.5, WHITE),
    }
    for bars, ident in enumerate((834, 833, 832, 831, 830, 829)):
        table[ident] = signal(bars)
    return table


def icons(old):
    return {ident: draw(old[ident]['width'], old[ident]['height'], parts) for ident, parts in parts_table().items()}
