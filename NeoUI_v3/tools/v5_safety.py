#!/usr/bin/env python3
"""v5 safety graphics: map pins, traffic warnings, SOS and warning lamps. PREVIEW ONLY.

Not registered in build_v5.py; awaiting the owner's approval. Editable master.
Pictograms, meaning colours, anchor points, canvas sizes and state differences come from the records
themselves. Lamps have two options: A "glow" (cleaner edges, lit finish) and B "plate" (the same
symbol, same size, on a quiet rounded backplate). Run directly to write the sheets.
"""
from collections import Counter
from math import exp, hypot
from pathlib import Path

from floating_glass import ICE, WHITE, blank, over, panel
from mcf_inventory import parse, write_png
from v5_dials import clamp, mix
from v5_leftovers import DARK, HALO, INK, lum
from v5_modern import edged

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT/'neoui_build/v4/NeoUI_v4_skin3.mcf'
OUT = PROJECT/'neoui_previews/v5/safety'

GRAPHITE = (13, 19, 28)
SPEED = 197
LAMPS = [i for i in range(197, 303) if i != 206]
PINS = [393, 394, 395, 396, 397, 398, 399, 409, 451, 1244, 400]
WARNINGS = [691, 797, 1161, 1162, 1183, 1184, 1185, 1186, 1187, 2288]
SOS = [337, 981, 1175, 1755, 1842, 1914]

SKIPPED = {1913: 'faint SOS watermark behind the call screen, already a flat thin outline'}


# ---- shared drawing -------------------------------------------------------------------------

def blur(values, w, h, sigma):
    reach = int(sigma*2+1)
    kernel = [exp(-k*k/(2*sigma*sigma)) for k in range(-reach, reach+1)]
    total = sum(kernel)
    out = values
    for dx, dy in ((1, 0), (0, 1)):
        src = out
        out = [sum(kernel[k+reach]*src[(y+dy*k)*w+x+dx*k] for k in range(-reach, reach+1)
                   if 0 <= x+dx*k < w and 0 <= y+dy*k < h)/total
               for y in range(h) for x in range(w)]
    return out


def spread(cover, w, h, reach):
    """Coverage grown by `reach` pixels with a soft edge."""
    n = int(reach)+1
    near = [(dx, dy, clamp(reach+.5-hypot(dx, dy))) for dx in range(-n, n+1) for dy in range(-n, n+1)]
    near = [(dx, dy, k) for dx, dy, k in near if k]
    return [min(1.0, max((cover[(y+dy)*w+x+dx]*k for dx, dy, k in near
                          if 0 <= x+dx < w and 0 <= y+dy < h), default=0))
            for y in range(h) for x in range(w)]


def paint(dst, cover, rgb, alpha):
    for p, c in enumerate(cover):
        if c > 0:
            over(dst, p*4, rgb, alpha*c)


