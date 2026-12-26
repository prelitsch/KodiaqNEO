#!/usr/bin/env python3
"""Draw the original "fine line" nav and media icons into the mapped local masters.

Only names listed in changesets/reshape-allowed.json are written. The masters as they
were before the first run are kept in neoui_workspace/refs/masters_before_fine_line/
and every run takes size, position and state colour from those copies.
"""
from collections import Counter
from math import cos, hypot, pi, sin
from pathlib import Path
import json
import shutil
import struct

from mcf_inventory import write_png
from visual_build import read_png

PROJECT = Path(__file__).resolve().parents[1]
BACKUP = PROJECT/'neoui_workspace/refs/masters_before_fine_line'
INK, FOCUS, DIM = (239, 246, 250), (119, 231, 244), (92, 101, 110)
ALERT = (226, 52, 52)
CARD_FILL, CARD_EDGE = (23, 32, 44), (58, 80, 98)


# Shapes are (kind, data). "line": open or closed polyline. "box": filled rectangle.
def line(*points):
    return ('line', list(points))


def closed(*points):
    return ('line', list(points)+[points[0]])


def box(x0, y0, x1, y1):
    return ('box', (x0, y0, x1, y1))


def arc(cx, cy, rx, ry, start=0, end=360):
    steps = max(6, int(abs(end-start)/8))
    return line(*[(cx+rx*cos((start+(end-start)*i/steps)*pi/180), cy+ry*sin((start+(end-start)*i/steps)*pi/180))
                  for i in range(steps+1)])


def rect(x0, y0, x1, y1, r):
    points = []
    for cx, cy, start in [(x1-r, y0+r, -90), (x1-r, y1-r, 0), (x0+r, y1-r, 90), (x0+r, y0+r, 180)]:
        points += arc(cx, cy, r, r, start, start+90)[1]
    return closed(*points)


def flag(x, y, w, h):
    """Checkered destination flag with its pole at x."""
    cw, ch = w/4, h/3
    squares = [box(x+i*cw, y+j*ch, x+(i+1)*cw, y+(j+1)*ch) for i in range(4) for j in range(3) if (i+j) % 2 == 0]
    return [closed((x, y), (x+w, y), (x+w, y+h), (x, y+h)), line((x, y), (x, y+h*2.1))]+squares


def map_sheet(x, y, w, h):
    a, b = w/3, h*0.13
    return [closed((x, y+b), (x+a, y), (x+2*a, y+b), (x+w, y), (x+w, y+h-b), (x+2*a, y+h), (x+a, y+h-b), (x, y+h)),
            line((x+a, y), (x+a, y+h-b)), line((x+2*a, y+b), (x+2*a, y+h))]


def eye(cx, cy, r):
    return [arc(cx, cy+r*0.55, r*1.25, r*1.25, 217, 323), arc(cx, cy-r*0.55, r*1.25, r*1.25, 37, 143),
            arc(cx, cy, r*0.25, r*0.25)]


NOTES = [arc(13, 36, 5.5, 5), arc(33, 32, 5.5, 5), line((18.5, 36), (18.5, 12), (38.5, 8), (38.5, 32)),
         line((18.5, 18), (38.5, 14))]
