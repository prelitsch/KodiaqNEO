#!/usr/bin/env python3
"""v5 leftovers: the class A graphics of neoui_reports/REMAINING_REVIEW.json. Editable master.

Graphite and ice, rounded glass, fine line, ice in place of green. Every picture keeps its size,
place and state differences; compass directions, fuel letters and dial ticks come from the records.
2325 (MENU tile, normal) has no green edge and is left as it is. Run directly to write the sheets.
"""
from math import hypot

from fine_line_icons import arc, line, rect
from floating_glass import ICE, POPUP_EDGE, POPUP_FILL, WHITE, blank, over, panel, strokes
from v5_dials import circle, clamp, mix
from v5_silver import fill, part, render

INK = (239, 246, 250)
DARK = (5, 8, 12)
HALO = (8, 14, 24)
TRACK = (46, 62, 80)
GREY = (150, 166, 180)
AMBER_CONTACT = (245, 205, 20)


def lum(raw, i):
    return (raw[i]*54+raw[i+1]*183+raw[i+2]*19) >> 8


def each(raw, change):
    """change(r, g, b, a) -> (r, g, b, a) on every pixel that is not fully transparent."""
    out, seen = bytearray(raw), {}
    for i in range(0, len(raw), 4):
        key = raw[i:i+4]
        if key[3]:
            if key not in seen:
                seen[key] = bytes(change(*key))
            out[i:i+4] = seen[key]
    return out


def ice(k):
    return tuple(round(c*k) for c in ICE)


# MENU tile frames: only the green pixels change, so edge place and width stay.

def menu_frame(row):
    def change(r, g, b, a):
        if not (g > r*1.15 and g > b*1.15):
            return r, g, b, a
        if g-max(r, b) >= 80:
            return (*ICE, a)
        return (*ice(g/255*.9), a)
    return each(row['raw'], change)


# Compass rings: same strokes and arrowhead, flat ice-white ring, ice arrowhead, even dark edge.

def morph(mask, w, h, reach, pick):
    out = mask
    for dx, dy in ((1, 0), (0, 1)):
        src = out
        out = [pick(src[(y+dy*k)*w+x+dx*k] if 0 <= x+dx*k < w and 0 <= y+dy*k < h else 0
                    for k in range(-reach, reach+1)) for y in range(h) for x in range(w)]
    return out


def compass(row):
    w, h, raw = row['width'], row['height'], row['raw']
    cover = [raw[i+3]/255*clamp((lum(raw, i)-30)/150) for i in range(0, len(raw), 4)]
    solid = [1 if c > .55 else 0 for c in cover]
    head = morph(morph(morph(solid, w, h, 2, min), w, h, 2, max), w, h, 1, max)
    out = blank(w, h)
    near = [(dx, dy, clamp(2.3-hypot(dx, dy))) for dx in range(-2, 3) for dy in range(-2, 3)]
    for y in range(h):
        for x in range(w):
            edge = max((cover[(y+dy)*w+x+dx]*k for dx, dy, k in near
                        if k and 0 <= x+dx < w and 0 <= y+dy < h), default=0)
            over(out, (y*w+x)*4, HALO, 240*min(1.0, edge*1.3))
            over(out, (y*w+x)*4, ICE if head[y*w+x] else INK, 255*min(1.0, cover[y*w+x]*1.15))
    return out


# Cursors: ice and white lines inside a dark casing, visible on light and dark maps.

