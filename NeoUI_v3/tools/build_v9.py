#!/usr/bin/env python3
"""v9: restyled route options panel and map side window ("Position"). Offline only; not packaged.

Built from the v8 payload. The bitmaps are the ones drawn by preview_nav_panel.py, which is what the
owner approved in neoui_previews/nav_panel/compare.html. The start screen is not touched.
Writes the skin payload, the build report and the before/after sheets.
"""
from pathlib import Path
import hashlib
import json
import sys

sys.dont_write_bytecode = True

import build_v7 as v7
import preview_nav_panel as design
from mcf_inventory import parse, write_png
from build_verified_v3 import rebuild, record_with_pixels

PROJECT = v7.PROJECT
SOURCE = PROJECT/'neoui_build/v8/NeoUI_v8_skin3.mcf'
SOURCE_SHA1 = '13290f1c342f73a78de0052d7fe083f72b4af1af'
OUT = PROJECT/'neoui_build/v9'
PREVIEW = PROJECT/'neoui_previews/v9'
GROUPS = {'route_panel': (2298, 1247, 1246, 1245, 135, 133, 136),
          'position_window': (1680, 1151, 1150, 1001, 1002, 312, 311, 313, 310)}

# Who else draws each changed record. Logical ids come from skin images.res; the views were found by a
# static scan of viewhandler.zip for getImage/getImageArray calls with a literal id, so it can miss uses.
SIDE_EFFECTS = {
    '2298': 'Flat fill black -> graphite (22,22,24). Also logical 91 (flying window gradient, about 15 views), '
            '243 (push-up window gradient, about 60 views: car, media, phone, navigation, sound), '
            '403 (subspeller gradient, 10 views) and 2859 (firmware scaling test image).',
    '1680': 'Logical 368 is the frame of every interactive split-screen window in Nmg, Nmn and Nwm, not only Position.',
    '1151, 1150': 'Logical 309/310 are the title and close buttons of those split-screen windows. The pressed '
                  'plate 1721 (logical 311) is unchanged, so pressing still shows the old v8 look.',
    '1001': 'Also the drop-down arrow in setting lists (logical 1345, 1346, 1347; many car, sound, phone and '
            'navigation setup views).',
    '1002': 'Logical 1336 is the general close icon: about 70 views (popups, media, phone, web, messages) '
            'get the round close button.',
    '310, 311, 312, 313': 'Also the premium GPS icons (logical 2542-2545, view Ni); latitude and longitude '
                          'also in view Nmihm.',
    '1247, 1246, 1245, 135, 133, 136': 'View Nmn route options only.',
}


def artwork(old):
    new = design.proposed()
    if set(new) != {i for ids in GROUPS.values() for i in ids}:
        raise ValueError('the approved design and the declared ids differ')
    pixels = {}
    for i, (width, height, raw) in new.items():
        size = old[i]['width'], old[i]['height']
        if i == 2298:                      # the preview uses a small tile of the same single colour
            if len(set(raw[k:k+4] for k in range(0, len(raw), 4))) != 1:
                raise ValueError('2298 is not one flat colour')
            raw = raw[:4]*(size[0]*size[1])
        elif (width, height) != size:
            raise ValueError(f'size differs for {i}')
        pixels[i] = bytes(raw)
    if set(pixels) & v7.protected():
        raise ValueError(f'protected records changed: {sorted(set(pixels) & v7.protected())}')
    if any(pixels[i] == old[i]['raw'] for i in pixels):
        raise ValueError('a declared record would not change')
    v7.check_states(old, pixels)
    return pixels


def over(dst, width, height, src, sw, sh, x, y):
    for row in range(max(0, -y), min(sh, height-y)):
        for col in range(max(0, -x), min(sw, width-x)):
            s = (row*sw+col)*4
            a = src[s+3]
            if a:
                d = ((y+row)*width+x+col)*4
                for c in range(3):
                    dst[d+c] = (src[s+c]*a+dst[d+c]*(255-a))//255


