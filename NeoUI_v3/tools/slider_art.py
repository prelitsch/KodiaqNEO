#!/usr/bin/env python3
"""Fine line sliders, level bars, progress bars, scroll bars and zoom bars.

Green fills become ice blue. Extents, stretch insets and fill levels are those of the originals.
White and grey pictures the car tints stay white or grey. Not touched: amber consumption bars,
the zero emission screens (green and blue carry meaning there) and tracks that are already thin.
"""
from fine_line_icons import INK, Canvas, arc, line, place
from floating_glass import ICE, blank, panel, strokes
from source_icons import text

DEEP = (64, 170, 205)              # dark end of an ice gradient
TRACK = (71, 79, 86)               # same grey as the firmware tracks that stay
RING_OFF = (112, 124, 136)
FILL_OFF = (52, 108, 124)
SHADOW = (0, 0, 0)

MINIBARS = range(50, 61)
MINISLIDERS = range(1080, 1098)    # even ids are active, odd ids dimmed; 1079 is empty


def bounds(record):
    """Left, top, right, bottom of the visible pixels; right and bottom are exclusive."""
    w, h, raw = record['width'], record['height'], record['raw']
    rows = [y for y in range(h) if any(raw[y*w*4+3:(y+1)*w*4:4])]
    cols = [x for x in range(w) if any(raw[x*4+3::w*4])]
    return cols[0], rows[0], cols[-1]+1, rows[-1]+1


def green(r, g, b):
    return g > r+20 and g > b+20