def polygon(points):
    """Signed distance to a convex polygon given clockwise on screen (negative inside)."""
    edges = list(zip(points, points[1:]+points[:1]))

    def distance(x, y):
        best, inside = 1e9, True
        for (ax, ay), (bx, by) in edges:
            dx, dy = bx-ax, by-ay
            t = clamp(((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy))
            best = min(best, hypot(x-ax-t*dx, y-ay-t*dy))
            if dx*(y-ay)-dy*(x-ax) < 0:
                inside = False
        return -best if inside else best
    return distance


def field(w, h, distance, offset=0.0):
    """Anti-aliased coverage of the shape distance(x, y) <= offset."""
    return [clamp(.5-(distance(x+.5, y+.5)-offset)) for y in range(h) for x in range(w)]


def shadow(dst, w, h, cover, alpha, dy=1, sigma=1.4):
    moved = [cover[(y-dy)*w+x] if 0 <= y-dy < h else 0 for y in range(h) for x in range(w)]
    paint(dst, blur(moved, w, h, sigma), (0, 0, 0), alpha)


def vertical(dst, w, cover, top, bottom, y0, y1, alpha=255):
    for p, c in enumerate(cover):
        if c > 0:
            over(dst, p*4, mix(top, bottom, clamp((p//w-y0)/max(1, y1-y0))), alpha*c)


def box_of(w, at):
    xs, ys = [p % w for p in at], [p//w for p in at]
    return min(xs), min(ys), max(xs)+1, max(ys)+1


def pixels(row, test):
    raw = row['raw']
    return [i//4 for i in range(0, len(raw), 4) if test(*raw[i:i+4])]


# ---- warning lamps --------------------------------------------------------------------------

def sample(a, w, h, x, y):
    """Catmull-Rom sample of a coverage plane at pixel coordinates."""
    ix, iy = int(x//1), int(y//1)

    def weights(t):
        return (((-t+2)*t-1)*t/2, ((3*t-5)*t*t+2)/2, ((-3*t+4)*t+1)*t/2, (t-1)*t*t/2)
    wx, wy = weights(x-ix), weights(y-iy)
    total = 0.0
    for j in range(4):
        for i in range(4):
            px, py = ix+i-1, iy+j-1
            if 0 <= px < w and 0 <= py < h:
                total += a[py*w+px]*wx[i]*wy[j]
    return total


def crisp(row):
    """The lamp's own silhouette with firmer edges: 4x resample, contrast curve, averaged back."""
    w, h, raw = row['width'], row['height'], row['raw']
    a = [raw[i+3]/255 for i in range(0, len(raw), 4)]
    out = []
    for y in range(h):
        for x in range(w):
            near = [a[v*w+u] for u in range(max(0, x-1), min(w, x+2)) for v in range(max(0, y-1), min(h, y+2))]
            if max(near) == 0 or min(near) == 1:
                out.append(a[y*w+x])
                continue
            total = 0.0
            for j in range(4):
                for i in range(4):
                    v = sample(a, w, h, x+(i+.5)/4-.5, y+(j+.5)/4-.5)
                    total += clamp((v-.5)*1.9+.5)
            out.append(.7*total/16+.3*a[y*w+x])
    return out


def lamp_colour(row):
    raw = row['raw']
    return Counter(bytes(raw[i:i+3]) for i in range(0, len(raw), 4) if raw[i+3] > 200).most_common(1)[0][0]


def symbol(row):
    """Speed limit sign or single-colour lamp as its own transparent layer, plus its coverage."""
    if row['id'] == SPEED:
        return speed_sign(row)
    w, h = row['width'], row['height']
    colour = tuple(lamp_colour(row))
    cover = crisp(row)
    at = [p for p, c in enumerate(cover) if c > .5]
    _, y0, _, y1 = box_of(w, at)
    layer = blank(w, h)
    lower = mix(colour, (214, 230, 242), .5) if min(colour) == 255 else mix(colour, (0, 0, 0), .04)
    vertical(layer, w, cover, mix(colour, (255, 255, 255), .17), lower, y0, y1)
    return layer, cover, colour


def speed_sign(row):
    """True circles for the disc and ring; the black km/h lettering is the original one."""
    w, h, raw = row['width'], row['height'], row['raw']
    red = (204, 22, 22)
    at = pixels(row, lambda r, g, b, a: a > 200 and r > 150 and g < 90 and b < 90)
    x0, y0, x1, y1 = box_of(w, at)
    cx, cy, outer = (x0+x1)/2, (y0+y1)/2, (x1-x0)/2
    row_cut = [raw[(int(cy)*w+x)*4:(int(cy)*w+x)*4+4] for x in range(x0, int(cx))]
    band = sum(1 for p in row_cut if p[0] > 150 and p[1] < 90)

    def disc(r):
        return field(w, h, lambda x, y: hypot(x-cx, y-cy)-r)
    layer = blank(w, h)
    paint(layer, disc(outer+2.2), (255, 255, 255), 255)
    paint(layer, disc(outer), red, 255)
    paint(layer, disc(outer-band), (255, 255, 255), 255)
    for y in range(h):
        for x in range(w):
            i = (y*w+x)*4
            if hypot(x+.5-cx, y+.5-cy) < outer-band-.3 and raw[i+3] > 200:
                over(layer, i, (0, 0, 0), 255-lum(raw, i))
    cover = [layer[i+3]/255 for i in range(0, len(layer), 4)]
    return layer, cover, red


def composite(dst, layer):
    for i in range(0, len(dst), 4):
        if layer[i+3]:
            over(dst, i, layer[i:i+3], layer[i+3])


def lamp_glow(row):
    """Option A: firmer edges, soft top light, thin dark gap and a faint bloom in the lamp colour."""
    w, h = row['width'], row['height']
    layer, cover, colour = symbol(row)
    out = blank(w, h)
    bloom = [min(.34, v*.8) for v in blur(cover, w, h, 2.2)]
    paint(out, bloom, colour, 255)
    paint(out, spread(cover, w, h, 1.3), DARK, 225)
    composite(out, layer)
    return out


def lamp_plate(row):
    """Option B: the symbol at its original size on a quiet rounded plate with a tinted hairline."""
    w, h = row['width'], row['height']
    layer, cover, colour = symbol(row)
    out = blank(w, h)

    def plate(x, y):
        r = 11
        qx, qy = abs(x-w/2)-(w/2-.5-r), abs(y-h/2)-(h/2-.5-r)
        return hypot(max(qx, 0), max(qy, 0))+min(max(qx, qy), 0)-r
    shape = field(w, h, plate)
    vertical(out, w, shape, (20, 28, 40), (7, 11, 17), 0, h)
    for y in range(h):
        for x in range(w):
            p = y*w+x
            glow = exp(-(((x+.5-w/2)/17)**2+((y+.5-h/2)/17)**2))
            over(out, p*4, colour, 20*glow*shape[p])
    # The hairline breaks where a wide symbol reaches the edge, so no symbol has to shrink.
    clear = spread(cover, w, h, 2.2)
    edge = [clamp(shape[y*w+x]-field_at(plate, x, y, -1.3))*(1-clear[y*w+x]) for y in range(h) for x in range(w)]
    paint(out, edge, mix((92, 116, 136), colour, .45), 215)
    composite(out, layer)
    return out


def field_at(distance, x, y, offset):
    return clamp(.5-(distance(x+.5, y+.5)-offset))


# ---- map pins -------------------------------------------------------------------------------

def depth_map(a, w, h):
    """Distance of every covered pixel from the outside of the silhouette."""
    outside = [(x, y) for y in range(-1, h+1) for x in range(-1, w+1)
               if not (0 <= x < w and 0 <= y < h) or a[y*w+x] < .5]
    edge = [(x, y) for x, y in outside
            if any(0 <= x+dx < w and 0 <= y+dy < h and a[(y+dy)*w+x+dx] >= .5
                   for dx in (-1, 0, 1) for dy in (-1, 0, 1))]
    return [min(hypot(x-u, y-v) for u, v in edge)-.5 if a[y*w+x] > 0 else 0
            for y in range(h) for x in range(w)]


def pin(row):
    """Same silhouette and tip: flat red body, fine white rim, graphite eye carrying the letter."""
    w, h, raw = row['width'], row['height'], row['raw']
    a = [raw[i+3]/255 for i in range(0, len(raw), 4)]
    x0, y0, x1, y1 = box_of(w, [p for p, v in enumerate(a) if v > .5])
    cx, r = (x0+x1)/2, (x1-x0)/2
    cy = y0+r
    eye = r-4.4
    depth = depth_map(a, w, h)
    out = blank(w, h)
    shadow(out, w, h, a, 165, dy=1, sigma=1.2)
    paint(out, spread(a, w, h, 1.0), HALO, 120)
    for y in range(h):
        for x in range(w):
            p = y*w+x
            if not a[p]:
                continue
            body = mix((255, 38, 40), (214, 0, 12), clamp((y-y0)/(y1-y0)))
            rim = clamp((2.4 if y < cy+r else 1.5)-depth[p])
            over(out, p*4, mix(body, (255, 255, 255), rim), 255*a[p])
    paint(out, field(w, h, lambda x, y: hypot(x-cx, y-cy)-eye), GRAPHITE, 255)
    letter = []
    for y in range(h):
        for x in range(w):
            i = (y*w+x)*4
            inside = hypot(x+.5-cx, y+.5-cy) < eye-.3
            letter.append(clamp((raw[i+1]-12)/235) if inside and raw[i+3] > 200 else 0)
    if sum(letter) > 8:
        paint(out, letter, (255, 255, 255), 255)
    else:
        paint(out, field(w, h, lambda x, y: hypot(x-cx, y-cy)-r*.22), (255, 255, 255), 255)
    return out


def press_pin(row):
    """Long-press pin: black to graphite glass, grey line to ice. Shape, ring and shadow stay."""
    out = bytearray(row['raw'])
    stops = ((0, GRAPHITE), (90, (52, 112, 130)), (185, ICE), (255, (226, 250, 253)))
    for i in range(0, len(out), 4):
        if out[i+3]:
            v = lum(out, i)
            if out[i+3] < 90 and v < 40:
                continue
            for (a, ca), (b, cb) in zip(stops, stops[1:]):
                if v <= b:
                    out[i:i+3] = bytes(mix(ca, cb, (v-a)/(b-a)))
                    break
    return out


def car_position(row):
    """Flat ring and arrow instead of the chrome ones; same centre, radius and arrow shape."""
    w, h, raw = row['width'], row['height'], row['raw']
    bright = [(p % w+.5, p//w+.5) for p in pixels(row, lambda r, g, b, a: a > 200 and r > 170)]
    cx, cy = w/2+1, h/2+1
    for _ in range(8):
        ring = [(x, y) for x, y in bright if hypot(x-cx, y-cy) > 17]
        radius = sum(hypot(x-cx, y-cy) for x, y in ring)/len(ring)
        cx += sum((x-cx)*(1-radius/hypot(x-cx, y-cy)) for x, y in ring)*2/len(ring)
        cy += sum((y-cy)*(1-radius/hypot(x-cx, y-cy)) for x, y in ring)*2/len(ring)
    radius = min(radius, cx-2.6, cy-2.6, w-cx-2.6, h-cy-2.6)
    arrow = []
    for y in range(h):
        for x in range(w):
            i = (y*w+x)*4
            inside = hypot(x+.5-cx, y+.5-cy) < radius-5
            arrow.append(clamp((lum(raw, i)-50)/120)*raw[i+3]/255 if inside else 0)
    out = blank(w, h)

    def annulus(width):
        return field(w, h, lambda x, y: abs(hypot(x-cx, y-cy)-radius)-width/2)
    paint(out, annulus(5.4), HALO, 215)
    paint(out, annulus(2.6), INK, 255)
    paint(out, spread(arrow, w, h, 1.5), HALO, 225)
    paint(out, arrow, ICE, 255)
    return out


# ---- traffic, camera and vehicle warnings ---------------------------------------------------

def triangle_sign(row):
    """Rounded true triangle with a fine white rim; band colour, size and mark stay."""
    w, h, raw = row['width'], row['height'], row['raw']
    grey = not pixels(row, lambda r, g, b, a: a > 240 and r > 150 and g < 60 and b < 60)
    if grey:
        band_at = pixels(row, lambda r, g, b, a: a > 240 and r == g == b and 108 <= r <= 116)
    else:
        band_at = pixels(row, lambda r, g, b, a: a > 240 and r > 150 and g < 60 and b < 60)
    colour = tuple(Counter(bytes(raw[p*4:p*4+3]) for p in band_at).most_common(1)[0][0])
    mark = pixels(row, lambda r, g, b, a: a > 240 and r < 60 and g < 60 and b < 60)
    bx0, ty, bx1, by = box_of(w, band_at)
    middle = [p % w for p in mark if p//w > ty+(by-ty)*.4 and bx0+(bx1-bx0)*.3 < p % w < bx1-(bx1-bx0)*.2]
    cx = (min(middle)+max(middle)+1)/2
    half = bx1-cx
    col = int(cx+half*.45)          # right of the mark: never inside the faded side
    thick = 0
    for y in range(by-1, ty, -1):
        i = (y*w+col)*4
        if raw[i+3] > 200 and all(abs(raw[i+c]-colour[c]) < 45 for c in range(3)):
            thick += 1
        elif thick:
            break
    small = half < 16                # the POI overlay: hardly any rounding, heavier band and shadow
    r = 1.4 if small else max(2.6, (by-ty)*.085)
    if small:
        thick = 2.3
    core = polygon([(cx, ty+r*(1.1 if small else 1.4)), (cx+half-r*1.5, by-r), (cx-half+r*1.5, by-r)])

    def edge(x, y):
        return core(x, y)-r
    rim = 1.2 if small else 1.8
    outer = field(w, h, edge, rim)
    out = blank(w, h)
    shadow(out, w, h, outer, 255 if small else 140, dy=1, sigma=1.8 if small else 1.3)
    if small:
        paint(out, spread(outer, w, h, 1.2), HALO, 190)
    paint(out, outer, (255, 255, 255), 255)
    vertical(out, w, field(w, h, edge), mix(colour, (255, 255, 255), .1), mix(colour, (0, 0, 0), .08), ty, by)
    vertical(out, w, field(w, h, edge, -thick), (255, 255, 255), (232, 240, 247), ty, by)
    for y in range(h):
        for x in range(w):
            i = (y*w+x)*4
            if abs(x+.5-cx) < half*(.3 if small else .2) and edge(x+.5, y+.5) < -thick-(-.3 if small else 1.5) and raw[i+3] > 200:
                over(out, i, (0, 0, 0), max(0, 250-lum(raw, i))*255/250)
    if row['id'] in (1161, 1162):
        # "Several messages" state: keep the fade of the left side, column by column.
        line = by-max(1, thick//2)
        fade = [raw[(line*w+x)*4+3]/255 if x < cx-half*.3 else 1.0 for x in range(w)]
        for x in range(1, w):
            fade[x] = max(fade[x], fade[x-1])
        for i in range(0, len(out), 4):
            out[i+3] = round(out[i+3]*fade[(i//4) % w])
    return out


def diamond_sign(row):
    """American style diamond: rounded corners, fine black keyline, same face colour and mark."""
    w, h, raw = row['width'], row['height'], row['raw']
    solid = pixels(row, lambda r, g, b, a: a > 200)
    x0, y0, x1, y1 = box_of(w, solid)
    cx, cy, half = (x0+x1)/2, (y0+y1)/2, (x1-x0)/2
    colour = tuple(Counter(bytes(raw[p*4:p*4+3]) for p in solid).most_common(1)[0][0])
    r = 6.0

    def shape(inset):
        k = half-inset-r*1.414
        core = polygon([(cx, cy-k), (cx+k, cy), (cx, cy+k), (cx-k, cy)])
        return lambda x, y: core(x, y)-r
    outer = field(w, h, shape(.8))
    out = blank(w, h)
    shadow(out, w, h, outer, 140, dy=1, sigma=1.3)
    paint(out, outer, mix(colour, (255, 255, 255), .25), 255)
    vertical(out, w, field(w, h, shape(1.8)), mix(colour, (255, 255, 255), .08), mix(colour, (0, 0, 0), .06), y0, y1)
    keyline = [clamp(a-b) for a, b in zip(field(w, h, shape(4.0)), field(w, h, shape(6.2)))]
    paint(out, keyline, (0, 0, 0), 255)
    for y in range(h):
        for x in range(w):
            i = (y*w+x)*4
            if abs(x+.5-cx)+abs(y+.5-cy) < half-11 and raw[i+3] > 200:
                over(out, i, (0, 0, 0), clamp(1-lum(raw, i)/max(1, lum(bytes(colour), 0)))*255)
    return out


def camera_sign(row):
    """Speed camera sign with rounded corners; camera drawing and red frame stay."""
    w, h, raw = row['width'], row['height'], row['raw']
    x0, y0, x1, y1 = box_of(w, pixels(row, lambda r, g, b, a: a > 200))
    red_at = pixels(row, lambda r, g, b, a: a > 200 and r > 150 and g < 80 and b < 80)
    rx0, ry0, rx1, ry1 = box_of(w, red_at)
    colour = tuple(Counter(bytes(raw[p*4:p*4+3]) for p in red_at).most_common(1)[0][0])
    mid = (ry0+ry1)//2
    thick = next(n for n in range(w) if raw[(mid*w+rx0+n)*4+1] > 150)

    def rounded(a, b, c, d, r):
        def distance(x, y):
            qx, qy = abs(x-(a+c)/2)-((c-a)/2-r), abs(y-(b+d)/2)-((d-b)/2-r)
            return hypot(max(qx, 0), max(qy, 0))+min(max(qx, qy), 0)-r
        return distance
    out = blank(w, h)
    outer = field(w, h, rounded(x0, y0, x1, y1, 11))
    shadow(out, w, h, outer, 140, dy=1, sigma=1.3)
    paint(out, outer, (255, 255, 255), 255)
    vertical(out, w, field(w, h, rounded(rx0, ry0, rx1, ry1, 9)), mix(colour, (255, 255, 255), .08),
             mix(colour, (0, 0, 0), .08), ry0, ry1)
    face = (rx0+thick, ry0+thick, rx1-thick, ry1-thick)
    vertical(out, w, field(w, h, rounded(*face, 4)), (255, 255, 255), (232, 240, 247), ry0, ry1)
    for y in range(face[1]+1, face[3]-1):
        for x in range(face[0]+1, face[2]-1):
            i = (y*w+x)*4
            over(out, i, (0, 0, 0), 255-lum(raw, i))
    return out


def not_available(row):
    """Function-not-available sign: the 3D ring and bar become flat, same size and direction."""
    w, h = row['width'], row['height']
    x0, y0, x1, y1 = box_of(w, pixels(row, lambda r, g, b, a: a > 200 and r > 150 and g < 80))
    cx, cy, outer = (x0+x1)/2, (y0+y1)/2, (x1-x0)/2
    band = 4.6
    radius = outer-band/2
    d = radius*.707
    start, end = (cx-d, cy+d), (cx+d, cy-d)

    def mark(x, y):
        dx, dy = end[0]-start[0], end[1]-start[1]
        t = clamp(((x-start[0])*dx+(y-start[1])*dy)/(dx*dx+dy*dy))
        return min(abs(hypot(x-cx, y-cy)-radius)-band/2,
                   hypot(x-start[0]-t*dx, y-start[1]-t*dy)-band/2+.2)
    cover = field(w, h, mark)
    out = blank(w, h)
    shadow(out, w, h, cover, 190, dy=1, sigma=1.2)
    paint(out, spread(cover, w, h, 1.2), HALO, 215)
    vertical(out, w, cover, (255, 40, 44), (222, 0, 10), y0, y1)
    return out


def info_cards(row):
    """Tyre pressure information background: the two white outlines become rounded glass cards."""
    w, h, raw = row['width'], row['height'], row['raw']
    lit = pixels(row, lambda r, g, b, a: a > 128)
    left = box_of(w, [p for p in lit if p % w < w//2])
    right = box_of(w, [p for p in lit if p % w >= w//2])
    out = blank(w, h)
    for x0, y0, x1, y1 in (left, right):
        panel(out, w, (x0, y0, x1, y1, 18), WHITE, 24, 9, border=200, border_rgb=(176, 200, 216))
    return out


# ---- SOS ------------------------------------------------------------------------------------

def sos(row):
    """Chrome lettering to flat ice white with a fine dark edge; same letters, same place."""
    return edged(row, INK, 45, 130)


# ---- groups ---------------------------------------------------------------------------------

def map_pins(old):
    art = {i: pin(old[i]) for i in (393, 394, 395, 396, 397, 398, 399, 409)}
    art[451] = car_position(old[451])
    art[1244] = press_pin(old[1244])
    art[400] = triangle_sign(old[400])
    return art


def warnings(old):
    art = {i: triangle_sign(old[i]) for i in (691, 1161, 1162, 1183, 1185)}
    art.update({i: diamond_sign(old[i]) for i in (1184, 1186)})
    art[1187] = camera_sign(old[1187])
    art[797] = not_available(old[797])
    art[2288] = info_cards(old[2288])
    return art


def sos_icons(old):
    return {i: sos(old[i]) for i in SOS}


def lamps_a(old):
    return {i: lamp_glow(old[i]) for i in LAMPS}


def lamps_b(old):
    return {i: lamp_plate(old[i]) for i in LAMPS}


def source():
    _, rows = parse(SOURCE)
    return {r['id']: r for r in rows}


# ---- preview sheets -------------------------------------------------------------------------

PAGE, BLACK, MAP = (46, 52, 60), (10, 14, 21), (222, 220, 210)
DIGITS = ('111101101101111', '010110010010111', '111001111100111', '111001111001111', '101101111001001',
          '111100111001111', '111100111101111', '111001001001001', '111101111101111', '111101111001111')


class Page:
    def __init__(self, width, height):
        self.w, self.h = width, height
        self.data = bytearray(bytes(PAGE+(255,))*(width*height))

    def put(self, raw, size, x, y, zoom, ground):
        w, h = size
        for py in range(h*zoom):
            for px in range(w*zoom):
                s = (py//zoom*w+px//zoom)*4
                i = ((y+py)*self.w+x+px)*4
                a = raw[s+3]
                for c in range(3):
                    self.data[i+c] = (raw[s+c]*a+ground[c]*(255-a)+127)//255

    def label(self, number, x, y):
        for n, ch in enumerate(str(number)):
            for j, bit in enumerate(DIGITS[int(ch)]):
                if bit == '1':
                    for sx in range(2):
                        for sy in range(2):
                            i = ((y+(j//3)*2+sy)*self.w+x+n*8+(j % 3)*2+sx)*4
                            self.data[i:i+3] = bytes((250, 196, 64))

    def save(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        write_png(OUT/name, self.w, self.h, bytes(self.data), 'RGBA')
        print(f'{name} {self.w}x{self.h}')


def sheet(name, old, arts, ids, zoom, grounds=(BLACK,), width=1600, real=True):
    """Each cell: id; enlarged old and new versions; the same at real size. One row per ground."""
    cells, x, y, line = [], 10, 10, 0
    for ident in ids:
        w, h = old[ident]['width'], old[ident]['height']
        n = 1+len(arts)
        k = zoom(max(w, h)) if callable(zoom) else zoom
        cw = n*(w*k+4)+(8+n*(w+4) if real else 0)
        ch = 16+len(grounds)*(h*k+4)
        if x+cw > width-10 and x > 10:
            x, y, line = 10, y+line+12, 0
        cells.append((ident, x, y, k))
        x, line = x+cw+26, max(line, ch)
    page = Page(width, y+line+10)
    for ident, cx, cy, k in cells:
        size = w, h = old[ident]['width'], old[ident]['height']
        page.label(ident, cx, cy)
        raws = [old[ident]['raw']]+[a[ident] for a in arts]
        for g, ground in enumerate(grounds):
            top = cy+16+g*(h*k+4)
            for n, raw in enumerate(raws):
                page.put(raw, size, cx+n*(w*k+4), top, k, ground)
                if real:
                    page.put(raw, size, cx+len(raws)*(w*k+4)+8+n*(w+4), top, 1, ground)
    page.save(name)


def overview(name, old, arts, ids, columns=15):
    """All lamps at real size: current, option A and option B as three blocks."""
    step = 58
    block = ((len(ids)+columns-1)//columns)*step+16
    sets = [{i: old[i]['raw'] for i in ids}]+arts
    page = Page(columns*step+14, len(sets)*block+10)
    for n, art in enumerate(sets):
        top = 10+n*block
        page.put(bytes(BLACK+(255,))*((columns*step)*(block-16)), (columns*step, block-16), 7, top, 1, BLACK)
        for k, i in enumerate(ids):
            page.put(art[i], (52, 52), 10+(k % columns)*step, top+3+k//columns*step, 1, BLACK)
    page.save(name)


def main():
    old = source()
    pins, warns, calls = map_pins(old), warnings(old), sos_icons(old)
    a, b = lamps_a(old), lamps_b(old)
    for art in (pins, warns, calls, a, b):
        for i, raw in art.items():
            if len(raw) != len(old[i]['raw']):
                raise ValueError(f'size differs: {i}')
    sheet('01_map_pins.png', old, [pins], PINS, lambda s: 5 if s <= 60 else 4, (BLACK, MAP))
    signs = [i for i in WARNINGS if i != 2288]
    sheet('02_warning_signs.png', old, [warns], signs, lambda s: 4 if s <= 60 else 3, (BLACK, MAP))
    sheet('03_tyre_info_background.png', old, [warns], [2288], 1, (BLACK,), width=2140, real=False)
    sheet('04_sos.png', old, [calls], SOS, lambda s: 5 if s <= 80 else 2, (BLACK,))
    for n in range(4):
        sheet(f'05_lamps_{n+1}.png', old, [a, b], LAMPS[n*27:(n+1)*27], 4, (BLACK,))
    overview('06_lamps_real_size.png', old, [a, b], LAMPS)


if __name__ == '__main__':
    main()
