#!/usr/bin/env python3
"""Rounded grey-blue styles (A, B, C) for the map POI badges, used by nav_poi.py.

Shapes are signed distance fields, so edges are anti-aliased. Canvas size, horizontal
centre and pointer tip (the resourceConfig.xml anchor) are kept; the alpha footprint is
not. Pictograms come from the original as a coverage mask and are only shrunk, about
the body centre, when the rounded outline needs the room.
"""
from math import hypot, sqrt

from fine_line_icons import Canvas, line

STYLES = {
    'A': dict(name='slate', top=(108, 134, 164), bottom=(58, 78, 104), rim=(214, 232, 247), rim_low=(148, 178, 206),
              rim_w=1.35, hair=0.45, shadow=0.28, gloss=0.0, glyph_shadow=0.25, circle=False),
    'B': dict(name='frost', top=(142, 162, 186), bottom=(88, 108, 136), rim=(246, 251, 255), rim_low=(170, 192, 214),
              rim_w=1.0, hair=0.30, shadow=0.42, gloss=0.30, glyph_shadow=0.50, circle=False),
    'C': dict(name='premium', top=(96, 122, 156), bottom=(34, 48, 72), rim=(244, 249, 253), rim_low=(122, 148, 178),
              rim_w=2.3, hair=0.45, shadow=0.45, gloss=0.16, glyph_shadow=0.40, circle=True),
}
EDGE_DARK = (14, 22, 34)

# (w, h) of a category badge -> body box, corner radius, pointer (has one), circle (cx, cy, r)
SIZES = {
    (58, 58): dict(box=(1.5, 0.5, 56.5, 49.5), r=14, tip=True, circle=(29, 25, 24.3)),
    (52, 52): dict(box=(3, 6.5, 49, 45), r=11, tip=False, circle=(26, 25.5, 22.5)),
    (44, 39): dict(box=(0.75, 0.5, 43.25, 37.75), r=10, tip=False, circle=(22, 19.3, 18.7)),
    (39, 39): dict(box=(2, 4.5, 37, 34.5), r=8, tip=False, circle=(19.5, 19.3, 17.3)),
}
# stack canvas -> (badge size it sits behind, step per layer); the badge is drawn at (0, 8)
STACKS = {(66, 66): ((58, 58), 4), (50, 47): ((44, 39), 3)}
BADGE_DY = 8


