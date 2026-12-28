#!/usr/bin/env python3
"""Off-car candidate: NeoUI restyle of the navigation map POI category badges.

Reads the firmware-extract sk/eu images.cff, writes neoui_build/navpoi/ (candidate and
manifest) and neoui_previews/v6/poi/. It never writes into the firmware extract.

Every restyled image keeps its canvas and its alpha channel byte for byte, so footprint,
pointer tip and the anchors in resourceConfig.xml are unchanged. The white pictogram is
taken from the original as a coverage mask and composited on the new badge.
Brand logos, the Skoda badges, the border-crossing road sign, shadows, route/target
flags and pins are deliberately left alone.

  python nav_poi.py                  flat candidate and its previews (default)
  python nav_poi.py --style A|B|C    rounded candidate under neoui_build/navpoi/style_X/
  python nav_poi.py --compare        preview sheets only, writes no images.cff
"""
import hashlib
import json
import re
import struct
import sys
import zlib
from math import hypot
from pathlib import Path

import nav_poi_round as rounded
from canim import read_png
from cff import Cff
from mcf_inventory import write_png

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT.parent/'app50_extract/lba0/navigation/resources/app/sk/eu/images.cff'
SOURCE_SHA1 = '7ddc1c0545b4077cb904c26b57302925ea10360e'
CONFIG = SOURCE.parent/'resourceConfig.xml'
CAR = PROJECT/'neoui_workspace/nav_from_car'  # backup copied from the car, when present
BUILD = PROJECT/'neoui_build/navpoi'
PREVIEW = PROJECT/'neoui_previews/v6/poi'
ROOTS = ('poi\\skoda\\', 'poi\\1\\skoda\\')
KEEP = ('Border_Crossing', 'Skoda_Dealer', 'Skoda_Service')  # road sign and official logo cards

GRAPHITE_TOP, GRAPHITE_BOTTOM = (50, 59, 70), (22, 27, 34)
ICE_TOP, ICE_BOTTOM = (196, 232, 244), (128, 188, 212)
RIM_DARK = (10, 13, 17)
GLYPH = (250, 253, 255)


def clamp(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else v


def mix(a, b, t):
    return tuple(a[i]+(b[i]-a[i])*t for i in range(3))


def lum(px, i):
    return (px[i]*3+px[i+1]*6+px[i+2])/10


def decode(data):
    # canim.read_png wants a path; the archive hands out bytes.
    tmp = BUILD/'.decode.png'
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_bytes(data)
    try:
        return read_png(tmp)
    finally:
        tmp.unlink()


def encode(w, h, px):
    def chunk(tag, payload):
        body = tag+payload
        return struct.pack('>I', len(payload))+body+struct.pack('>I', zlib.crc32(body))
    scan = b''.join(b'\0'+px[y*w*4:(y+1)*w*4] for y in range(h))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(scan, 9))+chunk(b'IEND', b''))


def outside_distance(w, h, px, limit=4):
    """Distance from each pixel centre to the nearest mostly transparent pixel or canvas edge."""
    def solid(x, y):
        return 0 <= x < w and 0 <= y < h and px[(y*w+x)*4+3] >= 128
    out = []
    for y in range(h):
        for x in range(w):
            best = float(limit)
            for dy in range(-limit, limit+1):
                for dx in range(-limit, limit+1):
                    d = hypot(dx, dy)
                    if d < best and not solid(x+dx, y+dy):
                        best = d
            out.append(best)
    return out


