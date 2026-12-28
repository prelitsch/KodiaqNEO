#!/usr/bin/env python3
"""v6 candidate: page arrows as fine chevrons and a modern Green Score leaf. Editable master.

PREVIEW ONLY: not registered in any build. The owner picks a leaf option first.
  option 'a' (line): fine outline, soft fill, one flowing midrib with tapered side veins.
  option 'b' (split): flat two tone leaf, the halves separated by a flowing midrib cut.
Size, centre and level colour of every leaf record are taken from the source record.
Run directly to write the sheets to neoui_previews/v6/eco_arrows/.
"""
from math import cos, pi, sin
from pathlib import Path

from fine_line_icons import Canvas, line
from mcf_inventory import parse, write_png
from phone_icons import ICE
from settings_icons import INK

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT/'neoui_build/v5/NeoUI_v5_skin3.mcf'
OUT = PROJECT/'neoui_previews/v6/eco_arrows'

BIG_LEAVES = range(2096, 2106)
SMALL_LEAF = 1555
BACKGROUND = 2106       # Green Score backdrop: gauge arc, pointer dot and the full-level leaf silhouette
ARROWS = {1647: (-1, ICE), 1648: (-1, INK), 1649: (-1, INK),     # previous: focus, plain, plain small
          1650: (1, ICE), 1651: (1, INK), 1652: (1, INK)}        # next
BLACK = (0, 0, 0)


# ---------------------------------------------------------------- arrows