def ice_fill(record, thick):
    """A green bar as a rounded ice gradient, centred where the original was."""
    w, h = record['width'], record['height']
    x0, y0, x1, y1 = bounds(record)
    top = max(y0, (y0+y1-thick+1)//2)
    thick = min(thick, y1-top)
    out = blank(w, h)
    panel(out, w, (x0, top, x1, top+thick, thick//2), ICE, 255)
    for x in range(x0, x1):
        t = (x-x0)/max(1, x1-1-x0)
        colour = bytes(round(a+(b-a)*t) for a, b in zip(DEEP, ICE))
        for y in range(top, top+thick):
            out[(y*w+x)*4:(y*w+x)*4+3] = colour
    return out


def flat(record, rgb, alpha=255, thick=None):
    """Plain rounded bar over the original extents; no outline."""
    w, h = record['width'], record['height']
    x0, y0, x1, y1 = bounds(record)
    if thick:
        y0 = (y0+y1-thick)//2
        y1 = y0+thick
    out = blank(w, h)
    panel(out, w, (x0, y0, x1, y1, min(x1-x0, y1-y0)//2), rgb, alpha)
    return out


def ice_shade(raw):
    """Stepped bar graphs: every green becomes ice of the same relative brightness."""
    out = bytearray(raw)
    for i in range(0, len(out), 4):
        r, g, b = out[i:i+3]
        if out[i+3] and green(r, g, b):
            out[i:i+3] = bytes(round(c*(0.12+0.88*g/255)) for c in ICE)
    return out


def minibar(record):
    w, h, raw = record['width'], record['height'], record['raw']
    x0, _, x1, _ = bounds(record)
    mid = h//2
    lit = [x for x in range(w) if green(*raw[(mid*w+x)*4:(mid*w+x)*4+3])]
    out = blank(w, h)
    panel(out, w, (x0+1, 2, x1-1, 6, 2), TRACK, 255)
    if lit:
        panel(out, w, (x0+1, 1, lit[-1]+1, 7, 3), ICE, 255)
    return out


def knob(out, w, cx, cy, radius, rim, core):
    panel(out, w, (cx-radius-1, cy-radius, cx+radius+1, cy+radius+2, radius+1), SHADOW, 90)
    panel(out, w, (cx-radius, cy-radius, cx+radius, cy+radius, radius), (13, 19, 28), 255,
          border=255, border_rgb=rim, width=2.2)
    if core:
        panel(out, w, (cx-3, cy-3, cx+3, cy+3, 3), core, 255)


def knob_columns(record):
    """The knob is the only part taller than the track."""
    w, h, raw = record['width'], record['height'], record['raw']
    return [x for x in range(w) if sum(a > 200 for a in raw[x*4+3::w*4]) >= 11]


def minisliders(old):
    centres = {i: (knob_columns(old[i])[0]+knob_columns(old[i])[-1]+1)//2 for i in MINISLIDERS}
    left, right = min(centres.values()), max(centres.values())
    out = {}
    for i in MINISLIDERS:
        w, h = old[i]['width'], old[i]['height']
        active = i % 2 == 0
        picture = blank(w, h)
        panel(picture, w, (left-6, 13, right+6, 17, 2), TRACK, 255 if active else 130)
        if centres[i] > left:
            panel(picture, w, (left-6, 12, centres[i], 18, 3), ICE if active else FILL_OFF, 255)
        knob(picture, w, centres[i], 15, 8, INK if active else RING_OFF, ICE if active else None)
        out[i] = picture
    return out


def handle(record, radius):
    w, h = record['width'], record['height']
    x0, y0, x1, y1 = bounds(record)
    out = blank(w, h)
    knob(out, w, (x0+x1)//2, (y0+y1)//2, radius, INK, ICE)
    return out


def dot(record):
    """Active page dot: solid ice, a little larger than the grey passive dots."""
    w, h = record['width'], record['height']
    x0, y0, x1, y1 = bounds(record)
    cx, cy, r = (x0+x1)//2, (y0+y1)//2, min(x1-x0, y1-y0)//2-1
    out = blank(w, h)
    panel(out, w, (cx-r, cy-r, cx+r, cy+r, r), ICE, 255)
    return out


def zoom_bar(old, ident):
    """Map scale: a thin ruler with two solid and two open sections; the auto variant keeps its lens."""
    w, h = old[ident]['width'], old[ident]['height']
    x0, y0, x1, y1 = bounds(old[168])
    canvas = Canvas(w, h, SHADOW)
    left, right, cy = x0+2, x1-3, (y0+y1)//2
    if ident == 169:
        left = 36
        lens = [arc(17, 12, 9.5, 9.5), line((24, 19), (31, 24))]+place(text('A', 0, 0, 1.0), 0.55, 14.2, 6.5)
    else:
        lens = []
    step = (right-left)/4
    ticks = [line((left+n*step, cy-5), (left+n*step, cy+3)) for n in range(5)]
    base = [line((left, cy-2), (right, cy-2)), line((left, cy+3), (right, cy+3))]
    solid = [('box', (left+n*step, cy-1.5, left+(n+1)*step, cy+2.5)) for n in (0, 2)]
    shapes = base+ticks+lens
    canvas.paint(canvas.coverage(shapes+solid, 2.2, 0.55), SHADOW)
    canvas.paint(canvas.coverage(solid, 1.7), ICE if ident == 169 else INK)
    canvas.paint(canvas.coverage(shapes, 0.85), INK)
    return canvas.bytes(SHADOW)


def icons(old):
    """old: id -> record. Returns id -> new raw RGBA pixels of the same size."""
    out = {}
    # Progress, volume, media and capacity fills.
    for i, thick in ((39, 6), (43, 6), (44, 6), (48, 6), (69, 4), (73, 8), (108, 5), (918, 8)):
        out[i] = ice_fill(old[i], thick)
    # Range bar: borderless indicator and a rounded outline.
    out[35] = flat(old[35], ICE)
    w, h = old[66]['width'], old[66]['height']
    out[66] = blank(w, h)
    x0, y0, x1, y1 = bounds(old[66])
    panel(out[66], w, (x0, y0, x1, y1, 6), INK, 0, border=130, width=1.2)
    # Outlined or shaded tracks become plain thin ones.
    out[15] = flat(old[15], TRACK, thick=4)
    out[71] = flat(old[71], TRACK)
    # Scroll bar thumb, tinted by the car: white, slimmer.
    w, h = old[83]['width'], old[83]['height']
    x0, y0, x1, y1 = bounds(old[83])
    out[83] = blank(w, h)
    panel(out[83], w, (x0+1, y0, x1-1, y1, (x1-x0-2)//2), (255, 255, 255), 255)
    for i in MINIBARS:
        out[i] = minibar(old[i])
    out.update(minisliders(old))
    out[917] = handle(old[917], 14)
    for i in (42, 822):
        out[i] = dot(old[i])
    for i in (168, 169, 170):
        out[i] = zoom_bar(old, i)
    # GreenLine bar graphs and their average line.
    for i in (1140, 1141, 1142, 1143, 1523):
        out[i] = ice_shade(old[i]['raw'])
    return {i: bytes(v) for i, v in out.items()}


if __name__ == '__main__':
    raise SystemExit('imported by the v4 build; nothing to run')
