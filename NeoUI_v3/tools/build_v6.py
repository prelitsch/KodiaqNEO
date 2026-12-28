#!/usr/bin/env python3
"""v6 design build on top of the installed v5 payload: page chevrons, the split Green Score leaf and its backdrop.
Offline only; not packaged for the car."""
from pathlib import Path
import hashlib
import json

from mcf_inventory import parse
from build_verified_v3 import rebuild, record_with_pixels
import v6_eco_arrows

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT/'neoui_build/v5/NeoUI_v5_skin3.mcf'
SOURCE_SHA1 = '2a48204e86b955e4ef3d0c6daf0b72b2c149dbb9'
OUT = PROJECT/'neoui_build/v6'
LEAF_OPTION = 'b'       # the owner's choice
EXPECTED = sorted([v6_eco_arrows.SMALL_LEAF, *v6_eco_arrows.ARROWS, *v6_eco_arrows.BIG_LEAVES,
                   v6_eco_arrows.BACKGROUND])


def build(data, rows):
    old = {r['id']: r for r in rows}
    pixels = v6_eco_arrows.icons(old, LEAF_OPTION)
    if sorted(pixels) != EXPECTED or any(pixels[i] == old[i]['raw'] for i in pixels):
        raise ValueError('the artwork does not match the intended records')
    return pixels, rebuild(data, rows, {i: record_with_pixels(old[i], raw) for i, raw in pixels.items()})


def main():
    blob = SOURCE.read_bytes()
    if hashlib.sha1(blob).hexdigest() != SOURCE_SHA1:
        raise ValueError('source is not the installed v5 payload')
    data, rows = parse(SOURCE)
    old = {r['id']: r for r in rows}
    pixels, result = build(data, rows)
    if build(data, rows)[1] != result:
        raise ValueError('rebuild is not deterministic')
    OUT.mkdir(parents=True, exist_ok=True)
    candidate = OUT/'NeoUI_v6_skin3.mcf'
    candidate.write_bytes(result)
    _, new_rows = parse(candidate)
    new = {r['id']: r for r in new_rows}
    changed = sorted(i for i in old if new[i]['record'] != old[i]['record'])
    if [r['id'] for r in new_rows] != [r['id'] for r in rows] or changed != EXPECTED:
        raise ValueError('unexpected record changes')
    if any(new[i]['raw'] != pixels[i] or (new[i]['width'], new[i]['height']) != (old[i]['width'], old[i]['height']) for i in pixels):
        raise ValueError('encoded pixels or geometry differ from the artwork')
    if rebuild(result, new_rows, {i: old[i]['record'] for i in changed}) != blob:
        raise ValueError('restore to v5 is not byte exact')
    report = dict(status='OFFLINE BUILD; NOT PACKAGED FOR THE CAR', source_sha1=SOURCE_SHA1, bytes=len(result),
                  sha1=hashlib.sha1(result).hexdigest(), sha256=hashlib.sha256(result).hexdigest(),
                  records=len(new_rows), changed=changed,
                  groups=dict(arrows=sorted(v6_eco_arrows.ARROWS),
                              leaf_option_b=sorted([v6_eco_arrows.SMALL_LEAF, *v6_eco_arrows.BIG_LEAVES]),
                              green_score_backdrop=[v6_eco_arrows.BACKGROUND]),
                  restore_to_v5_exact=True)
    (PROJECT/'neoui_reports/V6_BUILD.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
