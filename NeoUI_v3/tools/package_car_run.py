#!/usr/bin/env python3
"""Create a personal SD review package. Defaults to PRECHECK; never arms installation.

Contains proprietary/generated MCFs: output is local-only and ignored by Git.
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

ROOT=PROJECT.parent
SOURCE=PROJECT/'tools/car_run'
METADATA=dict(images_res='66dbe279caba75ad1fd4c0cccd5e636756da2de8',view='844c4127775432fdeb63ee6f020578e7ad015846',
              ambience='2b32d5611856cb74f9c57ed596bd83dd98c82b71',info='f1a2ac9acacffa5576cc58203d7c8f5e876e7f5b')


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def kib(size):return (size+1023)//1024


APPROVAL=PROJECT/'changesets/install-approval.json'
CANDIDATE_SHA1='2a48204e86b955e4ef3d0c6daf0b72b2c149dbb9'


def approval_for(candidate_sha256, path=APPROVAL):
    """The owner's install approval covers one exact candidate; any other build stays locked."""
    if not path.exists():return None
    record=read_json(path)
    if record.get('candidate_sha256')!=candidate_sha256:return None
    if not all(record.get(k) for k in ['date','approval','selected_skin3_evidence','precheck_evidence']):
        raise ValueError('install approval record is incomplete')
    return record


def unlock_runner(runner):
    for gate in ['RELEASE_APPROVED','SKIN3_CONFIRMED']:
        if runner.count(gate+'=0\n')!=1:raise ValueError('entry template gate not found exactly once: '+gate)
        runner=runner.replace(gate+'=0\n',gate+'=1\n')
    return runner


def declared_ids(report):
    return {i for ids in report['groups'].values() for i in ids}


def validate_build():
    """Rebuild into a scratch folder, require the reviewed candidate bytes, then check them against v4."""
    candidate = build_v5.OUT/'NeoUI_v5_skin3.mcf'
    data = candidate.read_bytes()
    if hashlib.sha1(data).hexdigest() != CANDIDATE_SHA1:
        raise ValueError('candidate is not the reviewed v5 build')
    reviewed_out = build_v5.OUT
    with workspace_staging(PROJECT/'neoui_build/car_packages') as tmp:
        build_v5.OUT = tmp
        try:
            build_v5.main()
            if (tmp/candidate.name).read_bytes() != data:
                raise ValueError('current artwork no longer reproduces the reviewed candidate')
        finally:
            build_v5.OUT = reviewed_out
    report = read_json(PROJECT/'neoui_reports/V5_BUILD.json')
    blob = build_v5.SOURCE.read_bytes()
    if identity(data) != {k: report[k] for k in ['bytes', 'sha1', 'sha256']}:
        raise ValueError('build report/candidate identity mismatch')
    _, old_rows = parse(build_v5.SOURCE)
    _, rows = parse(candidate)
    if [r['id'] for r in rows] != [r['id'] for r in old_rows]:
        raise ValueError('record inventory differs from v4')
    changed, geometry = set(), set()
    for old, new in zip(old_rows, rows):
        if old['record'] != new['record']:
            changed.add(new['id'])
        if (old['width'], old['height'], old['mode']) != (new['width'], new['height'], new['mode']):
            geometry.add(new['id'])
    if changed != declared_ids(report) or changed != set(report['changed']) or geometry:
        raise ValueError('changed records differ from the build report')
    if rebuild(data, rows, {r['id']: r['record'] for r in old_rows if r['id'] in changed}) != blob:
        raise ValueError('independent exact v4 restoration failed')
    validation = dict(record_count=len(rows), changed_records=len(changed), unchanged_records=len(rows)-len(changed),
                      geometry_preserved=True, exact_v4_restore=True)
    return report, data, validation


