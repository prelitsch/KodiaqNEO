#!/usr/bin/env python3
"""v8: five fixes seen on the car with v7. Offline only; not packaged for the car.

Writes the skin payload, the start screen and the build report. Built from the v7 payload.
"""
from pathlib import Path
import hashlib
import json
import sys

sys.dont_write_bytecode = True

import build_v7 as v7
import canim
import floating_glass
import v5_controls
from mcf_inventory import parse
from build_verified_v3 import rebuild, record_with_pixels

PROJECT = v7.PROJECT
SOURCE = PROJECT/'neoui_build/v7/NeoUI_v7_skin3.mcf'
SOURCE_SHA1 = 'b2ce9a695ebed7e7c1fa8578a73dfdc525f6d57f'
SPLASH_V7 = PROJECT/'neoui_build/splash/splash_v7_neoui.canim'
SPLASH_OUT = PROJECT/'neoui_build/splash/splash_v8_neoui.canim'
OUT = PROJECT/'neoui_build/v8'

# 1. List buttons (settings rows, source list): calm graphite without an edge line.
ROW = (38, 39, 43)
ROW_DISABLED_ALPHA = .30
# 2. Highlighted dock buttons: dark enough for a white label, still clearly above the bar (28, 28, 30).
DOCK_SELECTED = (48, 49, 55)
DOCK_PRESSED = (58, 59, 66)
DOCK_EDGE = .14
SELECTED_PLATES = (1712, 1713, 1714, 1719)
PRESSED_PLATES = (1135, 1715, 1716)
# 3. Popups that carry a pointer arrow: darker than their list buttons, soft edge.
PANEL = (22, 22, 24)
PANEL_EDGE = (52, 52, 58)
SQUARE_POPUP = 1888                     # source popup frame: square, white line, black shadow
SQUARE_BOX = (36, 36, 160, 160, 8)      # its outline; the firmware's fixed edge zone is 45 px
ROUNDED_POPUPS = (1371, 1372, 1374, 1375)
POINTERS = (183, 185, 187, 190, 192, 968, 971, 1113)
# 4. Scrollbar thumb. The car multiplies it by its own lime (150, 255, 0): this gives (48, 209, 0).
#    Where the car uses white instead, the thumb is (82, 209, 88). Both are the switch green family.
THUMB = 83
THUMB_RGB = (82, 209, 88)
# 5. Start screen.
DOG_BRIGHTNESS = .85


def list_buttons(old):
    box = (2, 4, 48, 90, 22)
    return {1131: v7.plain(old[1131], box, ROW),
            1134: v7.plain(old[1134], box, ROW, ROW_DISABLED_ALPHA)}


def relight(raw, before, after):
    """Move a v7 highlight (fill plus white edge at v7.LIT_EDGE) to a new fill; alpha is untouched."""
    out = bytearray(raw)
    for i in range(0, len(raw), 4):
        if not raw[i+3]:
            continue
        t = sum((raw[i+c]-before[c])/(255-before[c]) for c in range(3))/3/v7.LIT_EDGE
        t = min(1.0, max(0.0, t))*DOCK_EDGE
        out[i:i+3] = bytes(int(f+(255-f)*t+.5) for f in after)
    return bytes(out)


def dock(old):
    out = {i: relight(old[i]['raw'], v7.SELECTED, DOCK_SELECTED) for i in SELECTED_PLATES}
    out.update({i: relight(old[i]['raw'], v7.PRESSED, DOCK_PRESSED) for i in PRESSED_PLATES})
    return out


def square_popup(row):
    """Round the frame and soften its line; the shadow around the old square outline is kept."""
    w = row['width']
    out = bytearray(row['raw'])
    x0, y0, x1, y1, _ = SQUARE_BOX
    for y in range(y0, y1):
        for x in range(x0, x1):
            out[(y*w+x)*4:(y*w+x)*4+4] = bytes((0, 0, 0, 161))      # shadow behind the new corners
    v7.card(out, w, SQUARE_BOX, PANEL, 1.0, 1.0, PANEL_EDGE, .5)
    return bytes(out)


def pointer(raw):
    """Keep the arrow's shape: fill and line take the popup colours, its soft shadow stays dark."""
    out = bytearray(raw)
    for i in range(0, len(raw), 4):
        r, a = raw[i], raw[i+3]
        if not a:
            continue
        t = min(1.0, max(0.0, (r-13)/(150-13)))
        if t == 0 and a < 255:
            out[i:i+3] = bytes(3)
        else:
            out[i:i+3] = bytes(int(f+(e-f)*t+.5) for f, e in zip(PANEL, PANEL_EDGE))
    return bytes(out)


def popups(old):
    for module in (floating_glass, v5_controls):
        module.POPUP_FILL, module.POPUP_EDGE = PANEL, PANEL_EDGE
    out = {i: bytes(v5_controls.popup_panel(old[i], v5_controls.POPUPS[i])) for i in ROUNDED_POPUPS}
    out[SQUARE_POPUP] = square_popup(old[SQUARE_POPUP])
    out.update({i: pointer(old[i]['raw']) for i in POINTERS})
    return out