RUNE = [line((13, 15), (34, 34), (24, 43), (24, 5), (34, 14), (13, 33))]
GLYPHS = {
    'new_destination': flag(10, 7, 29, 18),
    'my_destinations': [arc(14, 15, 7, 7), arc(14, 40, 12, 14, 180, 360), line((2, 40), (26, 40))]+flag(30, 8, 17, 13),
    'poi': [arc(24, 18, 14, 14, 148, 392), line((12.2, 25.5), (24, 44), (35.8, 25.5)), arc(24, 18, 5, 5)],
    'map_view': map_sheet(12, 6, 34, 27)+eye(9, 37, 8),
    'switch_map': map_sheet(10, 18, 34, 25)+[arc(26, 16, 13, 11, 205, 335), line((33, 5), (38, 11.5), (30, 12.5)),
                                             arc(9, 20, 7, 7, 90, 270), line((5, 9), (10, 13), (5, 17))],
    # The small flag marks navigation voice guidance, as on the original icon.
    'announcements': [closed((19, 18), (25, 18), (34, 10), (34, 38), (25, 30), (19, 30)), arc(34, 24, 7, 9, -45, 45),
                      arc(34, 24, 13, 16, -45, 45)]+flag(2, 22, 11, 9),
    'setup': [line((7, 13), (27, 13)), line((35, 13), (41, 13)), line((7, 24), (13, 24)), line((21, 24), (41, 24)),
              line((7, 35), (24, 35)), line((32, 35), (41, 35)), line((31, 9), (31, 17)), line((17, 20), (17, 28)),
              line((28, 31), (28, 39))],
    'tv': [rect(5, 9, 43, 35, 3), line((15, 42), (33, 42)), line((24, 35), (24, 42))],
    'tuner': [rect(5, 17, 43, 41, 3), line((12, 17), (34, 6)), arc(32, 29, 6, 6), line((11, 24), (21, 24)),
              line((11, 30), (21, 30)), line((11, 36), (21, 36))],
    'media': NOTES,
    'playlist': [line((5, 11), (29, 11)), line((5, 22), (25, 22)), line((5, 33), (18, 33)), arc(29, 34, 4.5, 4),
                 line((33.5, 34), (33.5, 13), (42, 17))],
    'vehicle_view': [line((6, 36), (6, 30), (11, 27), (18, 20), (33, 20), (40, 28), (45, 30), (45, 36), (42, 36)),
                     line((19, 36), (31, 36)), arc(14, 36, 4.5, 4.5), arc(37, 36, 4.5, 4.5), line((13, 27), (39, 27))]
                    + eye(10, 13, 8),
    'next': [closed((7, 12), (23, 24), (7, 36)), closed((25, 12), (41, 24), (25, 36))],
    'previous': [closed((23, 12), (7, 24), (23, 36)), closed((41, 12), (25, 24), (41, 36))],
    'play': [closed((14, 9), (39, 24), (14, 39))],
    'pause': [rect(12, 9, 19, 39, 2), rect(29, 9, 36, 39, 2)],
    'note': NOTES,
    'bluetooth': RUNE,
}
LETTERS_BT = [line((0, 0), (0, 20)), line((0, 0), (8, 0), (11, 3), (11, 7), (8, 10), (0, 10)),
              line((8, 10), (12, 13), (12, 17), (9, 20), (0, 20)), line((18, 0), (32, 0)), line((25, 0), (25, 20))]


class Canvas:
    def __init__(self, width, height, blank):
        self.w, self.h = width, height
        self.px = [[blank[0], blank[1], blank[2], 0.0] for _ in range(width*height)]

    def paint(self, coverage, color):
        for index, a in coverage.items():
            p = self.px[index]
            out = a+p[3]*(1-a)
            for c in range(3):
                p[c] = (color[c]*a+p[c]*p[3]*(1-a))/out
            p[3] = out

    def coverage(self, shapes, half, strength=1.0):
        """Anti-aliased union of strokes (width 2*half) and filled boxes grown by half-1."""
        result = {}

        def area(x0, y0, x1, y1, distance, radius):
            for y in range(max(0, int(y0-radius-1)), min(self.h, int(y1+radius+2))):
                for x in range(max(0, int(x0-radius-1)), min(self.w, int(x1+radius+2))):
                    a = min(1.0, max(0.0, radius+0.5-distance(x+0.5, y+0.5)))*strength
                    if a > 0 and a > result.get(y*self.w+x, 0):
                        result[y*self.w+x] = a

        for kind, data in shapes:
            if kind == 'box':
                x0, y0, x1, y1 = data
                area(x0, y0, x1, y1, lambda x, y: hypot(max(x0-x, 0, x-x1), max(y0-y, 0, y-y1)), max(0.0, half-1.2))
                continue
            for (ax, ay), (bx, by) in zip(data, data[1:]):
                dx, dy = bx-ax, by-ay
                length = dx*dx+dy*dy or 1.0

                def distance(x, y):
                    t = min(1.0, max(0.0, ((x-ax)*dx+(y-ay)*dy)/length))
                    return hypot(x-ax-t*dx, y-ay-t*dy)

                area(min(ax, bx), min(ay, by), max(ax, bx), max(ay, by), distance, half)
        return result

    def bytes(self, blank):
        out = bytearray()
        for r, g, b, a in self.px:
            alpha = round(a*255)
            out += bytes((round(r), round(g), round(b), alpha) if alpha else (*blank, 0))
        return bytes(out)


def place(shapes, scale, ox, oy):
    def move(point):
        return (point[0]*scale+ox, point[1]*scale+oy)
    return [(kind, [move(p) for p in data]) if kind == 'line' else (kind, (*move(data[:2]), *move(data[2:])))
            for kind, data in shapes]


