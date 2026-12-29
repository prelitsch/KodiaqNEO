#!/usr/bin/env python3
"""Create a personal SD review package for the v9 skin. The start animation stays the v8 one: it is
verified and never rewritten. Defaults to PRECHECK; never arms installation.

Contains proprietary/generated MCFs and animation files: output is local-only and ignored by Git.
The writable engine is included for review, with compiled approval/skin gates 0.
"""
from pathlib import Path
import argparse
import hashlib
import importlib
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
import build_v7
import build_v8
import canim

ROOT=PROJECT.parent
SOURCE=PROJECT/'tools/car_run'
METADATA=dict(images_res='66dbe279caba75ad1fd4c0cccd5e636756da2de8',view='844c4127775432fdeb63ee6f020578e7ad015846',
              ambience='2b32d5611856cb74f9c57ed596bd83dd98c82b71',info='f1a2ac9acacffa5576cc58203d7c8f5e876e7f5b')


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def kib(size):return (size+1023)//1024


APPROVAL=PROJECT/'changesets/install-approval.json'
# The reviewed candidates; anything else is refused.
CANDIDATE_SHA1='334dd819447a5a2378f02c3379531de36fff6222'
SPLASH_SHA1='4834fa384be0e2b1ff09931a3a437deae60f2075'
# The start animation does not change in v9: the candidate is the v8 file already on the car.
SPLASH_CANDIDATE=PROJECT/'neoui_build/splash/splash_v8_neoui.canim'
SPLASH_V7=PROJECT/'neoui_build/splash/splash_v7_neoui.canim'
SPLASH_V8=SPLASH_CANDIDATE
SPLASH_B2=PROJECT/'neoui_build/splash/splash_B2_neoui.canim'
SPLASH_FACTORY=ROOT/'app50_extract/lba0/eso/hmi/splashscreen/skoda_standard_animation.canim'


def skin_builder():
    """Imported when packaging only, so that the installer tests do not depend on the artwork tools."""
    return importlib.import_module('build_v9')


def approval_for(candidate_sha256, splash_sha256, path=APPROVAL):
    """The owner's install approval covers one exact skin and one exact start animation.

    A record that does not name both, such as the record of an earlier release, unlocks nothing.
    """
    if not path.exists():return None
    record=read_json(path)
    if record.get('candidate_sha256')!=candidate_sha256 or record.get('splash_sha256')!=splash_sha256:return None
    if not all(record.get(k) for k in ['date','approval','selected_skin3_evidence','precheck_evidence']):
        raise ValueError('install approval record is incomplete')
    return record


def unlock_runner(runner):
    for gate in ['RELEASE_APPROVED','SKIN3_CONFIRMED']:
        if runner.count(gate+'=0\n')!=1:raise ValueError('entry template gate not found exactly once: '+gate)
        runner=runner.replace(gate+'=0\n',gate+'=1\n')
    return runner


def validate_build():
    """Rebuild into a scratch folder, require the reviewed candidate bytes, then check them against v8."""
    builder = skin_builder()
    candidate = builder.OUT/'NeoUI_v9_skin3.mcf'
    data = candidate.read_bytes()
    if hashlib.sha1(data).hexdigest() != CANDIDATE_SHA1:
        raise ValueError('candidate is not the reviewed v9 build')
    saved = builder.OUT
    with workspace_staging(PROJECT/'neoui_build/car_packages') as tmp:
        builder.OUT = tmp
        try:
            builder.main()
            if (tmp/candidate.name).read_bytes() != data:
                raise ValueError('current artwork no longer reproduces the reviewed candidate')
        finally:
            builder.OUT = saved
    report = read_json(PROJECT/'neoui_reports/V9_BUILD.json')
    blob = builder.SOURCE.read_bytes()
    if identity(data) != {k: report[k] for k in ['bytes', 'sha1', 'sha256']}:
        raise ValueError('build report/candidate identity mismatch')
    _, old_rows = parse(builder.SOURCE)
    _, rows = parse(candidate)
    if [r['id'] for r in rows] != [r['id'] for r in old_rows]:
        raise ValueError('record inventory differs from v8')
    changed, geometry = set(), set()
    for old, new in zip(old_rows, rows):
        if old['record'] != new['record']:
            changed.add(new['id'])
        if (old['width'], old['height'], old['mode']) != (new['width'], new['height'], new['mode']):
            geometry.add(new['id'])
    if changed != declared_ids(report) or changed != set(report['changed']) or geometry:
        raise ValueError('changed records differ from the build report')
    if rebuild(data, rows, {r['id']: r['record'] for r in old_rows if r['id'] in changed}) != blob:
        raise ValueError('independent exact v8 restoration failed')
    validation = dict(record_count=len(rows), changed_records=len(changed), unchanged_records=len(rows)-len(changed),
                      geometry_preserved=True, exact_v8_restore=True)
    return report, data, validation


