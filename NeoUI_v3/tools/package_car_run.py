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

from build_visual_revision import PROJECT, identity, load_context, prepare, validate_container, read_json, write_json, workspace_staging

ROOT=PROJECT.parent
SOURCE=PROJECT/'tools/car_run'
METADATA=dict(images_res='66dbe279caba75ad1fd4c0cccd5e636756da2de8',view='844c4127775432fdeb63ee6f020578e7ad015846',
              ambience='2b32d5611856cb74f9c57ed596bd83dd98c82b71',info='f1a2ac9acacffa5576cc58203d7c8f5e876e7f5b')


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


APPROVAL=PROJECT/'changesets/install-approval.json'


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


def validate_build(ctx, folder):
    manifest=read_json(folder/'manifest.json')
    files=set()
    for line in (folder/'SHA256SUMS').read_text().splitlines():
        expected,name=line.split('  ',1)
        path=(folder/name).resolve()
        if not path.is_relative_to(folder.resolve()) or digest(path)!=expected:raise ValueError('build checksum/path mismatch: '+name)
        files.add(name)
    actual={p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file() and p.name!='SHA256SUMS'}
    if files!=actual:raise ValueError('build checksum inventory incomplete')
    data,rows=validate_container(ctx,folder/'candidate.mcf')
    if identity(data)!=manifest['candidate'] or manifest['source_v2']['sha256']!=ctx['inputs']['v2']['data_sha256']:
        raise ValueError('build manifest/candidate identity mismatch')
    original=ctx['inputs']['v2']
    unreviewed = [r['id'] for r in rows if r['id'] not in ctx['base_targets']
                  and r['record'] != original['byid'][r['id']]['record']]
    if unreviewed:
        raise ValueError(f'expanded icon edits require runtime and shared-use review before car packaging: {unreviewed}')
    for e in manifest['entries']:
        master=PROJECT/e['master'].replace('\\','/')
        if digest(master)!=e['master_sha256']:raise ValueError('master edited since last build: '+e['name'])
    if ctx['expansion'] and not ctx['expansion'].keys() <= {e['name'] for e in manifest['entries']}:
        # Older builds lack the new masters. A no-edit expansion can still package
        # the same build, but pending PNG edits must be caught before packaging.
        rebuilt, _, _ = prepare(ctx, PROJECT/'resources/masters', set(), data, rows)
        if rebuilt != data:
            raise ValueError('current masters differ from the selected build')
    # Independent v2 restoration using saved source offsets, not the encoder.
    restored=bytearray(len(original['data']))
    end=52+len(rows)*16+4;restored[:end]=original['data'][:end];candidate={r['id']:r for r in rows}
    for old in original['rows']:
        record=old['record'] if old['id'] in ctx['base_targets'] else candidate[old['id']]['record']
        restored[old['offset']:old['offset']+old['record_bytes']]=record
    if bytes(restored)!=original['data']:raise ValueError('independent exact v2 restoration failed')
    return manifest,data