def clamp(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else v


def mix(a, b, t):
    return tuple(a[i]+(b[i]-a[i])*t for i in range(3))


def rounded_box(x, y, box, r):
    x0, y0, x1, y1 = box
    qx = abs(x-(x0+x1)/2)-(x1-x0)/2+r
    qy = abs(y-(y0+y1)/2)-(y1-y0)/2+r
    return hypot(max(qx, 0), max(qy, 0))+min(max(qx, qy), 0)-r


def drop(x, y, cx, top, r1, bottom, r2):
    """Vertical tapered capsule: circle r1 at top joined to circle r2 at bottom."""
    px, py, h = abs(x-cx), y-top, bottom-top
    b = (r1-r2)/h
    a = sqrt(1-b*b)
    k = -b*px+a*py
    if k < 0:
        return hypot(px, py)-r1
    if k > a*h:
        return hypot(px, py-h)-r2
    return a*px+b*py-r1


def smooth_union(a, b, k):
    h = clamp(0.5+0.5*(b-a)/k)
    return b+(a-b)*h-k*h*(1-h)


def shape(size, circle, dx=0.0, dy=0.0, pointer=True):
    """Signed distance function of the badge outline for a category canvas size."""
    g = SIZES[size]
    w, h = size

    def sd(x, y):
        x, y = x-dx, y-dy
        if circle:
            cx, cy, r = g['circle']
            d = hypot(x-cx, y-cy)-r
        else:
            d = rounded_box(x, y, g['box'], g['r'])
        if g['tip'] and pointer:
            top, r1 = (h-13, 8.5) if circle else (h-15, 8.0)
            d = smooth_union(d, drop(x, y, w/2, top, r1, h-1.1, 1.1), 3.0)
        return d
    return sd


def layer(buffer, i, color, alpha):
    """Source-over on a straight-alpha [r, g, b, a] list."""
    if alpha <= 0:
        return
    p = buffer[i]
    out = alpha+p[3]*(1-alpha)
    for c in range(3):
        p[c] = (color[c]*alpha+p[c]*p[3]*(1-alpha))/out
    p[3] = out


def to_bytes(buffer):
    out = bytearray()
    for r, g, b, a in buffer:
        alpha = round(a*255)
        out += bytes((round(r), round(g), round(b), alpha)) if alpha else b'\0\0\0\0'
    return bytes(out)


def body_colors(style, y, y0, y1):
    t = clamp((y-y0)/(y1-y0))
    fill = mix(style['top'], style['bottom'], t)
    if style['gloss']:
        fill = mix(fill, (255, 255, 255), style['gloss']*clamp(1-t/0.42))
    return fill, mix(style['rim'], style['rim_low'], t)


def surface(buffer, w, h, sd, style, size, weight=None, darken=0.0):
    _, y0, _, y1 = SIZES[size]['box']
    thin = 1.0 if size[0] >= 52 else 0.8
    for y in range(h):
        for x in range(w):
            px, py = x+0.5, y+0.5
            d = sd(px, py)
            cover = clamp(0.5-d)*(weight(px, py) if weight else 1.0)
            if cover <= 0:
                continue
            fill, rim = body_colors(style, py, y0, y1)
            rim_w = style['rim_w']*thin
            color = mix(fill, rim, clamp(d+rim_w+0.5))
            if style['circle']:  # dark groove inside the metal ring
                color = mix(color, EDGE_DARK, 0.45*clamp(1-abs(d+rim_w+0.6)))
            color = mix(color, EDGE_DARK, style['hair']*clamp(d+1.2))
            layer(buffer, y*w+x, mix(color, EDGE_DARK, darken), cover)


def shadow(buffer, w, h, sd, strength, weight=None):
    for y in range(h):
        for x in range(w):
            a = strength*clamp(0.6-sd(x+0.5, y-0.9)/2.6)
            if weight:
                a *= weight(x+0.5, y+0.5)
            layer(buffer, y*w+x, EDGE_DARK, a)


def sample(matte, w, h, x, y):
    x, y = x-0.5, y-0.5
    ix, iy = int(x//1), int(y//1)
    fx, fy = x-ix, y-iy
    total = 0.0
    for ox, oy, k in ((0, 0, (1-fx)*(1-fy)), (1, 0, fx*(1-fy)), (0, 1, (1-fx)*fy), (1, 1, fx*fy)):
        if 0 <= ix+ox < w and 0 <= iy+oy < h:
            total += matte[(iy+oy)*w+ix+ox]*k
    return total


def fitted_glyph(matte, size, style):
    """Centre the pictogram in the new body; shrink it only if it would touch the outline."""
    w, h = size
    lit = [(i % w+0.5, i//w+0.5) for i, a in enumerate(matte) if a > 0.3]
    if not lit:
        return matte
    x0, x1 = min(p[0] for p in lit)-0.5, max(p[0] for p in lit)+0.5
    y0, y1 = min(p[1] for p in lit)-0.5, max(p[1] for p in lit)+0.5
    gx, gy = (x0+x1)/2, (y0+y1)/2
    small = w < 52
    # The 39px-high badges have one pixel strokes, so they give up margin before glyph size.
    inset = style['rim_w']*0.8+0.4 if small else style['rim_w']+(1.6 if style['circle'] else 1.8)
    outline = shape(size, style['circle'], pointer=False)
    if style['circle']:
        tx, ty = SIZES[size]['circle'][:2]
    else:
        box = SIZES[size]['box']
        tx, ty = (box[0]+box[2])/2, (box[1]+box[3])/2
    scale = 1.0
    while scale > 0.6 and any(outline(tx+(x-gx)*scale, ty+(y-gy)*scale) > -inset for x, y in lit):
        scale -= 0.02
    if scale > 0.97:
        dx, dy = round(tx-gx), round(ty-gy)
        return [matte[(y-dy)*w+x-dx] if 0 <= x-dx < w and 0 <= y-dy < h else 0.0
                for y in range(h) for x in range(w)]
    out = []
    for y in range(h):
        for x in range(w):
            a = sum(sample(matte, w, h, gx+(x+(i+0.5)/4-tx)/scale, gy+(y+(j+0.5)/4-ty)/scale)
                    for i in range(4) for j in range(4))/16
            out.append(clamp(a*1.6-0.08) if small else clamp((a-0.5)*1.3+0.5))
    return out


def badge(size, matte, letter):
    w, h = size
    style = STYLES[letter]
    sd = shape(size, style['circle'])
    buffer = [[0.0, 0.0, 0.0, 0.0] for _ in range(w*h)]
    shadow(buffer, w, h, sd, style['shadow'])
    surface(buffer, w, h, sd, style, size)
    glyph = fitted_glyph(matte, size, style)
    for y in range(h):  # soft drop under the white pictogram keeps it crisp on the lighter fills
        for x in range(w):
            if y and glyph[(y-1)*w+x] > 0 and sd(x+0.5, y+0.5) < -1:
                layer(buffer, y*w+x, EDGE_DARK, glyph[(y-1)*w+x]*style['glyph_shadow'])
    for i, a in enumerate(glyph):
        if a > 0 and buffer[i][3] > 0:
            buffer[i][:3] = mix(buffer[i], (252, 254, 255), a)
    return to_bytes(buffer)


def stack(canvas_size, letter):
    w, h = canvas_size
    size, step = STACKS[canvas_size]
    style = STYLES[letter]
    front = shape(size, style['circle'], 0, BADGE_DY)

    def clear_of_front(x, y):
        return clamp(front(x, y)-0.2)

    buffer = [[0.0, 0.0, 0.0, 0.0] for _ in range(w*h)]
    for n in (2, 1):
        sd = shape(size, style['circle'], n*step, BADGE_DY-n*step, pointer=False)
        shadow(buffer, w, h, sd, style['shadow']*0.8, clear_of_front)
        surface(buffer, w, h, sd, style, size, clear_of_front, darken=0.10*n)
    return to_bytes(buffer)


GLYPH_STROKES = {
    'N': [line((0, 6), (0, 0), (4, 6), (4, 0))],
    'O': [line((0, 0), (4, 0), (4, 6), (0, 6), (0, 0))],
    'W': [line((0, 0), (1, 6), (2, 2), (3, 6), (4, 0))],
    'A': [line((0, 6), (2, 0), (4, 6)), line((1, 4), (3, 4))],
    'B': [line((0, 0), (0, 6), (3, 6), (4, 4.5), (3, 3), (4, 1.5), (3, 0), (0, 0)), line((0, 3), (3, 3))],
    'C': [line((4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5))],
}


def label(text, scale=4):
    """Row label for the comparison sheets."""
    w, h = (len(text)*6+2)*scale, 10*scale
    canvas = Canvas(w, h, (0, 0, 0))
    shapes = []
    for n, char in enumerate(text):
        shapes += [('line', [((x+n*6+1)*scale, (y+2)*scale) for x, y in data]) for _, data in GLYPH_STROKES[char]]
    canvas.paint(canvas.coverage(shapes, scale*0.9), (24, 120, 190))
    return w, h, canvas.bytes((0, 0, 0))


# Map shadows. The 58px tilted-map (3D) shadows are only a spot under the pointer tip and
# stay as they are; these are the ones that trace the square outline of the old badge.
# name below poi\[1\]skoda\ -> {canvas: (badge canvas, offset or ground plane, softness)}
SHADOWS = {
    'Shadow2D\\POI_Shadow2D-06.png': {(64, 64): ((58, 58), (2.5, 2.0), 3.0), (48, 43): ((44, 39), (1.5, 1.5), 2.0)},
    'POI_Stack\\Shadow2D\\POI_Stack_Shadow2D-06.png': {(74, 74): ((66, 66), (2.5, 2.0), 3.0),
                                                     (54, 51): ((50, 47), (1.5, 1.5), 2.0)},
    # (left, top, bottom): where the badge canvas lands on the ground, sheared 1.3px per row
    'Shadow3D\\POI_Shadow3D-06.png': {(56, 43): ((44, 39), (11.0, 33.5, 41.5), None)},
    'POI_Stack\\Shadow3D\\POI_Stack_Shadow3D-06.png': {(64, 51): ((50, 47), (12.5, 40.0, 49.5), None)},
}
SHEAR = 1.3


def outline(canvas_size, letter):
    """Silhouette of a badge or of a whole stack, and the part a stack shadow leaves open."""
    circle = STYLES[letter]['circle']
    if canvas_size in SIZES:
        return shape(canvas_size, circle), None
    size, step = STACKS[canvas_size]
    front = shape(size, circle, 0, BADGE_DY)
    layers = [shape(size, circle, n*step, BADGE_DY-n*step, pointer=False) for n in (1, 2)]
    return (lambda x, y: min(front(x, y), *(s(x, y) for s in layers))), front


def map_shadow(w, h, name, letter, alpha, color):
    badge_size, place, soft = SHADOWS[name][w, h]
    sd, front = outline(badge_size, letter)
    out = bytearray()
    for y in range(h):
        for x in range(w):
            if soft:
                u, v = x+0.5-place[0], y+0.5-place[1]
                a = clamp(0.5-(sd(u, v)-0.5)/soft)
                if front:
                    a *= clamp(front(x+0.5, y+0.5)+0.5)
            else:
                left, top, bottom = place
                hits = 0.0
                for i in range(4):
                    for j in range(4):
                        px, py = x+(i+0.5)/4, y+(j+0.5)/4
                        v = (py-top)*badge_size[1]/(bottom-top)
                        u = px-left+SHEAR*(py-top)
                        if 0 <= v <= badge_size[1] and sd(u, v) <= 0:
                            hits += clamp(front(u, v)+0.5) if front else 1.0
                a = hits/16
            value = round(alpha*a)
            out += bytes((*color, value)) if value else b'\0\0\0\0'
    return bytes(out)
