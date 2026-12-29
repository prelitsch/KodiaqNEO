#!/usr/bin/env python3
"""Build the restyled navigation images.cff (style A, round balloons) from the factory style archive.

Deterministic, off-car. Reads neoui_workspace/nav_iso/extract/images.cff (SHA1 checked), redraws every
record of the families marked "restyle" in nav_v2_inventory (except the four Skoda service shadows),
keeps every other record byte-identical and writes:

  neoui_build/nav_v2/images.cff, manifest.json, SHA256SUMS
  neoui_previews/nav_v2/full/<family>_<n>.png   before/after contact sheets of all changed records
"""
import hashlib
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True

from cff import Cff
from nav_v2_design import (BADGES, EDGE, FLAGS, GLYPHS, GRAPHITE, RED, Art, badge, balloon, bbox,
                           city, cluster, disc_marker, flag_marker, head, marker, moved, outline_for, rubberband,
                           silhouette_shadow, size_of, union)
from nav_v2_inventory import (EXTRACT, FAMILIES, OUT as PREVIEWS, PROJECT, SOURCE, SOURCE_SHA1, decode, family, load,
                              sheet)

STYLE = 'A'
OUT = PROJECT/'neoui_build/nav_v2'
EXPECTED_CHANGED = 786
EXPECTED_UNCHANGED = 2561
ROOTS = ('poi\\1\\skoda\\', 'poi\\skoda\\')
SHADOW_2D_ALPHA = .28
SHADOW_3D_ALPHA = .32


def anchors_of():
    """Record name -> anchor from resourceConfig.xml (some entries carry a tint after the two numbers)."""
    text = (EXTRACT/'resourceConfig.xml').read_text(encoding='utf-8-sig')
    anchors = {}
    for n, x, y in re.findall(r'name="images\.cff:([^",]+),\d+,\d+,\d+,\d+,(-?\d+),(-?\d+)[,"]', text):
        anchors.setdefault(n, (int(x), int(y)))   # first entry: the lettered markers, not the plain one
    return anchors


def targets(files):
    """Names that get new artwork."""
    names = sorted(n for n in files if FAMILIES[family(n)][1] == 'restyle')
    return [n for n in names if not n.rsplit('\\', 1)[-1].startswith('Skoda_Service_Shadow')]


def split(name):
    root = next(r for r in ROOTS if name.startswith(r))
    return root, name[len(root):].split('\\')


def marker_outline(png):
    """The same balloon that marker() draws into the footprint of an original pin."""
    x0, y0, x1, y1 = bbox(png)
    cx, tip = (x0+x1)/2, y1-.2
    r = min((x1-x0)/2, (tip-y0)*.40)
    return balloon(STYLE, cx, y0+r+.3, r, tip), r


def ellipse(cx, cy, rx, ry):
    def sd(x, y):
        k = (((x-cx)/rx)**2+((y-cy)/ry)**2)**.5
        return (k-1)*min(rx, ry)
    return sd


def ground_shadow(size, cx, cy, rx, ry):
    """Tilted map: a soft flat ellipse on the ground, kept inside the canvas."""
    w, h = size
    cy = min(cy, h-ry-1)
    rx = min(rx, w-cx-1, cx-1)
    if rx < 2 or cy < 1:
        raise ValueError('ground shadow does not fit its canvas')
    art = Art(w, h)
    art.fill(ellipse(cx, cy, rx, ry), EDGE, SHADOW_3D_ALPHA, soft=2.0)
    return art.png()


