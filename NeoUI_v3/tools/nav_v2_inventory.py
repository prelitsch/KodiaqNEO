#!/usr/bin/env python3
"""Inventory and contact sheets of the navigation images.cff the car loads (style ISO copy).

Read-only on the source. Writes neoui_previews/nav_v2/sheets/*.png and inventory.json.
"""
import hashlib
import json
import re
import struct
import sys
import zlib
from pathlib import Path

sys.dont_write_bytecode = True

from cff import Cff

PROJECT = Path(__file__).resolve().parents[1]
EXTRACT = PROJECT/'neoui_workspace/nav_iso/extract'
SOURCE = EXTRACT/'images.cff'
SOURCE_SHA1 = '7ddc1c0545b4077cb904c26b57302925ea10360e'
OUT = PROJECT/'neoui_previews/nav_v2'

# Family key -> (title, verdict, where it is shown according to resourceConfig.xml, note)
FAMILIES = {
    'poi_map': ('POI category badges, map', 'restyle', 'bottom-centre anchor: placed on the map', ''),
    'poi_list': ('POI category icons, list', 'restyle', 'anchor 0,0: drawn as a screen image (-HMI name)', ''),
    'poi_logo_cards': ('Skoda dealer/service, Autostadt and border crossing', 'leave', 'map and list', 'brand marks / road sign'),
    'brands_map': ('Brand logo badges, map', 'leave', 'map', 'brand logos'),
    'brands_list': ('Brand logo badges, list', 'leave', 'screen', 'brand logos'),
    'shadow_poi': ('POI badge shadows', 'restyle', 'under map badges (same anchor)', 'must follow the new outline'),
    'shadow_brand': ('Brand badge shadows', 'leave', 'under brand badges', 'belongs to unchanged logos'),
    'stack': ('Cluster stack behind a badge', 'restyle', 'map, several POI in one place', ''),
    'shadow_stack': ('Cluster stack shadows', 'restyle', 'under stacks', ''),
    'flags_static': ('Destination, stopover, home and misc flags', 'restyle', 'map, anchored at the foot', 'stopover numbers must stay'),
    'flags_anim': ('Animated destination and stopover flags (12 frames)', 'restyle', 'map, Targets_animated frames', 'frame count and order must stay'),
    'shadow_flags': ('Flag shadows', 'restyle', 'under flags', 'only if the flag outline changes'),
    'pins_map': ('Lettered pins A-H, map', 'restyle', 'map, anchored at the tip (Google folder)', ''),
    'pins_list': ('Lettered pins A-H, list', 'restyle', 'anchor 0,0 (_HMI name)', ''),
    'shadow_pins': ('Pin shadows', 'restyle', 'under pins', ''),
    'marker_dual': ('Dual list view markers', 'restyle', 'map, split screen list (folder name)', ''),
    'shadow_dual': ('Dual list marker shadows', 'restyle', 'under markers', ''),
    'marker_traffic': ('Traffic list markers', 'restyle', 'map, traffic list selection (folder name)', 'frame only, letters stay'),
    'city': ('City centre dots', 'restyle', 'map', 'very small'),
    'shadow_city': ('City dot shadows', 'leave', 'under city dots', 'already neutral'),
    'rubberband': ('Rubber band via point', 'restyle', 'map, dragging a route', ''),
    'pnav': ('PNAV route posts', 'leave', 'map, along the route', 'purpose uncertain; route colouring'),
    'tmc_on': ('Traffic events on route (TMC)', 'leave', 'map and list', 'traffic warnings'),
    'tmc_beside': ('Traffic events beside route (TMC)', 'leave', 'map and list', 'traffic warnings'),
    'tmc_was': ('Traffic events formerly on route (TMC)', 'leave', 'map and list', 'traffic warnings'),
    'shadow_tmc': ('Traffic event shadows', 'leave', 'under traffic events', 'traffic warnings'),
    'vza': ('Speed limit signs', 'leave', 'map/guidance (vza)', 'speed limit signs'),
    'roadshields': ('Country road number shields', 'leave', 'road labels on map', 'road signs'),
    'roadclass': ('Road class pictures', 'leave', 'road class (resource without anchor)', 'motorway/road sign pictures'),
    'countryflags': ('Country flags', 'leave', 'country list/border', 'national flags'),
}


def family(name):
    parts = name.split('\\')
    top, leaf, folders = parts[0], parts[-1], parts[1:-1]
    if folders and folders[0] == '1':
        folders = folders[1:]
    if top == 'roadicon':
        return 'roadshields'
    if top in ('vza', 'roadclass', 'countryflags'):
        return top
    if top == 'tti':
        if 'On_Route' in folders:
            return 'tmc_on'
        if 'Beside_Route' in folders:
            return 'tmc_beside'
        return 'tmc_was' if 'Was_On_Route' in folders else 'shadow_tmc'
    shadow = any(f.startswith('Shadow') for f in folders)
    group = folders[1] if len(folders) > 1 else ''
    if group == 'POI_Brands':
        return 'shadow_brand' if shadow else 'brands_list' if leaf.endswith('-HMI.png') else 'brands_map'
    if group == 'POI_Stack':
        return 'shadow_stack' if shadow else 'stack'
    if group in ('Targets', 'Targets_animated'):
        return 'shadow_flags' if shadow else 'flags_anim' if 'animated' in group else 'flags_static'
    if group == 'Google':
        return 'shadow_pins' if shadow else 'pins_list' if leaf.endswith('_HMI.png') else 'pins_map'
    if group == 'Dual_List_View':
        return 'shadow_dual' if shadow else 'marker_dual'
    if group == 'Cities':
        return 'shadow_city' if shadow else 'city'
    if group == 'Traffic_List':
        return 'marker_traffic'
    if group == 'Rubberband':
        return 'rubberband'
    if group == 'PNAV':
        return 'pnav'
    if shadow:
        return 'shadow_poi'
    if re.match(r'(Skoda_|Border_Crossing|Autostadt)', leaf):
        return 'poi_logo_cards'
    return 'poi_list' if leaf.endswith('-HMI.png') else 'poi_map'


