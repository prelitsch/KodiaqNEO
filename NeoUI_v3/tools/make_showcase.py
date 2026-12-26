#!/usr/bin/env python3
"""Build the local before/after showcase page. Reads MCFs and previews, writes only the showcase folder."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import hashlib
import html
import json
import shutil
import struct
import zlib

import build_v4
import build_v5
from mcf_inventory import parse, write_png

PROJECT = Path(__file__).resolve().parents[1]
ROOT = PROJECT.parent
PREVIEWS = PROJECT/'neoui_previews'
OUT = PREVIEWS/'showcase'
IMG = OUT/'img'
LEGACY = ROOT/'skin3_before_NeoUI.mcf'
LEGACY_SHA1 = '0a322d581cb320c60bc6be87e2817fcdf20aa2f2'
V4 = PROJECT/'neoui_build/v4/NeoUI_v4_skin3.mcf'
V5 = PROJECT/'neoui_build/v5/NeoUI_v5_skin3.mcf'
W, H = 1280, 640
BLUE = (0, 102, 255)
VERSIONS = (('legacy', 'Legacy (before NeoUI)'), ('v4', 'v4, recorded as installed on the car'),
            ('v5', 'v5, PC build only, not on the car'))


def load(path, sha1=None):
    data, rows = parse(path)
    digest = hashlib.sha1(data).hexdigest()
    if sha1 and digest != sha1:
        raise ValueError(f'unexpected SHA1 for {path.name}: {digest}')
    return {r['id']: r for r in rows}, digest


def esc(text):
    return html.escape(str(text))


def copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    return target.relative_to(OUT).as_posix()


def figure(src, caption, cls=''):
    return (f'<figure class="{cls}"><a href="{esc(src)}" target="_blank"><img loading="lazy" src="{esc(src)}" alt="{esc(caption)}"></a>'
            f'<figcaption>{esc(caption)}</figcaption></figure>')


def save_half(name, canvas):
    small = bytearray()
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            small += canvas[(y*W+x)*4:(y*W+x)*4+4]
    write_png(IMG/'screens'/name, W//2, H//2, bytes(small), 'RGBA')


def background(rows, base, glow):
    half = build_v4.composite(rows[base]['raw'], rows[glow]['raw'], BLUE)
    write = bytearray()
    for y in range(H//2):
        line = bytearray()
        for x in range(W//2):
            line += half[(y*W//2+x)*4:(y*W//2+x)*4+4]*2
        write += line*2
    return write


def menu(rows, icons):
    canvas = background(rows, 2331, 2330)
    for n, ident in enumerate(icons):
        record = rows[ident]
        cx, cy = 175+(n % 4)*310, 180+(n//4)*250
        build_v4.stamp(canvas, record, cx-record['width']//2, cy-record['height']//2)
    return canvas


def nav_bar(rows, slot):
    canvas = bytearray(bytes((13, 19, 28, 255))*(W*H))
    build_v4.stamp(canvas, dict(width=W, height=92, raw=nav_strip(rows)), 0, 0)
    for n, entry in enumerate(slot):
        build_v4.stamp(canvas, rows[entry['tile_mcf']], n*182, 0)
        build_v4.stamp(canvas, rows[entry['icon_mcf']], n*182+52, 3)
    return bytes(canvas[:W*92*4])


def player(rows, state):
    """Media player: background, source card, transport glyphs and bar records."""
    canvas = background(rows, 2331, 2330)
    build_v4.stamp(canvas, rows[2217], 770, 55)
    for name, x in (('previous', 90), ('pause', 330), ('next', 570)):
        build_v4.stamp(canvas, rows[state[name]], x, 345)
    bar = nav_strip(rows)
    build_v4.stamp(canvas, dict(width=W, height=92, raw=bar), 0, 548)
    for ident, x in ((1034, 170), (1036, 600), (1000, 1030)):
        build_v4.stamp(canvas, rows[ident], x, 568)
    return canvas


def nav_strip(rows):
    """The two bar layers combined with a sample blue ambient colour."""
    strip = bytearray()
    primary, secondary = rows[2095]['raw'], rows[2092]['raw']
    for i in range(0, len(primary), 4):
        pa, sa = primary[i+3]/255, secondary[i+3]/255
        a = sa+pa*(1-sa)
        for c in range(3):
            strip.append(round((secondary[i+c]*BLUE[c]/255*sa+primary[i+c]*pa*(1-sa))/a) if a else 0)
        strip.append(round(a*255))
    return bytes(strip)


def png_rgba(path):
    """Decode the 8 bit RGBA, unfiltered PNGs written by write_png; None for anything else."""
    data = path.read_bytes()
    pos, size, body = 8, None, b''
    while pos < len(data):
        length, tag = struct.unpack_from('>I4s', data, pos)
        chunk = data[pos+8:pos+8+length]
        if tag == b'IHDR':
            w, h, depth, colour = struct.unpack_from('>IIBB', chunk)
            if (depth, colour) != (8, 6):
                return None
            size = (w, h)
        elif tag == b'IDAT':
            body += chunk
        pos += 12+length
    raw = zlib.decompress(body)
    stride = size[0]*4+1
    if any(raw[y*stride] for y in range(size[1])):
        return None
    return size, b''.join(raw[y*stride+1:(y+1)*stride] for y in range(size[1]))


def menu_icons(rows_by_version):
    """Find the records behind the eight icons of the MENU background mockup."""
    found = []
    for name in ('radio', 'media', 'connect', 'carplay', 'phone', 'car', 'nav', 'info'):
        size, raw = png_rgba(PREVIEWS/f'icon_samples/menu_bg/{name}.png') or (None, None)
        match = None
        for rows in rows_by_version:
            match = next((i for i, r in sorted(rows.items())
                          if (r['width'], r['height']) == size and r['raw'] == raw), None)
            if match is not None:
                break
        if match is None:
            return None
        found.append(match)
    return found


def screens(rows):
    """rows: version -> records. Returns the screen preview blocks."""
    (IMG/'screens').mkdir(parents=True, exist_ok=True)
    for version, records in rows.items():
        build_v4.PREVIEW = IMG/'screens'/version
        build_v4.screens(rows['legacy'], records)
        for unused in ('screen_home.png', 'screen_media.png'):
            (IMG/'screens'/version/unused).unlink()
        write_png(IMG/f'screens/{version}/home.png', W//2, H//2, build_v5.home(records), 'RGBA')
        write_png(IMG/f'screens/{version}/alert.png', W//2, H//2, build_v5.popup(records), 'RGBA')
        for name, base, glow in (('bg_menu', 2331, 2330), ('bg_lists', 2333, 2332), ('bg_bar', 2329, 2328),
                                 ('bg_player', 2336, 2335), ('bg_2340', 2341, 2340)):
            save_half(f'{version}/{name}.png', background(records, base, glow))
    icons = menu_icons([rows['v4'], rows['v5'], rows['legacy']])
    states = json.loads((PREVIEWS/'vehicle_nav/state_index.json').read_text(encoding='utf-8'))
    media = json.loads((PREVIEWS/'media_bt/state_index.json').read_text(encoding='utf-8'))
    for version, records in rows.items():
        save_half(f'{version}/player.png', player(records, media['6']))
        if icons:
            save_half(f'{version}/menu.png', menu(records, icons))
        write_png(IMG/f'screens/{version}/navbar.png', W, 92, nav_bar(records, states['0']), 'RGBA')

    photos = {p.name[:2]: copy(p, IMG/'photos'/p.name) for p in sorted((ROOT/'reference_screens').glob('*.jpg'))}
    groups = [
        ('HOME', 'home', ['01'], 'Card layers, tiles and Bluetooth cover. The map is a flat stand-in; text is drawn by the car.'),
        ('MENU', 'menu', ['03'], 'Real background and icon records. Icon positions are approximated; labels are drawn by the car and left out.'),
        ('Media player', 'player', ['08'], 'Real records in approximated positions. Text, album art, shuffle and repeat are left out.'),
        ('Setup and lists', 'screen_list', ['06'], 'List rows are source-list button graphics stretched on the PC, so treat row shape as an approximation.'),
        ('Navigation bottom bar', 'navbar', ['04'], 'Bar, tile and icon records for state slot 0, laid side by side. Not exact screen coordinates.'),
        ('Alert popup', 'alert', [], 'Popup frame and button stretched on the PC the way the car stretches them.'),
        ('Dialog over the map', 'screen_popup', [], 'Dialog, buttons and dividers in an illustrative arrangement over a flat stand-in.'),
        ('Background: MENU and media', 'bg_menu', [], 'Base and glow layer with a sample blue ambient colour.'),
        ('Background: setup and lists', 'bg_lists', [], 'Base and glow layer with a sample blue ambient colour.'),
        ('Background: screens with a bottom bar', 'bg_bar', [], 'Base and glow layer with a sample blue ambient colour.'),
        ('Background: media player', 'bg_player', [], 'Base and glow layer with a sample blue ambient colour.'),
        ('Background: records 2341 and 2340', 'bg_2340', [], 'Base and glow layer with a sample blue ambient colour.'),
    ]
    blocks = []
    for title, key, shots, note in groups:
        if not (IMG/f'screens/v5/{key}.png').exists():
            continue
        figures = [figure(photos[s], 'Real car photo, legacy, from project start', 'photo') for s in shots]
        figures += [figure(f'img/screens/{v}/{key}.png', f'PC render: {label}') for v, label in VERSIONS]
        blocks.append(f'<h3>{esc(title)}</h3><p>{esc(note)}</p><div class="row">{"".join(figures)}</div>')
    others = ''.join(figure(photos[k], name, 'photo') for k, name in (
        ('02', 'HOME, phone connected'), ('05', 'Vehicle statistics'), ('07', 'HOME, media playing')) if k in photos)
    blocks.append('<h3>Other car photos (legacy only)</h3><p>No honest PC equivalent was rendered for these.</p>'
                  f'<div class="row">{others}</div>')
    return ''.join(blocks), len(groups), len(photos), icons


def sheet(source, caption):
    return figure(copy(source, IMG/'sheets'/source.relative_to(PREVIEWS)), caption, 'wide')


def earlier():
    """Previews made during earlier stages, shown as they were."""
    p = PREVIEWS
    sets = [
        ('v5 safety icon previews (lamp columns: previous, A used in v5, B not used)',
         [(f, f.stem.replace('_', ' ')) for f in sorted((p/'v5/safety').glob('*.png'))]),
        ('v5 leftovers and light finish update (before left, after right in each pair)',
         [(f, f.stem.replace('_', ' ')) for f in sorted((p/'v5/leftovers').glob('*.png'))]),
        ('v5 comparison sheets (v4 left, v5 right in each pair)',
         [(p/f'v5/{n}.png', f'v5 {n.replace("_", " ")}') for n in ('tiles_before_after', 'controls', 'silver', 'dials', 'pictures')]),
        ('v4 icon sheets (previous version left, v4 right in each pair)',
         [(f, f'v4 {f.stem.replace("_", " ")}') for f in sorted((p/'aurora').glob('*.png'))
          if not f.name.startswith(('screen_', '23'))]),
        ('v4 ambient colour samples',
         [(f, f.stem.replace('_', ' ')) for f in sorted((p/'aurora').glob('23*_aurora*.png'))]),
        ('v3 HOME cards, ambient tints (before is the v1 design source)',
         [(p/f'home_setup/home_{t}_{s}.png', f'{t} tint, {"v1" if s == "before" else "v3"}')
          for t in ('blue', 'red', 'white', 'ice') for s in ('before', 'after')]),
        ('v3 media player sample (before is the v1 design source)',
         [(p/f'media_bt/player_sample_{s}.png', 'v1' if s == 'before' else 'v3 candidate') for s in ('before', 'after')]),
        ('v3 vehicle and navigation sheets (before is the v1 design source)',
         [(p/f'vehicle_nav/{n}_{s}.png', f'{n}, {"v1" if s == "before" else "v3 candidate"}')
          for n in ('arrows', 'buttons', 'icons') for s in ('before', 'after')]),
        ('v3 transport controls', [(p/'CONTROL_COMPARISON.png', 'Left of each pair: before. Right: v3 candidate.')]),
    ]
    out, count = [], 0
    for title, files in sets:
        figures = [sheet(f, c) for f, c in files if f.exists()]
        count += len(figures)
        out.append(f'<details><summary>{esc(title)} ({len(figures)})</summary><div class="row">{"".join(figures)}</div></details>')
    return ''.join(out), count


def concepts():
    target = OUT/'concepts'
    shutil.copytree(PREVIEWS/'icon_samples', target/'icon_samples', dirs_exist_ok=True)
    copy(PREVIEWS/'v5/v5_mockups.html', target/'v5_mockups.html')
    pages = [
        ('v5_mockups.html', 'v5 HOME card and popup options', 'Drawings. H1 and P1 were chosen; H2, H3, P2 and P3 were not built.'),
        ('icon_samples/menu_backgrounds.html', 'MENU background options', 'Mockups. Aurora was chosen; graphite and horizon were not built.'),
        ('icon_samples/nav_media_styles.html', 'Navigation and media icon styles', 'Style samples, not firmware graphics.'),
        ('icon_samples/next_batch_styles.html', 'Bottom bar, cards and list styles', 'Style samples, not firmware graphics.'),
    ]
    out = ''.join(f'<details><summary>{esc(t)}</summary><p>{esc(n)} <a href="concepts/{f}" target="_blank">Open full page</a></p>'
                  f'<iframe loading="lazy" src="concepts/{f}" title="{esc(t)}"></iframe></details>' for f, t, n in pages)
    out += ('<p>One page built from real records at the v3 stage: <a href="concepts/icon_samples/before_after.html" '
            'target="_blank">fine line navigation and media icons, before and after</a>.</p>')
    return out, len(pages)


LEFTOVER_NAMES = dict(menu_highlight='Tiles, cards and frames', map_compass_rings='Map compass and cursors',
                      crosshairs='Map compass and cursors', button_plates='Buttons and controls',
                      selection_glows='Panels and overlays', bars_and_knobs='Sliders, scrollbars and progress',
                      drivegreen='DriveGreen', sport_offroad_dials='Dials and gauges',
                      pictures_placeholders='Illustrations and pictures', fuel_poi_badges='Fuel badges',
                      road_route_turn_arrows='Arrows', flags='Flags', logos_brands_qr='Logos',
                      letters_digits_text='Letters', warning_status_lamps='Warning lamps', sos_emergency='SOS',
                      map_pins_and_markers='Map pins', traffic_camera_vehicle_warnings='Traffic warnings')


def categorise(ident, record, symbols, v4_group, v5_group, review_group=None):
    if review_group:
        return LEFTOVER_NAMES[review_group]
    symbol = symbols[0] if symbols else ''
    size = (record['width'], record['height'])
    if size == (235, 154):
        return 'Main menu icons'
    if size[0] == W:
        return 'Backgrounds and full-width bars'
    if any(k in symbol for k in ('SLIDER', 'SCROLLBAR', 'PROGRESSBAR')) or v4_group == 'slider_icons':
        return 'Sliders, scrollbars and progress'
    if v5_group == 'dials' or 'DIAL' in symbol:
        return 'Dials and gauges'
    if v5_group == 'pictures':
        return 'Illustrations and pictures'
    if v5_group == 'tiles':
        return 'Tiles, cards and frames'
    if symbol.startswith('BUTTONS') or v5_group == 'controls':
        return 'Buttons and controls'
    by_group = {'source_icons': 'Source covers and source icons', 'settings_icons': 'Settings icons',
                'status_icons': 'Status icons', 'wizard_icons': 'Setup wizard', 'animation_icons': 'Animations',
                'floating_glass': 'Panels and overlays', 'mirror_tv_icons': 'Mirroring and TV icons'}
    if v4_group in by_group:
        return by_group[v4_group]
    if symbol.startswith('BACKGROUNDS'):
        return 'Panels and overlays'
    for prefix, name in (('ICONS_CAR', 'Vehicle icons'), ('ICONS_CLIMATE', 'Climate icons'), ('ICONS_NAVI', 'Navigation icons'),
                         ('ICONS_PHONE', 'Phone icons'), ('ICONS_AUDIO', 'Media and radio icons'),
                         ('ICONS_MEDIA', 'Media and radio icons'), ('ICONS_DTV', 'Mirroring and TV icons'),
                         ('ICONS_MIRROR', 'Mirroring and TV icons')):
        if symbol.startswith(prefix):
            return name
    by_group = {'media_icons': 'Media and radio icons', 'nav_icons': 'Navigation icons', 'phone_icons': 'Phone icons',
                'car_icons': 'Vehicle icons', 'climate_icons': 'Climate icons'}
    return by_group.get(v4_group, 'General icons')


def pairs(legacy, new):
    symbols = defaultdict(set)
    table = PROJECT/'neoui_reports/RESOLVED_RESOURCE_MAP.csv'
    with table.open(encoding='utf-8') as f:
        for row in csv.DictReader(f):
            if row['symbol']:
                symbols[int(row['mcf_id'])].add(row['symbol'])
    v4 = json.loads((PROJECT/'neoui_reports/V4_BUILD.json').read_text(encoding='utf-8'))
    v5 = json.loads((PROJECT/'neoui_reports/V5_BUILD.json').read_text(encoding='utf-8'))
    v4_of = {i: name for name, ids in v4.items() if isinstance(ids, list) for i in ids}
    v5_of = {i: name for name, ids in v5['groups'].items() for i in ids}
    review = json.loads((PROJECT/'neoui_reports/REMAINING_REVIEW.json').read_text(encoding='utf-8'))['classes']
    review_of = {i: name for c in 'AB' for name, group in review[c]['groups'].items() for i in group['ids']
                 if v5_of.get(i) in ('leftovers', 'class_b_finish', 'safety')}
    changed = sorted(i for i in legacy if any(legacy[i][k] != new[i][k] for k in ('raw', 'width', 'height', 'mode')))
    written = set()

    def image(record):
        name = hashlib.sha1(struct.pack('<HH', record['width'], record['height'])+record['raw']).hexdigest()[:16]+'.png'
        if name not in written:
            write_png(IMG/'records'/name, record['width'], record['height'], record['raw'], 'RGBA')
            written.add(name)
        return 'img/records/'+name

    cards = defaultdict(list)
    for ident in changed:
        a, b = legacy[ident], new[ident]
        names = sorted(symbols[ident])
        category = categorise(ident, b, names, v4_of.get(ident), v5_of.get(ident), review_of.get(ident))
        size = f'{b["width"]}×{b["height"]}'
        imgs = ''.join(f'<a href="{src}" target="_blank"><img loading="lazy" src="{src}" width="{r["width"]}" height="{r["height"]}" alt="{label} {ident}"></a>'
                       for label, r, src in (('legacy', a, image(a)), ('v5', b, image(b))))
        wide = ' wide' if b['width'] > 300 else ''
        cards[category].append(f'<div class="pair{wide}" data-id="{ident}" title="{esc(", ".join(names))}"><div class="imgs">{imgs}</div>'
                               f'<small>#{ident} · {size}</small></div>')
    order = ['Backgrounds and full-width bars', 'Main menu icons', 'Tiles, cards and frames', 'Panels and overlays',
             'Buttons and controls', 'Sliders, scrollbars and progress']
    order += sorted(set(cards)-set(order))
    nav, sections = [], []
    for name in order:
        if name not in cards:
            continue
        slug = ''.join(c if c.isalnum() else '-' for c in name.lower())
        nav.append(f'<a href="#{slug}">{esc(name)} <span>{len(cards[name])}</span></a>')
        sections.append(f'<section class="cat" id="{slug}"><h3>{esc(name)} <span>{len(cards[name])}</span></h3>'
                        f'<div class="pairs">{"".join(cards[name])}</div></section>')
    counts = {n: len(cards[n]) for n in order if n in cards}
    return ''.join(nav), ''.join(sections), len(changed), counts, len(written)


STYLE = '''
:root{color-scheme:dark;--bg:#0e1116;--card:#171b22;--line:#2a303a;--text:#e9edf2;--dim:#98a2b0;--link:#8fd3e0;--c1:#20252d;--c2:#2b313b}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.55 "Segoe UI",system-ui,sans-serif}
main,header{max-width:1500px;margin:0 auto;padding:0 28px}header{padding-top:48px}a{color:var(--link);text-decoration:none}
h1{font-size:30px;margin:0 0 8px}h2{font-size:23px;margin:72px 0 8px;border-top:1px solid var(--line);padding-top:32px}h3{font-size:17px;margin:36px 0 4px}
p{color:var(--dim);max-width:85ch;margin:4px 0 14px}h3 span,.tools a span{color:var(--dim);font-weight:400}
.stats{display:flex;gap:48px;flex-wrap:wrap;margin:28px 0}.stats b{display:block;font-size:34px;font-weight:600}.stats span{color:var(--dim)}
.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:18px;align-items:start}
figure{margin:0;min-width:0}figure img{display:block;width:100%;height:auto;border:1px solid var(--line);border-radius:6px}
figure.photo img{height:220px;object-fit:cover;object-position:50% 40%}figure.wide img{height:auto;max-height:70vh;object-fit:contain}
figcaption,small{font-size:12px;color:var(--dim)}
summary{cursor:pointer;padding:10px 0;font-size:16px}details{border-bottom:1px solid var(--line)}details>.row{padding:8px 0 20px}
iframe{width:100%;height:70vh;border:1px solid var(--line);border-radius:6px;margin-bottom:20px}
.tools{position:sticky;top:0;z-index:2;background:var(--bg);padding:12px 0;border-bottom:1px solid var(--line)}
.tools nav{display:flex;gap:6px 16px;flex-wrap:wrap;margin-top:8px;font-size:13px;max-height:30vh;overflow:auto}
input,select{font:inherit;background:var(--card);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:7px 10px;margin-right:8px}
.cat{scroll-margin-top:170px}.pairs{display:flex;flex-wrap:wrap;gap:12px}
.pair{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px;content-visibility:auto;contain-intrinsic-size:auto 250px auto 130px;max-width:100%}
.pair.wide{width:100%;max-width:900px;contain-intrinsic-size:auto 900px auto 260px}
.imgs{display:flex;gap:8px;align-items:flex-start}.imgs a{display:block;min-width:0;background:conic-gradient(var(--c1) 25%,var(--c2) 0 50%,var(--c1) 0 75%,var(--c2) 0) 0 0/16px 16px}
.imgs img{display:block;max-width:100%;height:auto;min-width:36px}.pair:not(.wide) .imgs img{max-width:min(170px,38vw)}.pair.wide .imgs a{flex:1}.pair.wide img{width:100%}
body.bg-black .imgs a{background:#000}body.bg-light{--c1:#c9ced5;--c2:#e6e9ed}
.hide{display:none}footer{margin:72px 0 40px}
@media(max-width:600px){main,header{padding-left:14px;padding-right:14px}.stats{gap:24px}.imgs img{max-width:38vw}}
'''

SCRIPT = '''
const q=document.getElementById('q'),bg=document.getElementById('bg'),found=document.getElementById('found');
q.addEventListener('input',()=>{
  const terms=q.value.split(/[\\s,]+/).filter(Boolean).map(t=>t.replace('#',''));
  const match=id=>!terms.length||terms.some(t=>{const r=t.match(/^(\\d+)-(\\d+)$/);return r?+id>=+r[1]&&+id<=+r[2]:id===t});
  let total=0;
  document.querySelectorAll('.cat').forEach(cat=>{
    let shown=0;
    cat.querySelectorAll('.pair').forEach(p=>{const ok=match(p.dataset.id);p.classList.toggle('hide',!ok);if(ok)shown++});
    cat.classList.toggle('hide',!shown);total+=shown;
  });
  found.textContent=terms.length?total+' shown':'';
});
bg.addEventListener('change',()=>document.body.className=bg.value);
'''


def main():
    legacy, _ = load(LEGACY, LEGACY_SHA1)
    v4, _ = load(V4, json.loads((PROJECT/'neoui_reports/V5_BUILD.json').read_text(encoding='utf-8'))['source_sha1'])
    v5, v5_sha = load(V5, json.loads((PROJECT/'neoui_reports/V5_BUILD.json').read_text(encoding='utf-8'))['sha1'])
    if set(legacy) != set(v5) or set(legacy) != set(v4):
        raise ValueError('record id sets differ')
    OUT.mkdir(parents=True, exist_ok=True)
    screen_html, screen_groups, photo_count, icons = screens(dict(legacy=legacy, v4=v4, v5=v5))
    nav, sections, changed, counts, unique = pairs(legacy, v5)
    earlier_html, sheet_count = earlier()
    concept_html, concept_count = concepts()
    total = len(legacy)
    in_v4 = sum(legacy[i]['raw'] != v4[i]['raw'] for i in legacy)
    stats = ''.join(f'<div><b>{n:,}</b><span>{label}</span></div>' for n, label in (
        (total, 'graphic records'), (changed, 'redrawn in v5'), (total-changed, 'untouched'), (in_v4, 'already redrawn in v4')))
    page = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NeoUI: legacy and new</title><style>{STYLE}</style></head><body>
<header><h1>NeoUI: legacy and new</h1>
<p>Škoda Kodiaq Columbus MIB2.5, skin3. Legacy is the M.I.B.-derived graphics file from before NeoUI. All renders here are made on a PC from the graphics files; none is a car screenshot. The only real car images are the photos of the legacy state. v4 is recorded as installed on the car. v5 is an offline build that has not been packaged or installed.</p>
<div class="stats">{stats}</div>
<p><a href="#screens">Screens</a> · <a href="#graphics">All changed graphics</a> · <a href="#earlier">Earlier sheets</a> · <a href="#concepts">Concepts</a></p></header>
<main>
<h2 id="screens">Screen previews</h2>{screen_html}
<h2 id="graphics">All changed graphics</h2>
<p>Each card shows legacy on the left and v5 on the right. Click a picture to open it at full size. Hover a card to see the firmware symbol names. Categories are a grouping made for this page. The car may tint some graphics at run time, which is not shown.</p>
<div class="tools"><input id="q" type="search" placeholder="Record id, e.g. 988 or 1635-1658" aria-label="Filter by record id">
<select id="bg" aria-label="Preview background"><option value="">Checkerboard</option><option value="bg-black">Black</option><option value="bg-light">Light checkerboard</option></select>
<span id="found"></span><nav>{nav}</nav></div>
{sections}
<h2 id="earlier">Earlier comparison sheets</h2>
<p>Sheets and samples made while building v3, v4 and v5, shown unchanged. v1 and v3 pictures are intermediate stages, not the current build.</p>{earlier_html}
<h2 id="concepts">Concept mockups</h2>
<p>Design proposals, not part of any build as drawn.</p>{concept_html}
<footer><p>Generated by tools/make_showcase.py from v5 SHA1 {v5_sha} and legacy SHA1 {LEGACY_SHA1}.</p></footer>
</main><script>{SCRIPT}</script></body></html>
'''
    (OUT/'index.html').write_text(page, encoding='utf-8')
    size = sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file())
    print(json.dumps(dict(output=str(OUT/'index.html'), files=sum(f.is_file() for f in OUT.rglob('*')), megabytes=round(size/1e6, 1),
                          records=total, changed=changed, untouched=total-changed, changed_v4=in_v4, unique_record_pngs=unique,
                          screen_groups=screen_groups, photos=photo_count, menu_icons=icons, sheets=sheet_count,
                          concepts=concept_count, categories=counts), indent=2))


if __name__ == '__main__':
    main()
