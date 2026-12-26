#!/usr/bin/env python3
"""v5 pictures: drive profile photos, eco tip graphics and the cabin, fuel cap, oil and key renders.

Every picture keeps its size. Photos and renders are toned from the original pixels, eco tip
glyphs are recoloured to the fine line style (eco stays green) and the garage opener keys are
drawn new. Not listed here: 2310 and 2311 (developer placeholders), safety symbols and logos.
"""
from floating_glass import ICE, WHITE, blank, over, panel

GROUND = (5, 8, 12)
ECO = (96, 224, 96)
CORNER = 8

PHOTOS = (2309, 2312, 2313, 2314, 2315, 2316, 2317, 2318)
LEAVES = 2317                      # the eco profile keeps its green foliage
CARDS = (*range(1681, 1692), *range(1701, 1707))     # framed tip glyphs, 172 x 96
ECO_SMALL = tuple(range(1692, 1701))
PLAIN = (*range(2161, 2172), 2181, 2182)             # large tip glyphs without a frame
ECO_LARGE = tuple(range(2172, 2181))
SEATS, FUEL_CAP = 2289, 2150
OIL = tuple(range(1979, 1989))
KEYS = {2280: 2, 2281: 1, 2282: 0, 2283: None}       # id -> highlighted key

PHOTO_TONES = ((0, GROUND), (70, (36, 50, 62)), (140, (100, 122, 138)), (210, (178, 197, 208)), (255, (226, 240, 246)))
CABIN_TONES = ((0, GROUND), (40, (20, 30, 40)), (120, (72, 92, 108)), (200, (136, 160, 176)), (255, (184, 204, 216)))
OIL_TONES = ((0, (4, 16, 24)), (90, (20, 92, 116)), (160, (62, 188, 212)), (205, (136, 232, 244)), (255, (238, 253, 255)))


