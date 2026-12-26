#!/usr/bin/env python3
"""Before/after contact sheets for the v5 leftover passes, written to neoui_previews/v5/leftovers/."""
from pathlib import Path

from mcf_inventory import parse, write_png

PROJECT = Path(__file__).resolve().parents[1]
OUT = PROJECT/'neoui_previews/v5/leftovers'
DARK, LIGHT, PAGE = (14, 20, 29), (222, 220, 210), (46, 52, 60)

# 3 x 5 digits for the id labels.
DIGITS = ('111101101101111', '010110010010111', '111001111100111', '111001111001111', '101101111001001',
          '111100111001111', '111100111101111', '111001001001001', '111101111101111', '111101111001111')


def source():
    _, rows = parse(PROJECT/'neoui_build/v4/NeoUI_v4_skin3.mcf')
    return {r['id']: r for r in rows}


def bounds(width, raws):
    at = [k//4 for raw in raws for k in range(0, len(raw), 4) if raw[k+3] > 12]
    xs, ys = [i % width for i in at], [i//width for i in at]
    return min(xs), min(ys), max(xs)+1, max(ys)+1


def sheet(name, old, new, ids=None, light=False, width=1600, zoom=None, crops=None):
    """Each cell: id, before, after on the dark background; light=True repeats the pair on a light map."""
    ids = sorted(new) if ids is None else ids
    grounds = (DARK, LIGHT) if light else (DARK,)
    cells, x, y, line = [], 8, 8, 0
    for ident in ids:
        record = old[ident]
        box = (crops or {}).get(ident) or bounds(record['width'], (record['raw'], new[ident]))
        w, h = box[2]-box[0], box[3]-box[1]
        big = max(w, h)
        k = zoom or (6 if big <= 30 else 4 if big <= 60 else 3 if big <= 100 else 2 if big <= 200 else 1)
        step = 1
        while w*k//step*2+8 > width-16:
            step += 1
        dw, dh = w*k//step, h*k//step
        stacked = dw*2+8 > width//2 and light
        cw = dw*2+4 if (stacked or not light) else dw*4+12
        ch = (dh*2+4 if stacked else dh)+14
        if x+cw > width-8:
            x, y, line = 8, y+line+10, 0
        cells.append((ident, x, y, box, k, step, dw, dh, stacked))
        x, line = x+cw+18, max(line, ch)
    height = y+line+10
    page = bytearray(bytes(PAGE+(255,))*(width*height))

    def put(px, py, rgb, a):
        i = (py*width+px)*4
        for c in range(3):
            page[i+c] = (rgb[c]*a+page[i+c]*(255-a)+127)//255

    for ident, cx, cy, box, k, step, dw, dh, stacked in cells:
        for n, ch in enumerate(str(ident)):
            for j, bit in enumerate(DIGITS[int(ch)]):
                if bit == '1':
                    for sx in range(2):
                        for sy in range(2):
                            put(cx+n*8+(j % 3)*2+sx, cy+(j//3)*2+sy, (250, 196, 64), 255)
        w, raws = old[ident]['width'], (old[ident]['raw'], new[ident])
        for g, ground in enumerate(grounds):
            for column, raw in enumerate(raws):
                left = cx+column*(dw+4)+(0 if stacked else g*(2*dw+12))
                top = cy+14+(g*(dh+4) if stacked else 0)
                for py in range(dh):
                    for px in range(dw):
                        s = ((box[1]+py*step//k)*w+box[0]+px*step//k)*4
                        put(left+px, top+py, ground, 255)
                        if raw[s+3]:
                            put(left+px, top+py, raw[s:s+3], raw[s+3])
    OUT.mkdir(parents=True, exist_ok=True)
    write_png(OUT/name, width, height, bytes(page), 'RGBA')
    print(f'{len(ids)} records -> {OUT/name} {width}x{height}')