def validate_splash(states, previews):
    """The start animation must be exactly the v8 file already on the car; render it for review."""
    data = SPLASH_CANDIDATE.read_bytes()
    if hashlib.sha1(data).hexdigest() != SPLASH_SHA1 or identity(data) != states['neoui_v8']:
        raise ValueError('start animation is not the v8 file on the car')
    if identity(SPLASH_V7.read_bytes()) != states['neoui_v7'] or identity(SPLASH_B2.read_bytes()) != states['neoui_b2'] or identity(SPLASH_FACTORY.read_bytes()) != states['factory']:
        raise ValueError('start animation reference differs from the release policy')
    model = canim.load(SPLASH_CANDIDATE)[2]
    sim = canim.simulate(model)
    length = max(a[2]+a[3] for a in sim[2])
    frames = [canim.render(model, sim, int(length*n/11)) for n in range(12)]
    width, height = model['width'], model['height']
    canim.sheet([canim.shrink(f, width, height, 4) for f in frames], 3, previews/'splash_v8_unchanged.png')
    return data, dict(screen=[width, height], image_count=len(model['images']), unchanged_from_v8=True,
                      written_by_this_release=False, zlib_stream_complete=True)


def declared_ids(report):
    return {i for ids in report['groups'].values() for i in ids}