def change_sheets(folder, report, candidate):
    """Before/after contact sheets of every changed record, read from the two MCF files themselves.

    Each cell is the record ID, the v4 image and the v5 image on a dark ground. Large records are
    reduced by an integer step. Indexed records are shown as greyscale palette indexes.
    """
    old = {r['id']: r for r in parse(build_v5.SOURCE)[1]}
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
    test_report=read_json(PROJECT/'neoui_build/car_run_test_report.json')
    if (test_report['status']!='PASS' or test_report['core_sha256']!=digest(SOURCE/'installer_core.sh')
            or test_report['launcher_sha256']!=digest(SOURCE/'command.sh')
            or test_report['runner_template_sha256']!=digest(SOURCE/'run.sh.in')
            or test_report['test_source_sha256']!=digest(PROJECT/'tools/test_car_installer.py')):
        raise ValueError('installer simulation report is missing, failing or stale')
    # On Windows the first bash on PATH is usually the WSL alias, which fails without a distribution.
    git_bash=Path(r'C:\Program Files\Git\bin\bash.exe')
    shell=str(git_bash) if git_bash.is_file() else shutil.which('bash')
    inputs={'core':digest(SOURCE/'installer_core.sh'),'launcher':digest(SOURCE/'command.sh'),
            'entry_template':digest(SOURCE/'run.sh.in'),'packager':digest(Path(__file__)),
            'tests':digest(PROJECT/'tools/test_car_installer.py'),'test_report':digest(PROJECT/'neoui_build/car_run_test_report.json'),
            'build_report':digest(PROJECT/'neoui_reports/V5_BUILD.json')}
    approval=approval_for(candidate['sha256'])
    if approval:inputs['install_approval']=digest(APPROVAL)
    release='v5-'+candidate['sha256'][:12]+'-'+hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()[:12]
    if approval:release+='-install'
    out=PROJECT/'neoui_build/car_packages';out.mkdir(parents=True,exist_ok=True)
    destination=out/release
    policy=read_json(PROJECT/'release-policy.json')
    refs={
        'skin3_v4_payload_reference.mcf':(build_v5.SOURCE,policy['known_reference_states']['neoui_v4'],'payload installed by the v4 release; live backup is created separately on SD at install'),
        'skin3_v3_payload_reference.mcf':(build_v4.SOURCE,policy['known_reference_states']['neoui_v3'],'payload installed by the v3 release'),
        'skin3_MIB_pre_NeoUI_backup.mcf':(ROOT/'skin3_before_NeoUI.mcf',policy['known_reference_states']['mib_pre_neoui'],'historical PC pre-NeoUI M.I.B. backup')}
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
        archive=ROOT/'M.I.B._More-Incredible-Bash-3.6.0.zip'
        with zipfile.ZipFile(archive) as z:
            names=[n for n in z.namelist() if n.replace('\\','/').endswith('mod/images/SKG13_P4526/skin3/info.txt')]
            if len(names)!=1:raise ValueError('M.I.B. archive skin3 info.txt is missing/ambiguous')
            info_data=z.read(names[0]);info_provenance=archive.name+' :: '+names[0]
    if hashlib.sha1(info_data).hexdigest()!=METADATA['info']:raise ValueError('skin3 info.txt archive/reference hash differs')
    review=dict(release=release,firmware='MHI2_ER_SKG13_P4526',mu='1440',target='/net/mmx/mnt/app/eso/hmi/lsd/Resources/skin3/images.mcf',
                candidate=candidate,expected_v4=policy['known_reference_states']['neoui_v4'],
                default_mode='PRECHECK',installer_included=True,release_approved=False,selected_skin3_confirmed=False,
                installation_enabled=False,vehicle_tested=False,independent_v4_restore_exact=True,changed_areas={k:len(v) for k,v in report['groups'].items()},changed_ids=report['groups'],
                metadata_info_provenance=info_provenance,
                validation=validation,simulation=test_report,source_digests=inputs,
                app_required_kib=kib(policy['known_reference_states']['neoui_v4']['bytes'])+kib(len(data))+kib(max(policy['known_reference_states']['neoui_v4']['bytes'],len(data)))+102400,
                device_hash_policy='mandatory SHA1+exact size; optional SHA256 must match if present; PC always verifies SHA256',
                open_gates=['user must review this release report and approve this exact candidate before installation','the v5 screens have never been seen on the vehicle','the restyled warning lamps, traffic signs, speed limit sign, map pins and SOS graphics have been checked only as PC renderings','restore and rollback are PC-simulated, not vehicle-tested'])
    if approval:
        review.update(default_mode='PRECHECK',release_approved=True,selected_skin3_confirmed=True,installation_enabled=True,
                      install_approval=approval,
                      open_gates=['restore and rollback are PC-simulated, not vehicle-tested','no proven recovery if the screen fails to load'])
    with workspace_staging(out) as tmp:
        v5=tmp/'mod/neoui/v5';(v5/'payloads').mkdir(parents=True);(v5/'references').mkdir();(v5/'sessions').mkdir();(v5/'backups').mkdir()
        (v5/'payloads/NeoUI_v5_skin3.mcf').write_bytes(data)
        for name,(path,_,_) in refs.items():shutil.copyfile(path,v5/'references'/name)
        core=(SOURCE/'installer_core.sh').read_text().replace('\r\n','\n').encode()
        (v5/'installer_core.sh').write_bytes(core)
        old=review['expected_v4'];new=review['candidate'];v3=policy['known_reference_states']['neoui_v3'];mib=policy['known_reference_states']['mib_pre_neoui']
        constants=dict(RELEASE_ID=release,CORE_SHA=hashlib.sha1(core).hexdigest(),OLD_SHA=old['sha1'],OLD_SHA256=old['sha256'],OLD_BYTES=str(old['bytes']),
                       NEW_SHA=new['sha1'],NEW_SHA256=new['sha256'],NEW_BYTES=str(new['bytes']),V3_SHA=v3['sha1'],V3_BYTES=str(v3['bytes']),MIB_SHA=mib['sha1'],MIB_BYTES=str(mib['bytes']),
                       IMAGES_RES_SHA=METADATA['images_res'],VIEW_SHA=METADATA['view'],AMBIENCE_SHA=METADATA['ambience'],INFO_SHA=METADATA['info'])
        runner=(SOURCE/'run.sh.in').read_text()
        for key,value in constants.items():runner=runner.replace('@'+key+'@',value)
        if re.search(r'@[A-Z0-9_]+@',runner):raise ValueError('unresolved entry template placeholder')
        if 'RELEASE_APPROVED=0' not in runner or 'SKIN3_CONFIRMED=0' not in runner:raise ValueError('review package must remain locked')
        if approval:runner=unlock_runner(runner)
        (v5/'run.sh').write_text(runner,encoding='ascii',newline='\n')
        launcher=(SOURCE/'command.sh').read_text().replace('@RUN_SHA@',hashlib.sha1((v5/'run.sh').read_bytes()).hexdigest())
        (tmp/'mod/command.sh').write_text(launcher,encoding='ascii',newline='\n')
        for script in [tmp/'mod/command.sh',v5/'run.sh',v5/'installer_core.sh']:
            result=subprocess.run([shell,'-n',str(script)],capture_output=True,text=True)
            if result.returncode:raise ValueError('shell syntax failed: '+result.stderr)
        (tmp/'review/previews').mkdir(parents=True)
        for preview in ['home_v4.png','home_v5.png','popup_v4.png','popup_v5.png']:
            shutil.copyfile(build_v5.PREVIEW/preview,tmp/'review/previews'/preview)
        change_sheets(tmp/'review/previews',report,v5/'payloads/NeoUI_v5_skin3.mcf')
        shutil.copyfile(PROJECT/'neoui_reports/V5_BUILD.json',tmp/'review/build_report.json')
        write_json(tmp/'RELEASE_REVIEW.json',review)
        write_json(tmp/'SIMULATION_REPORT.json',test_report)
        inventory=[dict(file='mod/neoui/v5/references/'+n,identity=e,provenance=provenance) for n,(_,e,provenance) in refs.items()]
        write_json(tmp/'BACKUP_INVENTORY.json',dict(references=inventory,live_v4_backup='created and independently hashed from current images.mcf before any app write; reference payload is not relabeled as a live backup'))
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
            if any(n.endswith(('INSTALL_V5_NOW','RESTORE_V4')) for n in z.namelist()):raise ValueError('package is unexpectedly armed')
        if archive.exists():
            if digest(archive)!=digest(staged_zip):raise ValueError('immutable ZIP collision')
        else:staged_zip.rename(archive)
    review.update(package_directory=str(destination.relative_to(PROJECT)),archive=str(archive.relative_to(PROJECT)),archive_sha256=digest(archive),archive_bytes=archive.stat().st_size)
    write_json(out/'latest_review.json',review)
    write_json(PROJECT/'neoui_reports/CAR_RUN_RELEASE_REVIEW_V5.json',review)
    (PROJECT/'neoui_reports/CAR_RUN_RELEASE_REVIEW_V5.md').write_text(docs['RELEASE_MANIFEST.md']+'\n\nArchive: `'+review['archive']+'`\n\nZIP SHA256: `'+review['archive_sha256']+'`\n',encoding='utf-8')
    return review


