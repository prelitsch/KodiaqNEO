#!/usr/bin/env python3
"""v5 design build on top of the installed v4 payload. Offline only; not packaged for the car."""
from pathlib import Path
import hashlib
import json

from mcf_inventory import parse, write_png
from build_verified_v3 import rebuild, record_with_pixels
from build_v4 import W, H, stamp
from flat_cards import cards
from tile_art import tiles
import v5_controls
import v5_dials
import v5_leftovers
import v5_modern
import v5_pictures
import v5_safety
import v5_silver

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT/'neoui_build/v4/NeoUI_v4_skin3.mcf'
SOURCE_SHA1 = '2ae3321d2b7a832e36e6911276378098e010b86a'
OUT = PROJECT/'neoui_build/v5'
PREVIEW = PROJECT/'neoui_previews/v5'
BLUE = (0, 102, 255)


def home(rows):
    """HOME composed from the real layers; the map is a flat stand-in and the car adds the text."""
    canvas = bytearray(bytes((5, 8, 12, 255))*(W*H))
    for y in range(64, H):
        canvas[y*W*4:(y*W+866)*4] = bytes((70, 72, 74, 255))*866
    for top in (40, 340):
        layer = bytearray(rows[2127]['raw'])
        light = rows[2126]['raw']
        for i in range(0, len(layer), 4):
            a = light[i+3]/255
            for c in range(3):
                layer[i+c] = round(light[i+c]*BLUE[c]/255*a+layer[i+c]*(1-a))
        stamp(canvas, dict(width=407, height=300, raw=bytes(layer)), 873, top)
    for x in (905, 1081):
        stamp(canvas, rows[1786], x, 100)
    stamp(canvas, rows[1772], 993, 400)
    small = bytearray()
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            small += canvas[(y*W+x)*4:(y*W+x)*4+4]
    return bytes(small)


def popup(rows):
    """Alert popup: the v4 frame (stretched with 20 px insets) and the button (24 px left and right)."""
    canvas = bytearray(bytes((34, 40, 38, 255))*(W*H))

    def stretched(record, width, height, ix, iy):
        w, h, raw = record['width'], record['height'], record['raw']

        def src(p, full, size, inset):
            if inset == 0 or p < inset:
                return p
            if p >= size-inset:
                return full-size+p
            return inset+(p-inset)*(full-2*inset)//(size-2*inset)
        out = bytearray()
        for y in range(height):
            for x in range(width):
                s = (src(y, h, height, iy)*w+src(x, w, width, ix))*4
                out += raw[s:s+4]
        return dict(width=width, height=height, raw=bytes(out))

    stamp(canvas, stretched(rows[1373], 1000, 340, 20, 20), 140, 150)
    stamp(canvas, stretched(rows[1110], 860, 92, 24, 0), 210, 370)
    small = bytearray()
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            small += canvas[(y*W+x)*4:(y*W+x)*4+4]
    return bytes(small)


def main():
    blob = SOURCE.read_bytes()
    if hashlib.sha1(blob).hexdigest() != SOURCE_SHA1:
        raise ValueError('source is not the installed v4 payload')
    data, rows = parse(SOURCE)
    old = {r['id']: r for r in rows}
    pixels = cards(old)
    groups = {'cards': sorted(pixels)}
    safety = {**v5_safety.lamps_a(old), **v5_safety.map_pins(old), **v5_safety.warnings(old), **v5_safety.sos_icons(old)}
    for name, art in (('tiles', tiles(old)), ('controls', v5_controls.icons(old)), ('silver', v5_silver.icons(old)),
                      ('dials', v5_dials.icons(old)), ('pictures', v5_pictures.icons(old)),
                      ('leftovers', v5_leftovers.icons(old)),
                      ('class_b_finish', v5_modern.icons(old)),     # separate, can be dropped
                      ('safety', safety)):                             # lamp style A, pins, signs, SOS
        art = {i: raw for i, raw in art.items() if raw != old[i]['raw']}
        if set(art) & set(pixels):
            raise ValueError(f'{name}: records drawn twice: {sorted(set(art) & set(pixels))}')
        pixels.update(art)
        groups[name] = sorted(art)
    replacements = {i: record_with_pixels(old[i], raw) for i, raw in pixels.items()}
    result = rebuild(data, rows, replacements)
    OUT.mkdir(parents=True, exist_ok=True)
    candidate = OUT/'NeoUI_v5_skin3.mcf'
    candidate.write_bytes(result)
    _, new_rows = parse(candidate)
    new = {r['id']: r for r in new_rows}
    changed = sorted(i for i in old if new[i]['record'] != old[i]['record'])
    if [r['id'] for r in new_rows] != [r['id'] for r in rows] or changed != sorted(pixels):
        raise ValueError('unexpected record changes')
    if any(new[i]['raw'] != pixels[i] or (new[i]['width'], new[i]['height']) != (old[i]['width'], old[i]['height']) for i in pixels):
        raise ValueError('encoded pixels or geometry differ from the artwork')
    if rebuild(result, new_rows, {i: old[i]['record'] for i in changed}) != blob:
        raise ValueError('restore to v4 is not byte exact')
    PREVIEW.mkdir(parents=True, exist_ok=True)
    write_png(PREVIEW/'home_v4.png', W//2, H//2, home(old), 'RGBA')
    write_png(PREVIEW/'home_v5.png', W//2, H//2, home(new), 'RGBA')
    for name, source in (('popup_v4.png', old), ('popup_v5.png', new)):
        write_png(PREVIEW/name, W//2, H//2, popup(source), 'RGBA')
    report = dict(status='OFFLINE BUILD; NOT PACKAGED FOR THE CAR', source_sha1=SOURCE_SHA1, bytes=len(result),
                  sha1=hashlib.sha1(result).hexdigest(), sha256=hashlib.sha256(result).hexdigest(),
                  records=len(new_rows), changed=changed, groups=groups, restore_to_v4_exact=True)
    (PROJECT/'neoui_reports/V5_BUILD.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
