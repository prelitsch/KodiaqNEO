#!/usr/bin/env python3
"""v7 "Classic CarPlay" design build on top of the v6 payload. Offline only; not packaged for the car.

Writes the skin payload, the start screen, the build report and before/after contact sheets.
The dog photo is a private local file in the git-ignored neoui_workspace/ folder.
"""
from collections import defaultdict
from colorsys import rgb_to_hsv
from math import atan2, ceil, cos, exp, hypot, pi, radians, sin, sqrt
from pathlib import Path
import csv
import hashlib
import json
import re
import sys
import zlib

sys.dont_write_bytecode = True

import canim
import floating_glass
import tile_art
import v5_controls
from mcf_inventory import parse, write_png
from build_verified_v3 import rebuild, record_with_pixels

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT/'neoui_build/v6/NeoUI_v6_skin3.mcf'
SOURCE_SHA1 = '2b15839ea2501818629979416e2e9336ddeec189'
OUT = PROJECT/'neoui_build/v7'
PREVIEW = PROJECT/'neoui_previews/v7'
DOG = PROJECT/'neoui_workspace/dog_source.png'
DOG_SHA1 = 'd2dc86e2b27e12bf5d4c511a2b4455d97fbfa021'
SPLASH_SOURCE = PROJECT/'neoui_build/splash/splash_B2_neoui.canim'
SPLASH_OUT = PROJECT/'neoui_build/splash/splash_v7_neoui.canim'

CARD = (28, 28, 30)
CARD2 = (44, 44, 46)
BUTTON = (58, 58, 60)
# State ladder: disabled is faintest, then normal, then selected, then pressed (both graphite highlights).
SELECTED = (82, 82, 90)
PRESSED = (92, 92, 98)
LIT_EDGE = .22      # soft light edge of a highlighted state
WHITE = (255, 255, 255)
ICON_INK = (242, 242, 247)


# ---------------------------------------------------------------- pixels

def blank(w, h):
    return bytearray(w*h*4)


def over(dst, i, rgb, a):
    """Straight alpha source-over of one pixel; a is 0..1."""
    if a <= 0:
        return
    a = min(a, 1.0)
    base = dst[i+3]/255
    out = a+base*(1-a)
    for c in range(3):
        dst[i+c] = int((rgb[c]*a+dst[i+c]*base*(1-a))/out+.5)
    dst[i+3] = int(out*255+.5)


def distance(x, y, box):
    """Signed distance of a point to a rounded rectangle (x0, y0, x1, y1, r)."""
    x0, y0, x1, y1, r = box
    qx = abs(x-(x0+x1)/2)-((x1-x0)/2-r)
    qy = abs(y-(y0+y1)/2)-((y1-y0)/2-r)
    return hypot(max(qx, 0), max(qy, 0))+min(max(qx, qy), 0)-r


def card(dst, w, box, rgb, alpha=1.0, edge=0.0, edge_rgb=WHITE, width=1.5):
    """Anti-aliased rounded rectangle with an inner edge line."""
    h = len(dst)//4//w
    x0, y0, x1, y1, _ = box
    for y in range(max(0, y0-1), min(h, y1+1)):
        for x in range(max(0, x0-1), min(w, x1+1)):
            d = distance(x+.5, y+.5, box)
            inside = max(0.0, min(1.0, .5-d))
            if not inside:
                continue
            i = (y*w+x)*4
            over(dst, i, rgb, alpha*inside)
            if edge:
                over(dst, i, edge_rgb, edge*inside*max(0.0, min(1.0, width+.5+d)))


# ---------------------------------------------------------------- background: soft horizon glow

def g(d, width):
    return exp(-(d/width)**2)


def horizon(width=1280, height=640):
    """The approved "softer" horizon: untinted base record and the glow record the car tints."""
    base, glow = blank(width, height), blank(width, height)
    for y in range(height):
        v = (y+.5)/height
        for x in range(width):
            u = (x+.5)/width
            d = v-(.735+.035*(2*u-1)**2)
            alpha = (.20*g(d, .0070)*g(u-.5, .36) +
                     .30*g(u-.5, .42)*exp(-abs(d)/(.130 if d < 0 else .065)) +
                     .100*g(u-.5, .70)*g(d, .30) +
                     .050*g(u-.5, .22)*g(v-.02, .22))
            k = g(u-.5, .55)*g(v-.74, .16)
            noise = ((x*1103515245+y*12345) >> 7 & 255)/256-.5     # dither against banding
            i = (y*width+x)*4
            base[i:i+4] = bytes((*(max(0, min(255, int(c+lift*k-(shade if d > 0 else 0)+.5+noise)))
                                   for c, lift, shade in zip((4, 6, 10), (8, 10, 16), (2, 2, 3))), 255))
            glow[i:i+4] = bytes((245, 245, 245, max(0, min(255, int(min(.40, alpha)*255+.5+noise)))))
    return base, glow


DOCK = (14, 548, 1266, 632, 30)     # the control bar painted into four backgrounds
ART = (732, 66, 1254, 526, 40)      # the cover frame painted into the player background