def id_ranges(ids):
    runs = []
    for i in sorted(ids):
        if runs and i == runs[-1][1]+1:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    return ', '.join(str(a) if a == b else f'{a}-{b}' for a, b in runs)


def facts(r):
    areas=', '.join(f"{k.replace('_',' ')} {v}" for k,v in r['changed_areas'].items())
    inventory='\n'.join(f"- {k.replace('_',' ')} ({len(v)}): {id_ranges(v)}" for k,v in r['changed_ids'].items())
    return f"""Firmware MHI2_ER_SKG13_P4526 / MU1440 only. Replaces only {r['target']}.
Expected predecessor (v4): {r['expected_v4']['bytes']} bytes, SHA1 {r['expected_v4']['sha1']}, SHA256 {r['expected_v4']['sha256']}.
Candidate (v5): {r['candidate']['bytes']} bytes, SHA1 {r['candidate']['sha1']}, SHA256 {r['candidate']['sha256']}.

Changed records: {r['validation']['changed_records']} of {r['validation']['record_count']} ({areas}). Image dimensions and record modes are unchanged and the build restores to exact v4 bytes on PC. review/previews holds before/after sheets of every changed record, read from the two MCF files, and composed HOME and popup views. They are PC renderings, not vehicle screenshots; where each record appears on screen has not been verified on the car for every record.

Safety graphics: this release restyles warning and status lamps, traffic warning signs including the speed limit sign, map pins and SOS graphics (group "safety"). Look at those sheets before approving; confirm on the car that each symbol and colour still reads as before.

Application free space required: {r['app_required_kib']} KiB, measured again on every run. The v2 and v3 backups left on the unit by earlier installs are not touched.
Simulation: {r['simulation']['test_methods']} test methods, {r['simulation']['engine_invocations']} engine runs on PC with mocked QNX tools. Restore and rollback have never run on this vehicle.

Changed image IDs:

{inventory}
"""