def body_of(files, name, anchors):
    """(flat outline, radius, anchor of the body) for the object a shadow belongs to."""
    root, parts = split(name)
    group = parts[0]
    big = root == ROOTS[0]
    badge_size = (58, 58) if big else (44, 39)
    if group == 'Shadow2D' or group == 'Shadow3D':
        body = root+'Car_Parks-06.png'
        return outline_for(STYLE, badge_size), BADGES[badge_size][2], anchors[body]
    if group == 'POI_Stack':
        cx, cy, r, tip, _, _ = BADGES[badge_size]
        step = 4 if big else 3
        sd = union(balloon(STYLE, cx, cy+8, r, tip+8), head(STYLE, cx+2*step, cy+8-2*step, r))
        return sd, r, anchors[root+'POI_Stack\\POI_Stack-06.png']
    if group == 'Targets':
        kind = parts[-1].split('_Shadow')[0]
        body = root+'Targets\\'+('Stopover_0' if kind == 'Stopover' else kind)+'.png'
        size = size_of(files[body])
        cx, cy, r, tip = FLAGS[size]
        if kind == 'Misc' and size == (48, 52):
            sd = head(STYLE, cx, 22, r)
        else:
            sd = balloon(STYLE, cx, cy, r, tip)
        return sd, r, anchors[body]
    body = root+('Google\\Pin_0.png' if group == 'Google' else 'Dual_List_View\\Marker_A.png')
    sd, r = marker_outline(files[body])
    return sd, r, anchors[body]


def shadow(files, name, anchors):
    size = size_of(files[name])
    sd, r, (bx, by) = body_of(files, name, anchors)
    ax, ay = anchors[name]
    if 'Shadow3D' not in name and 'Shadow_3D' not in name:
        return silhouette_shadow(size, sd, (bx-ax+2.0, by-ay+1.5), SHADOW_2D_ALPHA, 3.0)
    x, y = -ax, -ay   # the map point inside the shadow canvas
    _, parts = split(name)
    if parts[0] == 'Shadow3D':
        return ground_shadow(size, x, y-.5, r*.62, r*.17)
    if parts[0] == 'POI_Stack':
        return ground_shadow(size, x+r*.2, y-1, r*.85, r*.2)
    if parts[0] == 'Targets' and parts[-1].startswith('Misc') and by == -22:   # centre anchored record
        y += r
    return ground_shadow(size, x+r*.5, y-r*.1, r*.85, r*.24)


def draw(files, name, anchors):
    root, parts = split(name)
    size = size_of(files[name])
    leaf = parts[-1][:-4]
    fam = family(name)
    if fam in ('poi_map', 'poi_list'):
        category = leaf.rsplit('-', 1)[0] if leaf.endswith(('-06', '-HMI')) else leaf
        if category not in GLYPHS:
            raise ValueError('no pictogram for '+category)
        return badge(STYLE, size, category)
    if fam.startswith('shadow_'):
        return shadow(files, name, anchors)
    if fam == 'stack':
        return cluster(STYLE, size, leaf.startswith('POI_Stack_White'))
    if fam in ('flags_static', 'flags_anim'):
        frame = None
        if fam == 'flags_anim':
            leaf, number_text = leaf.rsplit('_', 1)
            frame = int(number_text)-1
        number = None
        if leaf.startswith('Stopover_'):
            kind = 'Stopover'
            number = leaf.split('_')[1]
            number = None if number == '0' else number
        else:
            kind = {'Destination': 'Destination', 'Home_Destination': 'Home', 'Misc': 'Misc'}[leaf]
        return flag_marker(STYLE, size, kind, number, frame)
    if fam in ('pins_map', 'pins_list'):
        letter = leaf.split('_')[1]
        return marker(STYLE, files[name], RED, '' if letter == '0' else letter)
    if fam == 'marker_dual':
        return marker(STYLE, files[name], GRAPHITE, leaf[len('Marker_'):])
    if fam == 'marker_traffic':
        return disc_marker(STYLE, files[name], leaf[len('Map_List_Marker_'):])
    if fam == 'city':
        return city(STYLE, size, leaf in ('City_Center', 'City_Center_Capitol'))
    if fam == 'rubberband':
        x0, _, x1, _ = bbox(files[name])
        return rubberband(size, x1-x0 > 100)
    raise ValueError('no painter for '+name)


_STATE = {}


def _init():
    _STATE['files'] = load()
    _STATE['anchors'] = anchors_of()


def _work(name):
    return name, draw(_STATE['files'], name, _STATE['anchors'])


def render_all(names):
    with ProcessPoolExecutor(initializer=_init) as pool:
        return dict(pool.map(_work, names, chunksize=4))


