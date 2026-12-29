#!/usr/bin/env python3
"""images.cff v3: the v2 archive with the subtler grouped-POI stack. Offline only; not packaged.

One translucent disc instead of two solid ones, radius 80 percent, as approved in
neoui_previews/nav_panel/compare.html. Changes the four stack bitmaps and the two 2D stack shadows
(the 3D shadows are ground ellipses that do not follow the disc shapes). Writes:

  neoui_build/nav_v3/images.cff, manifest.json, SHA256SUMS
  neoui_previews/v9/nav_stack_before_after.png
"""
import hashlib
import json
import sys

sys.dont_write_bytecode = True

import preview_nav_panel as preview
from build_nav_v2 import SHADOW_2D_ALPHA, anchors_of, check
from cff import Cff
from nav_v2_design import BADGES, EDGE, Art, balloon, head, moved, size_of
from nav_v2_inventory import PROJECT, SOURCE, decode, load, sheet

BASE = PROJECT/'neoui_build/nav_v2/images.cff'
BASE_SHA1 = 'd1f069e0242e2fd7434051fd171c5b17c37393b7'
OUT = PROJECT/'neoui_build/nav_v3'
SHEET = PROJECT/'neoui_previews/v9/nav_stack_before_after.png'
ROOTS = (('poi\\1\\skoda\\', (58, 58), 4), ('poi\\skoda\\', (44, 39), 3))
DISC_ALPHA = .45


def outlines(badge_size, step):
    """The front balloon (badge drawn at (0, 8)) and the single disc behind it."""
    cx, cy, r, tip, _, ring_w = BADGES[badge_size]
    front = balloon('A', cx, cy+8, r, tip+8)
    disc = head('A', cx+1.5*step, cy+8-1.5*step, r*.80)
    return front, disc, ring_w


def stack(size, badge_size, step, light):
    front, disc, ring_w = outlines(badge_size, step)

    def behind(x, y):
        return max(disc(x, y), -front(x, y)+.8)
    art = Art(*size)
    art.fill(behind, (255, 255, 255) if light else (176, 182, 194), DISC_ALPHA)
    art.fill(lambda x, y: max(behind(x, y), -disc(x, y)-ring_w*.6), (255, 255, 255), .35)
    return art.png()


def shadow(size, badge_size, step, place):
    """Same offset and softness as v2; the disc casts as much less shadow as it is translucent."""
    front, disc, _ = outlines(badge_size, step)
    front, disc = moved(front, *place), moved(disc, *place)
    art = Art(*size)
    art.fill(lambda x, y: max(disc(x, y), -front(x, y)), EDGE, SHADOW_2D_ALPHA*DISC_ALPHA, grow=.3, soft=3.0)
    art.fill(front, EDGE, SHADOW_2D_ALPHA, grow=.3, soft=3.0)
    return art.png()


def draw(files, anchors):
    new = {}
    for root, badge_size, step in ROOTS:
        for stem, light in (('POI_Stack', False), ('POI_Stack_White', True)):
            name = root+'POI_Stack\\'+stem+'-06.png'
            new[name] = stack(size_of(files[name]), badge_size, step, light)
        name = root+'POI_Stack\\Shadow2D\\POI_Stack_Shadow2D-06.png'
        bx, by = anchors[root+'POI_Stack\\POI_Stack-06.png']
        ax, ay = anchors[name]
        new[name] = shadow(size_of(files[name]), badge_size, step, (bx-ax+2.0, by-ay+1.5))
    for stem, light in (('POI_Stack', False), ('POI_Stack_White', True)):
        if new['poi\\1\\skoda\\POI_Stack\\'+stem+'-06.png'] != preview.subtle_stack(light):
            raise ValueError('stack differs from the approved preview')
    return new


def stack_sheet(before, after):
    """Top row v2, bottom row v3, the badge composed on top of each stack; shadows alone at the end."""
    def composed(files, root, name):
        w, h, px = decode(files[root+'POI_Stack\\'+name])
        bw, bh, badge = decode(files[root+'Gas_Station-06.png'])
        out = bytearray(px)
        for y in range(min(bh, h-8)):
            for x in range(min(bw, w)):
                s, d = (y*bw+x)*4, ((y+8)*w+x)*4
                a = badge[s+3]
                if a:
                    total = a*255+out[d+3]*(255-a)
                    for c in range(3):
                        out[d+c] = (badge[s+c]*a*255+out[d+c]*out[d+3]*(255-a))//total
                    out[d+3] = total//255
        return w, h, bytes(out)

    def row(files):
        out = []
        for root, _, _ in ROOTS:
            out += [composed(files, root, 'POI_Stack-06.png'), composed(files, root, 'POI_Stack_White-06.png'),
                    decode(files[root+'POI_Stack\\Shadow2D\\POI_Stack_Shadow2D-06.png'])]
        return out
    bar = (1180, 4, bytes((120, 130, 150, 255))*(1180*4))
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    SHEET.write_bytes(sheet(row(before)+[bar]+row(after), background=(96, 102, 112), scale=4))


def main():
    old_raw = BASE.read_bytes()
    if hashlib.sha1(old_raw).hexdigest() != BASE_SHA1:
        raise ValueError('base is not the v2 images.cff')
    factory, anchors = load(), anchors_of()
    before = Cff(old_raw).files()
    new = draw(factory, anchors)
    if draw(factory, anchors) != new:
        raise ValueError('drawing is not deterministic')
    archive = Cff(old_raw)
    for entry in archive.entries:
        name = entry[0].decode('latin-1')
        if name in new:
            entry[3] = new[name]
    raw = archive.pack()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/'images.cff').write_bytes(raw)
    written = (OUT/'images.cff').read_bytes()
    changed, unchanged = check(written, old_raw, new)     # also proves names, sizes, format and the other records
    restore = Cff(written)
    for entry in restore.entries:
        name = entry[0].decode('latin-1')
        if name in new:
            entry[3] = before[name]
    if restore.pack() != old_raw:
        raise ValueError('restore to v2 is not byte exact')
    stock = Cff(SOURCE.read_bytes()).files()
    after = Cff(written).files()
    against_stock = sum(stock[n] != after[n] for n in stock)
    sha1, sha256 = hashlib.sha1(written).hexdigest(), hashlib.sha256(written).hexdigest()
    manifest = dict(status='OFFLINE BUILD; NOT PACKAGED FOR THE CAR', base='nav_v2', base_sha1=BASE_SHA1,
                    base_bytes=len(old_raw), bytes=len(written), sha1=sha1, sha256=sha256, changed=changed,
                    unchanged=unchanged, changed_against_factory=against_stock, restore_to_v2_exact=True,
                    records=[dict(name=n, size=list(size_of(new[n])),
                                  old_sha256=hashlib.sha256(before[n]).hexdigest(),
                                  new_sha256=hashlib.sha256(new[n]).hexdigest()) for n in sorted(new)])
    (OUT/'manifest.json').write_bytes((json.dumps(manifest, indent=1)+'\n').encode())
    (OUT/'SHA256SUMS').write_bytes(('%s  images.cff\n' % sha256).encode())
    stack_sheet(before, after)
    print({k: v for k, v in manifest.items() if k != 'records'})


if __name__ == '__main__':
    main()
