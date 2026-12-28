#!/usr/bin/env python3
"""Create a personal SD review package for the v6 skin and navigation image file. Defaults to PRECHECK;
never arms installation.

Contains proprietary/generated MCFs and navigation images: output is local-only and ignored by Git.
The writable engine is included for review, with compiled approval/skin gates 0.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import zipfile

from build_visual_revision import PROJECT, identity, read_json, write_json, workspace_staging
from build_verified_v3 import rebuild
from mcf_inventory import parse, write_png
from v5_safety import DIGITS
import build_v4
import build_v5
import build_v6
import cff
import nav_poi

ROOT=PROJECT.parent
SOURCE=PROJECT/'tools/car_run'
METADATA=dict(images_res='66dbe279caba75ad1fd4c0cccd5e636756da2de8',view='844c4127775432fdeb63ee6f020578e7ad015846',
              ambience='2b32d5611856cb74f9c57ed596bd83dd98c82b71',info='f1a2ac9acacffa5576cc58203d7c8f5e876e7f5b')


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def kib(size):return (size+1023)//1024


APPROVAL=PROJECT/'changesets/install-approval.json'
CANDIDATE_SHA1='2b15839ea2501818629979416e2e9336ddeec189'
NAV_SHA1='aa4a8c6e0fdaad82d43e3d1baa65ddaebfa9a5c3'
NAV_CANDIDATE=PROJECT/'neoui_build/navpoi/style_A/eu/images.cff'
NAV_FROM_CAR=PROJECT/'neoui_workspace/nav_from_car/IMAGES.CFF'
NAV_CONFIG_FROM_CAR=PROJECT/'neoui_workspace/nav_from_car/resourceConfig.xml'
NAV_STYLE='A'


def approval_for(candidate_sha256, nav_sha256, path=APPROVAL):
    """The owner's install approval covers one exact skin and one exact navigation file.

    The navigation file is a separate gate: a record that does not name it unlocks nothing.
    """
    if not path.exists():return None
    record=read_json(path)
    if record.get('candidate_sha256')!=candidate_sha256 or record.get('nav_sha256')!=nav_sha256:return None
    if not all(record.get(k) for k in ['date','approval','selected_skin3_evidence','precheck_evidence','nav_approval','nav_precheck_evidence']):
        raise ValueError('install approval record is incomplete')
    return record


def unlock_runner(runner):
    for gate in ['RELEASE_APPROVED','SKIN3_CONFIRMED','NAV_APPROVED']:
        if runner.count(gate+'=0\n')!=1:raise ValueError('entry template gate not found exactly once: '+gate)
        runner=runner.replace(gate+'=0\n',gate+'=1\n')
    return runner


def validate_build():
    """Rebuild into a scratch folder, require the reviewed candidate bytes, then check them against v5."""
    candidate = build_v6.OUT/'NeoUI_v6_skin3.mcf'
    data = candidate.read_bytes()
    if hashlib.sha1(data).hexdigest() != CANDIDATE_SHA1:
        raise ValueError('candidate is not the reviewed v6 build')
    reviewed_out = build_v6.OUT
    with workspace_staging(PROJECT/'neoui_build/car_packages') as tmp:
        build_v6.OUT = tmp
        try:
            build_v6.main()
            if (tmp/candidate.name).read_bytes() != data:
                raise ValueError('current artwork no longer reproduces the reviewed candidate')
        finally:
            build_v6.OUT = reviewed_out
    report = read_json(PROJECT/'neoui_reports/V6_BUILD.json')
    blob = build_v6.SOURCE.read_bytes()
    if identity(data) != {k: report[k] for k in ['bytes', 'sha1', 'sha256']}:
        raise ValueError('build report/candidate identity mismatch')
    _, old_rows = parse(build_v6.SOURCE)
    _, rows = parse(candidate)
    if [r['id'] for r in rows] != [r['id'] for r in old_rows]:
        raise ValueError('record inventory differs from v5')
    changed, geometry = set(), set()
    for old, new in zip(old_rows, rows):
        if old['record'] != new['record']:
            changed.add(new['id'])
        if (old['width'], old['height'], old['mode']) != (new['width'], new['height'], new['mode']):
            geometry.add(new['id'])
    if changed != declared_ids(report) or changed != set(report['changed']) or geometry:
        raise ValueError('changed records differ from the build report')
    if rebuild(data, rows, {r['id']: r['record'] for r in old_rows if r['id'] in changed}) != blob:
        raise ValueError('independent exact v5 restoration failed')
    validation = dict(record_count=len(rows), changed_records=len(changed), unchanged_records=len(rows)-len(changed),
                      geometry_preserved=True, exact_v5_restore=True)
    return report, data, validation


def validate_nav(states, previews):
    """Rebuild the navigation candidate from the firmware extract and check it against the car's own file.

    The rebuild writes only into a scratch folder; its comparison sheets are copied to `previews`.
    """
    data, original = NAV_CANDIDATE.read_bytes(), NAV_FROM_CAR.read_bytes()
    if hashlib.sha1(data).hexdigest() != NAV_SHA1:
        raise ValueError('navigation candidate is not the reviewed style A build')
    for blob, expected in [(original, states['original']), (data, states['neoui_style_a'])]:
        if identity(blob) != expected:
            raise ValueError('navigation file differs from the release policy')
    if identity(NAV_CONFIG_FROM_CAR.read_bytes()) != {k: states['config'][k] for k in ['bytes', 'sha1', 'sha256']}:
        raise ValueError('resourceConfig.xml differs from the release policy')
    saved = nav_poi.BUILD, nav_poi.PREVIEW
    with workspace_staging(PROJECT/'neoui_build/car_packages') as tmp:
        nav_poi.BUILD, nav_poi.PREVIEW = tmp, tmp/'sheets/poi'
        try:
            nav_poi.build(NAV_STYLE)
            if (tmp/f'style_{NAV_STYLE}/eu/images.cff').read_bytes() != data:
                raise ValueError('current artwork no longer reproduces the reviewed navigation candidate')
            manifest = read_json(tmp/f'style_{NAV_STYLE}/manifest.json')
            for sheet in sorted((tmp/'sheets/poi_round').glob('*.png')):
                shutil.copyfile(sheet, previews/('nav_'+sheet.name))
        finally:
            nav_poi.BUILD, nav_poi.PREVIEW = saved
    old, new = cff.Cff(original), cff.Cff(data)
    if old.names() != new.names() or old.index != new.index:
        raise ValueError('navigation entry inventory differs from the original')
    before, after = old.files(), new.files()
    changed = sorted(n for n in after if after[n] != before[n])
    if changed != sorted(e['name'] for e in manifest['changed']):
        raise ValueError('changed navigation entries differ from the build manifest')
    for name in changed:
        if before[name][16:24] != after[name][16:24]:  # PNG width and height
            raise ValueError('navigation image size changed: '+name)
    for name in changed:
        new.replace(name, before[name])
    if new.pack() != original:
        raise ValueError('independent exact navigation restoration failed')
    return data, dict(entry_count=len(after), changed_entries=len(changed), unchanged_entries=len(after)-len(changed),
                      image_sizes_preserved=True, entry_names_and_index_preserved=True, exact_original_restore=True,
                      changed_names=changed)


def declared_ids(report):
    return {i for ids in report['groups'].values() for i in ids}


def change_sheets(folder, report, candidate):
    """Before/after contact sheets of every changed record, read from the two MCF files themselves.

    Each cell is the record ID, the v5 image and the v6 image on a dark ground. Large records are
    reduced by an integer step. Indexed records are shown as greyscale palette indexes.
    """
    old = {r['id']: r for r in parse(build_v6.SOURCE)[1]}
    new = {r['id']: r for r in parse(candidate)[1]}
    width, limit, ground = 1600, 1400, (13, 19, 28)

    def save(name, cells):
        height = max(y+14+h for _, _, y, _, _, h in cells)+8
        page = bytearray(bytes(ground+(255,))*(width*height))
        for ident, x, y, step, w, h in cells:
            for n, digit in enumerate(str(ident)):
                for j, bit in enumerate(DIGITS[int(digit)]):
                    if bit == '1':
                        for sx in range(2):
                            for sy in range(2):
                                at = ((y+(j//3)*2+sy)*width+x+n*8+(j % 3)*2+sx)*4
                                page[at:at+3] = bytes((250, 196, 64))
            for side, record in enumerate((old[ident], new[ident])):
                raw, full = record['raw'], record['width']
                indexed = len(raw) == full*record['height']
                left = x+side*(w+4)
                for py in range(h):
                    for px in range(w):
                        source = py*step*full+px*step
                        at = ((y+14+py)*width+left+px)*4
                        if indexed:
                            page[at:at+3] = bytes((raw[source],))*3
                            continue
                        r, g, b, a = raw[source*4:source*4+4]
                        for c, value in enumerate((r, g, b)):
                            page[at+c] = (value*a+ground[c]*(255-a)+127)//255
        write_png(folder/name, width, height, bytes(page), 'RGBA')

    for group, ids in report['groups'].items():
        cells, x, y, line, number = [], 8, 8, 0, 1
        for ident in ids:
            record = old[ident]
            step = 1
            while max(record['width'], record['height'])//step > 200:
                step += 1
            w, h = max(1, record['width']//step), max(1, record['height']//step)
            cell = max(w*2+4, 36)
            if x+cell > width-8:
                x, y, line = 8, y+line+10, 0
            if y+h+14 > limit and cells:
                save(f'changed_{group}_{number:02}.png', cells)
                cells, x, y, line, number = [], 8, 8, 0, number+1
            cells.append((ident, x, y, step, w, h))
            x, line = x+cell+18, max(line, h+14)
        if cells:
            save(f'changed_{group}_{number:02}.png', cells)


def package():
    report,data,validation=validate_build()
    candidate=identity(data)
    policy=read_json(PROJECT/'release-policy.json')
    states=policy['known_reference_states'];nav_states=policy['nav']
    test_report=read_json(PROJECT/'neoui_build/car_run_test_report.json')
    if (test_report['status']!='PASS' or test_report['core_sha256']!=digest(SOURCE/'installer_core.sh')
            or test_report['launcher_sha256']!=digest(SOURCE/'command.sh')
            or test_report['runner_template_sha256']!=digest(SOURCE/'run.sh.in')
            or test_report['test_source_sha256']!=digest(PROJECT/'tools/test_car_installer.py')):
        raise ValueError('installer simulation report is missing, failing or stale')
    # On Windows the first bash on PATH is usually the WSL alias, which fails without a distribution.
    git_bash=Path(r'C:\Program Files\Git\bin\bash.exe')
    shell=str(git_bash) if git_bash.is_file() else shutil.which('bash')
    out=PROJECT/'neoui_build/car_packages';out.mkdir(parents=True,exist_ok=True)
    with workspace_staging(out) as tmp:
        v6=tmp/'mod/neoui/v6';(v6/'payloads').mkdir(parents=True);(v6/'references').mkdir();(v6/'sessions').mkdir();(v6/'backups').mkdir()
        previews=tmp/'review/previews';previews.mkdir(parents=True)
        nav_data,nav_validation=validate_nav(nav_states,previews)
        nav_candidate=identity(nav_data);nav_original=nav_states['original']
        inputs={'core':digest(SOURCE/'installer_core.sh'),'launcher':digest(SOURCE/'command.sh'),
                'entry_template':digest(SOURCE/'run.sh.in'),'packager':digest(Path(__file__)),
                'tests':digest(PROJECT/'tools/test_car_installer.py'),'test_report':digest(PROJECT/'neoui_build/car_run_test_report.json'),
                'build_report':digest(PROJECT/'neoui_reports/V6_BUILD.json'),'policy':digest(PROJECT/'release-policy.json'),
                'nav_candidate':nav_candidate['sha256'],'nav_original':nav_original['sha256'],
                'nav_poi':digest(PROJECT/'tools/nav_poi.py'),'nav_poi_round':digest(PROJECT/'tools/nav_poi_round.py'),'cff':digest(PROJECT/'tools/cff.py')}
        approval=approval_for(candidate['sha256'],nav_candidate['sha256'])
        if approval:inputs['install_approval']=digest(APPROVAL)
        release='v6-'+candidate['sha256'][:12]+'-nav-'+hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()[:12]
        if approval:release+='-install'
        destination=out/release
        refs={
            'skin3_v5_payload_reference.mcf':(build_v6.SOURCE,states['neoui_v5'],'payload installed by the v5 release; live backup is created separately on SD at install'),
            'skin3_v4_payload_reference.mcf':(build_v5.SOURCE,states['neoui_v4'],'payload installed by the v4 release'),
            'skin3_v3_payload_reference.mcf':(build_v4.SOURCE,states['neoui_v3'],'payload installed by the v3 release'),
            'skin3_MIB_pre_NeoUI_backup.mcf':(ROOT/'skin3_before_NeoUI.mcf',states['mib_pre_neoui'],'historical PC pre-NeoUI M.I.B. backup'),
            'nav_images_original_reference.cff':(NAV_FROM_CAR,nav_original,"copy of the car's images.cff taken by the navigation backup script; identical to the firmware extract")}
        for name,(path,expected,_) in refs.items():
            if identity(path.read_bytes())!=expected:raise ValueError('recovery reference differs: '+name)
        original_skin=ROOT/'app50_extract/lba0/eso/hmi/lsd/Resources/skin1'
        info=ROOT/'Complete initial SD Card Data/mod/images/SKG13_P4526/skin3/info.txt'
        for name,path in [('images_res',original_skin/'images.res'),('view',original_skin/'viewhandler.zip'),('ambience',original_skin/'ambienceColorMap.res')]:
            if hashlib.sha1(path.read_bytes()).hexdigest()!=METADATA[name]:raise ValueError('metadata source lineage mismatch: '+name)
        if info.exists():
            info_data=info.read_bytes();info_provenance='saved SD skin3/info.txt'
        else:
            # Read a single member of the preserved original archive; never extract
            # into the firmware source tree or recreate a missing original silently.
            archive_source=ROOT/'M.I.B._More-Incredible-Bash-3.6.0.zip'
            with zipfile.ZipFile(archive_source) as z:
                names=[n for n in z.namelist() if n.replace('\\','/').endswith('mod/images/SKG13_P4526/skin3/info.txt')]
                if len(names)!=1:raise ValueError('M.I.B. archive skin3 info.txt is missing/ambiguous')
                info_data=z.read(names[0]);info_provenance=archive_source.name+' :: '+names[0]
        if hashlib.sha1(info_data).hexdigest()!=METADATA['info']:raise ValueError('skin3 info.txt archive/reference hash differs')
        sizes=[(states['neoui_v5']['bytes'],candidate['bytes']),(nav_original['bytes'],nav_candidate['bytes'])]
        review=dict(release=release,firmware='MHI2_ER_SKG13_P4526',mu='1440',target=policy['device_target'],
                    candidate=candidate,expected_v5=states['neoui_v5'],
                    nav=dict(target=nav_states['device_target'],expected_original=nav_original,candidate=nav_candidate,
                             read_only_config=nav_states['config'],validation=nav_validation,gate='NAV_APPROVED',ever_run_on_a_car=False),
                    default_mode='PRECHECK',installer_included=True,release_approved=False,selected_skin3_confirmed=False,nav_approved=False,
                    installation_enabled=False,vehicle_tested=False,independent_v5_restore_exact=True,changed_areas={k:len(v) for k,v in report['groups'].items()},changed_ids=report['groups'],
                    metadata_info_provenance=info_provenance,
                    validation=validation,simulation=test_report,source_digests=inputs,
                    app_required_kib=102400+sum(kib(a)+kib(b)+kib(max(a,b)) for a,b in sizes),
                    app_free_kib_last_seen=249803,sd_required_kib=8192+sum(kib(max(a,b)) for a,b in sizes),
                    device_hash_policy='mandatory SHA1+exact size; optional SHA256 must match if present; PC always verifies SHA256',
                    open_gates=['the owner must approve this exact skin and, separately, this exact navigation file, after an on-car precheck',
                                'the v6 screens and the changed map badges have never been seen on the vehicle',*OPEN_RISKS])
        if approval:
            review.update(release_approved=True,selected_skin3_confirmed=True,nav_approved=True,installation_enabled=True,
                          install_approval=approval,open_gates=OPEN_RISKS)
        (v6/'payloads/NeoUI_v6_skin3.mcf').write_bytes(data)
        (v6/'payloads/NeoUI_v6_nav_images.cff').write_bytes(nav_data)
        for name,(path,_,_) in refs.items():shutil.copyfile(path,v6/'references'/name)
        core=(SOURCE/'installer_core.sh').read_text().replace('\r\n','\n').encode()
        (v6/'installer_core.sh').write_bytes(core)
        old=states['neoui_v5'];v4=states['neoui_v4'];v3=states['neoui_v3'];mib=states['mib_pre_neoui']
        constants=dict(RELEASE_ID=release,CORE_SHA=hashlib.sha1(core).hexdigest(),
                       OLD_SHA=old['sha1'],OLD_SHA256=old['sha256'],OLD_BYTES=str(old['bytes']),
                       NEW_SHA=candidate['sha1'],NEW_SHA256=candidate['sha256'],NEW_BYTES=str(candidate['bytes']),
                       NAV_OLD_SHA=nav_original['sha1'],NAV_OLD_SHA256=nav_original['sha256'],NAV_OLD_BYTES=str(nav_original['bytes']),
                       NAV_NEW_SHA=nav_candidate['sha1'],NAV_NEW_SHA256=nav_candidate['sha256'],NAV_NEW_BYTES=str(nav_candidate['bytes']),
                       NAV_CONFIG_SHA=nav_states['config']['sha1'],
                       V4_SHA=v4['sha1'],V4_BYTES=str(v4['bytes']),V3_SHA=v3['sha1'],V3_BYTES=str(v3['bytes']),MIB_SHA=mib['sha1'],MIB_BYTES=str(mib['bytes']),
                       IMAGES_RES_SHA=METADATA['images_res'],VIEW_SHA=METADATA['view'],AMBIENCE_SHA=METADATA['ambience'],INFO_SHA=METADATA['info'])
        runner=(SOURCE/'run.sh.in').read_text()
        for key,value in constants.items():runner=runner.replace('@'+key+'@',value)
        if re.search(r'@[A-Z0-9_]+@',runner):raise ValueError('unresolved entry template placeholder')
        if any(gate+'=0\n' not in runner for gate in ['RELEASE_APPROVED','SKIN3_CONFIRMED','NAV_APPROVED']):raise ValueError('review package must remain locked')
        if approval:runner=unlock_runner(runner)
        (v6/'run.sh').write_text(runner,encoding='ascii',newline='\n')
        launcher=(SOURCE/'command.sh').read_text().replace('@RUN_SHA@',hashlib.sha1((v6/'run.sh').read_bytes()).hexdigest())
        (tmp/'mod/command.sh').write_text(launcher,encoding='ascii',newline='\n')
        for script in [tmp/'mod/command.sh',v6/'run.sh',v6/'installer_core.sh']:
            result=subprocess.run([shell,'-n',str(script)],capture_output=True,text=True)
            if result.returncode:raise ValueError('shell syntax failed: '+result.stderr)
        change_sheets(previews,report,v6/'payloads/NeoUI_v6_skin3.mcf')
        for preview in ['arrows_before_after.png','green_score_screen_mock.png','screen_scale.png']:
            shutil.copyfile(PROJECT/'neoui_previews/v6/eco_arrows'/preview,previews/preview)
        shutil.copyfile(PROJECT/'neoui_reports/V6_BUILD.json',tmp/'review/build_report.json')
        write_json(tmp/'RELEASE_REVIEW.json',review)
        write_json(tmp/'SIMULATION_REPORT.json',test_report)
        inventory=[dict(file='mod/neoui/v6/references/'+n,identity=e,provenance=provenance) for n,(_,e,provenance) in refs.items()]
        write_json(tmp/'BACKUP_INVENTORY.json',dict(references=inventory,
            live_backups='skin and navigation file are each copied from the unit to mod/neoui/v6/backups and verified before any application write; RESTORE_V5 uses these live copies, not the references',
            unit_backups=['images.mcf.neoui-v5-before-v6','images.cff.neoui-original-before-v6']))
        docs=install_documents(review) if approval else documents(review)
        for name,text in docs.items():(tmp/name).write_text(text,encoding='utf-8',newline='\n')
        sums=[hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(tmp).as_posix() for p in sorted(tmp.rglob('*')) if p.is_file()]
        (tmp/'SHA256SUMS').write_text('\n'.join(sums)+'\n',encoding='ascii')
        if destination.exists():
            a={p.relative_to(tmp):digest(p) for p in tmp.rglob('*') if p.is_file()};b={p.relative_to(destination):digest(p) for p in destination.rglob('*') if p.is_file()}
            if a!=b:raise ValueError('immutable package collision')
        else:tmp.rename(destination)
    archive=out/(release+'.zip')
    # Deterministic ZIP metadata; no live SD is read or written.
    with workspace_staging(out) as zip_tmp:
        staged_zip=zip_tmp/'review.zip'
        with zipfile.ZipFile(staged_zip,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p in sorted(destination.rglob('*')):
                if p.is_file():
                    zi=zipfile.ZipInfo(p.relative_to(destination).as_posix(),(2026,11,12,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED;zi.external_attr=0o644<<16;z.writestr(zi,p.read_bytes())
        with zipfile.ZipFile(staged_zip) as z:
            if z.testzip() is not None:raise ValueError('ZIP integrity failure')
            for line in z.read('SHA256SUMS').decode().splitlines():
                expected,name=line.split('  ',1)
                if hashlib.sha256(z.read(name)).hexdigest()!=expected:raise ValueError('ZIP payload checksum mismatch: '+name)
            if any(n.endswith(('INSTALL_V6_NOW','RESTORE_V5')) for n in z.namelist()):raise ValueError('package is unexpectedly armed')
        if archive.exists():
            if digest(archive)!=digest(staged_zip):raise ValueError('immutable ZIP collision')
        else:staged_zip.rename(archive)
    review.update(package_directory=str(destination.relative_to(PROJECT)),archive=str(archive.relative_to(PROJECT)),archive_sha256=digest(archive),archive_bytes=archive.stat().st_size)
    write_json(out/'latest_review.json',review)
    write_json(PROJECT/'neoui_reports/CAR_RUN_RELEASE_REVIEW_V6.json',review)
    (PROJECT/'neoui_reports/CAR_RUN_RELEASE_REVIEW_V6.md').write_text(docs['RELEASE_MANIFEST.md']+'\n\nArchive: `'+review['archive']+'`\n\nZIP SHA256: `'+review['archive_sha256']+'`\n',encoding='utf-8')
    return review


def id_ranges(ids):
    runs = []
    for i in sorted(ids):
        if runs and i == runs[-1][1]+1:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    return ', '.join(str(a) if a == b else f'{a}-{b}' for a, b in runs)


OPEN_RISKS=['install, rollback and restore are PC-simulated only; this two-file engine has never run on the vehicle',
            'no proven recovery if the screen or navigation fails to load; restore needs the M.I.B. menu to open',
            'the changed navigation images have never run on any car, and they apply to navigation under every skin',
            'it is not known whether navigation keeps images.cff open; if so the read-only remount after the rename may fail']


def facts(r):
    areas=', '.join(f"{k.replace('_',' ')} {v}" for k,v in r['changed_areas'].items())
    inventory='\n'.join(f"- {k.replace('_',' ')} ({len(v)}): {id_ranges(v)}" for k,v in r['changed_ids'].items())
    nav=r['nav']
    return f'''Firmware MHI2_ER_SKG13_P4526 / MU1440 only. One run writes two files.

Skin: {r['target']}
- expected predecessor (v5): {r['expected_v5']['bytes']} bytes, SHA1 {r['expected_v5']['sha1']}, SHA256 {r['expected_v5']['sha256']}
- candidate (v6): {r['candidate']['bytes']} bytes, SHA1 {r['candidate']['sha1']}, SHA256 {r['candidate']['sha256']}

Navigation images (separate gate NAV_APPROVED): {nav['target']}
- expected predecessor (original): {nav['expected_original']['bytes']} bytes, SHA1 {nav['expected_original']['sha1']}, SHA256 {nav['expected_original']['sha256']}
- candidate (rounded slate map badges, style A): {nav['candidate']['bytes']} bytes, SHA1 {nav['candidate']['sha1']}, SHA256 {nav['candidate']['sha256']}
- read only, must match for install: {nav['read_only_config']['device_path']}, SHA1 {nav['read_only_config']['sha1']}

The start animation is not written and not read; it stays as it is.

Skin records changed: {r['validation']['changed_records']} of {r['validation']['record_count']} ({areas}). Navigation entries changed: {nav['validation']['changed_entries']} of {nav['validation']['entry_count']} (category badges, cluster stacks and their map shadows). Image sizes are unchanged and both files restore to their exact predecessors on PC. The navigation file applies to all skins, not only skin3. review/previews holds PC renderings, not vehicle screenshots. The map badge alpha footprint differs from the original (rounded outline).

Application free space required: {r['app_required_kib']} KiB (last seen free: {r['app_free_kib_last_seen']} KiB), measured again on every run. SD free space required: {r['sd_required_kib']} KiB. Backups left on the unit by earlier installs are not touched.
Simulation: {r['simulation']['test_methods']} test methods, {r['simulation']['engine_invocations']} engine runs on PC with mocked QNX tools.

## How one run behaves

- Both files are checked first. SD backups of both are made and verified before any application write; unit backups of both before any rename; both new files are staged and verified beside their targets; then the two same-filesystem renames run back to back.
- INSTALL is all or nothing: if the second file fails, the first is rolled back. Each file is reported separately (SKIN_..., NAV_... lines) and the log ends with FINAL_STATE SKIN=.. NAV=...
- INSTALL requires both exact predecessors. MIXED_STATE (only one updated) is resolved with RESTORE_V5.
- RESTORE_V5 restores each file as its own step. If the second fails, the first stays restored (it is the known good file) and the failed one is put back as it was before the run; run it again.
- RESTORE_V5 with a file it cannot trust (unrecognised, missing, or its SD backup or saved owner/mode missing or wrong; for the skin also changed metadata) leaves that file untouched, restores the other, prints RESTORE_SKIPPED=.. and ends END=RESTORE_PARTIAL with RUN_EXIT=2.
- Interrupted run (power loss): the temporary files it leaves on the unit stop later runs. RESTORE_V5 removes them, only beside a file it positively recognises, and returns both files to the predecessors. A leftover mod/neoui/v6/.run-lock on the SD card must be deleted on the PC after the logs have been copied.

Changed skin image IDs:

{inventory}
'''


ROLLBACK='''# Restore and interruption limitations

RESTORE_V5 returns the skin to v5 and the navigation images to the original file, whichever of the two is changed. It needs the live backups made on the SD card with their saved owner/mode, and the same firmware/MU. To restore: remove INSTALL_V6_NOW, create an empty mod/neoui/v6/RESTORE_V5, run the same script once, expect FINAL_STATE SKIN=v5 NAV=original, END=RESTORE_COMPLETED and RUN_EXIT=0, delete the marker, reboot. END=RESTORE_PARTIAL means one file was left as it was: read the RESTORE_SKIPPED line and bring the logs back.

It never overwrites a skin or navigation file it does not recognise, including a missing or truncated one.

This returns to v5 only. The start animation is not touched by v6; returning it to the factory one needs the v5 package after the skin is back on v5. Keep the earlier folders and backups on the card.

A shell script cannot recover from power loss during a rename, damaged media, filesystem faults or a screen that no longer starts. Restore depends on the M.I.B. menu still opening. Never delete files on the unit by hand to force another run; bring the logs back first.
'''

COPY_STEPS='''On the PC, from the package folder, with the SD card as E: (existing card files other than mod/command.sh are kept):

```powershell
Copy-Item -LiteralPath E:\\mod\\command.sh -Destination E:\\mod\\command.sh.nav-backup.bak -ErrorAction Stop
Copy-Item -LiteralPath .\\mod\\neoui\\v6 -Destination E:\\mod\\neoui\\v6 -Recurse -ErrorAction Stop
Copy-Item -LiteralPath .\\mod\\command.sh -Destination E:\\mod\\command.sh -Force -ErrorAction Stop
```
'''


def install_documents(r):
    manifest=f'''# NeoUI v6 INSTALL package {r['release']}

STATUS: INSTALL-CAPABLE for exactly this skin and this navigation file, on the owner's recorded approvals of {r['install_approval']['date']}. No marker is supplied: without INSTALL_V6_NOW a run is still PRECHECK only. PC-validated only: not yet installed or seen on the vehicle.

{facts(r)}
Skin approval: "{r['install_approval']['approval']}"
Navigation approval: "{r['install_approval']['nav_approval']}"
'''
    steps='''# Install, check, restore

Before: keep the full unit backup on another drive, connect an external charger, keep the car parked.

'''+COPY_STEPS+'''
1. Create an empty file mod/neoui/v6/INSTALL_V6_NOW (no extension). Eject safely.
2. M.I.B. -> advanced_settings -> run_individual_script. Run once. Do not press Back, remove the card or switch off.
3. Success is FINAL_STATE SKIN=v6 NAV=neoui, END=INSTALL_COMPLETED and RUN_EXIT=0. On any FAILED or CRITICAL line: do not rerun, do not reboot after CRITICAL, photograph the screen and keep the card.
4. After success delete INSTALL_V6_NOW on the PC, reboot and check MENU, HOME, navigation (day and night map badges, clusters, shadows, route calculation), Green Score, page arrows, media, phone, settings, car screens, speed limit sign and warning symbols.
'''
    return {'RELEASE_MANIFEST.md':manifest,'PRECHECK_AND_INSTALL.md':steps,'ROLLBACK.md':ROLLBACK}


def documents(r):
    manifest=f'''# NeoUI v6 + navigation images car-run review package {r['release']}

STATUS: PC-VALIDATED REVIEW PACKAGE ONLY. Nothing here has been run or seen on the vehicle. Installation is locked (RELEASE_APPROVED=0, SKIN3_CONFIRMED=0, NAV_APPROVED=0): a marker alone cannot write. A run is PRECHECK only.

{facts(r)}
To install, review this package and approve this exact skin and this exact navigation file; a new package is then generated. Do not edit gate constants or hashes.
'''
    precheck='''# Precheck run

This package can only run a precheck. Do not create install or restore markers.

'''+COPY_STEPS+'''
1. Eject safely, then M.I.B. -> advanced_settings -> run_individual_script.
2. Expect, among others: FIRMWARE=MHI2_ER_SKG13_P4526 MU=1440; PACKAGE_FILES_VERIFIED; SKIN_TARGET=... STATE=v5; NAV_CONFIG=... SHA1='''+r['nav']['read_only_config']['sha1']+'''; NAV_TARGET=... STATE=original ... ATTR=777 0 0; CURRENT_STATE SKIN=v5 NAV=original; APP_FREE_KIB=... APP_REQUIRED_KIB='''+str(r['app_required_kib'])+'''; PRECHECK_OK APPLICATION_WRITES=0; END=PRECHECK_COMPLETE_NOT_INSTALL_AUTHORIZATION; RUN_EXIT=0. The log is mod/neoui/v6/NeoUI_v6_result.txt.

The precheck writes only logs to the SD card. It does not copy backups and does not test whether the application filesystem can be written. On any FAILED line, stop and bring the logs back.
'''
    return {'RELEASE_MANIFEST.md':manifest,'PRECHECK_AND_INSTALL.md':precheck,'ROLLBACK.md':ROLLBACK}


if __name__=='__main__':
    try:
        r=package();print(json.dumps({k:r[k] for k in ['release','archive','archive_sha256','archive_bytes','installation_enabled','open_gates']},indent=2))
    except (ValueError,OSError,KeyError,AssertionError) as ex:
        raise SystemExit('PACKAGE FAILED: '+str(ex))