def rows_of(px, w, y0, y1):
    ys = [i//4//w for i in range(0, len(px), 4) if px[i+3] > 200]
    return min(ys), max(ys)


def row_background(images):
    """Per-row luminance of the empty badge: median over all categories of the side columns."""
    w, h, first = images[0]
    mid = h//3
    left = next(x for x in range(w) if first[(mid*w+x)*4+3] > 200)
    result = []
    for y in range(h):
        values = sorted(lum(p, (y*w+x)*4) for _, _, p in images for x in range(left+2, left+5))
        result.append(values[len(values)//2])
    return result


def glyph_alpha(px, i, base):
    return clamp(((lum(px, i)-base)/max(1.0, 254-base)-0.07)/0.82)


def glyph_matte(w, h, px, background):
    distance = outside_distance(w, h, px)
    # No pictogram reaches the top three rows; what shows there is the old corner highlight.
    return [glyph_alpha(px, i*4, background[i//w]) if i >= 3*w and px[i*4+3] and distance[i] > 1.2 else 0.0
            for i in range(w*h)]


def badge(w, h, px, background):
    distance = outside_distance(w, h, px)
    top, bottom = rows_of(px, w, 0, h)
    edge = 1.0 if h < 45 else 1.35
    out = bytearray(px)
    for y in range(h):
        t = clamp((y-top)/max(1, bottom-top))
        fill, ice = mix(GRAPHITE_TOP, GRAPHITE_BOTTOM, t), mix(ICE_TOP, ICE_BOTTOM, t)
        for x in range(w):
            i = (y*w+x)*4
            if not px[i+3]:
                continue
            d = distance[y*w+x]
            color = mix(fill, ice, clamp(edge+1.0-d))
            color = mix(color, RIM_DARK, 0.35*clamp(1.7-d))  # holds the ice edge off a day map
            if d > 1.2:
                color = mix(color, GLYPH, glyph_alpha(px, i, background[y]))
            out[i:i+3] = bytes(round(c) for c in color)
    return bytes(out)


def stack(w, h, px):
    """Layer edges peeking out behind a clustered badge: keep the ridges as ice lines."""
    top, bottom = rows_of(px, w, 0, h)
    out = bytearray(px)

    def near(x, y, fallback):
        if 0 <= x < w and 0 <= y < h and px[(y*w+x)*4+3] > 60:
            return lum(px, (y*w+x)*4)
        return fallback

    for y in range(h):
        t = clamp((y-top)/max(1, bottom-top))
        fill, ice = mix(GRAPHITE_TOP, GRAPHITE_BOTTOM, t), mix(ICE_TOP, ICE_BOTTOM, t)
        for x in range(w):
            i = (y*w+x)*4
            if not px[i+3]:
                continue
            here = lum(px, i)
            ridge = max(clamp((here-near(x, y+1, here)-22)/30), clamp((here-near(x-1, y, here)-10)/22))
            if not (0 <= y-1 and px[((y-1)*w+x)*4+3] > 60):
                ridge = max(ridge, 0.85)  # outermost top line
            if x+1 >= w or px[(y*w+x+1)*4+3] <= 60:
                ridge = max(ridge, 0.75)  # outermost right line
            out[i:i+3] = bytes(round(c) for c in mix(fill, ice, ridge))
    return bytes(out)


def targets(names):
    categories = []
    for name in names:
        for root in ROOTS:
            rest = name[len(root):] if name.startswith(root) else ''
            if rest and '\\' not in rest and rest.endswith(('-06.png', '-HMI.png')):
                if rest.rsplit('-', 1)[0] not in KEEP:
                    categories.append(name)
    stacks = [root+'POI_Stack\\POI_Stack-06.png' for root in ROOTS]
    return categories, stacks


def paste(canvas, cw, ch, image, ox, oy, scale):
    w, h, px = image
    for y in range(h):
        for x in range(w):
            i = (y*w+x)*4
            a = px[i+3]/255
            if not a:
                continue
            for yy in range(oy+y*scale, oy+(y+1)*scale):
                for xx in range(ox+x*scale, ox+(x+1)*scale):
                    if 0 <= xx < cw and 0 <= yy < ch:
                        j = (yy*cw+xx)*4
                        for c in range(3):
                            canvas[j+c] = round(px[i+c]*a+canvas[j+c]*(1-a))


DAY, NIGHT = (232, 228, 217), (64, 58, 50)


def sheet(path, rows, cell, scale, columns):
    """rows: list of layered images [(image, dx, dy), ...]; each is drawn on night and day."""
    cw, chh = cell[0]*scale, cell[1]*scale
    lines = (len(rows)+columns-1)//columns
    width, height = cw*columns, chh*lines
    canvas = bytearray(bytes((*NIGHT, 255))*(width*height))
    for n, layers in enumerate(rows):
        ox, oy = n % columns*cw, n//columns*chh
        for image, dx, dy in layers:
            paste(canvas, width, height, image, ox+dx*scale, oy+dy*scale, scale)
    day = bytearray(bytes((*DAY, 255))*(width*height))
    for n, layers in enumerate(rows):
        ox, oy = n % columns*cw, n//columns*chh
        for image, dx, dy in layers:
            paste(day, width, height, image, ox+dx*scale, oy+dy*scale, scale)
    write_png(path, width, height*2, bytes(canvas+day), 'RGBA')


def previews(old, new, categories):
    PREVIEW.mkdir(parents=True, exist_ok=True)
    big = [n for n in categories if n.startswith(ROOTS[1]) and n.endswith('-06.png')]
    lists = [n for n in categories if n.startswith(ROOTS[1]) and n.endswith('-HMI.png')]
    small = [n for n in categories if n.startswith(ROOTS[0]) and n.endswith('-06.png')]
    stack_big, stack_small = ROOTS[1]+'POI_Stack\\POI_Stack-06.png', ROOTS[0]+'POI_Stack\\POI_Stack-06.png'
    for label, files in (('before', old), ('after', new)):
        img = {n: files[n] for n in big+lists+small+[stack_big, stack_small]}
        img = {n: decode(d) for n, d in img.items()}
        for scale, suffix in ((1, 'realsize'), (4, 'x4')):
            sheet(PREVIEW/f'badges58_{label}_{suffix}.png', [[(img[n], 3, 3)] for n in big], (64, 64), scale,
                  10 if scale == 1 else 7)
        sheet(PREVIEW/f'badges39_{label}_x4.png', [[(img[n], 3, 3)] for n in small], (50, 45), 4, 9)
        sheet(PREVIEW/f'list52_{label}_x2.png', [[(img[n], 3, 3)] for n in lists], (58, 58), 2, 10)
        names = [b for b in big if any(k in b for k in ('Gas_Station-', 'Car_Parks', 'Pharmacy', 'Coffee',
                                                        'Education', 'Hotels', 'Medical', 'Restaurants'))]
        clusters = [[(img[stack_big], 3, 3), (img[n], 3, 11)] for n in names]
        little = [[(img[stack_small], 8, 0), (img[n.replace(ROOTS[1], ROOTS[0])], 8, 8)] for n in names]
        for scale, suffix in ((1, 'realsize'), (4, 'x4')):
            sheet(PREVIEW/f'stacks_{label}_{suffix}.png', clusters+little, (72, 72), scale, len(names))


def styled_pixels(style, name, stacks, decoded, backgrounds):
    w, h, px = decoded[name]
    if style == 'flat':
        return stack(w, h, px) if name in stacks else badge(w, h, px, backgrounds[w, h])
    if name in stacks:
        return rounded.stack((w, h), style)
    return rounded.badge((w, h), glyph_matte(w, h, px, backgrounds[w, h]), style)


def load():
    raw = SOURCE.read_bytes()
    assert hashlib.sha1(raw).hexdigest() == SOURCE_SHA1, 'unexpected source images.cff'
    archive = Cff(raw)
    assert archive.pack() == raw, 'round trip not byte exact'
    old = archive.files()
    categories, stacks = targets(archive.names())
    decoded = {n: decode(old[n]) for n in categories+stacks}
    groups = {}
    for name in categories:
        w, h, _ = decoded[name]
        groups.setdefault((w, h), []).append(name)
    backgrounds = {size: row_background([decoded[n] for n in names]) for size, names in groups.items()}
    return raw, archive, old, categories, stacks, decoded, backgrounds


def shadow_targets(names):
    return [root+name for root in ROOTS for name in rounded.SHADOWS
            if root+name in names and not (root == ROOTS[1] and 'Shadow3D' in name)]


def anchors():
    """Entry name -> (x, y) offset from resourceConfig.xml."""
    text = CONFIG.read_text(encoding='utf-8-sig')
    found = re.findall(r'name="images\.cff:([^",]+),\d+,\d+,(\d+),(\d+),(-?\d+),(-?\d+)"', text)
    return {n: ((int(w), int(h)), (int(x), int(y))) for n, w, h, x, y in found}


def car_backup():
    """Confirm the car's files are the ones this candidate is built from."""
    files = {p.name.lower(): p for p in CAR.iterdir()} if CAR.is_dir() else {}
    if 'images.cff' not in files:
        return None
    assert files['images.cff'].read_bytes() == SOURCE.read_bytes(), 'car images.cff differs from the extract'
    assert files['resourceconfig.xml'].read_bytes() == CONFIG.read_bytes(), 'car resourceConfig.xml differs'
    return str(files['images.cff'].relative_to(PROJECT)).replace('\\', '/')


def build(style='flat'):
    raw, archive, old, categories, stacks, decoded, backgrounds = load()
    car = car_backup()
    shadows = [] if style == 'flat' else shadow_targets(set(archive.names()))
    for name in shadows:
        w, h, px = decoded[name] = decode(old[name])
        key = next(k for k in rounded.SHADOWS if name.endswith('skoda\\'+k))
        color = next(bytes(px[i:i+3]) for i in range(0, len(px), 4) if px[i+3])
        archive.replace(name, encode(w, h, rounded.map_shadow(w, h, key, style, max(px[3::4]), color)))
    for name in categories+stacks:
        w, h, px = decoded[name]
        styled = styled_pixels(style, name, stacks, decoded, backgrounds)
        assert style != 'flat' or styled[3::4] == px[3::4]
        archive.replace(name, encode(w, h, styled))
    candidate = archive.pack()

    # Verify the written bytes independently of the object that produced them.
    check, original = Cff(candidate), Cff(raw)
    new = check.files()
    assert check.index == original.index and check.names() == original.names()
    changed = sorted(n for n in new if new[n] != old[n])
    assert changed == sorted(categories+stacks+shadows), 'unexpected set of changed entries'
    assert check.pack() == candidate, 'candidate does not round-trip'
    placed = anchors()
    for name in changed:
        if name in placed:
            assert placed[name][0] == decoded[name][:2], 'canvas differs from resourceConfig: '+name
    for name in changed:
        w, h, px = decode(new[name])
        assert (w, h) == decoded[name][:2], name
        assert style != 'flat' or px[3::4] == decoded[name][2][3::4], name

    folder = BUILD if style == 'flat' else BUILD/f'style_{style}'
    out = folder/'eu/images.cff'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(candidate)
    manifest = {
        'status': 'off-car design candidate; not installable, never run on the unit',
        'source': {'sha1': SOURCE_SHA1, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)},
        'candidate': {'sha1': hashlib.sha1(candidate).hexdigest(),
                      'sha256': hashlib.sha256(candidate).hexdigest(), 'bytes': len(candidate)},
        'entries': len(new),
        'style': style,
        'car_backup_identical_to_source': car,
        'device_path': '/net/mmx/mnt/app/navigation/resources/app/sk/eu/images.cff',
        'changed_count': len(changed),
        'changed': [{'name': n, 'canvas': list(decoded[n][:2]),
                     'anchor': list(placed[n][1]) if n in placed else None,
                     'old_bytes': len(old[n]), 'new_bytes': len(new[n]),
                     'old_sha1': hashlib.sha1(old[n]).hexdigest(),
                     'new_sha1': hashlib.sha1(new[n]).hexdigest()} for n in changed],
    }
    (folder/'manifest.json').write_text(json.dumps(manifest, indent=1)+'\n', encoding='utf-8')
    if style == 'flat':
        previews(old, new, categories)
    else:
        final_preview(old, new, placed, style)
    print(json.dumps({k: manifest[k] for k in ('source', 'candidate', 'entries')}, indent=1))
    print('changed entries', len(changed), '(categories', len(categories), 'stacks', len(stacks),
          'shadows', len(shadows), ')')
    print('car backup identical:', car)


def final_preview(old, new, placed, style):
    """Original against the candidate, each badge composed with its shadow at the config anchors."""
    folder = PREVIEW.parent/'poi_round'
    folder.mkdir(parents=True, exist_ok=True)
    cache = {}

    def image(files, name):
        key = (id(files), name)
        if key not in cache:
            cache[key] = decode(files[name])
        return cache[key]

    cell, keys = 92, ('Car_Parks', 'Gas_Station', 'Pharmacy', 'Coffee_Shop', 'Hotels_and_Motels', 'Hospital',
                      'Airport', 'Restaurants')
    for scale, suffix in ((1, 'realsize'), (3, 'x3')):
        blocks = []
        for root in (ROOTS[1], ROOTS[0]):
            for view in ('Shadow2D', 'Shadow3D'):
                for stacked in (False, True):
                    items = []
                    for row, files in enumerate((old, new)):
                        for n, key in enumerate(keys):
                            ax, ay = n*cell+38, row*cell+78
                            layers = [f'{root}{view}\\POI_{view}-06.png', root+key+'-06.png']
                            if stacked:  # the cluster variants use their own, higher anchor
                                layers = [f'{root}POI_Stack\\{view}\\POI_Stack_{view}-06.png', layers[0],
                                          root+'POI_Stack\\POI_Stack-06.png', layers[1]]
                            for name in layers:
                                dx, dy = placed[name][1]
                                items.append((image(files, name), (ax+dx)*scale, (ay+dy)*scale))
                    blocks.append((2*cell*scale, scale, items))
        grid(folder/f'final_{style}_before_after_{suffix}.png', blocks, len(keys)*cell*scale)


SAMPLES = ('Car_Parks', 'Gas_Station', 'Pharmacy', 'Coffee_Shop', 'Hotels_and_Motels', 'Hospital', 'Airport',
           'Restaurants')
COMPARE = ('flat', 'A', 'B', 'C')


def grid(path, blocks, width):
    """blocks: (height, scale, [(image, x, y)]) stacked downwards, once on night and once on day."""
    height = sum(b[0] for b in blocks)
    halves = []
    for colour in (NIGHT, DAY):
        canvas = bytearray(bytes((*colour, 255))*(width*height))
        top = 0
        for tall, scale, items in blocks:
            for image, x, y in items:
                paste(canvas, width, height, image, x, top+y, scale)
            top += tall
        halves.append(bytes(canvas))
    write_png(path, width, height*2, b''.join(halves), 'RGBA')


def compare():
    """Current flat candidate against the three rounded styles. Preview images only."""
    _, _, _, _, stacks, decoded, backgrounds = load()

    def image(style, name):
        w, h, _ = decoded[name]
        return w, h, styled_pixels(style, name, stacks, decoded, backgrounds)

    folder = PREVIEW.parent/'poi_round'
    folder.mkdir(parents=True, exist_ok=True)
    big, small = ROOTS[1], ROOTS[0]
    margin, width = 130, 130+8*200
    large, real, little, clusters, little_clusters = [], [], [], [], []
    for row, style in enumerate(COMPARE):
        tag = rounded.label('NOW' if style == 'flat' else style)
        for items, step in ((large, 200), (real, 66), (clusters, 222), (little_clusters, 56)):
            items.append((tag, 4, row*step+(8 if step > 100 else 0), 1))
        for n, key in enumerate(SAMPLES):
            x = margin+n*200
            large.append((image(style, big+key+'-06.png'), x, row*200+12, 3))
            real.append((image(style, big+key+'-06.png'), margin+n*66, row*66+4, 1))
            real.append((image(style, small+key+'-06.png'), margin+8*66+24+n*50, row*66+12, 1))
            real.append((image(style, big+key+'-HMI.png'), margin+8*66+24+8*50+24+n*56, row*66+7, 1))
            for items, root, step, cell, scale in ((clusters, big, 222, 200, 3), (little_clusters, small, 56, 60, 1)):
                cx, cy = margin+n*cell, row*step+6
                items.append((image(style, root+'POI_Stack\\POI_Stack-06.png'), cx, cy, scale))
                items.append((image(style, root+key+'-06.png'), cx, cy+rounded.BADGE_DY*scale, scale))

    def pack(*parts):
        blocks = []
        for items, height in parts:
            for scale in sorted({i[3] for i in items}):
                blocks.append((0, scale, [(i[0], i[1], i[2]) for i in items if i[3] == scale]))
            blocks.append((height, 1, []))
        return blocks

    grid(folder/'compare.png', pack((large, 4*200+10), (real, 4*66+12)), width)
    grid(folder/'stacks.png', pack((clusters, 4*222+10), (little_clusters, 4*56+12)), width)
    print('wrote', folder/'compare.png', folder/'stacks.png')


if __name__ == '__main__':
    args = sys.argv[1:]
    if args == ['--compare']:
        compare()
    elif not args:
        build()
    elif len(args) == 2 and args[0] == '--style' and args[1] in ('flat', *rounded.STYLES):
        build(args[1])
    else:
        sys.exit(__doc__)