def change_sheets(folder, report, candidate):
    """Before/after contact sheets of every changed record, read from the two MCF files themselves.

    Each cell is the record ID, the v8 image and the v9 image on a dark ground. Large records are
    reduced by an integer step. Indexed records are shown as greyscale palette indexes.
    """
    old = {r['id']: r for r in parse(skin_builder().SOURCE)[1]}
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
    if not CANDIDATE_SHA1 or not SPLASH_SHA1:raise ValueError('reviewed candidate hashes are not pinned yet')
    builder=skin_builder()
    policy=read_json(PROJECT/'release-policy.json')
    states=policy['known_reference_states'];splash_states=policy['splash']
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
        v9=tmp/'mod/neoui/v9';(v9/'payloads').mkdir(parents=True);(v9/'references').mkdir();(v9/'sessions').mkdir();(v9/'backups').mkdir()
        previews=tmp/'review/previews';previews.mkdir(parents=True)
        report,data,validation=validate_build()
        candidate=identity(data)
        splash_data,splash_validation=validate_splash(splash_states,previews)
        animation=identity(splash_data);previous=splash_states['neoui_v8']
        inputs={'core':digest(SOURCE/'installer_core.sh'),'launcher':digest(SOURCE/'command.sh'),
                'entry_template':digest(SOURCE/'run.sh.in'),'packager':digest(Path(__file__)),
                'tests':digest(PROJECT/'tools/test_car_installer.py'),'test_report':digest(PROJECT/'neoui_build/car_run_test_report.json'),
                'build_report':digest(PROJECT/'neoui_reports/V9_BUILD.json'),'policy':digest(PROJECT/'release-policy.json'),
                'splash_candidate':animation['sha256'],'splash_v8':previous['sha256'],'canim':digest(PROJECT/'tools/canim.py')}
        approval=approval_for(candidate['sha256'],animation['sha256'])
        if approval:inputs['install_approval']=digest(APPROVAL)
        release='v9-'+candidate['sha256'][:12]+'-splash-'+hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()[:12]
        if approval:release+='-install'
        destination=out/release
        refs={
            'skin3_v8_payload_reference.mcf':(builder.SOURCE,states['neoui_v8'],'payload installed by the v8 release; live backup is created separately on SD at install'),
            'skin3_v7_payload_reference.mcf':(build_v8.SOURCE,states['neoui_v7'],'payload installed by the v7 release'),
            'skin3_v6_payload_reference.mcf':(build_v7.SOURCE,states['neoui_v6'],'payload installed by the v6 release'),
            'skin3_v5_payload_reference.mcf':(build_v6.SOURCE,states['neoui_v5'],'payload installed by the v5 release'),
            'skin3_v4_payload_reference.mcf':(build_v5.SOURCE,states['neoui_v4'],'payload installed by the v4 release'),
            'skin3_v3_payload_reference.mcf':(build_v4.SOURCE,states['neoui_v3'],'payload installed by the v3 release'),
            'skin3_MIB_pre_NeoUI_backup.mcf':(ROOT/'skin3_before_NeoUI.mcf',states['mib_pre_neoui'],'historical PC pre-NeoUI M.I.B. backup'),
            'splash_v8_reference.canim':(SPLASH_V8,previous,'start animation installed by the v8 release; live backup is created separately on SD by the precheck'),
            'splash_v7_reference.canim':(SPLASH_V7,splash_states['neoui_v7'],'start animation installed by the v7 release; PC copy only, not read by the v9 engine'),
            'splash_b2_reference.canim':(SPLASH_B2,splash_states['neoui_b2'],'start animation installed by the v5 release; PC copy only, not read by the v9 engine'),
            'splash_factory_reference.canim':(SPLASH_FACTORY,splash_states['factory'],'factory standard animation from the firmware extract, identical to the file read from the car; PC copy only, not read by the v9 engine')}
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
        old=states['neoui_v8']
        review=dict(release=release,firmware='MHI2_ER_SKG13_P4526',mu='1440',target=policy['device_target'],
                    candidate=candidate,expected_v8=old,
                    splash=dict(target=splash_states['device_target'],expected_v8=previous,candidate=animation,
                                validation=splash_validation,written_by_this_release=False,installed_by='v8 release'),
                    not_written=dict(navigation_images=policy['nav']['device_target']),
                    default_mode='PRECHECK',installer_included=True,release_approved=False,selected_skin3_confirmed=False,
                    installation_enabled=False,vehicle_tested=False,independent_v8_restore_exact=True,changed_areas={k:len(v) for k,v in report['groups'].items()},changed_ids=report['groups'],
                    metadata_info_provenance=info_provenance,
                    validation=validation,simulation=test_report,source_digests=inputs,
                    app_required_kib=102400+kib(old['bytes'])+kib(candidate['bytes'])+kib(max(old['bytes'],candidate['bytes'])),
                    app_free_kib_last_seen=201797,sd_required_kib=8192+kib(max(old['bytes'],candidate['bytes'])),
                    persist_required_kib=512+kib(previous['bytes'])+kib(animation['bytes']),
                    device_hash_policy='mandatory SHA1+exact size; optional skin SHA256 must match if present; PC always verifies SHA256',
                    side_effects=report['side_effects'],
                    open_gates=['the owner must approve this exact skin (with the unchanged v8 start animation)',
                                'the v9 screens have never been seen on the vehicle',*OPEN_RISKS])
        if approval:
            review.update(release_approved=True,selected_skin3_confirmed=True,installation_enabled=True,
                          install_approval=approval,open_gates=OPEN_RISKS)
        (v9/'payloads/NeoUI_v9_skin3.mcf').write_bytes(data)
        (v9/'payloads/NeoUI_v9_splash.canim').write_bytes(splash_data)
        for name,(path,_,_) in refs.items():shutil.copyfile(path,v9/'references'/name)
        core=(SOURCE/'installer_core.sh').read_text().replace('\r\n','\n').encode()
        (v9/'installer_core.sh').write_bytes(core)
        v7=states['neoui_v7'];v6=states['neoui_v6'];v5=states['neoui_v5'];v4=states['neoui_v4'];v3=states['neoui_v3'];mib=states['mib_pre_neoui']
        constants=dict(RELEASE_ID=release,CORE_SHA=hashlib.sha1(core).hexdigest(),
                       OLD_SHA=old['sha1'],OLD_SHA256=old['sha256'],OLD_BYTES=str(old['bytes']),
                       NEW_SHA=candidate['sha1'],NEW_SHA256=candidate['sha256'],NEW_BYTES=str(candidate['bytes']),
                       SPLASH_OLD_SHA=previous['sha1'],SPLASH_OLD_BYTES=str(previous['bytes']),
                       SPLASH_NEW_SHA=animation['sha1'],SPLASH_NEW_BYTES=str(animation['bytes']),
                       V7_SHA=v7['sha1'],V7_BYTES=str(v7['bytes']),V6_SHA=v6['sha1'],V6_BYTES=str(v6['bytes']),V5_SHA=v5['sha1'],V5_BYTES=str(v5['bytes']),V4_SHA=v4['sha1'],V4_BYTES=str(v4['bytes']),V3_SHA=v3['sha1'],V3_BYTES=str(v3['bytes']),MIB_SHA=mib['sha1'],MIB_BYTES=str(mib['bytes']),
                       IMAGES_RES_SHA=METADATA['images_res'],VIEW_SHA=METADATA['view'],AMBIENCE_SHA=METADATA['ambience'],INFO_SHA=METADATA['info'])
        runner=(SOURCE/'run.sh.in').read_text()
        for key,value in constants.items():runner=runner.replace('@'+key+'@',value)
        if re.search(r'@[A-Z0-9_]+@',runner):raise ValueError('unresolved entry template placeholder')
        if any(gate+'=0\n' not in runner for gate in ['RELEASE_APPROVED','SKIN3_CONFIRMED']):raise ValueError('review package must remain locked')
        if approval:runner=unlock_runner(runner)
        (v9/'run.sh').write_text(runner,encoding='ascii',newline='\n')
        launcher=(SOURCE/'command.sh').read_text().replace('@RUN_SHA@',hashlib.sha1((v9/'run.sh').read_bytes()).hexdigest())
        (tmp/'mod/command.sh').write_text(launcher,encoding='ascii',newline='\n')
        for script in [tmp/'mod/command.sh',v9/'run.sh',v9/'installer_core.sh']:
            result=subprocess.run([shell,'-n',str(script)],capture_output=True,text=True)
            if result.returncode:raise ValueError('shell syntax failed: '+result.stderr)
        change_sheets(previews,report,v9/'payloads/NeoUI_v9_skin3.mcf')
        shutil.copyfile(PROJECT/'neoui_reports/V9_BUILD.json',tmp/'review/build_report.json')
        write_json(tmp/'RELEASE_REVIEW.json',review)
        write_json(tmp/'SIMULATION_REPORT.json',test_report)
        inventory=[dict(file='mod/neoui/v9/references/'+n,identity=e,provenance=provenance) for n,(_,e,provenance) in refs.items()]
        write_json(tmp/'BACKUP_INVENTORY.json',dict(references=inventory,
            live_backups='the skin and the start animation are each copied from the unit to mod/neoui/v9/backups and verified before any application write; RESTORE_V8 uses these live copies, not the references',
            unit_backups=['images.mcf.neoui-v8-before-v9']))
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
            if any(n.endswith(('INSTALL_V9_NOW','RESTORE_V8')) for n in z.namelist()):raise ValueError('package is unexpectedly armed')
        if archive.exists():
            if digest(archive)!=digest(staged_zip):raise ValueError('immutable ZIP collision')
        else:staged_zip.rename(archive)
    review.update(package_directory=str(destination.relative_to(PROJECT)),archive=str(archive.relative_to(PROJECT)),archive_sha256=digest(archive),archive_bytes=archive.stat().st_size)
    write_json(out/'latest_review.json',review)
    write_json(PROJECT/'neoui_reports/CAR_RUN_RELEASE_REVIEW_V9.json',review)
    (PROJECT/'neoui_reports/CAR_RUN_RELEASE_REVIEW_V9.md').write_text(docs['RELEASE_MANIFEST.md']+'\n\nArchive: `'+review['archive']+'`\n\nZIP SHA256: `'+review['archive_sha256']+'`\n',encoding='utf-8')
    return review


