#!/usr/bin/env python3
"""Aurora backgrounds and floating glass controls on top of the installed v3 payload. Offline only.

Each background is two layers. The firmware multiplies the glow layer by the ambient colour and
draws it over the base layer, so the new glow is neutral and the colour comes from the car.
The base layers only lose their floor stripes. This file is the editable master for the artwork.
"""
from math import exp
from pathlib import Path
import hashlib
import json

from mcf_inventory import parse, write_png
from build_verified_v3 import rebuild, record_with_pixels
from floating_glass import artwork
from source_icons import sources
from phone_icons import phone
from settings_icons import settings
import anim_icons
import car_icons
import climate_icons
import media_icons
import mirror_tv_icons
import nav_icons
import slider_art
import status_icons
import wizard_art

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT/'neoui_build/car_packages/v3-a29276762ef1-45e9fee56406-install/mod/neoui/v3/payloads/NeoUI_v3_skin3.mcf'
SOURCE_SHA1 = '98e856d0193cc31985d10eee8f5c619a177607f0'
OUT = PROJECT/'neoui_build/v4'
PREVIEW = PROJECT/'neoui_previews/aurora'

W, H = 1280, 640
STRIPE_TOP = 470
STRIPED = [2321, 2329, 2331, 2333, 2336, 2337, 2338, 2341]
GLOWS = [2328, 2330, 2332, 2335, 2340]
BOX = (730, 64, 1256, 529)   # media artwork frame in 2335 / 2336
GREY = 225
PEAK = 156                   # strongest alpha of the original glow
CLOUDS = [(230, 90, 620, 340, 0.80), (1070, 450, 600, 280, 0.60)]


def in_box(x, y):
    return BOX[0] <= x < BOX[2] and BOX[1] <= y < BOX[3]