def backgrounds(old):
    base, glow = horizon()
    out = {i: bytes(base) for i in (2331, 2333)}
    out.update({i: bytes(glow) for i in (2330, 2332)})

    bar_base, bar_glow = bytearray(base), bytearray(glow)
    bar_glow[541*1280*4:] = bytes(len(bar_glow)-541*1280*4)
    card(bar_base, 1280, DOCK, CARD, edge=.09)
    out.update({2329: bytes(bar_base), 2341: bytes(bar_base), 2328: bytes(bar_glow), 2340: bytes(bar_glow)})

    player_base, player_glow = bytearray(base), bytearray(glow)
    card(player_base, 1280, ART, CARD, edge=.09)
    for y in range(ART[1], ART[3]):
        for x in range(ART[0], ART[2]):
            cover = max(0.0, min(1.0, .5-distance(x+.5, y+.5, ART)))
            player_glow[(y*1280+x)*4+3] = int(player_glow[(y*1280+x)*4+3]*(1-cover)+.5)
    source = old[2336]['raw']       # the speaker symbol painted into the background stays
    for y in range(360, 416):
        for x in range(1160, 1226):
            i = (y*1280+x)*4
            if source[i+3] and max(source[i:i+3]) > 16:
                for c in range(3):
                    player_base[i+c] = max(player_base[i+c], source[i+c]*source[i+3]//255)
    out.update({2336: bytes(player_base), 2335: bytes(player_glow)})
    return out


# ---------------------------------------------------------------- chrome: dock, plates, tiles, cards, popups, buttons

def plain(row, box, rgb, alpha=1.0, edge=0.0, edge_rgb=WHITE, width=1.5):
    out = blank(row['width'], row['height'])
    card(out, row['width'], box, rgb, alpha, edge, edge_rgb, width)
    return bytes(out)


def chrome(old):
    out = {}
    out[2095] = plain(old[2095], (14, 4, 1266, 88, 30), CARD, .94)
    out[2092] = plain(old[2092], (14, 4, 1266, 88, 30), (225, 225, 225), 0.0, .14, (225, 225, 225))
    out[2094] = plain(old[2094], (14, 4, 1266, 88, 30), CARD, 1.0, .09)
    out[2094] = bytes(v if n % 4 != 3 else 255 for n, v in enumerate(out[2094]))
    out[2094] = opaque_on(out[2094], (4, 7, 11))

    for i in (1712, 1713, 1714, 1719):
        out[i] = plain(old[i], (10, 10, 172, 82, 24), SELECTED, 1.0, LIT_EDGE)
    for i in (1715, 1716):
        out[i] = plain(old[i], (10, 10, 172, 82, 24), PRESSED, 1.0, LIT_EDGE)

    tile = (3, 3, 178, 178, 24)     # 25 px stretch insets
    out[1805] = plain(old[1805], tile, SELECTED, 1.0, LIT_EDGE)
    out[1806] = plain(old[1806], tile, PRESSED, 1.0, LIT_EDGE)
    out[1807] = plain(old[1807], tile, CARD2, 1.0, .09)
    out[1786] = plain(old[1786], (3, 3, 163, 163, 44), CARD2, 1.0, .09)
    out[1785] = plain(old[1785], (3, 3, 163, 163, 44), PRESSED, 1.0, LIT_EDGE)

    home = (3, 4, 404, 296, 40)
    base = bytearray(bytes((4, 6, 10, 255))*(407*300))
    card(base, 407, home, CARD, edge=.09)
    out[2127] = bytes(base)
    out[2126] = plain(old[2126], home, (225, 225, 225), 0.0, .16, (225, 225, 225))

    for i, box, rgb in ((1373, (2, 2, 74, 74, 20), CARD2), (1788, (2, 2, 168, 168, 40), CARD2),
                        (1559, (2, 2, 98, 98, 23), CARD2)):
        out[i] = plain(old[i], box, rgb, 1.0, .09)

    for i, box, rgb, alpha, edge, edge_rgb in (
            (1110, (1, 4, 47, 88, 22), BUTTON, 1.0, .09, WHITE),
            (1109, (1, 4, 47, 88, 22), PRESSED, 1.0, LIT_EDGE, WHITE),
            (1111, (1, 4, 47, 88, 22), CARD2, .45, .05, WHITE),
            (1131, (2, 4, 48, 90, 22), BUTTON, 1.0, .09, WHITE),
            (1132, (2, 4, 48, 90, 22), PRESSED, 1.0, LIT_EDGE, WHITE),
            (1133, (2, 4, 48, 90, 22), PRESSED, 1.0, LIT_EDGE, WHITE),
            (1134, (2, 4, 48, 90, 22), CARD2, .45, .05, WHITE)):
        out[i] = plain(old[i], box, rgb, alpha, edge, edge_rgb, 2)

    # v5 popup panels and square buttons: same geometry, neutral colours.
    for module in (floating_glass, v5_controls):
        module.POPUP_FILL, module.POPUP_EDGE = CARD2, (84, 84, 88)
    for i, box in v5_controls.POPUPS.items():
        out[i] = bytes(v5_controls.popup_panel(old[i], box))
    for i, (box, level, open_side) in v5_controls.BUTTONS.items():
        out[i] = bytes(v5_controls.button(old[i]['width'], old[i]['height'], box, level, open_side))
    for i, box in v5_controls.ENTRY_FIELD.items():
        out[i] = bytes(v5_controls.entry_field(old[i]['width'], old[i]['height'], box))
    return out


def opaque_on(raw, rgb):
    out = bytearray(bytes((*rgb, 255))*(len(raw)//4))
    for i in range(0, len(raw), 4):
        over(out, i, raw[i:i+3], raw[i+3]/255)
    return bytes(out)


# ---------------------------------------------------------------- highlighted states

# Pressed and selected records, paired with their siblings by catalog symbol (and the v5 tile_art table).
LIT_PRESSED = (173, 893, 894, 899, 920, 921, 963, 1135, 1540, 1561, 1566, 1709, 1721, 1800, 1803, 1830, 1930,
               1933, 1936, 1939, 1961, 2076, 2324)
LIT_SELECTED = (1560, 1565, 1802, 1929, 1932, 1935, 1938, 2323)
LIT_ROWS = (1118, 1125, 1128)       # pressed pills of the underline-frame buttons
FAINT = (1562,)                     # disabled plate that looked like its normal sibling

# normal (or None), highlighted states, disabled (or None)
STATE_GROUPS = (
    (1110, (1109,), 1111), (1131, (1132, 1133), 1134), (1707, (1712, 1713, 1714, 1715, 1716, 1719), None),
    (1807, (1805, 1806), None), (1786, (1785,), None), (1127, (1125,), 1126), (1130, (1128,), 1129),
    (1123, (1118,), 1124), (1119, (1118,), 1120), (1121, (1118,), 1122), (895, (893, 894), 896),
    (1931, (1929, 1930), None), (1934, (1932, 1933), None), (1937, (1935, 1936), None), (1940, (1938, 1939), None),
    (1801, (1800,), None), (1804, (1802, 1803), None), (1567, (1565, 1566), None), (1563, (1560, 1561), 1562),
    (174, (173,), None), (964, (963,), None), (922, (920,), None), (923, (921,), None), (1542, (1540,), 1541),
    (1710, (1709,), None), (1136, (1135,), None), (2077, (2076,), None), (2325, (2323, 2324), None),
)


def lift(row, rgb):
    """A graphite highlight in the record's own outline; white symbols of the v6 record are carried over."""
    w, h, raw = row['width'], row['height'], row['raw']
    x0, y0, x1, y1, r = outline(row)
    out = blank(w, h)
    card(out, w, (x0, y0, x1, y1, r), rgb, 1.0, LIT_EDGE)
    for y in range(y0+4, y1-4):
        for x in range(x0+4, x1-4):
            i = (y*w+x)*4
            cr, cg, cb, a = raw[i:i+4]
            if a > 150 and min(cr, cg, cb) > 140 and max(cr, cg, cb)-min(cr, cg, cb) < 30:
                over(out, i, raw[i:i+3], a/255)
    return out


def states(old):
    out = {i: lift(old[i], PRESSED) for i in LIT_PRESSED}
    out.update({i: lift(old[i], SELECTED) for i in LIT_SELECTED})
    tile_art.person(out[1800], old[1800])
    for i in LIT_ROWS:
        out[i] = plain(old[i], (3, 5, 47, 89, 22), PRESSED, 1.0, LIT_EDGE)
    for i in FAINT:
        x0, y0, x1, y1, r = outline(old[i])
        out[i] = plain(old[i], (x0, y0, x1, y1, r), CARD2, .45, .05)
    return {i: bytes(v) for i, v in out.items()}


def brightness(row, raw, box):
    """Mean luminance inside the highlight's box, composited on the dark background."""
    x0, y0, x1, y1 = box[:4]
    total = 0.0
    for y in range(y0, y1):
        for i in range((y*row['width']+x0)*4, (y*row['width']+x1)*4, 4):
            a = raw[i+3]/255
            total += sum(raw[i:i+3])/3*a+9*(1-a)
    return total/((x1-x0)*(y1-y0))


def check_states(old, pixels):
    """Every highlighted state is clearly lighter than normal and disabled; disabled is the faintest."""
    def level(i, box):
        return brightness(old[i], pixels.get(i, old[i]['raw']), box)
    table, failed = [], []
    for normal, lit, disabled in STATE_GROUPS:
        for i in lit:
            box = outline(dict(old[i], raw=pixels.get(i, old[i]['raw'])))
            base, value = level(normal, box), level(i, box)
            off = None if disabled is None else level(disabled, box)
            table.append((normal, i, disabled, round(base, 1), round(value, 1), None if off is None else round(off, 1)))
            if value < base+8 or (off is not None and value < off+8):
                failed.append(table[-1])
        # Line-only frames have almost no area, so their disabled order is checked for filled plates only.
        if off is not None and normal in (1110, 1131, 1563) and off > base-4:
            failed.append((normal, disabled, round(base, 1), round(off, 1)))
    if failed:
        raise ValueError(f'state brightness order: {failed}')
    return table


# ---------------------------------------------------------------- switches and radios

def disc(dst, w, cx, cy, r, rgb):
    for y in range(int(cy-r-1), int(cy+r+2)):
        for x in range(int(cx-r-1), int(cx+r+2)):
            if 0 <= x < w and 0 <= y < len(dst)//4//w:
                over(dst, (y*w+x)*4, rgb, max(0.0, min(1.0, r-hypot(x+.5-cx, y+.5-cy)+.5)))


def switch(row, state):
    """A 52 x 30 switch centred in the checkbox record (scaled for the large premium record)."""
    w, h = row['width'], row['height']
    k = 1.6 if w > 60 else 1.0
    left, top = round((w-52*k)/2), round((h-30*k)/2)
    out = blank(w, h)
    colour = dict(on=(48, 209, 88), off=(72, 72, 74), mixed=(42, 122, 64))[state]
    card(out, w, (left, top, left+round(52*k), top+round(30*k), round(15*k)), colour)
    if state == 'mixed':
        card(out, w, (round(w/2-15*k), round(h/2-2*k), round(w/2+15*k), round(h/2+2*k), round(2*k)), WHITE)
    else:
        disc(out, w, left+(37 if state == 'on' else 15)*k, top+15*k, 13*k, WHITE)
    return bytes(out)


def radio(row, on):
    w, h = row['width'], row['height']
    out = blank(w, h)
    cx, cy = w/2, h/2
    if on:
        disc(out, w, cx, cy, 18, (209, 209, 214))
        disc(out, w, cx, cy, 7, (28, 28, 30))
    else:
        for y in range(h):
            for x in range(w):
                over(out, (y*w+x)*4, (142, 142, 147), max(0.0, min(1.0, 2.0-abs(hypot(x+.5-cx, y+.5-cy)-17))))
    return bytes(out)


def controls(old):
    out = {598: switch(old[598], 'on'), 599: switch(old[599], 'off'), 600: switch(old[600], 'mixed'),
           1547: switch(old[1547], 'on'), 1548: switch(old[1548], 'off'),
           498: radio(old[498], False), 499: radio(old[499], True)}
    return out


# ---------------------------------------------------------------- menu icons: own line drawings on a 100 x 100 grid

def gear_path(teeth=8, outer=30, inner=23):
    points = []
    for n in range(teeth):
        a = 2*pi*n/teeth
        for offset, r in ((-.30, inner), (-.17, outer), (.17, outer), (.30, inner)):
            angle = a+offset*2*pi/teeth*1.25
            points.append(f'{50+r*cos(angle):.1f} {50+r*sin(angle):.1f}')
    return 'M'+'L'.join(points)+'Z'


def circle(cx, cy, r, ry=None):
    ry = ry or r
    return f'M{cx-r} {cy}a{r} {ry} 0 1 0 {2*r} 0a{r} {ry} 0 1 0 {-2*r} 0Z'


def box(x, y, w, h, r):
    return (f'M{x+r} {y}h{w-2*r}a{r} {r} 0 0 1 {r} {r}v{h-2*r}a{r} {r} 0 0 1 {-r} {r}h{-(w-2*r)}'
            f'a{r} {r} 0 0 1 {-r} {-r}v{-(h-2*r)}a{r} {r} 0 0 1 {r} {-r}Z')


# name: (stroked paths, filled paths)
GLYPHS = {
    'radio': (['M39 62a16 16 0 0 1 0-24M61 38a16 16 0 0 1 0 24M29.5 72a30 30 0 0 1 0-44M70.5 28a30 30 0 0 1 0 44'],
              [circle(50, 50, 5.5)]),
    'media': (['M39 66V30l34-7v35', 'M39 40l34-7', circle(31, 67, 9, 7.5), circle(65, 59, 9, 7.5)], []),
    'connect': ([circle(50, 50, 28), circle(50, 50, 12.5, 28), 'M22 50h56M27 35q23 8 46 0M27 65q23-8 46 0'], []),
    'smartlink': (['M44 68H26q-5 0-5-5V33q0-5 5-5h48q5 0 5 5v9', box(53, 48, 22, 32, 5), 'M31 77h13M62 73h4'], []),
    'phone': (['M34 23q3-2 5 1l8 12q2 3-1 6l-5 4q7 13 19 20l5-5q3-3 6-1l11 7q3 2 1 5-4 9-13 8C47 78 22 53 22 32q1-7 12-9z'], []),
    'car': (['M28 47l6-17q2-5 7-5h18q5 0 7 5l6 17', 'M27 47h46q6 1 6 8v14H21V55q0-7 6-8z',
             'M28 69v6M72 69v6M31 58h8M61 58h8'], []),
    'nav': (['M75 24L56 77q-2 4-4-1l-6-20q-1-2-3-3l-19-6q-5-2-1-4z'], []),
    'info': ([circle(50, 50, 28), 'M50 47v18'], [circle(50, 36, 3.8)]),
    'gear': ([gear_path(), circle(50, 50, 9)], []),
    'sound': (['M25 41h12l17-15v48L37 59H25Z', 'M64 39a16 16 0 0 1 0 22M72 30a28 28 0 0 1 0 40'], []),
    'pictures': ([box(22, 27, 56, 46, 8), 'M28 68l15-18 11 12 8-8 12 14'], [circle(62, 40, 5)]),
    'control': ([box(30, 20, 40, 60, 8), 'M45 72h10'], ['M43 37l18 11-18 11Z']),
    'climate': (['M50 22v56M26 36l48 28M26 64l48-28M43 25l7 7 7-7M43 75l7-7 7 7'
                 'M27 46l9-3-2-9M73 54l-9 3 2 9M34 66l2-9-9-3M66 34l-2 9 9 3'], []),
}
COLOURS = {
    'radio': ('8b4d58', '5a2d37'), 'media': ('7d4d79', '4f2f52'), 'connect': ('317873', '1d4c4b'),
    'smartlink': ('585b8c', '373960'), 'phone': ('42775a', '284d39'), 'car': ('5c6676', '38404d'),
    'nav': ('3d6b9b', '25456a'), 'info': ('8f6e42', '604727'), 'sound': ('8b5a48', '5a372c'),
    'gear': ('6b6b72', '45454b'), 'pictures': ('4f7a4a', '31502e'), 'control': ('7d4d79', '4f2f52'),
    'climate': ('3a7288', '25495a'),
}
# record id -> (glyph, pressed)
MENU = {}
for _first, _name in ((1808, 'radio'), (1810, 'info'), (1812, 'sound'), (1814, 'gear'), (1816, 'pictures'),
                      (1818, 'phone'), (1820, 'nav'), (1822, 'connect'), (1824, 'smartlink'), (1826, 'control'),
                      (1828, 'media'), (1832, 'climate'), (1834, 'smartlink'), (1836, 'car'), (1838, 'smartlink'),
                      (1840, 'smartlink')):
    MENU[_first], MENU[_first+1] = (_name, True), (_name, False)


def arc_points(x0, y0, rx, ry, large, sweep, x1, y1):
    """SVG elliptical arc (no axis rotation) as a polyline."""
    px, py = (x0-x1)/2, (y0-y1)/2
    scale = (px/rx)**2+(py/ry)**2
    if scale > 1:
        rx, ry = rx*sqrt(scale), ry*sqrt(scale)
    num = max(0.0, (rx*ry)**2-(rx*py)**2-(ry*px)**2)
    k = sqrt(num/((rx*py)**2+(ry*px)**2))*(-1 if large == sweep else 1)
    cxp, cyp = k*rx*py/ry, -k*ry*px/rx
    cx, cy = cxp+(x0+x1)/2, cyp+(y0+y1)/2
    start = atan2((py-cyp)/ry, (px-cxp)/rx)
    delta = atan2((-py-cyp)/ry, (-px-cxp)/rx)-start
    if sweep and delta < 0:
        delta += 2*pi
    elif not sweep and delta > 0:
        delta -= 2*pi
    steps = max(4, int(abs(delta)/radians(6)))
    return [(cx+rx*cos(start+delta*n/steps), cy+ry*sin(start+delta*n/steps)) for n in range(1, steps+1)]


def polylines(path):
    """The SVG path commands used above (M L H V C Q A Z, absolute and relative) as point lists."""
    tokens = re.findall(r'[A-Za-z]|-?(?:\d+\.?\d*|\.\d+)', path)
    count = dict(m=2, l=2, h=1, v=1, c=6, q=4, a=7, z=0)
    lines, current, x, y, i, command = [], [], 0.0, 0.0, 0, ''
    while i < len(tokens):
        if tokens[i].isalpha():
            command = tokens[i]
            i += 1
        kind, rel = command.lower(), command.islower()
        v = [float(t) for t in tokens[i:i+count[kind]]]
        i += count[kind]
        ox, oy = (x, y) if rel else (0.0, 0.0)
        if kind == 'z':
            current.append(current[0])
            x, y = current[0]
            continue
        if kind == 'm':
            if current:
                lines.append(current)
            x, y = ox+v[0], oy+v[1]
            current = [(x, y)]
            command = 'l' if rel else 'L'
            continue
        if kind == 'l':
            x, y = ox+v[0], oy+v[1]
            current.append((x, y))
        elif kind == 'h':
            x = ox+v[0]
            current.append((x, y))
        elif kind == 'v':
            y = oy+v[0]
            current.append((x, y))
        elif kind in 'cq':
            p = [(x, y)]+[(ox+v[n], oy+v[n+1]) for n in range(0, len(v), 2)]
            for step in range(1, 17):
                t = step/16
                q = p
                while len(q) > 1:
                    q = [(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t) for a, b in zip(q, q[1:])]
                current.append(q[0])
            x, y = p[-1]
        else:
            rx, ry, _, large, sweep, ex, ey = v
            ex, ey = ox+ex, oy+ey
            current += arc_points(x, y, rx, ry, int(large), int(sweep), ex, ey)
            x, y = ex, ey
    if current:
        lines.append(current)
    return lines


def draw_glyph(dst, w, name, cx, cy, size, rgb, width=4.6):
    k = size/100
    stroked, filled = GLYPHS[name]

    def place(paths):
        return [[(cx+(x-50)*k, cy+(y-50)*k) for x, y in line] for path in paths for line in polylines(path)]

    lines, shapes = place(stroked), place(filled)
    segments = [(a, b) for line in lines+shapes for a, b in zip(line, line[1:])]
    half = width*k/2
    near = {}
    for (ax, ay), (bx, by) in segments:
        dx, dy = bx-ax, by-ay
        length = dx*dx+dy*dy or 1e-9
        for y in range(int(min(ay, by)-half-1), int(max(ay, by)+half+2)):
            for x in range(int(min(ax, bx)-half-1), int(max(ax, bx)+half+2)):
                t = max(0.0, min(1.0, ((x+.5-ax)*dx+(y+.5-ay)*dy)/length))
                cover = half+.5-hypot(x+.5-ax-t*dx, y+.5-ay-t*dy)
                if cover > near.get((x, y), 0.0):
                    near[x, y] = min(1.0, cover)
    for shape in shapes:
        xs, ys = [p[0] for p in shape], [p[1] for p in shape]
        edges = list(zip(shape, shape[1:]+shape[:1]))
        for y in range(int(min(ys)), ceil(max(ys))):
            for x in range(int(min(xs)), ceil(max(xs))):
                hit = 0
                for sy in range(4):
                    for sx in range(4):
                        px, py = x+(sx+.5)/4, y+(sy+.5)/4
                        hit += sum((a[1] > py) != (b[1] > py) and px < a[0]+(py-a[1])*(b[0]-a[0])/(b[1]-a[1])
                                   for a, b in edges) % 2
                near[x, y] = max(near.get((x, y), 0.0), hit/16)
    for (x, y), cover in sorted(near.items()):
        over(dst, (y*w+x)*4, rgb, cover)


def menu_icon(row, name, pressed):
    w, h, size = row['width'], row['height'], 140
    left, top = (w-size)//2, (h-size)//2
    shape = (left, top, left+size, top+size, round(size*.27))
    upper, lower = (tuple(bytes.fromhex(c)) for c in COLOURS[name])
    out = blank(w, h)
    for y in range(top, top+size):
        t = (y+.5-top)/size
        fill = [int(a+(b-a)*t+.5) for a, b in zip(upper, lower)]
        shine = .28+(.05-.28)*t*2 if t < .5 else .05+(.10-.05)*(t-.5)*2
        for x in range(left, left+size):
            d = distance(x+.5, y+.5, shape)
            inside = max(0.0, min(1.0, .5-d))
            if inside:
                i = (y*w+x)*4
                over(out, i, fill, inside)
                over(out, i, WHITE, shine*inside*max(0.0, min(1.0, 2.0+d)))
                if pressed:
                    over(out, i, WHITE, .22*inside)
                    over(out, i, WHITE, .80*inside*max(0.0, min(1.0, 3.5+d)))
    draw_glyph(out, w, name, left+size/2, top+size/2, size, ICON_INK)
    return bytes(out)


# ---------------------------------------------------------------- neutral accent on everything else

# Never touched: warnings, safety, status, map and guidance art, sources, covers, flags, gauges, pictures.
KEEP_SYMBOLS = ('MNVR', 'N_ARROW', 'CROSSHAIR', 'CURRENT_CAR_POSITION', 'LONGPRESS', 'FLAGS_', 'SPECIAL_NO_SCALE_TEST',
                'STATUS', 'WARN', 'PREMIUM_CAR_OIL', 'THINK_BLUE', 'OFFROAD', 'SPORT_', 'CLOCK_OFF', 'UGDO',
                'CAPACITY', 'GESTURES', 'TYRE', 'RKA', 'PDC', 'ASSIST', 'SOURCE', 'BLUETOOTH', 'BT_AUDIO', 'USB',
                'SDCARD', 'COVER_', 'NOT_AVAILABLE', 'DEFAULT', 'PLACEHOLDER', 'JUKEBOX', 'COMPASS', 'BATTERY', 'ETRAK',
                'DYNAUDIO', 'MAP_STARTUP', 'LOADING_NAVI', 'TESTMODE')
KEEP_IDS = (1772, 1782)     # Bluetooth cover tiles
DOG_RECORDS = {1754: 'fill', 1723: 'fill', 1758: 'fill', 1919: 'stand', 2134: 'stand'}


def accent(raw, is_chrome):
    """Move the cyan accent to neutral graphite; luminance, alpha ranking and shape are kept."""
    out = bytearray(raw)
    count = 0
    cache = {}
    for i in range(0, len(raw), 4):
        key = raw[i:i+4]
        if key not in cache:
            r, gr, b, a = key
            hue, saturation, _ = rgb_to_hsv(r/255, gr/255, b/255)
            new = None
            if a and 170 <= hue*360 <= 205 and saturation > .12 and max(r, gr, b)-min(r, gr, b) > 18:
                if is_chrome and a < 170:       # translucent selection and pressed fills
                    new = bytes((120, 120, 132, min(255, a*9//5)))
                else:
                    light = (r*54+gr*183+b*19) >> 8
                    new = bytes((light, light, min(255, light+5), a))
            cache[key] = new
        if cache[key] is not None:
            out[i:i+4] = cache[key]
            count += a_visible(key)
    return bytes(out), count


def a_visible(pixel):
    return 1 if pixel[3] > 20 else 0


def difference(a, b):
    return sum(abs(x-y) for x, y in zip(a, b))/len(a)


def neutralise(old, symbols, keep, done):
    """Recolour the remaining accented records, never merging two states that looked different."""
    out = {}
    for i, row in sorted(old.items()):
        names = ' '.join(sorted(symbols[i]))
        if i in keep or i in done or row['mode'] != '0x1104' or any(k in names for k in KEEP_SYMBOLS):
            continue
        is_chrome = names.startswith(('BUTTONS', 'BACKGROUNDS')) and not any(k in names for k in ('PROGRESSBAR', 'SCROLLBAR'))
        if (row['width'], row['height']) == (1280, 640):
            continue
        raw, count = accent(row['raw'], is_chrome)
        if count > 8 and count >= .03*sum(a > 20 for a in row['raw'][3::4]):    # a real accent, not stray pixels
            out[i] = raw
    # A recoloured state must stay as distinct from its sibling states as it was.
    families = defaultdict(list)
    for i, row in old.items():
        for name in symbols[i]:
            stem = re.sub(r'_(PRESSED|SELECTED|NORMAL|DISABLED|ACTIVE|INACTIVE)', '', re.sub(r'(_PNG\w*|_[0-9]+[A-Z]?)+$', '', name))
            families[stem, row['width'], row['height']].append(i)
    reverted = set()
    for members in families.values():
        members = sorted(set(members))
        if len(members) > 40:       # animation frames, not states
            continue
        for n, a in enumerate(members):
            for b in members[n+1:]:
                if not ({a, b} & set(out)) or {a, b} & done:
                    continue
                before = difference(old[a]['raw'], old[b]['raw'])
                after = difference(out.get(a, old[a]['raw']), out.get(b, old[b]['raw']))
                if before > 1.0 and after < .35*before:
                    reverted.update({a, b} & set(out))
    return {i: raw for i, raw in out.items() if i not in reverted}, sorted(reverted)


# ---------------------------------------------------------------- dog photo

def resize(src, size):
    """Square RGBA resize, 3x3 supersampled bilinear on premultiplied colour."""
    w, h, px = src

    def sample(x, y):
        x, y = min(max(x, 0), w-1), min(max(y, 0), h-1)
        x0, y0 = int(x), int(y)
        total = [0.0]*4
        for yy, ky in ((y0, 1-(y-y0)), (min(y0+1, h-1), y-y0)):
            for xx, kx in ((x0, 1-(x-x0)), (min(x0+1, w-1), x-x0)):
                i, k = (yy*w+xx)*4, kx*ky
                a = px[i+3]*k
                for c in range(3):
                    total[c] += px[i+c]*a
                total[3] += a
        return total

    result = bytearray(size*size*4)
    for y in range(size):
        for x in range(size):
            total = [0.0]*4
            for j in (1, 3, 5):
                for i in (1, 3, 5):
                    s = sample((x+i/6)*w/size-.5, (y+j/6)*h/size-.5)
                    total = [a+b for a, b in zip(total, s)]
            a = total[3]
            if a:
                result[(y*size+x)*4:(y*size+x)*4+4] = bytes([int(total[c]/a+.5) for c in range(3)]+[int(a/9+.5)])
    return size, size, bytes(result)


def enlarge(src, size):
    """Catmull-Rom enlargement on premultiplied colour."""
    w, _, px = src

    def weights(t):
        return (((-t+2)*t-1)*t/2, ((3*t-5)*t*t+2)/2, ((-3*t+4)*t+1)*t/2, (t-1)*t*t/2)
    taps = []
    for i in range(size):
        x = (i+.5)*w/size-.5
        first = int(x//1)
        taps.append([(min(max(first+n-1, 0), w-1), k) for n, k in enumerate(weights(x-first))])
    out = bytearray(size*size*4)
    for y in range(size):
        for x in range(size):
            r = gr = b = a = 0.0
            for yy, ky in taps[y]:
                for xx, kx in taps[x]:
                    i = (yy*w+xx)*4
                    k = kx*ky*px[i+3]
                    r += px[i]*k
                    gr += px[i+1]*k
                    b += px[i+2]*k
                    a += k
            if a > 1:
                out[(y*size+x)*4:(y*size+x)*4+4] = bytes(max(0, min(255, int(v+.5))) for v in (r/a, gr/a, b/a, a))
    return size, size, bytes(out)


def soften(dog, side=16, bottom=22):
    """Remove the faint alpha fringe and the stray last column, then fade the three cut edges."""
    w, h, px = dog
    out = bytearray(px)
    for y in range(h):
        for x in range(w):
            i = (y*w+x)*4+3
            a = max(0, out[i]-24)*255/231
            if x == 0 or x >= w-2:
                a = 0
            for d, reach in ((x-1, side), (w-3-x, side), (h-1-y, bottom)):
                t = min(1.0, max(0.0, (d+1)/reach))
                a *= t*t*(3-2*t)
            out[i] = int(a+.5)
    return w, h, bytes(out)


def outline(record):
    """Card outline of a record: bounding box and corner radius of its plate."""
    w, h, raw = record['width'], record['height'], record['raw']
    solid = [(i % w, i//w) for i in range(w*h) if raw[i*4+3] > 12]
    if solid:
        x0, x1 = min(p[0] for p in solid), max(p[0] for p in solid)+1
        y0, y1 = min(p[1] for p in solid), max(p[1] for p in solid)+1
        if len(solid) > .8*(x1-x0)*(y1-y0):
            d = 0
            while d < (x1-x0)//2 and raw[((y0+d)*w+x0+d)*4+3] <= 12:
                d += 1
            return x0, y0, x1, y1, min(round(d/.2929), (min(x1-x0, y1-y0))//4)
    return 1, 1, w-1, h-1, max(8, min(w, h)//10)


def dog_card(record, dog, mode):
    """A card in the record's own shape with the photo standing on its bottom edge, at most 1.2x."""
    w, h = record['width'], record['height']
    shape = outline(record)
    x0, y0, x1, y1, radius = shape
    cw, ch = x1-x0, y1-y0
    large = mode != 'fill'
    size = min(int(dog[0]*1.2), int(ch*.82)) if large else min(cw, ch)
    left, top = x0+(cw-size)//2, y1-size
    glow_y = top+size*.42

    def cover(x, y, b):
        if not (b[0] <= x+.5 <= b[2] and b[1] <= y+.5 <= b[3]):
            return 0.0
        dx, dy = max(b[0]+b[4]-x-.5, x+.5-(b[2]-b[4]), 0), max(b[1]+b[4]-y-.5, y+.5-(b[3]-b[4]), 0)
        if not (dx or dy):
            return 1.0
        return max(0.0, min(1.0, b[4]-hypot(dx, dy)+.5))

    out = blank(w, h)
    for y in range(h):
        t = (y-y0)/max(1, ch)
        for x in range(w):
            k = cover(x, y, shape)
            if not k:
                continue
            light = exp(-((hypot(x-(x0+cw/2), y-glow_y))/(size*.62))**2)
            rgb = [int(a-b*t+c*light) for a, b, c in ((50, 26, 34), (57, 30, 38), (68, 36, 46))]
            edge = k-cover(x, y, (x0+1.5, y0+1.5, x1-1.5, y1-1.5, max(0, radius-1.5)))
            over(out, (y*w+x)*4, rgb, k)
            if edge > 0:
                over(out, (y*w+x)*4, WHITE, edge*(.30-.20*t))
    source = soften(dog, side=max(6, size//16), bottom=1) if large else soften(dog, side=4, bottom=1)
    picture = (enlarge if size > dog[0] else resize)(source, size)[2]
    for y in range(size):
        for x in range(size):
            i = (y*size+x)*4
            X, Y = left+x, top+y
            if picture[i+3] and 0 <= X < w and 0 <= Y < h:
                over(out, (Y*w+X)*4, picture[i:i+3], picture[i+3]/255*cover(X, Y, shape))
    return bytes(out)


# ---------------------------------------------------------------- start screen: B2 with the dog bottom left

def splash(dog):
    """Paint the 192 px cut-out into the two opaque background images of B2; program and sizes stay."""
    _, _, model = canim.load(SPLASH_SOURCE)
    images = list(model['images'])
    canvas = bytearray(images[0][2]+images[6][2])
    size, left = min(192, dog[0]), 36
    picture = resize(soften(dog), size)[2]
    for y in range(size):
        for x in range(size):
            i = (y*size+x)*4
            a = picture[i+3]/255
            j = ((640-size+y)*1280+left+x)*4
            for c in range(3):
                canvas[j+c] = int(canvas[j+c]+(picture[i+c]-canvas[j+c])*a+.5)
    images[0] = (1280, 490, bytes(canvas[:1280*490*4]))
    images[6] = (1280, 150, bytes(canvas[1280*490*4:]))
    result = dict(model, images=images)
    return zlib.compress(canim.build(result), canim.ZLIB_LEVEL), result


def check_splash(blob):
    _, raw, before = canim.load(SPLASH_SOURCE)
    SPLASH_OUT.write_bytes(blob)
    if not all(canim.roundtrip(SPLASH_OUT)[:2]):
        raise ValueError('start screen does not round trip')
    _, new_raw, after = canim.load(SPLASH_OUT)
    changed = [n for n, (a, b) in enumerate(zip(before['images'], after['images'])) if a != b]
    if changed != [0, 6] or len(raw) != len(new_raw) or len(before['images']) != len(after['images']):
        raise ValueError(f'unexpected start screen change {changed}')
    if [i[:2] for i in before['images']] != [i[:2] for i in after['images']]:
        raise ValueError('start screen image sizes differ')
    if {k: v for k, v in before.items() if k != 'images'} != {k: v for k, v in after.items() if k != 'images'}:
        raise ValueError('start screen program differs')


# ---------------------------------------------------------------- contact sheets

def sheet(path, ids, old, pixels, cell, columns):
    """Before (left) and after (right) of each record on a dark grey ground, in id order."""
    pair = cell*2+4
    width, rows = columns*(pair+8), (len(ids)+columns-1)//columns
    height = rows*(cell+8)
    canvas = bytearray(bytes((24, 26, 30, 255))*(width*height))
    for n, i in enumerate(ids):
        w, h = old[i]['width'], old[i]['height']
        step = max(1, ceil(w/cell), ceil(h/cell))
        for side, raw in enumerate((old[i]['raw'], pixels[i])):
            ox, oy = (n % columns)*(pair+8)+4+side*(cell+4), (n//columns)*(cell+8)+4
            for y in range(cell):
                canvas[((oy+y)*width+ox)*4:((oy+y)*width+ox+cell)*4] = bytes((60, 66, 76, 255))*cell
            for y in range(h//step):
                for x in range(w//step):
                    k = (y*step*w+x*step)*4
                    a = raw[k+3]
                    if a:
                        d = ((oy+y)*width+ox+x)*4
                        for c in range(3):
                            canvas[d+c] = (raw[k+c]*a+canvas[d+c]*(255-a))//255
    write_png(path, width, height, bytes(canvas), 'RGBA')


# ---------------------------------------------------------------- build

def symbol_table():
    symbols = defaultdict(set)
    with (PROJECT/'neoui_reports/RESOLVED_RESOURCE_MAP.csv').open(encoding='utf-8') as f:
        for row in csv.DictReader(f):
            if row['symbol']:
                symbols[int(row['mcf_id'])].add(row['symbol'])
    return symbols


def protected():
    v4 = json.loads((PROJECT/'neoui_reports/V4_BUILD.json').read_text(encoding='utf-8'))
    v5 = json.loads((PROJECT/'neoui_reports/V5_BUILD.json').read_text(encoding='utf-8'))['groups']
    return set(v5['safety']) | set(v4['status_icons']) | set(v4['source_icons']) | set(v5['pictures']) | set(KEEP_IDS)


def artwork(old, dog):
    """id -> new pixels and group name -> ids."""
    symbols, keep = symbol_table(), protected()
    groups = {'backgrounds': backgrounds(old), 'chrome': chrome(old), 'switches_and_radios': controls(old),
              'menu_icons': {i: menu_icon(old[i], name, pressed) for i, (name, pressed) in MENU.items()},
              'dog_placeholders': {i: dog_card(old[i], dog, mode) for i, mode in DOG_RECORDS.items()},
              'highlight_states': states(old)}
    done = {i for group in groups.values() for i in group}
    if done != set().union(*groups.values()) or len(done) != sum(map(len, groups.values())):
        raise ValueError('records drawn twice')
    neutral, reverted = neutralise(old, symbols, keep, done)
    groups['neutral_accent'] = neutral
    pixels = {i: raw for group in groups.values() for i, raw in group.items() if raw != old[i]['raw']}
    if set(pixels) & keep:
        raise ValueError(f'protected records changed: {sorted(set(pixels) & keep)}')
    check_states(old, pixels)
    return pixels, {name: sorted(i for i in group if i in pixels) for name, group in groups.items()}, reverted


def load_dog():
    if hashlib.sha1(DOG.read_bytes()).hexdigest() != DOG_SHA1:
        raise ValueError('unexpected dog photo')
    return canim.read_png(DOG)


def main():
    blob = SOURCE.read_bytes()
    if hashlib.sha1(blob).hexdigest() != SOURCE_SHA1:
        raise ValueError('source is not the v6 payload')
    data, rows = parse(SOURCE)
    old = {r['id']: r for r in rows}
    dog = load_dog()

    pixels, groups, reverted = artwork(old, dog)
    result = rebuild(data, rows, {i: record_with_pixels(old[i], raw) for i, raw in pixels.items()})
    again = artwork(old, dog)[0]
    if rebuild(data, rows, {i: record_with_pixels(old[i], raw) for i, raw in again.items()}) != result:
        raise ValueError('rebuild is not deterministic')

    OUT.mkdir(parents=True, exist_ok=True)
    candidate = OUT/'NeoUI_v7_skin3.mcf'
    candidate.write_bytes(result)
    _, new_rows = parse(candidate)
    new = {r['id']: r for r in new_rows}
    changed = sorted(i for i in old if new[i]['record'] != old[i]['record'])
    if [r['id'] for r in new_rows] != [r['id'] for r in rows] or changed != sorted(pixels):
        raise ValueError('unexpected record changes')
    if any(new[i]['raw'] != pixels[i] or any(new[i][k] != old[i][k] for k in ('width', 'height', 'mode', 'flags'))
           for i in changed):
        raise ValueError('pixels or geometry differ')
    if rebuild(result, new_rows, {i: old[i]['record'] for i in changed}) != blob:
        raise ValueError('restore to v6 is not byte exact')

    screen = splash(dog)[0]
    if splash(dog)[0] != screen:
        raise ValueError('start screen is not deterministic')
    check_splash(screen)

    PREVIEW.mkdir(parents=True, exist_ok=True)
    sizes = {'backgrounds': (320, 2), 'chrome': (182, 4), 'switches_and_radios': (110, 4),
             'menu_icons': (236, 3), 'dog_placeholders': (428, 1), 'neutral_accent': (80, 8),
             'highlight_states': (182, 4)}
    for name, ids in groups.items():
        cell, columns = sizes[name]
        pages = [ids[n:n+160] for n in range(0, len(ids), 160)]
        for n, page in enumerate(pages):
            suffix = f'_{n+1}' if len(pages) > 1 else ''
            sheet(PREVIEW/f'{name}{suffix}.png', page, old, pixels, cell, columns)

    report = dict(status='OFFLINE BUILD; NOT PACKAGED FOR THE CAR', source_sha1=SOURCE_SHA1,
                  bytes=len(result), sha1=hashlib.sha1(result).hexdigest(),
                  sha256=hashlib.sha256(result).hexdigest(), records=len(new_rows), changed=changed,
                  groups=groups, restore_to_v6_exact=True)
    (PROJECT/'neoui_reports/V7_BUILD.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print({k: v for k, v in report.items() if k not in ('changed', 'groups')})
    print('changed', len(changed), {k: len(v) for k, v in groups.items()})
    print('kept distinct (not recoloured):', reverted)
    print('start screen', len(screen), hashlib.sha1(screen).hexdigest(), hashlib.sha256(screen).hexdigest())


if __name__ == '__main__':
    main()
