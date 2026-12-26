#!/usr/bin/env python3
"""v5 radio placeholders, clock faces and off-road / sport instruments. Editable master.

The car rotates and stacks these pictures, so centres, radii, tick positions, numbers and
lettering are taken from the records themselves. Green accents become ice blue; red stays.
"""
from math import hypot

from floating_glass import ICE, POPUP_FILL, WHITE, blank, over, panel

INK = (239, 246, 250)
NAVY = POPUP_FILL
RING = (34, 46, 60)          # outer band of the compass cards
EDGE = (150, 170, 186)
DARK = (5, 8, 12)

COMPASS_CARDS = range(2135, 2146)
# Only the green parts of these change.
GREEN = (2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028, 2029, 2030, 2034, *range(2036, 2048))
DOMES = (2015, 2018, 2032, 2033)


def clamp(value):
    return max(0.0, min(1.0, value))


def mix(a, b, t):
    return tuple(round(x+(y-x)*t) for x, y in zip(a, b))


def circle(dst, w, cx, cy, r, rgb, alpha, width=None):
    """Anti-aliased disc, or a ring of the given width centred on radius r."""
    reach = r+(width or 0)/2+1
    for y in range(max(0, int(cy-reach)), min(len(dst)//4//w, int(cy+reach)+2)):
        for x in range(max(0, int(cx-reach)), min(w, int(cx+reach)+2)):
            d = hypot(x-cx, y-cy)
            cover = clamp(r-d+.5) if width is None else clamp(width/2+.5-abs(d-r))
            if cover:
                over(dst, (y*w+x)*4, rgb, alpha*cover)


def is_green(r, g, b):
    return g > r+30 and g > b+30


def ice_green(raw):
    out = bytearray(raw)
    for i in range(0, len(out), 4):
        r, g, b = out[i:i+3]
        if is_green(r, g, b):
            k = min(1.0, g/225)
            out[i:i+3] = bytes(round(c*k) for c in ICE)
    return out


def compass_card(raw):
    """Grey card to navy glass; white marks stay, the green heading letter turns ice."""
    out = ice_green(raw)
    for i in range(0, len(out), 4):
        r, g, b = raw[i:i+3]
        if not out[i+3] or is_green(r, g, b):
            continue
        v = (r+g+b)//3
        if v <= 66:
            out[i:i+3] = bytes(mix(NAVY, RING, clamp((v-46)/20)))
        else:
            out[i:i+3] = bytes(mix(RING, INK, clamp((v-66)/180)))
    return out


def dome(raw):
    """Glossy half dome of the tilt gauges: same shape, flat and lighter."""
    out = ice_green(raw)
    for i in range(0, len(out), 4):
        r, g, b = raw[i:i+3]
        if not is_green(r, g, b) and b > r and out[i+3] <= 64:
            out[i:i+4] = bytes((110, 176, 204, min(34, out[i+3]*2)))
    return out


def tinted(raw, colour):
    """Grey pointer or glow moved to one colour, keeping its shading and outline."""
    out = bytearray(raw)
    for i in range(0, len(out), 4):
        if out[i+3]:
            k = min(1.0, sum(out[i:i+3])/3/225)
            out[i:i+3] = bytes(round(c*k) for c in colour)
    return out


def lift(out, row, cx, cy, inner, outer, level, colour=INK):
    """Copy marks and lettering from a dial: level(x, y) gives their coverage, 0..1."""
    w, h = row['width'], row['height']
    for y in range(h):
        for x in range(w):
            if inner <= hypot(x-cx, y-cy) <= outer:
                cover = level(x, y)
                if cover > 0:
                    over(out, (y*w+x)*4, colour, 255*cover)


def brightness(row):
    w, raw = row['width'], row['raw']

    def value(x, y):
        i = (y*w+x)*4
        return sum(raw[i:i+3])/3*raw[i+3]/255
    return value


def stands_out(row, cx, cy, threshold, span):
    """Radial marks: brighter than the dial beside them, so chrome rings and glare arcs stay behind."""
    value = brightness(row)

    def level(x, y):
        v = value(x, y)
        if v <= threshold:
            return 0
        d = hypot(x-cx, y-cy) or 1
        tx, ty = (cy-y)/d, (x-cx)/d
        beside = max(value(round(x+tx*k), round(y+ty*k)) for k in (-6, 6))
        return clamp((v-beside-threshold)/span)
    return level


def face(row, cx, cy, r, edge, alpha=235):
    out = blank(row['width'], row['height'])
    circle(out, row['width'], cx, cy, r, NAVY, alpha)
    circle(out, row['width'], cx, cy, r-1, edge, 170, 2)
    return out


def clock_skoda(row):
    out = face(row, 190.8, 192, 166.5, ICE, 255)
    w, raw = row['width'], row['raw']
    # The teal face has almost no red, so the red channel alone holds numbers, ticks and lettering.
    lift(out, row, 190.8, 192, 0, 164,
         lambda x, y: clamp((raw[(y*w+x)*4]*raw[(y*w+x)*4+3]/255-105)/120))
    return out


def clock_plain(row, ticks):
    out = face(row, 191, 190.6, 166, EDGE)
    if ticks:
        value = brightness(row)
        lift(out, row, 191, 190.6, 0, 159, lambda x, y: clamp((value(x, y)-80)/120))
    return out


def clock_sport(row):
    out = face(row, 190.5, 190.5, 171, ICE)
    marks = stands_out(row, 190.5, 190.5, 18, 80)
    # The scale is symmetric: the best of the four mirror points fills in ticks washed out by the gloss.
    lift(out, row, 190.5, 190.5, 112, 149,
         lambda x, y: max(marks(a, b) for a in (x, 381-x) for b in (y, 381-y)))
    return out


def knob(row):
    """Stopwatch / boost style dial: the chrome knob becomes a flat face with the same scale."""
    w = row['width']
    cx, cy = 169.5, 169.5
    out = face(row, cx, cy, 161, EDGE)
    circle(out, w, cx, cy, 73, EDGE, 150, 2)
    circle(out, w, cx, cy, 72, DARK, 150)
    lift(out, row, cx, cy, 90, 128, stands_out(row, cx, cy, 45, 90))
    return out


def plate_dial(row, ring, ring_alpha, ring_width):
    """Round gauge plate with an inner ring (grey, or ice when selected)."""
    w = row['width']
    out = face(row, 164.5, 164.5, 128, EDGE, 225)
    circle(out, w, 164.5, 164.5, 119, ring, ring_alpha, ring_width)
    return out


def glass_cover(row):
    w = row['width']
    out = blank(w, row['height'])
    circle(out, w, 170, 169.5, 138, (110, 176, 204), 20)
    circle(out, w, 170, 169.5, 136.8, INK, 190, 2)
    return out


def soft_ring(row):
    w = row['width']
    out = blank(w, row['height'])
    circle(out, w, 164, 164, 114.5, WHITE, 9)
    circle(out, w, 164, 164, 113.5, EDGE, 75, 1.8)
    return out


def hub(row, ringed):
    """Centre cap of the clock hands."""
    w = row['width']
    out = blank(w, row['height'])
    if ringed:
        circle(out, w, 28.5, 28.5, 10, NAVY, 255)
        circle(out, w, 28.5, 28.5, 9, ICE, 255, 2)
        circle(out, w, 28.5, 28.5, 3, INK, 255)
    else:
        circle(out, w, 28.5, 28.5, 11, INK, 255)
        circle(out, w, 28.5, 28.5, 4.5, ICE, 255)
    return out


def speaker(row):
    """Station without a logo."""
    w = row['width']
    out = blank(w, row['height'])
    circle(out, w, 78, 76, 65, NAVY, 235)
    circle(out, w, 78, 76, 64, EDGE, 150, 2)
    circle(out, w, 78, 76, 46, WHITE, 90, 2)
    circle(out, w, 78, 76, 28, ICE, 220, 3)
    circle(out, w, 78, 76, 9, ICE, 255)
    return out


def media_tile(row, box, fill, alpha):
    w = row['width']
    out = blank(w, row['height'])
    panel(out, w, box, fill, alpha, border=80, border_rgb=EDGE)
    return out


def dab(row):
    """DAB background: flat dark fade, the lettering kept as its own fine outline."""
    w, h, raw = row['width'], row['height'], row['raw']
    out = bytearray()
    for y in range(h):
        out += bytes((*mix((15, 23, 34), DARK, y/(h-1)), 255))*w
    for y in range(80, 215):
        for x in range(70, 360):
            i = (y*w+x)*4
            over(out, i, mix(ICE, INK, .5), 220*clamp((raw[i]-44)/18))
    return out


def fm(row):
    """FM background: see-through like the original, with the lettering as a fine outline."""
    w, raw = row['width'], row['raw']
    out = blank(w, row['height'])
    panel(out, w, (0, 0, w, row['height'], 3), WHITE, 18, border=60)
    for y in range(40, 152):
        for x in range(30, w-30):
            i = (y*w+x)*4
            over(out, i, mix(ICE, INK, .5), 210*clamp((raw[i+3]-52)/20))
    return out


def icons(old):
    """old: id -> record. Returns id -> new pixels."""
    out = {i: compass_card(old[i]['raw']) for i in COMPASS_CARDS}
    out.update({i: ice_green(old[i]['raw']) for i in GREEN})
    out.update({i: dome(old[i]['raw']) for i in DOMES})
    # radio and media placeholders
    out[1754] = speaker(old[1754])
    out[1759] = media_tile(old[1759], (9, 8, 153, 152, 3), WHITE, 12)
    out[1743] = media_tile(old[1743], (10, 10, 138, 138, 4), NAVY, 255)
    out[2134] = dab(old[2134])
    out[1919] = fm(old[1919])
    # clock and standby
    out[2146] = clock_skoda(old[2146])
    out[2147] = clock_plain(old[2147], True)
    out[2148] = clock_plain(old[2148], False)
    out[2149] = clock_sport(old[2149])
    out[900] = hub(old[900], False)
    out[902] = hub(old[902], True)
    out[2320] = tinted(old[2320]['raw'], (132, 178, 205))
    # sport instruments
    out[2080] = soft_ring(old[2080])
    out[2081] = plate_dial(old[2081], WHITE, 45, 4)
    out[2082] = plate_dial(old[2082], ICE, 235, 5)
    out[2083] = knob(old[2083])
    out[2084] = tinted(old[2084]['raw'], ICE)
    out[2087] = tinted(old[2087]['raw'], ICE)
    out[2088] = glass_cover(old[2088])
    return {i: bytes(v) for i, v in out.items()}