def id_ranges(ids):
    runs = []
    for i in sorted(ids):
        if runs and i == runs[-1][1]+1:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    return ', '.join(str(a) if a == b else f'{a}-{b}' for a, b in runs)


OPEN_RISKS=['install, rollback and restore of this release are PC-simulated only',
            'no proven recovery if the screen or navigation fails to load or the unit does not boot; restore needs the M.I.B. menu to open',
                        'temporary files left by an interrupted run stop every later run, including RESTORE_V8, and no script removes them',
            'no release of the start animation here: neither install nor restore writes it, and RESTORE_V8 changes the skin only']


def facts(r):
    areas=', '.join(f"{k.replace('_',' ')} {v}" for k,v in r['changed_areas'].items())
    shared='\n'.join(f'- {k}: {v}' for k,v in r['side_effects'].items())
    inventory='\n'.join(f"- {k.replace('_',' ')} ({len(v)}): {id_ranges(v)}" for k,v in r['changed_ids'].items())
    s=r['splash']
    return f'''Firmware MHI2_ER_SKG13_P4526 / MU1440 only. One install run writes one file, the skin.

Skin: {r['target']}
- expected predecessor (v8): {r['expected_v8']['bytes']} bytes, SHA1 {r['expected_v8']['sha1']}, SHA256 {r['expected_v8']['sha256']}
- candidate (v9): {r['candidate']['bytes']} bytes, SHA1 {r['candidate']['sha1']}, SHA256 {r['candidate']['sha256']}

Start animation: {s['target']} (unchanged, stays v8; verified on every run, never written)
- required (v8): {s['expected_v8']['bytes']} bytes, SHA1 {s['expected_v8']['sha1']}, SHA256 {s['expected_v8']['sha256']}

The navigation images file is not written and not read; this release does not change it.

Skin records changed: {r['validation']['changed_records']} of {r['validation']['record_count']} ({areas}). Image sizes are unchanged and the skin restores to the exact v8 bytes on PC. review/previews holds PC renderings, not vehicle screenshots.

Application free space required: {r['app_required_kib']} KiB (last seen free: {r['app_free_kib_last_seen']} KiB, before the v8 install left one more backup of about 21600 KiB), measured again on every run. SD free space required: {r['sd_required_kib']} KiB. Persist free space required: {r['persist_required_kib']} KiB. Backups left on the unit by earlier installs are not touched.
Simulation: {r['simulation']['test_methods']} test methods, {r['simulation']['engine_invocations']} engine runs on PC with mocked QNX tools.

## How one run behaves

- This is the engine of the v8 release, which ran on the car, with new names, versions, checksums, one more reference check and one added line that skips writing an unchanged start animation.
- Every run checks both files first. A precheck writes nothing on the unit; it saves the v8 start animation and its owner/mode to mod/neoui/v9/backups on the SD card.
- Install order: SD backups, application remounted writable, skin backed up on the unit, staged, renamed, verified, application remounted read-only. The log shows PLAN SKIN_CHANGE=1 SPLASH_CHANGE=0. The persist filesystem is not remounted or written.
- A failure before the skin rename changes nothing. A failure during the skin rename rolls the skin back.
- INSTALL requires the exact v8 skin and the exact v8 start animation. RESTORE_V8 returns the skin only.
- RESTORE_V8 does nothing if either file is unrecognised or missing, or a needed SD backup or saved owner/mode is missing or wrong.

Images shared with other screens (static scan, can miss uses):

{shared}

Changed skin image IDs:

{inventory}
'''