def package():
    ctx=load_context();ctx['inputs']['v2']['data_sha256']=hashlib.sha256(ctx['inputs']['v2']['data']).hexdigest()
    pointer=read_json(PROJECT/'neoui_build/visual_builds/latest.json')
    folder=(PROJECT/pointer['build_directory']).resolve()
    if not folder.is_relative_to((PROJECT/'neoui_build/visual_builds').resolve()):raise ValueError('unsafe latest build path')
    manifest,data=validate_build(ctx,folder)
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
            'visual_build_manifest':digest(folder/'manifest.json')}
    approval=approval_for(manifest['candidate']['sha256'])
    if approval:inputs['install_approval']=digest(APPROVAL)
    release='v3-'+manifest['candidate']['sha256'][:12]+'-'+hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()[:12]
    if approval:release+='-install'
    out=PROJECT/'neoui_build/car_packages';out.mkdir(parents=True,exist_ok=True)
    destination=out/release
    policy=read_json(PROJECT/'release-policy.json')
    refs={
        'skin3_v2_payload_reference.mcf':(PROJECT/'neoui_workspace/asset_dump/skin3_neoui_v2_pilot.mcf',policy['known_reference_states']['neoui_v2_pilot'],'cached payload reference; live backup is created separately on SD at install'),
        'skin3_v1_backup_before_v2.mcf':(ROOT/'v2/backups/skin3_NeoUI_v1_before_v2.mcf',policy['known_reference_states']['neoui_v1'],'user-copied SD v1 backup saved before v2'),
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
                candidate=manifest['candidate'],expected_v2=policy['known_reference_states']['neoui_v2_pilot'],
                default_mode='PRECHECK',installer_included=True,release_approved=False,selected_skin3_confirmed=False,
                installation_enabled=False,vehicle_tested=False,independent_v2_restore_exact=True,
                metadata_info_provenance=info_provenance,
                validation=manifest['validation'],simulation=test_report,source_digests=inputs,
                app_required_kib=((32861680+1023)//1024+(len(data)+1023)//1024+(max(32861680,len(data))+1023)//1024+102400),
                screenshot_app_free_kib=326097,device_hash_policy='mandatory SHA1+exact size; optional SHA256 must match if present; PC always verifies SHA256',
                open_gates=['selected skin3 observation remains unconfirmed','user must review this release report before explicit installation approval','new QNX writer/logging/remount/error paths are PC-simulated, not vehicle-tested'])
    if approval:
        review.update(default_mode='PRECHECK',release_approved=True,selected_skin3_confirmed=True,installation_enabled=True,
                      install_approval=approval,
                      open_gates=['write and restore paths are PC-simulated, not vehicle-tested','no proven recovery if the screen fails to load'])
    with workspace_staging(out) as tmp:
        v3=tmp/'mod/neoui/v3';(v3/'payloads').mkdir(parents=True);(v3/'references').mkdir();(v3/'sessions').mkdir();(v3/'backups').mkdir()
        (v3/'payloads/NeoUI_v3_skin3.mcf').write_bytes(data)
        for name,(path,_,_) in refs.items():shutil.copyfile(path,v3/'references'/name)
        core=(SOURCE/'installer_core.sh').read_text().replace('\r\n','\n').encode()
        (v3/'installer_core.sh').write_bytes(core)
        old=review['expected_v2'];new=review['candidate'];v1=policy['known_reference_states']['neoui_v1'];mib=policy['known_reference_states']['mib_pre_neoui']
        constants=dict(RELEASE_ID=release,CORE_SHA=hashlib.sha1(core).hexdigest(),OLD_SHA=old['sha1'],OLD_SHA256=old['sha256'],OLD_BYTES=str(old['bytes']),
                       NEW_SHA=new['sha1'],NEW_SHA256=new['sha256'],NEW_BYTES=str(new['bytes']),V1_SHA=v1['sha1'],V1_BYTES=str(v1['bytes']),MIB_SHA=mib['sha1'],MIB_BYTES=str(mib['bytes']),
                       IMAGES_RES_SHA=METADATA['images_res'],VIEW_SHA=METADATA['view'],AMBIENCE_SHA=METADATA['ambience'],INFO_SHA=METADATA['info'])
        runner=(SOURCE/'run.sh.in').read_text()
        for key,value in constants.items():runner=runner.replace('@'+key+'@',value)
        if re.search(r'@[A-Z0-9_]+@',runner):raise ValueError('unresolved entry template placeholder')
        if 'RELEASE_APPROVED=0' not in runner or 'SKIN3_CONFIRMED=0' not in runner:raise ValueError('review package must remain locked')
        if approval:runner=unlock_runner(runner)
        (v3/'run.sh').write_text(runner,encoding='ascii',newline='\n')
        launcher=(SOURCE/'command.sh').read_text().replace('@RUN_SHA@',hashlib.sha1((v3/'run.sh').read_bytes()).hexdigest())
        (tmp/'mod/command.sh').write_text(launcher,encoding='ascii',newline='\n')
        for script in [tmp/'mod/command.sh',v3/'run.sh',v3/'installer_core.sh']:
            result=subprocess.run([shell,'-n',str(script)],capture_output=True,text=True)
            if result.returncode:raise ValueError('shell syntax failed: '+result.stderr)
        shutil.copytree(folder/'previews',tmp/'review/previews')
        shutil.copyfile(folder/'manifest.json',tmp/'review/visual_build_manifest.json')
        shutil.copyfile(folder/'changeset.json',tmp/'review/visual_changeset.json')
        write_json(tmp/'RELEASE_REVIEW.json',review)
        write_json(tmp/'SIMULATION_REPORT.json',test_report)
        inventory=[dict(file='mod/neoui/v3/references/'+n,identity=e,provenance=provenance) for n,(_,e,provenance) in refs.items()]
        write_json(tmp/'BACKUP_INVENTORY.json',dict(references=inventory,live_v2_backup='created and independently hashed from current images.mcf before any app write; reference payload is not relabeled as a live backup'))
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
            if any(n.endswith(('INSTALL_V3_NOW','RESTORE_V2')) for n in z.namelist()):raise ValueError('package is unexpectedly armed')
        if archive.exists():
            if digest(archive)!=digest(staged_zip):raise ValueError('immutable ZIP collision')
        else:staged_zip.rename(archive)
    review.update(package_directory=str(destination.relative_to(PROJECT)),archive=str(archive.relative_to(PROJECT)),archive_sha256=digest(archive),archive_bytes=archive.stat().st_size)
    write_json(out/'latest_review.json',review)
    write_json(PROJECT/'neoui_reports/CAR_RUN_RELEASE_REVIEW.json',review)
    (PROJECT/'neoui_reports/CAR_RUN_RELEASE_REVIEW.md').write_text(docs['RELEASE_MANIFEST.md']+'\n\nArchive: `'+review['archive']+'`\n\nZIP SHA256: `'+review['archive_sha256']+'`\n',encoding='utf-8')
    return review


def install_documents(r):
    manifest=f'''# NeoUI v3 INSTALL package {r['release']}

STATUS: INSTALL-CAPABLE. Both gates are 1 for this exact candidate only, on the owner's recorded approval of {r['install_approval']['date']}. No marker is supplied: without INSTALL_V3_NOW a run is still PRECHECK only.

Firmware MHI2_ER_SKG13_P4526 / MU1440. Replaces only {r['target']}.
Expected v2: {r['expected_v2']['bytes']} bytes, SHA1 {r['expected_v2']['sha1']}.
Candidate: {r['candidate']['bytes']} bytes, SHA1 {r['candidate']['sha1']}, SHA256 {r['candidate']['sha256']}.

Approval: "{r['install_approval']['approval']}"
Selected skin: {r['install_approval']['selected_skin3_evidence']}
Precheck: {r['install_approval']['precheck_evidence']}
Simulation: {r['simulation']['test_methods']} test methods on PC. Writing, restore and rollback have never run on this vehicle.
'''
    steps='''# Install, check, restore

Before: copy the full unit backup to another drive, connect an external charger, keep the car parked.

1. Copy mod/command.sh, mod/neoui/v3/run.sh and mod/neoui/v3/installer_core.sh to the same places on the SD card.
2. Create an empty file mod/neoui/v3/INSTALL_V3_NOW (no extension). Eject safely.
3. M.I.B. -> advanced_settings -> run_individual_script. Run once. Do not press Back, remove the card or switch off.
4. Success is END=INSTALL_COMPLETED and RUN_EXIT=0. On any FAILED or CRITICAL line: do not rerun, do not reboot after CRITICAL, photograph the screen and keep the card.
5. After success delete INSTALL_V3_NOW on the PC, then reboot the unit and check MENU, navigation and media.

Restore v2: remove INSTALL_V3_NOW, create an empty mod/neoui/v3/RESTORE_V2, run the same script once, expect END=RESTORE_COMPLETED, delete the marker, reboot.
'''
    rollback=documents(r)['ROLLBACK.md'].replace('Restore is locked in this review package. In a future approved package, RESTORE_V2','RESTORE_V2')
    return {'RELEASE_MANIFEST.md':manifest,'PRECHECK_AND_INSTALL.md':steps,'ROLLBACK.md':rollback}


def documents(r):
    manifest=f'''# NeoUI v3 car-run review package {r['release']}

STATUS: PC-VALIDATED REVIEW PACKAGE. Installation is compiled locked (`RELEASE_APPROVED=0`, `SKIN3_CONFIRMED=0`). Default run is PRECHECK with SD logging. A marker alone cannot enable a write. No install/restore marker is supplied. Review this report and resolve the selected-skin observation before a separately authorized release is generated. Do not edit gate constants or hashes to bypass the lock.

Firmware: MHI2_ER_SKG13_P4526 / MU1440 only. Target: {r['target']}. This is a versioned replacement of M.I.B.-derived skin3; it adds no independent selectable skin. No skin0/1/2, selector, viewhandler, ambience map, road colors, map engine or safety icons are changed.

Expected v2 predecessor: {r['expected_v2']['bytes']} bytes; SHA1 {r['expected_v2']['sha1']}; SHA256 {r['expected_v2']['sha256']}.
Candidate: {r['candidate']['bytes']} bytes; SHA1 {r['candidate']['sha1']}; SHA256 {r['candidate']['sha256']}.

All 94 v2 changes (including 74 MENU/foundation changes), 106 protected MENU/foundation records and every unmapped record are preserved byte-for-byte. The visual build decodes and verifies all 2,345 records. Independent reconstruction to exact v2 bytes passed on PC. Exact mapped IDs/states/dimensions/alpha/evidence and pixel/record hashes are in review/visual_build_manifest.json; the gallery review/previews/index.html is decoded-resource comparison, not vehicle rendering proof.

The same precheck function is mandatory for PRECHECK, INSTALL and RESTORE. It verifies firmware/MU, source/payload/recovery identities, numeric permissions/owner, all four skin3 metadata hashes, current-state stability, raw df/mount output and capacity. Device checks use SHA1 plus exact bytes (field-tested utility); SHA256 is additionally checked when available. SHA256 is mandatory on PC. Missing date is not bypassed by a guessed timestamp: precheck runs in the same invocation immediately before a write.

Space guard: {r['app_required_kib']} KiB app free required (v2 copy + payload staging + rollback staging + 100 MiB reserve); screenshot free 326097 KiB is historical only. Fresh app and SD capacity is measured every run. SD requires a full live backup plus 8 MiB log reserve. Existing backup bytes are checked and never silently overwritten. Actual numeric mode/uid/gid are read, saved on SD, applied to staging and verified; 777 is not assumed.

SD log setup performs write/readback and sync, with the previously observed SD-only remount if read-only. It aborts before application access on log initialization failure. Every child stdout/stderr line is saved in mod/neoui/v3/sessions/session_N.log; completed sessions are appended to mod/neoui/v3/NeoUI_v3_result.txt. Read the numbered session first after interruption; aggregate append may not yet have happened. If the SD is full/removed or power fails, logging cannot be guaranteed.

Writable path: independently verified live v2 SD backup + saved attributes; app RW remount; verified on-device v2 backup; adjacent verified staging; final predecessor recheck; same-filesystem rename; sync/final hash+attributes; RO remount. Failures are distinguished as pre-write abort, staged-but-not-replaced, verified new bytes with RO failure, rollback verified, or critical rollback failure. Backups are always preserved. A temporary file left by a failed step is removed only while the target is verified unchanged; otherwise it is preserved for diagnosis. Default precheck never remounts/writes the application. Stale stages, conflicting markers, unknown hashes or failed dependencies stop the run. A per-package SD lock prevents overlapping runs and blocks after an interrupted lock.

Simulation: {r['simulation']['test_methods']} test methods, {r['simulation']['engine_invocations']} engine invocations using synthetic files and mocked QNX utilities. Successful install/restore, strict no-app-write precheck, missing dependencies/payload, wrong firmware/MU/hash/metadata, capacity, stale files/markers/backups, copy/staging/attributes/rename/hash/sync/remount failures, rollback failures and signal interruption are covered. Shell syntax is checked with Git for Windows Bash. These are PC tests, not QNX hardware tests; command status, ownership and mount behavior are modeled. The new package is not vehicle-tested.

Remaining approval gates: selected skin3 has not been observed; user must inspect this release report and explicitly authorize installation. QNX atomic rename, remount behavior and power-loss durability are not guaranteed by simulation. A corrupted MCF or interrupted filesystem write may prevent GUI/GEM loading, making script rollback unavailable. This package cannot honestly be described as absolutely fail-safe.
'''
    precheck=f'''# Run the review package through M.I.B.

This review build is PRECHECK-only in effect; the included install/restore engine is locked. Do not create install/restore markers now. Do not edit run.sh constants.

1. Extract the ZIP on PC and read RELEASE_MANIFEST.md. Inspect review/previews/index.html. Preserve the existing SD mod/command.sh on PC before replacing it.
2. Copy only the extracted mod/command.sh and mod/neoui/v3 directory to the same locations on the existing M.I.B. SD card. This package does not contain the complete M.I.B. toolbox. Keep old backups and logs; do not overwrite an existing v3 directory blindly. A conflicting marker or stale lock/stage will stop execution.
3. Safely eject the card, insert it, open M.I.B. -> advanced_settings -> run_individual_script. The wrapper may remount only the SD writable for logging. It prints the numbered session path, runs the mandatory diagnostics, and displays the captured result when complete.
4. Use RUN_EXIT/LAUNCHER_CHILD_EXIT and END, not M.I.B.'s unconditional "it is all done!". A failed or critical result means stop; do not repeatedly rerun. Never reboot during a write. This review build cannot enter the write path.
5. When complete, safely remove the card. Restore your prior mod/command.sh from its PC backup. Copy mod/neoui/v3/sessions/session_N.log and mod/neoui/v3/NeoUI_v3_result.txt back to PC and send them for review. If log initialization failed, retain the on-screen error; no log can be promised without a writable SD.

Example PC preparation (run from the repository root; replace X: with the actual SD drive letter). These commands back up the existing launcher and v3 folder to PC before copying. They are instructions only; the packager never accesses an SD card:

```powershell
$kit = (Resolve-Path '.\\NeoUI_v3\\neoui_build\\car_packages\\{r['release']}').Path
$sd = 'X:'
$save = '.\\NeoUI_v3\\neoui_workspace\\sd_launcher_backups\\{r['release']}'
if (Test-Path -LiteralPath $save) {{ throw 'PC backup folder already exists; preserve it and choose a new backup folder for this run.' }}
New-Item -ItemType Directory -Force -Path $save | Out-Null
if (Test-Path -LiteralPath "$sd\\mod\\command.sh") {{ Copy-Item -LiteralPath "$sd\\mod\\command.sh" -Destination "$save\\command.sh.original" }}
if (Test-Path -LiteralPath "$sd\\mod\\neoui\\v3") {{ Copy-Item -LiteralPath "$sd\\mod\\neoui\\v3" -Destination "$save\\v3.before-review" -Recurse }}
New-Item -ItemType Directory -Force -Path "$sd\\mod\\neoui" | Out-Null
Copy-Item -LiteralPath "$kit\\mod\\neoui\\v3" -Destination "$sd\\mod\\neoui" -Recurse -Force
Copy-Item -LiteralPath "$kit\\mod\\command.sh" -Destination "$sd\\mod\\command.sh" -Force
```

After the run, retrieve complete logs (create the PC destination first):

```powershell
$receipts = '.\\NeoUI_v3\\neoui_workspace\\baseline_receipts\\{r['release']}'
New-Item -ItemType Directory -Force -Path $receipts | Out-Null
Copy-Item -LiteralPath "$sd\\mod\\neoui\\v3\\sessions" -Destination $receipts -Recurse
Copy-Item -LiteralPath "$sd\\mod\\neoui\\v3\\NeoUI_v3_result.txt" -Destination $receipts
if (Test-Path -LiteralPath "$save\\command.sh.original") {{ Copy-Item -LiteralPath "$save\\command.sh.original" -Destination "$sd\\mod\\command.sh" -Force }}
```

In a future explicitly approved package, no marker remains PRECHECK, INSTALL_V3_NOW runs the identical precheck then installation in one invocation, and RESTORE_V2 runs the identical precheck then exact-v2 restore. The markers are mutually exclusive; DIAGNOSTIC_ONLY is rejected. Arming instructions are deliberately not supplied for this locked review build. Remove any install/restore marker on PC after a future approved successful run. Installation will replace the full MCF, not a single PNG.
'''
    rollback='''# Restore and interruption limitations

Restore is locked in this review package. In a future approved package, RESTORE_V2 requires the exact current v3 release hash, a verified live-v2 backup and its saved numeric owner/mode, the exact firmware/MU, verified payload/recovery files and fresh capacity. It does not accept an unknown target. No fallback to v1 is performed.

Installation copies the live v2 MCF to SD and verifies it before app changes, then keeps a verified app-side v2 backup. Restore first copies current v3 bytes to a separately labeled SD backup. Original pre-NeoUI M.I.B., SD-v1 backup, v2 payload reference and newly copied live predecessor remain distinct. Reference copies are not relabeled as live backups.

After a replacement failure, best-effort rollback verifies the exact predecessor source, stages it adjacent to the target, restores saved attributes, renames, syncs and verifies final bytes. If any step fails, the result is CRITICAL; preserve all backups, stage files and logs and do not reboot blindly. A RO-remount failure after a verified replacement is reported separately; it is not described as no change.

Catchable signals trigger best-effort handling. SIGKILL, power loss, damaged media, filesystem faults and a non-starting GUI cannot be made safe by a shell script. M.I.B. rollback depends on GEM remaining accessible. No boot recovery or independent bench recovery has been proven. Do not rely on this package as a brick-recovery guarantee. Never delete a stale stage/lock on the vehicle just to force a rerun; retrieve logs and review the exact state first.
'''
    return {'RELEASE_MANIFEST.md':manifest,'PRECHECK_AND_INSTALL.md':precheck,'ROLLBACK.md':rollback}


if __name__=='__main__':
    try:
        r=package();print(json.dumps({k:r[k] for k in ['release','archive','archive_sha256','archive_bytes','installation_enabled','open_gates']},indent=2))
    except (ValueError,OSError,KeyError) as ex:
        raise SystemExit('PACKAGE FAILED: '+str(ex))