def clamp(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else v


def luma(r, g, b):
    return (r*299+g*587+b*114)//1000


def ramp(tones):
    """256 entry colour table through the given (level, colour) stops."""
    table = []
    for (a, low), (b, high) in zip(tones, tones[1:]):
        for v in range(a, b if b < 255 else 256):
            t = (v-a)/(b-a)
            table.append(tuple(round(low[c]+(high[c]-low[c])*t) for c in range(3)))
    return table


def mix(a, b, t):
    return tuple(round(a[c]+(b[c]-a[c])*t) for c in range(3))


def feather(out, w, h, side, top, bottom):
    """Fade the outer edge so a rectangular picture melts into the dark screen."""
    def fade(p, size, near, far):
        t = 1.0
        if near and p < near:
            t = (p+.5)/near
        if far and size-1-p < far:
            t = min(t, (size-p-.5)/far)
        return t*t*(3-2*t)
    across = [fade(x, w, side, side) for x in range(w)]
    down = [fade(y, h, top, bottom) for y in range(h)]
    for y in range(h):
        for x in range(w):
            k = across[x]*down[y]
            if k < 1:
                i = (y*w+x)*4+3
                out[i] = round(out[i]*k)


def photo(row, leaves):
    w, h, raw = row['width'], row['height'], row['raw']
    table, out = ramp(PHOTO_TONES), bytearray(raw)
    for i in range(0, len(raw), 4):
        r, g, b = raw[i:i+3]
        tone = table[luma(r, g, b)]
        if leaves:
            green = clamp((g-b-14)/30)*clamp((g-r+14)/14)
            if green:
                v = luma(r, g, b)
                tone = mix(tone, (min(255, v*2//3), min(255, v*6//5), min(255, v*2//3)), green)
        out[i:i+3] = bytes(tone)
    feather(out, w, h, 40, 24, 72)
    return out


def seats(row):
    w, h, raw = row['width'], row['height'], row['raw']
    table, out = ramp(CABIN_TONES), bytearray(raw)
    for i in range(0, len(raw), 4):
        out[i:i+3] = bytes(table[luma(*raw[i:i+3])])
    feather(out, w, h, 28, 0, 36)
    return out


def fuel_cap(row):
    """Toned car side; the yellow frame and the green holder become the ice highlight."""
    w, h, raw = row['width'], row['height'], row['raw']
    table, glow, out = ramp(CABIN_TONES), ramp(OIL_TONES), bytearray(raw)
    for i in range(0, len(raw), 4):
        r, g, b = raw[i:i+3]
        v = luma(r, g, b)
        tone = table[v]
        frame = clamp((min(r, g)-b-30)/110) if r >= g else 0.0
        cap = clamp((g-b-12)/45) if g > r-4 else 0.0
        if frame:
            tone = mix(tone, ICE, frame)
        elif cap:
            tone = mix(tone, glow[min(255, v*5//4)], cap)
        out[i:i+3] = bytes(tone)
    feather(out, w, h, 24, 16, 28)
    return out


def oil(row):
    """Amber oil and its reflection turn ice; the red minimum mark stays red."""
    w, raw = row['width'], row['raw']
    table, out = ramp(OIL_TONES), bytearray(raw)
    for i in range(0, len(raw), 4):
        r, g, b, a = raw[i:i+4]
        if not a or r <= b+12 or (g < b and a > 170):   # opaque reds stay, the faint halo does not
            continue
        if g < r*0.42 and r > 110 and a > 170:            # the minimum mark
            continue
        warm = clamp((r-b-12)/40)
        out[i:i+3] = bytes(mix((r, g, b), table[luma(r, g, b)], warm))
        floor = clamp((i//4//w-160)/20)      # the reflection below the container
        out[i+3] = round(a*(1-0.55*warm*floor))
    return out


def outline(row, floor=150):
    w, raw = row['width'], row['raw']
    xs = [k//4 % w for k in range(0, len(raw), 4) if raw[k+3] > floor]
    ys = [k//4//w for k in range(0, len(raw), 4) if raw[k+3] > floor]
    return min(xs), min(ys), max(xs)+1, max(ys)+1


def blue_glyph(out, row, box):
    """Navy outlines become light lines, the light blue body becomes an ice tint."""
    w, raw = row['width'], row['raw']
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        for x in range(x0, x1):
            i = (y*w+x)*4
            r, g, b, a = raw[i:i+4]
            if not a:
                continue
            stroke = clamp((178-luma(r, g, b))/125)
            body = clamp((b-r)/95)*(1-stroke)
            over(out, i, ICE, a*body*0.45)
            over(out, i, WHITE, a*stroke)


def green_glyph(out, row):
    """White outlines become green lines, the green body a green tint; black drops away."""
    raw = row['raw']
    for i in range(0, len(raw), 4):
        r, g, b, a = raw[i:i+4]
        if not a:
            continue
        line = clamp((r-19)/230)                       # white share
        body = clamp(g/195)*(1-line)
        over(out, i, ECO, a*body*0.45)
        over(out, i, ECO, a*line)


def card(row):
    w, h = row['width'], row['height']
    x0, y0, x1, y1 = outline(row)
    out = blank(w, h)
    panel(out, w, (x0, y0, x1, y1, CORNER), WHITE, 24, 12, border=70)
    blue_glyph(out, row, (x0+9, y0+9, x1-9, y1-9))
    return out


def plain(row):
    out = blank(row['width'], row['height'])
    blue_glyph(out, row, (0, 0, row['width'], row['height']))
    return out


def eco(row):
    out = blank(row['width'], row['height'])
    green_glyph(out, row)
    return out


def keys(row, chosen):
    """Three garage opener keys; the highlighted one is filled ice with a bright edge."""
    w, h = row['width'], row['height']
    out = blank(w, h)
    panel(out, w, (49, 21, 891, 216, 18), WHITE, 16, 8, border=60)
    for n, x in enumerate((128, 359, 590)):
        box = (x, 56, x+223, 182, 14)
        if n == chosen:
            panel(out, w, box, ICE, 150, 95, border=255, width=3)
        else:
            panel(out, w, box, WHITE, 42, 22, border=110)
        light = (WHITE, 255) if n == chosen else (WHITE, 80)
        panel(out, w, (x+81, 158, x+142, 164, 3), light[0], light[1])
    return out


def icons(old):
    """old: id -> record. Returns id -> new pixels."""
    out = {i: photo(old[i], i == LEAVES) for i in PHOTOS}
    out.update({i: card(old[i]) for i in CARDS})
    out.update({i: plain(old[i]) for i in PLAIN})
    out.update({i: eco(old[i]) for i in ECO_SMALL+ECO_LARGE})
    out.update({i: oil(old[i]) for i in OIL})
    out.update({i: keys(old[i], chosen) for i, chosen in KEYS.items()})
    out[SEATS] = seats(old[SEATS])
    out[FUEL_CAP] = fuel_cap(old[FUEL_CAP])
    return {i: bytes(v) for i, v in out.items()}