ROLLBACK='''# Restore and interruption limitations

RESTORE_V8 returns the skin to v8. The start animation is not changed by this release, so it is not written. It needs the live skin backup made on the SD card with its saved owner/mode, the unit still holding the v8 start animation, and the same firmware/MU. To restore: remove INSTALL_V9_NOW, create an empty mod/neoui/v9/RESTORE_V8, run the same script once, expect FINAL_STATE SKIN=v8 SPLASH=v8, END=RESTORE_COMPLETED and RUN_EXIT=0, delete the marker, reboot.

It never overwrites a skin file it does not recognise, including a missing or truncated one.

## Going further back

The order is: v9 RESTORE_V8, then the v8 package RESTORE_V7 (skin v7 and the v7 start animation), then the v7 package RESTORE_V6 (skin v6 and the B2 start animation), then the v6 package RESTORE_V5 (skin v5; this also returns the navigation images to the original), then the v5 package RESTORE_V4 (skin v4 and the factory start animation). Each needs its own folder with its live backups on the card, and its own command.sh in mod/. Keep the earlier folders on the card.

## Interrupted run

After a power loss, temporary files (names ending in .neoui-v9-stage or .neoui-v8-restore-stage) can remain beside the skin. Every later run, including RESTORE_V8, then stops with 'interrupted/unknown staging file exists'. No script removes them: bring the logs back first. A leftover mod/neoui/v9/.run-lock on the SD card must be deleted on the PC after the logs have been copied.

A shell script cannot recover from power loss during a rename, damaged media, filesystem faults, or a unit or screen that no longer starts. Restore depends on the M.I.B. menu still opening. Never delete files on the unit by hand to force another run.
'''