def check(raw, old_raw, new):
    """Re-parse the written archive and prove what did and did not change."""
    before, after = Cff(old_raw), Cff(raw)
    if after.pack() != raw:
        raise ValueError('round trip differs')
    if before.names() != after.names() or before.index != after.index:
        raise ValueError('names or index differ')
    if before.header[:3]+before.header[5:] != after.header[:3]+after.header[5:]:
        raise ValueError('header differs')
    if [e[1:3] for e in before.entries] != [e[1:3] for e in after.entries]:
        raise ValueError('entry flags differ')
    old, got = before.files(), after.files()
    changed = [n for n in old if old[n] != got[n]]
    if sorted(changed) != sorted(new):
        raise ValueError('changed set differs from the plan')
    for name in changed:
        data = got[name]
        if data != new[name] or data[:8] != old[name][:8]:
            raise ValueError('wrong bytes: '+name)
        if size_of(data) != size_of(old[name]) or data[24:29] != old[name][24:29]:
            raise ValueError('size or pixel format differs: '+name)
        w, h, px = decode(data)
        if len(px) != w*h*4 or not any(px[3::4]):
            raise ValueError('undecodable or empty: '+name)
    return len(changed), len(old)-len(changed)


def contact_sheets(files, new):
    folder = PREVIEWS/'full'
    folder.mkdir(parents=True, exist_ok=True)
    groups = {}
    for name in sorted(new):
        groups.setdefault(family(name), []).append(name)
    written = []
    for key, names in sorted(groups.items()):
        per = 72 if key == 'flags_anim' else 24 if key == 'rubberband' else 96
        for page in range(0, len(names), per):
            part = names[page:page+per]
            # originals first, then the new artwork in the same order, separated by a light bar
            bar = (1180, 4, bytes((120, 130, 150, 255))*(1180*4))
            images = [decode(files[n]) for n in part]+[bar]+[decode(new[n]) for n in part]
            suffix = '' if len(names) <= per else '_%d' % (page//per+1)
            path = folder/(key+suffix+'.png')
            scale = 4 if key == 'city' else 1
            if key == 'city':
                images = [decode(files[n]) for n in part]+[decode(new[n]) for n in part]
            path.write_bytes(sheet(images, background=(96, 102, 112) if key.startswith('shadow') else (44, 46, 52),
                                   scale=scale))
            written.append(path.name)
    return written


def main():
    files = load()
    old_raw = SOURCE.read_bytes()
    names = targets(files)
    if (len(names), len(files)-len(names)) != (EXPECTED_CHANGED, EXPECTED_UNCHANGED):
        raise ValueError('unexpected record counts: %d changed of %d' % (len(names), len(files)))
    new = render_all(names)
    archive = Cff(old_raw)
    for entry in archive.entries:
        name = entry[0].decode('latin-1')
        if name in new:
            entry[3] = new[name]
    raw = archive.pack()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/'images.cff').write_bytes(raw)
    written = (OUT/'images.cff').read_bytes()
    changed, unchanged = check(written, old_raw, new)
    sha1, sha256 = hashlib.sha1(written).hexdigest(), hashlib.sha256(written).hexdigest()
    counts = {}
    for name in new:
        counts[family(name)] = counts.get(family(name), 0)+1
    manifest = dict(style=STYLE, source_sha1=SOURCE_SHA1, source_bytes=len(old_raw), bytes=len(written),
                    sha1=sha1, sha256=sha256, changed=changed, unchanged=unchanged, families=counts,
                    records=[dict(name=n, size=list(size_of(new[n])), old_sha256=hashlib.sha256(files[n]).hexdigest(),
                                  new_sha256=hashlib.sha256(new[n]).hexdigest()) for n in sorted(new)])
    (OUT/'manifest.json').write_bytes((json.dumps(manifest, indent=1)+'\n').encode())
    (OUT/'SHA256SUMS').write_bytes(('%s  images.cff\n' % sha256).encode())
    sheets = contact_sheets(files, new)
    print('changed', changed, 'unchanged', unchanged)
    print(json.dumps(counts, sort_keys=True))
    print('images.cff', len(written), 'bytes (source %d)' % len(old_raw))
    print('SHA1', sha1)
    print('SHA256', sha256)
    print('sheets', len(sheets), ' '.join(sheets))


if __name__ == '__main__':
    main()