def bounds(shapes):
    points = []
    for kind, data in shapes:
        points += data if kind == 'line' else [data[:2], data[2:]]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def fit(shapes, target, limit=None):
    """Scale a glyph into the original icon's box, keeping its centre and aspect."""
    x0, y0, x1, y1 = bounds(shapes)
    tx0, ty0, tx1, ty1 = target
    tw, th = tx1-tx0, ty1-ty0
    if limit:
        tw, th = min(tw, limit[0]), min(th, limit[1])
    # A narrow original (single flag) may still use the normal icon width.
    if limit:
        tw, th = max(tw, 34), max(th, 32)
    scale = min(tw/(x1-x0), th/(y1-y0))
    return place(shapes, scale, (tx0+tx1)/2-(x0+x1)/2*scale, (ty0+ty1)/2-(y0+y1)/2*scale)


def analyse(width, raw):
    """Visible bounds, transparent colour and state colour of the original icon."""
    xs, ys, colors, clear = [], [], Counter(), Counter()
    for i in range(0, len(raw), 4):
        if raw[i+3] == 0:
            clear[tuple(raw[i:i+3])] += 1
            continue
        if raw[i+3] > 60:
            xs.append(i//4 % width)
            ys.append(i//4//width)
            if raw[i+3] > 200 and max(raw[i:i+3]) > 45:
                colors[tuple(raw[i:i+3])] += 1
    top = [c for c, _ in colors.most_common(3)]
    bright = max((max(c) for c in top), default=0)
    state = FOCUS if FOCUS in top[:1] else DIM if bright < 125 else INK
    return (min(xs), min(ys), max(xs)+1, max(ys)+1), clear.most_common(1)[0][0] if clear else (0, 0, 0), state


def glyph_for(name):
    parts = name.split('.')
    if '.card.' in name:
        return 'bluetooth' if '.bt.' in name else 'note'
    if name.startswith('vehicle.action.view'):
        return 'vehicle_view'
    return parts[2]


def draw(name, width, height, original):
    target, blank, color = analyse(width, original)
    canvas = Canvas(width, height, blank)
    shapes = GLYPHS[glyph_for(name)]
    if '.card.' in name:
        x0, y0, x1, y1 = target
        panel = rect(x0+2, y0+2, x1-2, y1-2, 28)
        inside = {}
        for y in range(y0+2, y1-2):
            for x in range(x0+2, x1-2):
                dx = max(x0+30-x-0.5, 0, x+0.5-(x1-30))
                dy = max(y0+30-y-0.5, 0, y+0.5-(y1-30))
                a = min(1.0, max(0.0, 28.5-hypot(dx, dy)))
                if a:
                    inside[y*width+x] = a
        canvas.paint(inside, CARD_FILL)
        canvas.paint(canvas.coverage([panel], 1.2), CARD_EDGE)
        if 'source_off' in name:
            color = DIM
        elif color == DIM:
            color = INK
        cx, cy = (x0+x1)/2, (y0+y1)/2
        symbol = fit(shapes, (cx-85, cy-95, cx+85, cy+75))
        canvas.paint(canvas.coverage(symbol, 4.5), color)
        if '.bt.' in name:
            canvas.paint(canvas.coverage(place(LETTERS_BT, 1.3, x0+34, y1-60), 1.8), color)
        return canvas.bytes(blank)
    if name.startswith('media.transport.'):
        placed, half = fit(shapes, target), 1.9
    else:
        placed, half = fit(shapes, target, limit=(40, 38)), 1.25
    # A soft dark halo keeps thin strokes readable on maps and light backgrounds.
    canvas.paint(canvas.coverage(placed, half+1.4, 0.45), (0, 0, 0))
    canvas.paint(canvas.coverage(placed, half), color)
    if 'announcements' in name:
        x0, y0, x1, y1 = bounds(placed)
        canvas.paint(canvas.coverage([line((x0, y1), (x1, y0))], half+0.2), ALERT)
    return canvas.bytes(blank)


def main():
    catalog = json.loads((PROJECT/'resource-map.json').read_text(encoding='utf-8-sig'))['resources']
    allowed = json.loads((PROJECT/'changesets/reshape-allowed.json').read_text(encoding='utf-8'))['names']
    for name in allowed:
        item = catalog[name]
        relative = item['master'].replace('\\', '/').removeprefix('resources/masters/')
        master, saved = PROJECT/'resources/masters'/relative, BACKUP/relative
        if not saved.exists():
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(master, saved)
        width, height = struct.unpack('>II', saved.read_bytes()[16:24])
        write_png(master, width, height, draw(name, width, height, read_png(saved, width, height)), 'RGBA')
    print(f'drew {len(allowed)} fine line icons; originals kept in {BACKUP.relative_to(PROJECT)}')


if __name__ == '__main__':
    main()