def decode(data):
    """8-bit RGBA, non-interlaced PNG bytes -> (w, h, pixels)."""
    pos, idat, w, h = 8, [], 0, 0
    while pos < len(data):
        length, tag = struct.unpack_from('>I4s', data, pos)
        body = data[pos+8:pos+8+length]
        if tag == b'IHDR':
            w, h, depth, colour, _, _, interlace = struct.unpack('>IIBBBBB', body)
            if (depth, colour, interlace) != (8, 6, 0):
                raise ValueError('unexpected PNG format')
        elif tag == b'IDAT':
            idat.append(body)
        pos += 12+length
    scan = zlib.decompress(b''.join(idat))
    stride, out, prev = w*4, bytearray(), bytearray(w*4)
    for y in range(h):
        at = y*(stride+1)
        kind, row = scan[at], bytearray(scan[at+1:at+1+stride])
        if kind:
            for x in range(stride):
                a = row[x-4] if x >= 4 else 0
                b, c = prev[x], prev[x-4] if x >= 4 else 0
                if kind == 1:
                    p = a
                elif kind == 2:
                    p = b
                elif kind == 3:
                    p = (a+b)//2
                else:
                    q = a+b-c
                    pa, pb, pc = abs(q-a), abs(q-b), abs(q-c)
                    p = a if pa <= pb and pa <= pc else b if pb <= pc else c
                row[x] = (row[x]+p) & 255
        out += row
        prev = row
    return w, h, bytes(out)


def encode(w, h, px):
    def chunk(tag, payload):
        body = tag+payload
        return struct.pack('>I', len(payload))+body+struct.pack('>I', zlib.crc32(body))
    scan = b''.join(b'\0'+px[y*w*4:(y+1)*w*4] for y in range(h))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(scan, 9))+chunk(b'IEND', b''))


def sheet(images, background=(44, 46, 52), scale=1, width=1200, pad=6):
    """Images laid out left to right, wrapping; returns PNG bytes."""
    places, x, y, line = [], pad, pad, 0
    for w, h, px in images:
        cw, ch = w*scale, h*scale
        if x+cw+pad > width and x > pad:
            x, y, line = pad, y+line+pad, 0
        places.append((x, y, w, h, px))
        x, line = x+cw+pad, max(line, ch)
    height = y+line+pad
    canvas = bytearray(bytes((*background, 255))*(width*height))
    for ox, oy, w, h, px in places:
        for j in range(h):
            for i in range(w):
                at = (j*w+i)*4
                a = px[at+3]/255
                if not a:
                    continue
                for yy in range(oy+j*scale, oy+(j+1)*scale):
                    for xx in range(ox+i*scale, min(width, ox+(i+1)*scale)):
                        k = (yy*width+xx)*4
                        for c in range(3):
                            canvas[k+c] = round(px[at+c]*a+canvas[k+c]*(1-a))
    return encode(width, height, bytes(canvas))


def load():
    raw = SOURCE.read_bytes()
    if hashlib.sha1(raw).hexdigest() != SOURCE_SHA1:
        raise ValueError('unexpected images.cff')
    return Cff(raw).files()


def main():
    files = load()
    groups = {}
    for name in sorted(files):
        groups.setdefault(family(name), []).append(name)
    if set(groups) != set(FAMILIES):
        raise ValueError('families differ: %s' % (set(groups) ^ set(FAMILIES)))
    folder = OUT/'sheets'
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for key, (title, verdict, shown, note) in FAMILIES.items():
        names = groups[key]
        sizes = {}
        for name in names:
            w, h = struct.unpack('>II', files[name][16:24])
            sizes['%dx%d' % (w, h)] = sizes.get('%dx%d' % (w, h), 0)+1
        shown_names = names
        if key == 'roadshields':  # one country per sheet would be 46 sheets; a sample is enough
            shown_names = names[::9]
        if key == 'flags_anim':
            shown_names = [n for n in names if '\\1\\' in n]
        scale = 3 if key in ('city', 'shadow_city', 'pnav') else 1
        (folder/(key+'.png')).write_bytes(sheet([decode(files[n]) for n in shown_names], scale=scale))
        rows.append(dict(family=key, title=title, verdict=verdict, shown=shown, note=note,
                         count=len(names), sizes=sizes, names=names, sheet='sheets/%s.png' % key,
                         sheet_shows=len(shown_names)))
        print(key, verdict, len(names), sizes)
    total = sum(r['count'] for r in rows)
    (OUT/'inventory.json').write_text(json.dumps(dict(source_sha1=SOURCE_SHA1, records=total, families=rows),
                                                 indent=1)+'\n', encoding='utf-8')
    print('total', total, 'restyle', sum(r['count'] for r in rows if r['verdict'] == 'restyle'))


if __name__ == '__main__':
    main()