def bounds(row, threshold=110):
    w, raw = row['width'], row['raw']
    at = [k//4 for k in range(0, len(raw), 4) if raw[k+3] > threshold]
    xs, ys = [p % w for p in at], [p//w for p in at]
    return min(xs), min(ys), max(xs)+1, max(ys)+1


def chevron(row, way, colour):
    """Chevron with the proportions of 1518-1521, centred on the old triangle and sized from it,
    so the smaller third state stays smaller."""
    w, h = row['width'], row['height']
    x0, y0, x1, y1 = bounds(row)
    cx, cy = (x0+x1)/2, (y0+y1)/2
    half_h = (y1-y0)*0.40
    half_w = half_h/2
    stroke = w/36
    shape = [line((cx-way*half_w, cy-half_h), (cx+way*half_w, cy), (cx-way*half_w, cy+half_h))]
    canvas = Canvas(w, h, BLACK)
    canvas.paint(canvas.coverage(shape, stroke+1.5, 0.45), BLACK)
    canvas.paint(canvas.coverage(shape, stroke), colour)
    return canvas.bytes(BLACK)


# ---------------------------------------------------------------- leaf geometry

def bezier(p0, p1, p2, p3, steps=48):
    out = []
    for i in range(steps+1):
        t = i/steps
        u = 1-t
        out.append(tuple(u*u*u*p0[c]+3*u*u*t*p1[c]+3*u*t*t*p2[c]+t*t*t*p3[c] for c in (0, 1)))
    return out


# Leaf frame: u to the right, v up from the blade base (0) to the tip (1).
BASE, TIP = (0.0, 0.0), (0.07, 1.0)
LEFT = bezier(BASE, (-0.46, 0.07), (-0.52, 0.66), TIP)
RIGHT = bezier(BASE, (0.54, 0.13), (0.40, 0.70), TIP)
MIDRIB = bezier(BASE, (0.09, 0.30), (-0.08, 0.58), TIP)
STEM = bezier((-0.055, -0.17), (-0.035, -0.09), (-0.010, -0.035), (0.004, 0.02), 16)
TILT = 27*pi/180


def tilted(point):
    u, v = point
    return u*cos(TILT)+v*sin(TILT), -u*sin(TILT)+v*cos(TILT)


def fitter(box):
    """Map the tilted leaf (stem included) into the pixel box of the source picture, same centre."""
    points = [tilted(p) for p in LEFT+RIGHT+STEM]
    us, vs = [p[0] for p in points], [p[1] for p in points]
    x0, y0, x1, y1 = box
    scale = min((x1-x0)/(max(us)-min(us)), (y1-y0)/(max(vs)-min(vs)))
    ox = (x0+x1)/2-scale*(max(us)+min(us))/2
    oy = (y0+y1)/2+scale*(max(vs)+min(vs))/2

    def move(point):
        u, v = tilted(point)
        return ox+u*scale, oy-v*scale
    return move, scale


def along(path, t):
    i = min(len(path)-2, int(t*(len(path)-1)))
    f = t*(len(path)-1)-i
    return tuple(path[i][c]+(path[i+1][c]-path[i][c])*f for c in (0, 1))


def tapered(path, start, end):
    """Polygon around a path (pixel coordinates) whose half width runs from start to end."""
    near, far = [], []
    n = len(path)
    for i, (x, y) in enumerate(path):
        ax, ay = path[max(0, i-1)]
        bx, by = path[min(n-1, i+1)]
        length = ((bx-ax)**2+(by-ay)**2)**0.5 or 1.0
        nx, ny = -(by-ay)/length, (bx-ax)/length
        half = start+(end-start)*i/(n-1)
        near.append((x+nx*half, y+ny*half))
        far.append((x-nx*half, y-ny*half))
    return near+far[::-1]


def polygon(width, height, points, samples=6):
    """Anti-aliased even-odd fill: exact across, supersampled down. Returns {pixel: coverage}."""
    out = {}
    edges = list(zip(points, points[1:]+points[:1]))
    top = max(0, int(min(p[1] for p in points)))
    bottom = min(height, int(max(p[1] for p in points))+2)
    for y in range(top, bottom):
        for s in range(samples):
            yy = y+(s+0.5)/samples
            xs = sorted(ax+(yy-ay)*(bx-ax)/(by-ay) for (ax, ay), (bx, by) in edges if (ay <= yy) != (by <= yy))
            for left, right in zip(xs[::2], xs[1::2]):
                for x in range(max(0, int(left)), min(width, int(right)+1)):
                    part = min(right, x+1)-max(left, x)
                    if part > 0:
                        out[y*width+x] = out.get(y*width+x, 0)+part/samples
    return {i: min(1.0, a) for i, a in out.items()}


def level_colour(row):
    """Level colour: rgb of the most opaque pixels of the source picture."""
    raw = row['raw']
    pixels = [tuple(raw[i:i+4]) for i in range(0, len(raw), 4) if raw[i+3] > 110]
    bright = sorted(pixels, key=lambda p: (p[3], sum(p[:3])))[-max(1, len(pixels)//25):]
    return tuple(sum(p[c] for p in bright)//len(bright) for c in range(3))


def lighter(colour, amount):
    return tuple(round(c+(255-c)*amount) for c in colour)


def darker(colour, amount):
    return tuple(round(c*(1-amount)) for c in colour)


def shade(canvas, coverage, low, high, a_low, a_high, move):
    """Gradient fill from the blade base (low colour) to the tip (high colour)."""
    w = canvas.w
    (bx, by), (tx, ty) = move(BASE), move(TIP)
    dx, dy = tx-bx, ty-by
    length = dx*dx+dy*dy
    steps = 32
    bands = [{} for _ in range(steps)]
    for i, a in coverage.items():
        t = min(1.0, max(0.0, ((i % w+0.5-bx)*dx+(i//w+0.5-by)*dy)/length))
        k = min(steps-1, int(t*steps))
        bands[k][i] = a*(a_low+(a_high-a_low)*t)
    for k, band in enumerate(bands):
        t = (k+0.5)/steps
        canvas.paint(band, tuple(round(low[c]+(high[c]-low[c])*t) for c in range(3)))


# ---------------------------------------------------------------- the two options

def leaf_line(row, small):
    w, h = row['width'], row['height']
    colour = level_colour(row)
    half = 3.0 if small else 2.9
    x0, y0, x1, y1 = bounds(row)
    move, scale = fitter((x0+half, y0+half, x1-half, y1-half))
    canvas = Canvas(w, h, BLACK)
    outline = [move(p) for p in LEFT+RIGHT[::-1]]
    blade = polygon(w, h, outline)
    if not small:
        shade(canvas, blade, colour, colour, 0.34, 0.04, move)
    canvas.paint(canvas.coverage([line(*outline)], half+1.4, 0.35), BLACK)
    canvas.paint(canvas.coverage([line(*outline)], half), colour)
    stem = [move(p) for p in STEM]
    midrib = [move(p) for p in MIDRIB[:int(len(MIDRIB)*0.82)]]
    canvas.paint(canvas.coverage([line(*stem)], half), colour)
    canvas.paint(polygon(w, h, tapered(stem[-1:]+midrib[1:], half*(0.9 if small else 1.0), half*0.25)), colour)
    if not small:
        # side veins leave the midrib and bend towards the tip, stopping short of the edge
        for side, edge in ((-1, LEFT), (1, RIGHT)):
            for t, reach in ((0.24, 0.70), (0.45, 0.66)) if side < 0 else ((0.31, 0.70), (0.53, 0.64)):
                start = along(MIDRIB, t)
                goal = along(edge, t+0.25)
                end = tuple(start[c]+(goal[c]-start[c])*reach for c in (0, 1))
                c1 = (start[0]+(end[0]-start[0])*0.45, start[1]+(end[1]-start[1])*0.20)
                c2 = (start[0]+(end[0]-start[0])*0.80, start[1]+(end[1]-start[1])*0.62)
                vein = [move(p) for p in bezier(start, c1, c2, end, 24)]
                canvas.paint(polygon(w, h, tapered(vein, half*0.62, half*0.12)), colour)
    return canvas.bytes(BLACK)


def leaf_split(row, small):
    w, h = row['width'], row['height']
    colour = level_colour(row)
    x0, y0, x1, y1 = bounds(row)
    move, scale = fitter((x0+0.5, y0+0.5, x1-0.5, y1-0.5))
    canvas = Canvas(w, h, BLACK)
    midrib = [move(p) for p in MIDRIB]
    halves = [polygon(w, h, [move(p) for p in edge]+midrib[::-1]) for edge in (LEFT, RIGHT)]
    # the cut: wide at the base, closing to nothing near the tip
    gap = polygon(w, h, tapered([move(along(MIDRIB, i/40*0.93)) for i in range(41)],
                                scale*(0.030 if small else 0.020), 0.0))
    whole = polygon(w, h, [move(p) for p in LEFT+RIGHT[::-1]])
    left, right = halves
    for i in whole:
        # one silhouette for both halves, so no hairline shows where they meet near the tip
        a = whole[i]*(1-gap.get(i, 0))
        share = right.get(i, 0)/((left.get(i, 0)+right.get(i, 0)) or 1)
        whole[i] = a
        left[i], right[i] = a, share
    shade(canvas, {i: a for i, a in left.items() if i in whole}, darker(colour, 0.46), darker(colour, 0.22),
          1.0, 1.0, move)
    shade(canvas, {i: whole[i]*right[i] if i in whole else 0 for i in right if whole.get(i, 0)*right[i] > 0},
          colour, lighter(colour, 0.30), 1.0, 1.0, move)
    canvas.paint(canvas.coverage([line(*[move(p) for p in STEM+[along(MIDRIB, 0.04), along(MIDRIB, 0.085)]])], 3.0 if small else 3.2), colour)
    return canvas.bytes(BLACK)


LEAF_OPTIONS = {'a': leaf_line, 'b': leaf_split}


# ---------------------------------------------------------------- Green Score backdrop

def connected(row):
    """Connected groups of the not fully transparent pixels."""
    w, h, raw = row['width'], row['height'], row['raw']
    seen, groups = set(), []
    for start in range(w*h):
        if raw[start*4+3] and start not in seen:
            seen.add(start)
            stack, group = [start], []
            while stack:
                p = stack.pop()
                group.append(p)
                for y in range(max(0, p//w-1), min(h, p//w+2)):
                    for x in range(max(0, p % w-1), min(w, p % w+2)):
                        q = y*w+x
                        if raw[q*4+3] and q not in seen:
                            seen.add(q)
                            stack.append(q)
            groups.append(group)
    return groups


def backdrop(row, full_leaf):
    """The old upright leaf silhouette redrawn in the shape of option b, placed like the full-level leaf,
    with the fill and edge colours of the original. Gauge arc and pointer dot keep their exact bytes."""
    w, h, raw = row['width'], row['height'], row['raw']
    groups = connected(row)
    outline = max(groups, key=lambda g: max(p % w for p in g)-min(p % w for p in g))
    pixels = sorted((tuple(raw[p*4:p*4+4]) for p in outline if raw[p*4+3] > 8), key=lambda c: c[3])
    fill = pixels[len(pixels)//2]
    edge = max(pixels, key=lambda c: sum(c[:3])*c[3])
    x0, y0, x1, y1 = bounds(full_leaf)
    move, _ = fitter((x0+0.5, y0+0.5, x1-0.5, y1-0.5))
    blade = [move(p) for p in LEFT+RIGHT[::-1]]
    canvas = Canvas(w, h, BLACK)
    canvas.paint({i: a*fill[3]/255 for i, a in polygon(w, h, blade).items()}, fill[:3])
    for shape in (blade+blade[:1], [move(p) for p in STEM]):
        canvas.paint(canvas.coverage([line(*shape)], 1.0, edge[3]/255), edge[:3])
    out = bytearray(canvas.bytes(BLACK))
    for group in groups:
        if group is not outline:
            for p in group:
                out[p*4:p*4+4] = raw[p*4:p*4+4]
    return bytes(out)


def icons(old, option='a'):
    """Records of one leaf option plus the six page arrows: {id: RGBA bytes}."""
    draw = LEAF_OPTIONS[option]
    out = {i: chevron(old[i], way, colour) for i, (way, colour) in ARROWS.items()}
    out.update({i: draw(old[i], False) for i in BIG_LEAVES})
    out[SMALL_LEAF] = draw(old[SMALL_LEAF], True)
    if option == 'b':
        out[BACKGROUND] = backdrop(old[BACKGROUND], old[BIG_LEAVES[0]])
    return out


# ---------------------------------------------------------------- preview sheets

DIGITS = ('111101101101111', '010110010010111', '111001111100111', '111001111001111', '101101111001001',
          '111100111001111', '111100111101111', '111001001001001', '111101111101111', '111101111001111')


class Page:
    def __init__(self, width, height, ground):
        self.w, self.h = width, height
        self.px = bytearray(bytes(ground+(255,))*(width*height))

    def put(self, x, y, rgb, a):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y*self.w+x)*4
            for c in range(3):
                self.px[i+c] = (rgb[c]*a+self.px[i+c]*(255-a)+127)//255

    def rect(self, x, y, w, h, rgb):
        for py in range(y, y+h):
            for px in range(x, x+w):
                self.put(px, py, rgb, 255)

    def image(self, raw, width, height, x, y, zoom=1, shrink=1):
        for py in range(height*zoom//shrink):
            for px in range(width*zoom//shrink):
                sx, sy = px*shrink//zoom, py*shrink//zoom
                block = [(sy+j)*width+sx+i for j in range(shrink) for i in range(shrink)
                         if sx+i < width and sy+j < height]
                a = sum(raw[p*4+3] for p in block)
                if a:
                    rgb = tuple(sum(raw[p*4+c]*raw[p*4+3] for p in block)//a for c in range(3))
                    self.put(x+px, y+py, rgb, a//len(block))

    def number(self, value, x, y):
        for n, ch in enumerate(str(value)):
            for j, bit in enumerate(DIGITS[int(ch)]):
                if bit == '1':
                    self.rect(x+n*12+(j % 3)*3, y+(j//3)*3, 3, 3, (250, 196, 64))

    def save(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        write_png(OUT/name, self.w, self.h, bytes(self.px), 'RGBA')
        print(OUT/name)


DARK, SKY, PANEL = (14, 20, 29), (22, 84, 120), (46, 52, 60)


def arrow_sheet(old, new):
    """Columns are records; rows: before, after (dark), after on the screen blue. Shown 2x."""
    ids = sorted(ARROWS)
    page = Page(len(ids)*256+16, 3*248+40, PANEL)
    for n, i in enumerate(ids):
        x = 16+n*256
        page.number(i, x, 10)
        for r, (raw, ground) in enumerate(((old[i]['raw'], DARK), (new[i], DARK), (new[i], SKY))):
            page.rect(x, 36+r*248, 240, 240, ground)
            page.image(raw, 120, 120, x, 36+r*248, zoom=2)
    page.save('arrows_before_after.png')


def leaf_sheet(old, options):
    """Columns are levels 10 to 1, rows: before, option a, option b; then the small leaf at 1x and 4x."""
    cw, ch = 164, 204
    page = Page(10*cw+16, 3*(ch+8)+30+416, PANEL)
    rows = [{i: old[i]['raw'] for i in old}]+[options[k] for k in 'ab']
    for n, i in enumerate(BIG_LEAVES):
        page.number(i, 16+n*cw, 8)
    for r, source in enumerate(rows):
        for n, i in enumerate(BIG_LEAVES):
            x, y = 16+n*cw, 30+r*(ch+8)
            page.rect(x, y, cw-8, ch, DARK)
            page.image(source[i], 311, 391, x, y+4, shrink=2)
    y = 30+3*(ch+8)+8
    for r, source in enumerate(rows):
        x = 16+r*540
        page.rect(x, y, 524, 400, DARK)
        page.image(source[SMALL_LEAF], 100, 100, x, y, zoom=4)
        page.image(source[SMALL_LEAF], 100, 100, x+412, y+150)
    page.save('leaf_before_a_b.png')


def screen_sheet(old, options):
    """Real size on a flat stand-in for the screen blue. Panels: installed v5, option a, option b."""
    pw, ph = 760, 520
    page = Page(pw*3+32, ph+16, PANEL)
    for n, source in enumerate(({i: old[i]['raw'] for i in old}, options['a'], options['b'])):
        x = 8+n*(pw+8)
        for y in range(ph):
            t = y/ph
            page.rect(x, 8+y, pw, 1, tuple(round(a+(b-a)*t) for a, b in zip((26, 104, 146), (9, 30, 48))))
        for level, dx in ((2096, 0), (2100, 250), (2105, 470)):
            page.image(source[level], 311, 391, x+dx-60 if level == 2096 else x+dx-40, 8)
        page.image(source[1648], 120, 120, x+40, 400)
        page.image(source[1647], 120, 120, x+200, 400)
        page.image(source[SMALL_LEAF], 100, 100, x+360, 410)
        page.image(source[1650], 120, 120, x+480, 400)
        page.image(source[1651], 120, 120, x+620, 400)
    page.save('screen_scale.png')


def main():
    _, rows = parse(SOURCE)
    old = {r['id']: r for r in rows}
    options = {k: icons(old, k) for k in LEAF_OPTIONS}
    for art in options.values():
        for i, raw in art.items():
            if len(raw) != old[i]['width']*old[i]['height']*4:
                raise ValueError(f'canvas size changed: {i}')
    arrow_sheet(old, options['a'])
    leaf_sheet(old, options)
    screen_sheet(old, options)


if __name__ == '__main__':
    main()