def scrollbar(old):
    out = bytearray(old[THUMB]['raw'])
    for i in range(0, len(out), 4):
        if out[i+3]:
            out[i:i+3] = bytes(THUMB_RGB)
    return {THUMB: bytes(out)}


def artwork(old):
    groups = {'1_list_buttons': list_buttons(old), '2_dock_highlights': dock(old),
              '3_popups_and_arrows': popups(old), '4_scrollbar_thumb': scrollbar(old)}
    pixels = {i: raw for group in groups.values() for i, raw in group.items() if raw != old[i]['raw']}
    if len(set().union(*groups.values())) != sum(map(len, groups.values())):
        raise ValueError('records drawn twice')
    if set(pixels) & v7.protected():
        raise ValueError(f'protected records changed: {sorted(set(pixels) & v7.protected())}')
    v7.check_states(old, pixels)
    return pixels, {name: sorted(i for i in group if i in pixels) for name, group in groups.items()}


def dimmed(dog):
    w, h, px = dog
    out = bytearray(px)
    for i in range(0, len(out), 4):
        for c in range(3):
            out[i+c] = int(out[i+c]*DOG_BRIGHTNESS+.5)
    return w, h, bytes(out)


def start_screen():
    dog = v7.load_dog()
    if v7.splash(dog)[0] != SPLASH_V7.read_bytes():
        raise ValueError('the v7 start screen cannot be reproduced')
    screen = v7.splash(dimmed(dog))[0]
    if v7.splash(dimmed(dog))[0] != screen:
        raise ValueError('start screen is not deterministic')
    v7.SPLASH_OUT = SPLASH_OUT
    v7.check_splash(screen)         # writes the file; round trip, same program and image sizes
    _, old_raw, before = canim.load(SPLASH_V7)
    _, new_raw, after = canim.load(SPLASH_OUT)
    changed = [n for n, (a, b) in enumerate(zip(before['images'], after['images'])) if a != b]
    if (changed != [0, 6] or len(old_raw) != len(new_raw)
            or {k: v for k, v in before.items() if k != 'images'} != {k: v for k, v in after.items() if k != 'images'}):
        raise ValueError(f'unexpected start screen change against v7 {changed}')
    # Only the dog's 192 px square in the bottom left corner may differ.
    for n, top in ((0, 0), (6, 490)):
        a, b = before['images'][n][2], after['images'][n][2]
        for i in range(0, len(a), 4):
            if a[i:i+4] != b[i:i+4] and not (36 <= (i//4) % 1280 < 228 and top+(i//4)//1280 >= 448):
                raise ValueError('a pixel outside the dog changed')
    return screen


def main():
    blob = SOURCE.read_bytes()
    if hashlib.sha1(blob).hexdigest() != SOURCE_SHA1:
        raise ValueError('source is not the v7 payload')
    data, rows = parse(SOURCE)
    old = {r['id']: r for r in rows}

    pixels, groups = artwork(old)
    result = rebuild(data, rows, {i: record_with_pixels(old[i], raw) for i, raw in pixels.items()})
    if rebuild(data, rows, {i: record_with_pixels(old[i], raw) for i, raw in artwork(old)[0].items()}) != result:
        raise ValueError('rebuild is not deterministic')

    OUT.mkdir(parents=True, exist_ok=True)
    candidate = OUT/'NeoUI_v8_skin3.mcf'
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
        raise ValueError('restore to v7 is not byte exact')

    screen = start_screen()
    report = dict(status='OFFLINE BUILD; NOT PACKAGED FOR THE CAR', source_sha1=SOURCE_SHA1,
                  bytes=len(result), sha1=hashlib.sha1(result).hexdigest(),
                  sha256=hashlib.sha256(result).hexdigest(), records=len(new_rows), changed=changed,
                  groups=groups, restore_to_v7_exact=True,
                  start_screen=dict(file=SPLASH_OUT.name, bytes=len(screen), sha1=hashlib.sha1(screen).hexdigest(),
                                    sha256=hashlib.sha256(screen).hexdigest(), dog_brightness=DOG_BRIGHTNESS),
                  not_changed=['Shuffle and repeat icons 952-954, 956: white masks, the car colours them lime (FF96FF00).'],
                  records_detail={str(i): dict(width=old[i]['width'], height=old[i]['height'],
                                               old_sha1=hashlib.sha1(old[i]['raw']).hexdigest(),
                                               new_sha1=hashlib.sha1(pixels[i]).hexdigest()) for i in changed})
    (PROJECT/'neoui_reports/V8_BUILD.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print({k: v for k, v in report.items() if k not in ('changed', 'groups', 'records_detail')})
    print('changed', len(changed), groups)


if __name__ == '__main__':
    main()