def stretched(raw, sw, sh, w, h, insets):
    """Nine-slice with fixed edges, insets = (top, right, bottom, left)."""
    top, right, bottom, left = insets

    def index(n, size, source, first, last):
        if n < first:
            return n
        if n >= size-last:
            return source-size+n
        return first+(n-first)*(source-first-last)//(size-first-last)
    out = bytearray(w*h*4)
    for y in range(h):
        sy = index(y, h, sh, top, bottom)
        for x in range(w):
            k = (sy*sw+index(x, w, sw, left, right))*4
            out[(y*w+x)*4:(y*w+x)*4+4] = raw[k:k+4]
    return bytes(out)


def panels(path, old, pixels):
    """Both panels as composed from the records (no text), before on the left, after on the right."""
    width, height = 4*20+2*360+2*426, 483
    canvas = bytearray(bytes((85, 101, 90, 255))*(width*height))
    for n, raws in enumerate(({}, pixels)):
        def rec(i):
            return raws.get(i, old[i]['raw']), old[i]['width'], old[i]['height']

        def put(i, x, y, size=None, insets=None):
            raw, w, h = rec(i)
            if size:
                raw, (w, h) = stretched(raw, w, h, *size, insets), size
            over(canvas, width, height, raw, w, h, x, y)
        x = 20+n*(360+20)
        put(1372, x, 20, (360, 443), (20, 20, 20, 20))
        put(2298, x+11, 31, (338, 421), (0, 0, 0, 0))
        for k, icon in enumerate((1247, 1246, 1245)):
            y = 31+k*143
            put(icon, x+52, y+28)
            for j, hint in enumerate((135, 133, 136)):
                put(hint, x+294, y+4+j*40)
        x = 3*20+2*360+n*(426+20)-20
        put(1680, x, 20, (426, 423), (85, 30, 30, 30))
        put(1151, x+16, 36, (314, 65), (30, 20, 20, 20))
        put(1150, x+330, 36, (80, 65), (30, 20, 20, 20))
        put(1001, x+244, 43)
        put(1002, x+331, 42)
        for k, icon in enumerate((312, 311, 313, 310)):
            put(icon, x+36, 120+k*74)
    write_png(path, width, height, bytes(canvas), 'RGBA')


def main():
    blob = SOURCE.read_bytes()
    if hashlib.sha1(blob).hexdigest() != SOURCE_SHA1:
        raise ValueError('source is not the v8 payload')
    data, rows = parse(SOURCE)
    old = {r['id']: r for r in rows}

    pixels = artwork(old)
    result = rebuild(data, rows, {i: record_with_pixels(old[i], raw) for i, raw in pixels.items()})
    if rebuild(data, rows, {i: record_with_pixels(old[i], raw) for i, raw in artwork(old).items()}) != result:
        raise ValueError('rebuild is not deterministic')

    OUT.mkdir(parents=True, exist_ok=True)
    candidate = OUT/'NeoUI_v9_skin3.mcf'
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
        raise ValueError('restore to v8 is not byte exact')

    report = dict(status='OFFLINE BUILD; NOT PACKAGED FOR THE CAR', source_sha1=SOURCE_SHA1, source_bytes=len(blob),
                  bytes=len(result), sha1=hashlib.sha1(result).hexdigest(),
                  sha256=hashlib.sha256(result).hexdigest(), records=len(new_rows), changed=changed,
                  groups={name: sorted(ids) for name, ids in GROUPS.items()}, restore_to_v8_exact=True,
                  start_screen='unchanged (v8)',
                  not_changed=['1372 (route panel frame): already graphite since v8, as in the approved preview.',
                               '1721 (pressed title/close plate).',
                               'Separator lines, text and layout are firmware.'],
                  side_effects=SIDE_EFFECTS,
                  records_detail={str(i): dict(width=old[i]['width'], height=old[i]['height'],
                                               old_sha1=hashlib.sha1(old[i]['raw']).hexdigest(),
                                               new_sha1=hashlib.sha1(pixels[i]).hexdigest()) for i in changed})
    (PROJECT/'neoui_reports/V9_BUILD.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')

    PREVIEW.mkdir(parents=True, exist_ok=True)
    for name, ids in GROUPS.items():
        v7.sheet(PREVIEW/f'{name}_records.png', list(ids), old, pixels, 160, 4)
    panels(PREVIEW/'panels_before_after.png', old, pixels)
    print({k: v for k, v in report.items() if k not in ('records_detail', 'side_effects', 'not_changed')})


if __name__ == '__main__':
    main()