def remove_stripes(ident, raw):
    """Replace every stripe row by its own background colour (a low percentile of the row)."""
    out = bytearray(raw)
    for y in range(STRIPE_TOP, H):
        start = y*W*4
        row = raw[start:start+W*4]
        pixels = sorted((row[i:i+4] for i in range(0, W*4, 4)), key=lambda p: p[0]+p[1]+p[2])
        out[start:start+W*4] = pixels[W*15//100]*W
        if ident == 2336 and y < BOX[3]:
            # keep the frame lines, clear the stripes behind the frame
            for x in range(BOX[0], BOX[2]):
                if x < BOX[0]+6 or x >= BOX[2]-6 or y >= BOX[3]-6:
                    out[start+x*4:start+x*4+4] = row[x*4:x*4+4]
    return bytes(out)


def aurora(ident, raw):
    rows = [y for y in range(H) if any(raw[y*W*4+3:(y+1)*W*4:4])]
    top, bottom = rows[0], H-1 if ident == 2330 else 540
    out = bytearray(raw)
    fx = [[exp(-((x-cx)/rx)**2*2.2) for x in range(W)] for cx, _, rx, _, _ in CLOUDS]
    for y in range(top, bottom+1):
        fy = [k*exp(-((y-cy)/ry)**2*2.2) for _, cy, _, ry, k in CLOUDS]
        fade = 1.0 if ident == 2330 else max(0.0, min(1.0, (540-y)/90))
        for x in range(W):
            if ident == 2335 and in_box(x, y):
                continue
            a = 1-(1-fy[0]*fx[0][x])*(1-fy[1]*fx[1][x])
            dither = ((x*7+y*13) % 16)/16-0.47
            out[(y*W+x)*4:(y*W+x)*4+4] = bytes((GREY, GREY, GREY, max(0, min(PEAK, round(a*PEAK*fade+dither)))))
    return bytes(out)


def composite(base, glow, tint):
    """The firmware shader at half size: glow * tint * alpha + base * (1 - alpha)."""
    out = bytearray()
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            i = (y*W+x)*4
            a = glow[i+3]/255
            out += bytes(round(glow[i+c]*tint[c]/255*a+base[i+c]*(1-a)) for c in range(3))+b'\xff'
    return bytes(out)


def preview(old, new):
    PREVIEW.mkdir(parents=True, exist_ok=True)
    screens = [('MENU and media', 2331, 2330), ('Setup and lists', 2333, 2332),
               ('Screens with a bottom bar', 2329, 2328), ('Media player', 2336, 2335)]
    tints = [('blue', (0, 102, 255)), ('red', (255, 40, 30)), ('white', (210, 225, 235))]
    page = ['<!doctype html><meta charset="utf-8"><title>Aurora backgrounds</title>'
            '<style>body{margin:16px;background:#2a2f36;color:#eff6fa;font:15px "Segoe UI",system-ui}'
            'h2{font-size:18px}div{display:flex;flex-wrap:wrap;gap:10px}figure{margin:0}img{width:400px;display:block}</style>'
            '<h1>Aurora, built from the real graphics file</h1><p>PC rendering of the two background layers. '
            'The ambient colours are samples; icons, text and the bar highlight are drawn on top by the car.</p>']
    for title, base_id, glow_id in screens:
        page.append(f'<h2>{title}</h2><div>')
        for label, rows, tint in [('on car now, blue', old, tints[0][1])]+[('Aurora, '+n, new, t) for n, t in tints]:
            name = f'{glow_id}_{label.split()[0].lower()}_{label.split()[-1]}.png'
            write_png(PREVIEW/name, W//2, H//2, composite(rows[base_id]['raw'], rows[glow_id]['raw'], tint), 'RGBA')
            page.append(f'<figure><figcaption>{label}</figcaption><img src="{name}" alt="{label}"></figure>')
        page.append('</div>')
    (PREVIEW/'index.html').write_text(''.join(page), encoding='utf-8')


def stamp(canvas, record, x, y, width=None, inset=0):
    """Draw a record onto a full size screen; width stretches the middle like the firmware does."""
    w, h, raw = record['width'], record['height'], record['raw']
    width = width or w
    for py in range(h):
        for px in range(width):
            sx = px if px < inset else (w-width+px if px >= width-inset else
                                        (inset+(px-inset)*(w-2*inset)//(width-2*inset) if width != w else px))
            s, d = (py*w+sx)*4, ((y+py)*W+x+px)*4
            a = raw[s+3]/255
            for c in range(3):
                canvas[d+c] = round(raw[s+c]*a+canvas[d+c]*(1-a))


def screens(old, new):
    """Composed screens: real layers and icons, the car adds the text."""
    catalog = json.loads((PROJECT/'resource-map.json').read_text(encoding='utf-8'))['resources']
    named = {n: v['mcf_id'] for n, v in catalog.items()}
    bar_icons = [1034]+[next(i for n, i in named.items() if part in n) for part in ('playlist', 'setup') if any(part in n for n in named)]
    blue = (0, 102, 255)

    def full(base, glow, rows):
        half = composite(rows[base]['raw'], rows[glow]['raw'], blue)
        out = bytearray()
        for y in range(H//2):
            line = bytearray()
            for x in range(W//2):
                line += half[(y*W//2+x)*4:(y*W//2+x)*4+4]*2
            out += line*2
        return out

    def save(name, canvas):
        small = bytearray()
        for y in range(0, H, 2):
            for x in range(0, W, 2):
                small += canvas[(y*W+x)*4:(y*W+x)*4+4]
        write_png(PREVIEW/name, W//2, H//2, bytes(small), 'RGBA')

    bar = full(2329, 2328, new)
    stamp(bar, new[1714], 120, 548)
    for icon, x in zip(bar_icons, (211, 601, 991)):
        stamp(bar, new[icon], x-new[icon]['width']//2+0, 548+(92-new[icon]['height'])//2)
    for i, x in ((1807, 60), (1805, 261), (1806, 462)):
        stamp(bar, new[i], x, 180)
    stamp(bar, new[2217 if 2217 in new else 1034], 780, 70)
    save('screen_media.png', bar)

    lists = full(2333, 2332, new)
    for n, i in enumerate((1133, 1131, 1131, 1131)):
        stamp(lists, new[i], 50, 100+n*105, width=1180, inset=24)
    save('screen_list.png', lists)

    home = bytearray(bytes((5, 8, 12, 255))*(W*H))
    for y in range(64, H):     # flat placeholder where the car draws the map
        home[y*W*4:(y*W+866)*4] = bytes((70, 72, 74, 255))*866
    panel_rows = {i: new[i] for i in (2126, 2127)}
    for top in (40, 340):
        layer = bytearray(panel_rows[2127]['raw'])
        light = panel_rows[2126]['raw']
        for i in range(0, len(layer), 4):
            a = light[i+3]/255
            for c in range(3):
                layer[i+c] = round(light[i+c]*blue[c]/255*a+layer[i+c]*(1-a))
        stamp(home, dict(width=407, height=300, raw=bytes(layer)), 873, top)
    for x in (905, 1081):
        stamp(home, new[1786], x, 100)
    stamp(home, new[1772], 993, 400)
    save('screen_home.png', home)

    def stretch(record, width, height, inset):
        w, h, raw = record['width'], record['height'], record['raw']
        def src(p, full, size):
            if p < inset:
                return p
            if p >= size-inset:
                return full-size+p
            return inset+(p-inset)*(full-2*inset)//(size-2*inset)
        out = bytearray()
        for y in range(height):
            for x in range(width):
                s = (src(y, h, height)*w+src(x, w, width))*4
                out += raw[s:s+4]
        return dict(width=width, height=height, raw=bytes(out))

    menu = bytearray(bytes((34, 44, 40, 255))*(W*H))     # flat placeholder for the map
    stamp(menu, stretch(new[1788], 1036, 500, 40), 110, 40)
    stamp(menu, new[192], 600, 40+500-19-4)
    for y in (172, 268, 362):
        stamp(menu, new[19], 150, y, width=960, inset=20)
    for x, i in ((170, 499), (420, 498), (670, 498), (920, 498)):
        stamp(menu, new[i], x, 100)
    stamp(menu, new[599], 170, 200)
    for x, i in ((170, 498), (500, 498), (830, 499)):
        stamp(menu, new[i], x, 296)
    stamp(menu, new[599], 170, 396)
    stamp(menu, new[598], 670, 396)
    stamp(menu, new[2092], 0, 548)
    stamp(menu, new[1714], 549, 548)
    save('screen_popup.png', menu)


def source_sheet(old, new, ids, name='source_icons.png'):
    """Before and after, side by side, for every redrawn source picture."""
    cell, cols = 104, 8
    width, height = cols*(cell*2+12), -(-len(ids)//cols)*(cell+6)
    canvas = bytearray(bytes((24, 30, 40, 255))*(width*height))
    for n, ident in enumerate(ids):
        ox, oy = (n % cols)*(cell*2+12), (n//cols)*(cell+6)
        for side, rows in enumerate((old, new)):
            w, h, raw = rows[ident]['width'], rows[ident]['height'], rows[ident]['raw']
            k = max(1.0, max(w, h)/cell)
            for y in range(int(h/k)):
                for x in range(int(w/k)):
                    s = (int(y*k)*w+int(x*k))*4
                    d = ((oy+y)*width+ox+side*cell+x)*4
                    a = raw[s+3]/255
                    for c in range(3):
                        canvas[d+c] = round(raw[s+c]*a+canvas[d+c]*(1-a))
    write_png(PREVIEW/name, width, height, bytes(canvas), 'RGBA')


def main():
    blob = SOURCE.read_bytes()
    if hashlib.sha1(blob).hexdigest() != SOURCE_SHA1:
        raise ValueError('source is not the installed v3 payload')
    data, rows = parse(SOURCE)
    old = {r['id']: r for r in rows}
    pixels = {i: remove_stripes(i, old[i]['raw']) for i in STRIPED}
    pixels.update({i: aurora(i, old[i]['raw']) for i in GLOWS})
    glass = artwork(old, pixels)
    pixels.update(glass)
    source_art = sources(old)
    pixels.update(source_art)
    phone_art = phone(old)
    pixels.update(phone_art)
    settings_art = settings(old)
    taken = set(settings_art) & (set(glass) | set(source_art) | set(phone_art))
    if taken:
        raise ValueError(f'records drawn twice: {sorted(taken)}')
    pixels.update(settings_art)
    groups = {}
    for name, module in (('media', media_icons), ('nav', nav_icons), ('climate', climate_icons), ('mirror_tv', mirror_tv_icons), ('car', car_icons),
                         ('animation', anim_icons), ('slider', slider_art), ('status', status_icons), ('wizard', wizard_art)):
        art = module.icons(old)
        if name == 'nav':      # search and picture viewer are shared with the audio screens: media draws them
            art = {i: raw for i, raw in art.items() if i not in groups['media']}
        if name == 'status':   # Qi is a trademark: the original mark stays
            art = {i: raw for i, raw in art.items() if i not in (96, 97, 98)}
        art = {i: raw for i, raw in art.items() if raw != old[i]['raw']}
        taken = set(art) & set(pixels)
        if taken:
            raise ValueError(f'{name}: records drawn twice: {sorted(taken)}')
        pixels.update(art)
        groups[name] = art
    replacements = {i: record_with_pixels(old[i], raw) for i, raw in pixels.items()}
    result = rebuild(data, rows, replacements)
    if rebuild(data, rows, replacements) != result:
        raise ValueError('nondeterministic build')

    OUT.mkdir(parents=True, exist_ok=True)
    candidate = OUT/'NeoUI_v4_skin3.mcf'
    candidate.write_bytes(result)
    _, new_rows = parse(candidate)
    new = {r['id']: r for r in new_rows}
    changed = sorted(i for i in old if new[i]['record'] != old[i]['record'])
    if [r['id'] for r in new_rows] != [r['id'] for r in rows] or changed != sorted(pixels):
        raise ValueError('unexpected record changes')
    if any(new[i]['raw'] != pixels[i] or (new[i]['width'], new[i]['height']) != (old[i]['width'], old[i]['height']) for i in pixels):
        raise ValueError('encoded pixels or geometry differ from the artwork')
    if rebuild(result, new_rows, {i: old[i]['record'] for i in changed}) != blob:
        raise ValueError('restore to v3 is not byte exact')
    preview(old, new)
    screens(old, new)
    source_sheet(old, new, sorted(source_art))
    source_sheet(old, new, sorted(set(phone_art)-set(range(1328, 1349))), 'phone_icons.png')
    source_sheet(old, new, sorted(settings_art), 'settings_icons.png')
    report = dict(status='OFFLINE BUILD; NOT PACKAGED FOR THE CAR', source_sha1=SOURCE_SHA1,
                  bytes=len(result), sha1=hashlib.sha1(result).hexdigest(),
                  sha256=hashlib.sha256(result).hexdigest(), records=len(new_rows),
                  stripes_removed=STRIPED, glow_replaced=GLOWS, floating_glass=sorted(glass), source_icons=sorted(source_art), phone_icons=sorted(phone_art), settings_icons=sorted(settings_art), **{f'{k}_icons': sorted(v) for k, v in groups.items()}, restore_to_v3_exact=True)
    (PROJECT/'neoui_reports/V4_BUILD.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
