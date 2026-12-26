#!/usr/bin/env python3
"""v5 light finish update for arrows, flags, logos and letters (class B). Editable master.

Finish only: flat fill, even soft edge, rounded flag frame, ice instead of the green route accent.
Geometry, direction, highlighted and grey branches, flag designs, logo shapes and glyphs stay.
Turn indicators stay green. This is its own build group, so it can be dropped on its own.

Left byte identical, see SKIPPED: the warning and status lamps (already flat single colour, their
silhouette and colour carry the meaning), signs, coloured brand art, the QR code and flat lettering.
Run directly to write the sheets.
"""
from math import hypot

from floating_glass import POPUP_EDGE, blank, over, panel
from v5_dials import clamp, mix
from v5_leftovers import HALO, INK, TRACK, DARK, each, lum

ROUTE_GREEN = (36, 238, 5)
ICE = (119, 231, 244)

SKIPPED = {
    'warning or status lamp, already flat one colour with clean edges; any change would alter shape or meaning colour':
        [i for i in range(198, 303) if i != 206],
    'traffic sign': [197, 1242],
    'lane colour strips, already flat and the colour is the meaning': [63, 64, 65],
    'already flat white arrow with its own fade': [1944],
    'coloured brand art or official badge colours': [848, 849, 1419, 1739, 1884, 1885],
    'QR code, byte identical': [1923],
    'brand mark or wordmark already flat, or its outline is needed to read it':
        [96, 97, 98, 110, 111, 112, 1169, 1326, 1377, 1378, 1513, 1529, 1670, 1672, 1737, 1740, 1742, 1989, 1991],
    'lettering already flat, one colour, same font':
        [160, 161, 826, 828, 835, 836, 837, *range(852, 893), 903, 904, *range(2110, 2125)],
}


def edged(row, colour, low, span):
    """The bright shape of the record in one flat colour with a thin even dark edge."""
    w, h, raw = row['width'], row['height'], row['raw']
    cover = [raw[i+3]/255*clamp((lum(raw, i)-low)/span) for i in range(0, len(raw), 4)]
    near = [(dx, dy, clamp(2.2-hypot(dx, dy))) for dx in range(-2, 3) for dy in range(-2, 3)]
    out = blank(w, h)
    for y in range(h):
        for x in range(w):
            edge = max((cover[(y+dy)*w+x+dx]*k for dx, dy, k in near
                        if k and 0 <= x+dx < w and 0 <= y+dy < h), default=0)
            over(out, (y*w+x)*4, HALO, 210*min(1.0, edge))
            over(out, (y*w+x)*4, colour, 255*cover[y*w+x])
    return out


def lane(row):
    """Lane and junction list arrows: black, bars and outline move to graphite and glass; white stays."""
    stops = ((0, DARK), (63, TRACK), (169, (150, 170, 186)), (255, (255, 255, 255)))

    def change(r, g, b, a):
        v = lum(bytes((r, g, b)), 0)
        for (x0, c0), (x1, c1) in zip(stops, stops[1:]):
            if v <= x1:
                return (*mix(c0, c1, (v-x0)/(x1-x0)), a)
        return r, g, b, a
    return each(row['raw'], change)


def route(row):
    """Green highlighted branch to ice; grey branches and the shape are untouched."""
    def change(r, g, b, a):
        t = clamp((g-max(r, b))/(ROUTE_GREEN[1]-ROUTE_GREEN[0]))
        return (*(round(clamp((c+t*(i-v))/255)*255) for c, i, v in zip((r, g, b), ICE, ROUTE_GREEN)), a)
    return each(row['raw'], change)


def flag_frame(row):
    """Same flag, rounded corners and a fine glass frame instead of the square grey one."""
    w, h, raw = row['width'], row['height'], row['raw']
    at = [k//4 for k in range(0, len(raw), 4) if raw[k+3] > 128]
    box = (min(p % w for p in at), min(p//w for p in at), max(p % w for p in at)+1, max(p//w for p in at)+1, 3.5)
    mask = blank(w, h)
    panel(mask, w, box, INK, 255)
    out = bytearray(raw)
    for i in range(0, len(out), 4):
        out[i+3] = round(out[i+3]*mask[i+3]/255)
    panel(out, w, box, INK, 0, border=235, border_rgb=POPUP_EDGE, width=1.2)
    return out


def flat_gloss(row):
    """Monochrome brand mark: the white to grey gloss becomes flat white, edges keep their ratio.

    Works per connected bright part, so a grey word beside a white mark stays grey. The gloss runs
    top to bottom; the tone of a row is read two rows higher, which keeps the soft lower edge.
    """
    w, h, raw = row['width'], row['height'], row['raw']
    value = [max(raw[p*4:p*4+3]) if raw[p*4+3] > 200 else 0 for p in range(w*h)]
    left = {p for p in range(w*h) if value[p] >= 105
            and max(raw[p*4:p*4+3])-min(raw[p*4:p*4+3]) < 12}
    out = bytearray(raw)
    while left:
        part, todo = [], [left.pop()]
        while todo:
            p = todo.pop()
            part.append(p)
            for q in (p-1, p+1, p-w, p+w):
                if q in left:
                    left.remove(q)
                    todo.append(q)
        if max(value[p] for p in part) < 200:
            continue
        tone = {}
        for p in part:
            tone[p//w] = max(tone.get(p//w, 0), value[p])
        for p in part:
            top = tone.get(p//w-2) or tone[min(tone)]
            out[p*4:p*4+3] = bytes((min(255, round(value[p]*255/top)),))*3
    return out


def groups(old):
    """old: id -> record. Returns class B group name -> {id: new pixels}."""
    out = {
        'turn_indicators': {**{i: edged(old[i], (62, 214, 40), 10, 140) for i in (129, 732)},
                            **{i: edged(old[i], (114, 118, 124), 10, 95) for i in (130, 733)}},
        'direction_arrows': {i: edged(old[i], INK, 40, 140) for i in range(432, 440)},
        'lane_arrows': {i: lane(old[i]) for i in (23, 76, 77, 78, 79, *range(924, 944))},
        'route_arrows': {i: route(old[i]) for i in (*range(1208, 1242), 1243)},
        'flags': {i: flag_frame(old[i]) for i in range(548, 589)},
        'logos': {i: flat_gloss(old[i]) for i in (629, 983, 1171, 1174, 1176, 1671, 1741, 1990)},
        'letters': {i: edged(old[i], INK, 20, 190) for i in (589, *range(1468, 1490))},
    }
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
        sheet(f'B{n:02d}_{name}.png', old, art, light=name in ('letters', 'direction_arrows'))


if __name__ == '__main__':
    main()