def crosshair(row):
    w, h = row['width'], row['height']

    def change(r, g, b, a):
        if g > r+30 and g > b+30:
            return (*ice(max(.6, g/255)), max(a, 235))
        if max(r, g, b) >= 90:
            return (*INK, min(255, max(a, 170)))
        return r, g, b, a
    out = each(row['raw'], change)
    bright = [i//4 for i in range(0, len(out), 4) if out[i+3] >= 160 and out[i+1] >= 140]
    core = set(bright)
    halo = set()
    for p in bright:
        x, y = p % w, p//w
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if 0 <= x+dx < w and 0 <= y+dy < h and (y+dy)*w+x+dx not in core:
                    halo.add((y+dy)*w+x+dx)
    for p in halo:
        i = p*4
        top = bytes(out[i:i+4])
        out[i:i+4] = bytes((*HALO, 170))
        over(out, i, top[:3], top[3])
    return out


# Button plates. Box: outer edge of the frame; ring: the dark ring is part of it; open: side that
# runs off the picture; level: brightness of the original frame, which carries the state.

PLATES = {
    179: dict(box=(8, 8, 42, 42), alpha=191, level=132, r=6),
    180: dict(box=(8, 8, 42, 42), alpha=217, level=169, r=6),
    850: dict(box=(11, 11, 45, 45), alpha=191, level=198, r=6),
    897: dict(box=(3, 12, 45, 56), alpha=255, level=70, r=6, fill=(36, 48, 63), ring=True),
    898: dict(box=(3, 12, 45, 56), alpha=0, level=101, r=6, ring=True),
    905: dict(box=(0, 6, 45, 67), alpha=0, level=101, r=6, ring=True),
    906: dict(box=(3, 6, 45, 67), alpha=0, level=101, r=6, ring=True),
    907: dict(box=(3, 6, 48, 67), alpha=232, level=210, r=6, fill=(176, 190, 202), ring=True, open='right'),
    919: dict(box=(4, 8, 36, 93), alpha=0, level=150, r=6, open='bottom'),
    1062: dict(box=(11, 13, 51, 53), alpha=255, level=132, r=7, ring=True),
    1063: dict(box=(11, 13, 51, 53), alpha=255, level=66, r=7, ring=True),
    1104: dict(box=(11, 11, 55, 55), alpha=0, level=132, r=7),
    1106: dict(box=(11, 11, 55, 55), alpha=0, level=66, r=7),
    1107: dict(box=(10, 10, 56, 56), alpha=255, level=132, r=7, ring=True),
    1108: dict(box=(10, 10, 56, 56), alpha=255, level=66, r=7, ring=True),
    1138: dict(box=(4, 11, 46, 83), alpha=254, level=118, r=6),
    1387: dict(box=(0, 1, 90, 69), alpha=255, level=132, r=6, ring=True),
    1393: dict(box=(11, 11, 71, 71), alpha=217, level=66, r=8),
    1571: dict(box=(4, 4, 115, 94), alpha=255, level=255, r=8, fill=(212, 222, 231)),
    1888: dict(box=(36, 36, 160, 160), alpha=255, level=198, r=6, ring=True),
    1920: dict(box=(1, 1, 690, 68), alpha=128, level=132, r=8, fill=(58, 76, 94), open='right'),
    1942: dict(box=(20, 20, 250, 192), alpha=255, level=235, r=8, fill=(214, 224, 232), low=(138, 150, 163)),
}


def plate(row, box, alpha, level, r, fill=DARK, low=None, ring=False, open=None):
    w, h, raw = row['width'], row['height'], row['raw']
    x0, y0, x1, y1 = box
    if open == 'right':
        x1 += r+4
    if open == 'bottom':
        y1 += r+4
    out = bytearray(raw)
    # Outer soft shadow, sampled beside the frame; thin bevel highlights outside it are dropped.
    side = (((y0+y1)//2 % h)*w+x0-1)*4 if x0 > 0 else None
    shadow = raw[side+3] if side is not None and max(raw[side:side+3]) < 20 else 0
    for i in range(0, len(out), 4):
        if out[i] == out[i+1] == out[i+2] == 255 and 0 < out[i+3] <= 110:
            out[i:i+4] = bytes(4)
    mask = blank(w, h)
    panel(mask, w, (x0, y0, x1, y1, r), WHITE, 255)
    for y in range(max(0, y0), min(h, y1)):
        for x in range(max(0, x0), min(w, x1)):
            i = (y*w+x)*4
            out[i:i+4] = bytes((0, 0, 0, round(shadow*(255-mask[i+3])/255)))
    edge = min(255, round(level*1.05))
    inner = (x0, y0, x1, y1, r)
    if ring:
        panel(out, w, inner, DARK, 0, border=max(alpha, 210), border_rgb=DARK, width=1.6)
        inner = (x0+1, y0+1, x1-1, y1-1, r-1)
    glass = blank(w, h)
    if low:
        panel(glass, w, inner, fill, 255)
        for y in range(h):
            colour = bytes(mix(fill, low, clamp((y-y0)/(y1-y0))))
            for i in range(y*w*4, (y+1)*w*4, 4):
                if glass[i+3]:
                    glass[i:i+3] = colour
        panel(glass, w, inner, WHITE, 0, border=edge, border_rgb=WHITE, width=1.3)
    else:
        panel(glass, w, inner, fill, alpha, border=edge, border_rgb=POPUP_EDGE if level < 190 else WHITE,
              width=1.4)
    for i in range(0, len(glass), 4):
        if glass[i+3]:
            over(out, i, glass[i:i+3], glass[i+3])
    return out


def outline_plate(row):
    """1943: fine frame with its inner divider."""
    w, h = row['width'], row['height']
    out = bytearray(row['raw'])
    for y in range(32, 183):
        out[(y*w+32)*4:(y*w+238)*4] = bytes(206*4)
    panel(out, w, (32, 32, 238, 183, 8), WHITE, 0, border=140, border_rgb=POPUP_EDGE, width=1.3)
    for x in range(39, 231):
        over(out, (143*w+x)*4, POPUP_EDGE, 130)
    return out


def bubble(row):
    return each(row['raw'], lambda r, g, b, a: (*POPUP_FILL, min(255, a+25)) if r < 128 else (*POPUP_EDGE, min(255, a+60)))


def tab_plate(row, edged):
    """1150 / 1151: the glossy two tone tile becomes one smooth fade; 1150 keeps its left line."""
    w, h = row['width'], row['height']
    out = bytearray()
    for y in range(h):
        out += bytes((*mix((50, 64, 80), DARK, clamp(y/44)), 255))*w
    if edged:
        for y in range(h):
            over(out, y*w*4, INK, 230)
    return out


def ruler(row):
    def change(r, g, b, a):
        if a >= 170 and max(r, g, b) < 10:
            return (*ICE, a)
        if max(r, g, b) <= 10:
            return (*POPUP_FILL, a)
        if a == 255 or r != g:
            return (*(POPUP_EDGE if lum(bytes((r, g, b)), 0) > 80 else TRACK), a)
        return (110, 140, 165, min(a, 42))
    return each(row['raw'], change)


def glow(row):
    """White underline glow: ice line with rounded ends and a quieter glow."""
    w, raw = row['width'], row['raw']
    lit = [i//4 for i in range(0, len(raw), 4) if raw[i+3] > 200]
    top = lit[0]//w
    left, right = min(p % w for p in lit), max(p % w for p in lit)
    out = bytearray(raw)
    for i in range(0, len(out), 4):
        if out[i+3]:
            x, y = i//4 % w, i//4//w
            k = 1.0 if y == top else .65
            k *= clamp(.25+min(x-left, right-x)/24) if left <= x <= right else .5
            out[i:i+4] = bytes((*ICE, round(out[i+3]*k)))
    return out


# Bars, ticks and knobs.

def tint(row, colour):
    return each(row['raw'], lambda r, g, b, a: (*colour, a))


def pill(row, box, colour):
    out = blank(row['width'], row['height'])
    panel(out, row['width'], (*box, min(3, (box[3]-box[1])/2)), colour, 255)
    return out


def knob(row, cx, cy):
    w = row['width']
    out = blank(w, row['height'])
    circle(out, w, cx, cy, 16.5, HALO, 210)
    circle(out, w, cx, cy, 15, INK, 255)
    circle(out, w, cx, cy, 11.5, POPUP_FILL, 255)
    circle(out, w, cx, cy, 4, ICE, 255)
    return out


# DriveGreen screen: ice instead of green; dim markers stay dim.

def marker(row):
    return each(row['raw'], lambda r, g, b, a: (*ice(max(.2, g/255)), a))


def frame(row):
    out = blank(row['width'], row['height'])
    panel(out, row['width'], (0, 0, 50, 50, 9), ICE, 0, border=255, border_rgb=(14, 86, 112), width=5)
    return out


def halo_disc(row):
    w = row['width']
    out = bytearray(row['raw'])
    for i in range(0, len(out), 4):
        d = hypot(i//4 % w-31, i//4//w-31)
        if d > 20:
            out[i:i+3] = bytes(POPUP_EDGE)
            out[i+3] = round(out[i+3]*.45)
        else:
            out[i:i+4] = bytes(4)
    circle(out, w, 31, 31, 20, POPUP_FILL, 255)
    circle(out, w, 31, 31, 19.5, ICE, 200, 1.6)
    return out


def fade_line(row):
    return each(row['raw'], lambda r, g, b, a: (*mix(DARK, ICE, g/255), a))


def graph_back(row):
    def change(r, g, b, a):
        if r == g == b and r >= 40:
            return (46, 62, 80, a)
        t = clamp((g-20)/16)
        return (*mix((11, 17, 25), (17, 33, 47), t), a)
    return each(row['raw'], change)


def leaf(row):
    w, h, raw = row['width'], row['height'], row['raw']
    body = [1 if raw[i+3] > 200 and max(raw[i:i+3]) < 48 else 0 for i in range(0, len(raw), 4)]
    core = morph(body, w, h, 2, min)

    def change(r, g, b, a):
        if g > r+30 and g > b+30:
            return (*ice(g/255), a)
        if max(r, g, b) < 48:
            return (*POPUP_FILL, a)
        return (round(r*232/255), round(g*244/255), round(b*250/255), a)
    out = each(raw, change)
    for p, inside in enumerate(body):
        if inside and not core[p]:
            out[p*4:p*4+3] = bytes(mix(POPUP_FILL, POPUP_EDGE, .75))
    return out


def white_symbol(row):
    """Already flat tip symbols: cool white of the set, shadow unchanged."""
    return each(row['raw'], lambda r, g, b, a: (round(r*232/255), round(g*244/255), round(b*250/255), a))


# Off road and sport instruments.

def temperature(row):
    return each(row['raw'], lambda r, g, b, a: (*(round(c*min(1.0, g/150)) for c in (178, 198, 212)), a))


def scale_face(row):
    """Ring and ticks keep radius and angle; the shaded chrome ring becomes one glass line."""
    w, h, raw = row['width'], row['height'], row['raw']
    far = max(hypot(i//4 % w-159.5, i//4//w-159.5) for i in range(0, len(raw), 4) if raw[i+3] > 200)
    out = bytearray(raw)
    for i in range(0, len(out), 4):
        if not out[i+3]:
            continue
        if hypot(i//4 % w-159.5, i//4//w-159.5) > far-4:
            out[i:i+3] = bytes((176, 200, 216))
        else:
            out[i:i+3] = bytes(INK if lum(raw, i) > 150 else (84, 108, 130))
    return out


def level_marks(row):
    return each(row['raw'], lambda r, g, b, a: (*(INK if r > 150 else (96, 120, 142)), a))


# Placeholders and pictures.

def no_image(row, cx, cy, r, half):
    cut = r*.7071
    parts = [part([arc(cx, cy, r, r), line((cx-cut, cy+cut), (cx+cut, cy-cut))], GREY)]
    return render(row['width'], row['height'], parts, half)


def picture_icon(row):
    parts = [fill([(8, 11), (46, 11), (46, 41), (8, 41)], ICE, .10),
             part([rect(7, 11, 47, 42, 5), line((10, 39), (20, 28), (26, 34), (34, 23), (44, 35)),
                   arc(18, 20, 3.5, 3.5)], INK)]
    return render(row['width'], row['height'], parts, 1.3)


def viewer_guide(row):
    """Photos to the SD card, then shown on the screen: same places as before."""
    front = [(51, 92), (117, 108), (106, 155), (40, 139)]
    card = [(300, 83), (311, 72), (354, 72), (357, 76), (357, 106), (353, 108), (353, 118), (357, 121),
            (357, 142), (354, 145), (303, 145), (300, 142)]
    parts = [fill(front, ICE, .12), fill(card, ICE, .10),
             part([line((54, 90), (54, 73), (121, 72), (123, 77)), line((70, 93), (128, 76), (139, 119), (114, 126)),
                   line(*front, front[0]),
                   line((47, 135), (62, 128), (72, 130), (88, 118), (97, 116), (101, 139), (107, 132), (111, 141)),
                   arc(66, 121, 15, 4.5)], INK),
             part([line((192, 105), (234, 105), (234, 90), (263, 112), (234, 134), (234, 119), (192, 119))], ICE),
             part([line(*card, card[0])], INK),
             part([rect(316, 76, 320, 87, 1), rect(326, 76, 330, 87, 1), rect(336, 76, 340, 87, 1),
                   rect(346, 76, 350, 87, 1), rect(306, 83, 310, 92, 1)], AMBER_CONTACT),
             part([line((346, 180), *arc(333, 206, 13, 13, 0, 90)[1], (309, 219), (309, 203), (279, 228), (309, 253),
                        (309, 234), *arc(334, 211, 23, 23, 90, 0)[1], (357, 180))], ICE),
             part([rect(116, 175, 265, 283, 7), rect(125, 185, 151, 199, 2), line((154, 190), (154, 203), (130, 203)),
                   line((136, 188), (144, 192), (136, 196), (136, 188))], INK)]
    return render(row['width'], row['height'], parts, 1.6)


def night_map(row):
    """World map and globe: the same drawing in navy and steel blue."""
    def change(r, g, b, a):
        v = lum(bytes((r, g, b)), 0)/255
        return (min(255, round(5+120*v)), min(255, round(8+180*v)), min(255, round(12+215*v)), a)
    return each(row['raw'], change)


def fuel_badge(row):
    """Pump and CNG / LPG letters come from the record; only the plate behind them changes."""
    w, raw = row['width'], row['raw']
    out = blank(w, row['height'])
    panel(out, w, (3, 7, 49, 46, 8), POPUP_FILL, 255, border=235, border_rgb=POPUP_EDGE, width=1.5)
    for y in range(10, 44):
        back = lum(raw, (y*w+6)*4)
        for x in range(6, 46):
            i = (y*w+x)*4
            over(out, i, INK, 255*clamp((lum(raw, i)-back-6)/(212-back)*1.1))
    return out


def groups(old):
    """old: id -> record. Returns class A group name -> {id: new pixels}."""
    out = {'menu_highlight': {i: menu_frame(old[i]) for i in (2323, 2324, 2325)},
           'map_compass_rings': {i: compass(old[i]) for i in range(1420, 1468)},
           'crosshairs': {i: crosshair(old[i]) for i in (2322, 2343, 2344)}}
    plates = {i: plate(old[i], **spec) for i, spec in PLATES.items()}
    plates[1943] = outline_plate(old[1943])
    plates[1146] = bubble(old[1146])
    plates[1150] = tab_plate(old[1150], True)
    plates[1151] = tab_plate(old[1151], False)
    plates[1525] = ruler(old[1525])
    out['button_plates'] = plates
    out['selection_glows'] = {i: glow(old[i]) for i in (1941, 1956, 2184)}
    bars = {i: tint(old[i], ICE) for i in (29, 45)}
    bars.update({i: tint(old[i], (78, 98, 116)) for i in (30, 47)})
    bars.update({i: tint(old[i], TRACK) for i in (46, 61, 1583)})
    bars[1584] = tint(old[1584], (184, 210, 226))
    bars[70] = pill(old[70], (5, 5, 35, 20), ICE)
    bars[74] = pill(old[74], (5, 5, 35, 12), ICE)
    bars[109] = pill(old[109], (5, 8, 55, 13), (124, 152, 174))
    bars[1545] = knob(old[1545], 46, 53)
    bars[1582] = knob(old[1582], 58, 53)
    out['bars_and_knobs'] = bars
    green = {i: marker(old[i]) for i in (31, 32, 33, 34)}
    green.update({177: frame(old[177]), 974: halo_disc(old[974]), 1524: fade_line(old[1524]),
                  2089: graph_back(old[2089]), 2106: leaf(old[2106])})
    green.update({i: white_symbol(old[i]) for i in (2107, 2108, 2109)})
    out['drivegreen'] = green
    dials = {i: temperature(old[i]) for i in (1314, 1315, 1316, 1317)}
    dials.update({i: scale_face(old[i]) for i in (2016, 2017, 2031, 2035)})
    dials[2049] = level_marks(old[2049])
    out['sport_offroad_dials'] = dials
    out['pictures_placeholders'] = {
        545: no_image(old[545], 26.5, 26, 17.5, 1.7), 546: picture_icon(old[546]),
        1533: no_image(old[1533], 48, 48, 27, 2.0), 1534: no_image(old[1534], 48, 48, 27, 2.0),
        2125: viewer_guide(old[2125]), 2220: night_map(old[2220]), 2327: night_map(old[2327])}
    out['fuel_poi_badges'] = {i: fuel_badge(old[i]) for i in (401, 402, 403)}
    return {name: {i: bytes(v) for i, v in art.items()} for name, art in out.items()}


def icons(old):
    """old: id -> record. Returns id -> new pixels."""
    return {i: raw for art in groups(old).values() for i, raw in art.items()}


def main():
    from leftover_sheet import sheet, source
    old = source()
    for n, (name, art) in enumerate(groups(old).items(), 1):
        for i, raw in art.items():
            if len(raw) != len(old[i]['raw']):
                raise ValueError(f'size differs: {i}')
        light = name in ('map_compass_rings', 'crosshairs')
        crops = {2322: (560, 240, 720, 400), 2343: (520, 430, 680, 590)} if name == 'crosshairs' else None
        sheet(f'A{n:02d}_{name}.png', old, art, light=light, crops=crops)


if __name__ == '__main__':
    main()
