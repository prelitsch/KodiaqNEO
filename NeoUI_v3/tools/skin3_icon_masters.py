#!/usr/bin/env python3
"""Resolve and export the existing SKG13 skin3 icon artwork for local editing."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import argparse
import csv
import hashlib
import html
import json
import re
import zipfile

from images_res import resolve
from mcf_inventory import write_png
from viewhandler_image_refs import RX
from visual_build import read_png


MASTER_PREFIX = 'resources/masters/skin3-icons/'
METADATA_DIR = 'app50_extract/lba0/eso/hmi/lsd/Resources/skin1'
RES_SHA256 = '8d491108101560fcb0f1eca3eff7b46c023a30b0b970c37ba2d4cd831d71e0d1'
VIEW_SHA256 = '6f7cad69cdc7077c4aefc747931124e9acdbfb8e3f22295d28ec9304b8452256'


def digest(data):
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=2)
def resolve_aliases(project):
    metadata = project.parent / METADATA_DIR
    images = metadata / 'images.res'
    view = metadata / 'viewhandler.zip'
    if digest(images.read_bytes()) != RES_SHA256 or digest(view.read_bytes()) != VIEW_SHA256:
        raise ValueError('icon mapping requires the verified P4526 skin1 metadata used by skin3')
    names = defaultdict(set)
    with zipfile.ZipFile(view) as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            for match in RX.finditer(archive.read(entry)):
                names[int(match[1])].add(match[2].decode('ascii'))
    ambiguous = [logical for logical, aliases in names.items() if len(aliases) != 1]
    if ambiguous:
        raise ValueError(f'ambiguous firmware symbols: {ambiguous}')
    symbols = {logical: next(iter(aliases)) for logical, aliases in names.items()}
    by_record = defaultdict(list)
    for alias in resolve(images, symbols):
        if alias['mcf_id'] >= 0:
            by_record[alias['mcf_id']].append(alias)
    return dict(by_record)


def expanded_entries(ctx):
    """Map one physical PNG per record and retain every logical/layer alias."""
    records = ctx['inputs']['v2']['byid']
    aliases_by_record = resolve_aliases(ctx['project'])
    if records.keys() != aliases_by_record.keys():
        raise ValueError('images.res coverage differs from the validated skin3 record set')
    if ctx['base_targets'] & ctx['v2_delta']:
        raise ValueError('original v3 whitelist overlaps v2 edits')
    inventory = []
    expansion = {}
    original_names = {item['mcf_id']: name for name, item in ctx['catalog'].items()}
    for ident, row in sorted(records.items()):
        aliases = aliases_by_record[ident]
        symbols = sorted({alias['symbol'] for alias in aliases if alias['symbol']})
        icons = [symbol for symbol in symbols if symbol.startswith('ICONS_')]
        menu = [symbol for symbol in icons if '_MAIN_MENU_' in symbol]
        from_v2 = ident in ctx['v2_delta']
        item = dict(mcf_id=ident, dimensions=[row['width'], row['height']], mode=row['mode'],
                    icon=bool(icons), v2_change=from_v2, menu=bool(menu), logical_aliases=aliases)
        if ident in original_names:
            name = original_names[ident]
            item.update(name=name, master=ctx['catalog'][name]['master'].replace('\\', '/'),
                        status='existing v3 master')
        elif (icons or from_v2) and row['mode'] == '0x1104' and symbols:
            symbol = (menu or icons or symbols)[0]
            slug = re.sub(r'_PNG[A-Z0-9]?$', '', symbol).lower().replace('_', '-')
            if menu:
                family = 'v2-menu' if from_v2 else 'menu'
            elif from_v2:
                family = 'v2-shared'
            else:
                family = symbol.split('_', 2)[1].lower()
            name = f'skin3.{family}.mcf-{ident}'
            item.update(name=name, master=f'{MASTER_PREFIX}{family}/{ident:04d}-{slug[:40].rstrip("-")}.png',
                        status='offline master; review runtime use and shared aliases before release',
                        original_record_sha256=digest(row['record']), baseline_pixel_sha256=digest(row['raw']),
                        alpha_sha256=digest(row['raw'][3::4]),
                        affected_scope='skin3 bitmap binding; every listed alias shares this record',
                        confidence='Exact firmware table binding; on-screen use requires separate evidence',
                        evidence=['Verified image symbol in viewhandler.zip → logical ID/layer in images.res → exact v2 MCF record'])
            expansion[name] = item
        else:
            item['status'] = ('indexed image; palette workflow not verified' if row['mode'] != '0x1104'
                              else 'inventory only; outside the icon and v2 master sets')
        inventory.append(item)
    if not ctx['v2_delta'] <= {item['mcf_id'] for item in expansion.values()}:
        raise ValueError('v2 changes must all resolve to master files')
    return expansion, inventory


def gallery(project, entries):
    path = project/'neoui_previews/SKIN3_ICON_MASTERS.html'
    path.parent.mkdir(parents=True, exist_ok=True)
    e = html.escape
    cards = []
    for item in sorted(entries, key=lambda item: (not item['v2_change'], not item['menu'], item['mcf_id'])):
        if 'master' not in item:
            continue
        symbols = sorted({a['symbol'] for a in item['logical_aliases'] if a['symbol']})
        label = symbols[0] if symbols else item['name']
        if item['v2_change']:
            group = 'v2 MENU' if item['menu'] else 'v2 shared'
        elif item['menu']:
            group = 'MENU'
        else:
            relative = item['master'].removeprefix(MASTER_PREFIX).removeprefix('resources/masters/')
            group = relative.split('/')[0]
        refs = ''.join(f'<li>{e(a["symbol"])} · logical {a["logical_id"]} · {a["layer"]}</li>'
                       for a in item['logical_aliases'])
        source = '../'+item['master']
        cards.append(f'<article data-group="{e(group)}"><a href="{e(source)}"><img loading="lazy" src="{e(source)}" alt=""></a>'
                     f'<h2>{e(label)}</h2><p>{e(group)} · MCF {item["mcf_id"]} · {item["dimensions"][0]} × {item["dimensions"][1]}</p>'
                     f'<p><code>{e(item["name"])}</code></p><details><summary>File and firmware aliases</summary>'
                     f'<p>{e(item["master"])}</p><ul>{refs}</ul></details></article>')
    path.write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><title>NeoUI skin3 icon masters</title>
<style>body{font:16px system-ui;background:#121923;color:#edf4f7;margin:24px}label{display:block;margin-block:1em}input,select{font:inherit;padding:8px}main{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}article{border:1px solid #526271;padding:12px;overflow-wrap:anywhere}article[hidden]{display:none}h2{font-size:15px;margin-block:8px}p{margin-block:6px}li{font-size:13px}img{width:100%;height:100px;object-fit:contain;background:repeating-conic-gradient(#354353 0 25%,#202b39 0 50%) 0/16px 16px}a{color:#93dbef}</style>
<h1>Skin3 icon masters</h1><p>Search by firmware name, record number or build key. The gallery opens the actual editable PNG. Shared aliases identify the same bitmap. Firmware symbols do not establish visibility on this car.</p>
<label>Search <input id="query" type="search" placeholder="navigation, phone, 1821"></label>
<label>Group <select id="group"><option value="">All masters</option></select></label><p id="count" role="status"></p><main>'''+''.join(cards)+'''</main>
<script>const cards=[...document.querySelectorAll('article')], query=document.querySelector('#query'), group=document.querySelector('#group'), count=document.querySelector('#count');
for(const name of new Set(cards.map(card=>card.dataset.group))) group.add(new Option(name,name));
const rows=cards.map(card=>[card,card.textContent.toLowerCase()]);
function filter(){const terms=query.value.toLowerCase().trim().split(/\\s+/);let visible=0;for(const [card,text] of rows){card.hidden=!!(group.value&&group.value!==card.dataset.group)||!terms.every(t=>text.includes(t));if(!card.hidden)visible++;}count.textContent=visible+' masters shown';}
query.addEventListener('input',filter);group.addEventListener('change',filter);filter();</script></html>''', encoding='utf-8')
    return path


def export(project):
    from build_visual_revision import inside, load_context, previous, read_json, workspace_staging, write_json

    ctx = load_context(project, include_icons=False)
    v2 = ctx['inputs']['v2']['byid']
    expansion, inventory = expanded_entries(ctx)
    masters = project/'resources/masters'
    destination = inside(masters, 'skin3-icons')
    if destination.exists():
        stored = read_json(destination/'catalog.json')
        if stored != expansion:
            raise ValueError('existing expansion differs from the verified catalog')
        # A repeated export is an inventory refresh and preserves user edits.
        for item in expansion.values():
            if not inside(destination, item['master'].removeprefix(MASTER_PREFIX)).is_file():
                raise ValueError('missing existing master: '+item['master'])
    else:
        _, rows = previous(ctx)
        current = {row['id']: row for row in rows}
        with workspace_staging(masters) as staging:
            for item in expansion.values():
                ident = item['mcf_id']
                row = current[ident]
                if row['record'] != v2[ident]['record']:
                    raise ValueError(f'newly exported record {ident} differs from its verified v2 source')
                path = inside(staging, item['master'].removeprefix(MASTER_PREFIX))
                write_png(path, row['width'], row['height'], row['raw'], 'RGBA')
                if read_png(path, row['width'], row['height']) != row['raw']:
                    raise ValueError(f'PNG round-trip differs for record {ident}')
            write_json(staging/'catalog.json', expansion)
            staging.rename(destination)
    out = project/'neoui_workspace/skin3_catalog'
    out.mkdir(parents=True, exist_ok=True)
    write_json(out/'records.json', dict(images_res_sha256=RES_SHA256, viewhandler_sha256=VIEW_SHA256,
                                       records=inventory))
    with (out/'records.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['MCF ID','Width','Height','Mode','Icon','MENU','V2 change','Build key','Master','Status','Logical aliases'])
        for item in inventory:
            writer.writerow([item['mcf_id'], *item['dimensions'], item['mode'], item['icon'], item['menu'],
                             item['v2_change'], item.get('name',''), item.get('master',''), item['status'],
                             ' | '.join(f'{a["logical_id"]} {a["layer"]} {a["symbol"]}' for a in item['logical_aliases'])])
    page = gallery(project, inventory)
    print(json.dumps(dict(records=len(inventory), named_icons=sum(item['icon'] for item in inventory),
                          v2_menu_icons=sum(item['v2_change'] and item['menu'] for item in inventory),
                          v2_assets=len(ctx['v2_delta']), added_masters=len(expansion),
                          total_masters=len(expansion)+len(ctx['catalog']), gallery=str(page)), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    export(Path(__file__).resolve().parents[1])
