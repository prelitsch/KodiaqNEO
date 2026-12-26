#!/usr/bin/env python3
"""v5 glass replacements for the old green highlights and glossy tiles. Editable master.

Each picture keeps its size and the outline of the original. Green that carries meaning (turn
arrows, call, battery, checkmarks, assist and eco symbols, flags) is not listed here.
"""
from floating_glass import ICE, WHITE, blank, over, panel

CORNER = 8
STATES = {'normal': (WHITE, 30, 16, WHITE, 70),
          'selected': (ICE, 52, 30, ICE, 235),
          'pressed': (ICE, 110, 80, ICE, 210)}
# Highlights without a picture of their own.
FRAMES = (173, 893, 894, 899, 920, 921, 963, 1540, 1709, 1721, 1961)
PLAIN = {1560: 'selected', 1561: 'pressed', 1562: 'normal', 1563: 'normal', 1564: 'normal',
         1565: 'selected', 1566: 'pressed', 1567: 'normal', 1802: 'selected', 1803: 'pressed',
         1804: 'normal', 1960: 'normal'}
PEOPLE = {1800: 'pressed', 1801: 'normal'}
# Tiles with a light symbol that is carried over: music genres and the destination tiles.
SYMBOLS = {i: state for first in (1929, 1932, 1935, 1938)
           for i, state in zip(range(first, first+3), ('selected', 'pressed', 'normal'))}
SYMBOLS.update({1830: 'pressed', 1831: 'normal'})
LINES = 1738


def outline(row):
    """Box of the visible part, ignoring soft shadows."""
    w, h, raw = row['width'], row['height'], row['raw']
    xs = [k//4 % w for k in range(0, len(raw), 4) if raw[k+3] > 150]
    ys = [k//4//w for k in range(0, len(raw), 4) if raw[k+3] > 150]
    return min(xs), min(ys), max(xs)+1, max(ys)+1


def tile(row, state):
    w, h = row['width'], row['height']
    x0, y0, x1, y1 = outline(row)
    rgb, top, bottom, edge_rgb, edge = STATES[state]
    out = blank(w, h)
    panel(out, w, (x0, y0, x1, y1, CORNER), rgb, top, bottom, border=edge, border_rgb=edge_rgb)
    return out


def carry_symbol(out, row):
    """Copy the light grey symbol; the green frame and the dim gloss stay behind."""
    w, raw = row['width'], row['raw']
    x0, y0, x1, y1 = outline(row)
    for y in range(y0+10, y1-10):
        for x in range(x0+10, x1-10):
            i = (y*w+x)*4
            r, g, b, a = raw[i:i+4]
            light = (r+g+b)//3
            if a > 150 and light > 150 and max(r, g, b)-min(r, g, b) < 30:
                over(out, i, (r, g, b), min(255, (light-150)*5))


def person(out, row):
    w = row['width']
    x0, y0, x1, y1 = outline(row)
    cx, size = (x0+x1)//2, x1-x0
    head, top = size//6, y0+size//6
    panel(out, w, (cx-head, top, cx+head, top+2*head+6, head), WHITE, 70)
    half, neck = size//3, top+2*head+14
    panel(out, w, (cx-half, neck, cx+half, y1-12, size//6), WHITE, 70)


def lines(row):
    """The two list lines around a selected entry."""
    w, raw = row['width'], row['raw']
    out = bytearray(raw)
    for k in range(0, len(raw), 4):
        if raw[k+3]:
            out[k:k+3] = bytes(ICE)
    return out


def tiles(old):
    """old: id -> record. Returns id -> new pixels."""
    out = {i: tile(old[i], 'pressed') for i in FRAMES if i != 1960}
    out.update({i: tile(old[i], state) for i, state in PLAIN.items()})
    for i, state in PEOPLE.items():
        out[i] = tile(old[i], state)
        person(out[i], old[i])
    for i, state in SYMBOLS.items():
        out[i] = tile(old[i], state)
        carry_symbol(out[i], old[i])
    out[LINES] = lines(old[LINES])
    return {i: bytes(v) for i, v in out.items()}
