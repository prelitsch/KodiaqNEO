#!/usr/bin/env python3
"""Fine line setup wizard art: date/time stepper arrows and the connection wizard pictures.

The wizard tiles (478, 479, 1250-1255) are already drawn by settings_icons.py. The focused
(formerly green) arrows become ice blue on a soft glass pill, as selected bar buttons do.
"""
from fine_line_icons import INK, Canvas, arc, box, closed, line, rect
from floating_glass import ICE, blank, over, panel

GOLD = (250, 196, 64)
HALO = (0, 0, 0)

# Stepper chevrons on the original 100 x 100 footprint (triangle from about x 8..92, y 21..86).
DOWN = [line((22, 40), (50, 68), (78, 40))]
UP = [line((22, 68), (50, 40), (78, 68))]
ARROWS = {1551: (DOWN, True), 1552: (DOWN, False), 1553: (UP, True), 1554: (UP, False)}

# Connection wizard pictures, in picture coordinates (228 x 160), inside the original symbol's place.
WLAN = [(INK, 2.2, [arc(114, 105, 56, 54, 229, 311), arc(114, 105, 37, 36, 227, 313),
                    arc(114, 105, 19, 19, 225, 315)]),
        (ICE, 4.0, [arc(114, 103, 1, 1)])]
SIM = [(INK, 2.0, [closed((87, 46), (127, 46), (142, 61), (142, 117), (87, 117))]),
       (GOLD, 1.5, [rect(98, 72, 131, 102, 6), line((98, 82), (107, 82), (107, 92), (98, 92)),
                    line((131, 82), (122, 82), (122, 92), (131, 92)), line((114.5, 72), (114.5, 102))])]
STICK = [(INK, 1.8, [rect(103, 69, 127, 110, 6), line((107, 69), (107, 52), (123, 52), (123, 69)),
                     box(110, 58, 112, 61), box(118, 58, 120, 61)]),
         (GOLD, 1.5, [line((117, 77), (110, 91), (120, 89), (113, 103))])]
PICTURES = {1881: WLAN, 1882: SIM, 1883: STICK}


def glyph(width, height, parts):
    """Strokes with the soft dark halo used by the other fine line icons."""
    canvas = Canvas(width, height, HALO)
    for _, half, shapes in parts:
        canvas.paint(canvas.coverage(shapes, half+1.6, 0.45), HALO)
    for color, half, shapes in parts:
        canvas.paint(canvas.coverage(shapes, half), color)
    return canvas.bytes(HALO)


def arrow(width, height, shapes, focused):
    top = glyph(width, height, [(ICE if focused else INK, 2.6, shapes)])
    if not focused:
        return top
    out = blank(width, height)
    panel(out, width, (7, 17, width-7, height-9, 24), ICE, 46, 30, border=120)
    for i in range(0, len(top), 4):
        over(out, i, top[i:i+3], top[i+3])
    return bytes(out)


def icons(old):
    out = {}
    for ident, (shapes, focused) in ARROWS.items():
        out[ident] = arrow(old[ident]['width'], old[ident]['height'], shapes, focused)
    for ident, parts in PICTURES.items():
        out[ident] = glyph(old[ident]['width'], old[ident]['height'], parts)
    return out