COPY_STEPS='''On the PC, from the package folder, with the SD card as E: (existing card files other than mod/command.sh are kept):

```powershell
Copy-Item -LiteralPath E:\\mod\\command.sh -Destination E:\\mod\\command.sh.before-v9.bak -ErrorAction Stop
Copy-Item -LiteralPath .\\mod\\neoui\\v9 -Destination E:\\mod\\neoui\\v9 -Recurse -ErrorAction Stop
Copy-Item -LiteralPath .\\mod\\command.sh -Destination E:\\mod\\command.sh -Force -ErrorAction Stop
```
'''


def install_documents(r):
    a=r['install_approval']
    manifest=f'''# NeoUI v9 INSTALL package {r['release']}

STATUS: INSTALL-CAPABLE for exactly this skin (start animation unchanged), on the owner's recorded approval of {a['date']}. No marker is supplied: without INSTALL_V9_NOW a run is still PRECHECK only. PC-validated only: not yet installed or seen on the vehicle.

{facts(r)}
Approval: "{a['approval']}"
Recorded precheck evidence: "{a['precheck_evidence']}"
'''
    steps='''# Install, check, restore

Before: keep the full unit backup on another drive, connect an external charger, keep the car parked.

'''+COPY_STEPS+'''
1. Create an empty file mod/neoui/v9/INSTALL_V9_NOW (no extension). Eject safely.
2. M.I.B. -> advanced_settings -> run_individual_script. Run once. The same run does the full precheck first. Do not press Back, remove the card or switch off.
3. Success is FINAL_STATE SKIN=v9 SPLASH=v8, END=INSTALL_COMPLETED and RUN_EXIT=0. On any FAILED or CRITICAL line: do not rerun, do not reboot after CRITICAL, photograph the screen and keep the card.
4. After success delete INSTALL_V9_NOW on the PC, reboot and check the start animation, the route options panel, the map Position window, popups and setting lists, MENU, HOME, navigation, media, phone, settings, car screens, speed limit sign and warning symbols.
'''
    return {'RELEASE_MANIFEST.md':manifest,'PRECHECK_AND_INSTALL.md':steps,'ROLLBACK.md':ROLLBACK}


def documents(r):
    manifest=f'''# NeoUI v9 car-run review package {r['release']}

STATUS: PC-VALIDATED REVIEW PACKAGE ONLY. Nothing here has been run or seen on the vehicle. Installation is locked (RELEASE_APPROVED=0, SKIN3_CONFIRMED=0): a marker alone cannot write. A run is PRECHECK only.

{facts(r)}
To install, review this package and approve this exact skin; a new package is then generated. Do not edit gate constants or hashes.
'''
    precheck='''# Precheck run

This package can only run a precheck. Do not create install or restore markers.

'''+COPY_STEPS+'''
1. Eject safely, then M.I.B. -> advanced_settings -> run_individual_script.
2. Expect, among others: FIRMWARE=MHI2_ER_SKG13_P4526 MU=1440; TARGET=... SHA1='''+r['expected_v8']['sha1']+'''; SPLASH_TARGET=... STATE=v8; APP_FREE_KIB=... APP_REQUIRED_KIB='''+str(r['app_required_kib'])+'''; PRECHECK_OK APPLICATION_WRITES=0; END=PRECHECK_COMPLETE_NOT_INSTALL_AUTHORIZATION; RUN_EXIT=0. The log is mod/neoui/v9/NeoUI_v9_result.txt.

The precheck writes logs and a copy of the start animation to the SD card. It does not test whether the application or persist filesystem can be written. On any FAILED line, stop and bring the logs back.
'''
    return {'RELEASE_MANIFEST.md':manifest,'PRECHECK_AND_INSTALL.md':precheck,'ROLLBACK.md':ROLLBACK}


if __name__=='__main__':
    try:
        r=package();print(json.dumps({k:r[k] for k in ['release','archive','archive_sha256','archive_bytes','installation_enabled','open_gates']},indent=2))
    except (ValueError,OSError,KeyError,AssertionError) as ex:
        raise SystemExit('PACKAGE FAILED: '+str(ex))