ROLLBACK='''# Restore and interruption limitations

Restore needs the exact v5 payload installed, the live v4 backup on SD with its saved owner/mode, the same firmware/MU and enough free space. To restore: remove INSTALL_V5_NOW, create an empty mod/neoui/v5/RESTORE_V4, run the same script once, expect END=RESTORE_COMPLETED, delete the marker, reboot.

This returns to v4 only. Going further back needs the v4 package: its mod/command.sh replaces the v5 one on the SD card, and it restores v3 using the live backup in the v4 folder on the card. Keep the earlier folders and backups.

A shell script cannot recover from power loss, damaged media, filesystem faults or a screen that no longer starts. Restore depends on the M.I.B. menu still opening. No boot recovery has been proven. Never delete a stale stage or lock file on the unit to force another run; bring the logs back first.
'''


def install_documents(r):
    manifest=f"""# NeoUI v5 INSTALL package {r['release']}

STATUS: INSTALL-CAPABLE for this exact candidate only, on the owner's recorded approval of {r['install_approval']['date']}. No marker is supplied: without INSTALL_V5_NOW a run is still PRECHECK only. PC-validated only: not yet installed or seen on the vehicle.

{facts(r)}
Approval: "{r['install_approval']['approval']}"
"""
    steps='''# Install, check, restore

Before: keep the full unit backup on another drive, connect an external charger, keep the car parked.

1. Copy mod/command.sh and the whole mod/neoui/v5 folder to the same places on the SD card.
2. Create an empty file mod/neoui/v5/INSTALL_V5_NOW (no extension). Eject safely.
3. M.I.B. -> advanced_settings -> run_individual_script. Run once. Do not press Back, remove the card or switch off.
4. Success is END=INSTALL_COMPLETED and RUN_EXIT=0. On any FAILED or CRITICAL line: do not rerun, do not reboot after CRITICAL, photograph the screen and keep the card.
5. After success delete INSTALL_V5_NOW on the PC, reboot the unit and check MENU, HOME, navigation, map pins, media, phone, SOS, settings, car screens, the speed limit sign and warning symbols.
'''
    return {'RELEASE_MANIFEST.md':manifest,'PRECHECK_AND_INSTALL.md':steps,'ROLLBACK.md':ROLLBACK}


def documents(r):
    manifest=f"""# NeoUI v5 car-run review package {r['release']}

STATUS: PC-VALIDATED REVIEW PACKAGE ONLY. Nothing here has been run or seen on the vehicle. Installation is locked (RELEASE_APPROVED=0, SKIN3_CONFIRMED=0): a marker alone cannot write. A run is PRECHECK only.

{facts(r)}
To install, review this package and approve this exact candidate; a new package is then generated. Do not edit gate constants or hashes.
"""
    precheck='''# Precheck run

This package can only run a precheck. Do not create install or restore markers.

1. Copy mod/command.sh and the whole mod/neoui/v5 folder to the same places on the SD card. This replaces the v4 mod/command.sh. Keep the v3 and v4 folders and their backups.
2. Eject safely, then M.I.B. -> advanced_settings -> run_individual_script.
3. Expect PRECHECK_OK and RUN_EXIT=0. The log is mod/neoui/v5/NeoUI_v5_result.txt.

The precheck confirms that the unit still holds the exact v4 file; if it reports an unknown installed state, stop and bring the logs back.
'''
    return {'RELEASE_MANIFEST.md':manifest,'PRECHECK_AND_INSTALL.md':precheck,'ROLLBACK.md':ROLLBACK}


if __name__=='__main__':
    try:
        r=package();print(json.dumps({k:r[k] for k in ['release','archive','archive_sha256','archive_bytes','installation_enabled','open_gates']},indent=2))
    except (ValueError,OSError,KeyError) as ex:
        raise SystemExit('PACKAGE FAILED: '+str(ex))
