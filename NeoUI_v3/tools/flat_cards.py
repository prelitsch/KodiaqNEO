#!/usr/bin/env python3
"""v5 HOME style H1: square cards, edge to edge beside the map. Editable master.

Picture sizes stay as they are. The square tiles and the Bluetooth cover are also used by other
screens, so their new corners show there too.
"""
from math import exp

from floating_glass import ICE, NEUTRAL, WHITE, blank, over, panel, strokes

HOME = (0, 4, 407, 300, 0)    # inside the 407 x 300 picture: left, top, right, bottom, radius
CORNER = 4                    # tiles inside the cards
BASE = (5, 8, 12, 255)
# Popup and system buttons (P1). The car draws their label in white, so the fill stays dark enough
# to read it. Left and right 24 px are not stretched, so the radius stays inside them.
BUTTON = (2, 6, 46, 86, 18)
BUTTONS = {1110: ((16, 128, 158), 255, ICE, 190),    # normal
           1109: ((24, 164, 196), 255, WHITE, 230),  # pressed
           1111: ((52, 66, 76), 200, WHITE, 40)}     # disabled


def home_panel():
    w, h = 407, 300
    base = blank(w, h, BASE)
    panel(base, w, HOME, WHITE, 16, 7, border=52, width=0.6)
    mask = blank(w, h)
    panel(mask, w, HOME, NEUTRAL, 255)
    light = blank(w, h)
    for y in range(h):
        for x in range(w):
            a = exp(-(((x-70)/200)**2+((y-40)/165)**2)*2.2)*0.55
            b = exp(-(((x-345)/190)**2+((y-245)/135)**2)*2.2)*0.40
            dither = ((x*7+y*13) % 16)/16-0.47
            over(light, (y*w+x)*4, NEUTRAL,
                 max(0, round((1-(1-a)*(1-b))*mask[(y*w+x)*4+3]*0.75+dither)))
    panel(light, w, HOME, NEUTRAL, 0, border=60, width=0.6)
    return base, light


def cover_tile(w, h, rgb):
    out = blank(w, h)
    panel(out, w, (3, 3, w-3, h-3, CORNER), WHITE, 30, 18, border=70)
    cx, cy, s = w/2, h/2, 2.5
    path = [(cx+x*s, cy+y*s) for x, y in [(-9, -9), (9, 9), (0, 18), (0, -18), (9, -9), (-9, 9)]]
    strokes(out, w, list(zip(path, path[1:])), rgb, 4.6)
    return out


def cards(old):
    """old: id -> record. Returns id -> new pixels."""
    out = {}
    out[2127], out[2126] = home_panel()
    for i, rgb in ((1772, WHITE), (1782, (125, 140, 153))):
        out[i] = cover_tile(old[i]['width'], old[i]['height'], rgb)
    for i, fill, edge, rgb in ((1786, 34, 80, WHITE), (1785, 104, 210, ICE)):
        w, h = old[i]['width'], old[i]['height']
        out[i] = blank(w, h)
        panel(out[i], w, (3, 3, w-3, h-3, CORNER), rgb, fill, fill//3, border=edge)
    w, h = old[1135]['width'], old[1135]['height']
    out[1135] = blank(w, h)
    panel(out[1135], w, (1, 4, w-1, h-4, CORNER), ICE, 62, 42, border=150)
    for i, (rgb, fill, edge_rgb, edge) in BUTTONS.items():
        w, h = old[i]['width'], old[i]['height']
        out[i] = blank(w, h)
        panel(out[i], w, BUTTON, rgb, fill, fill, border=edge, border_rgb=edge_rgb)
    return {i: bytes(v) for i, v in out.items()}
