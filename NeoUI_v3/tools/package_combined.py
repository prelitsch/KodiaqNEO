#!/usr/bin/env python3
"""Combine the approved v9 skin package and the approved navigation style into one armed SD package.

The two installers are copied byte for byte (the v9 mod/command.sh becomes mod/neoui/v9/launcher.sh);
tools/combined/ adds the script that orders them. Both install markers are included.
Off-car: writes only neoui_build/car_packages/ and neoui_reports/COMBINED_RELEASE_REVIEW_V9_NAV.md.
"""
import hashlib
import json
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True

import build_nav_install  # noqa: E402
import package_car_run  # noqa: E402
from build_visual_revision import PROJECT, workspace_staging, write_json  # noqa: E402

SOURCE = PROJECT/'tools/combined'
OUT = PROJECT/'neoui_build/car_packages'
REPORT = PROJECT/'neoui_reports/COMBINED_RELEASE_REVIEW_V9_NAV.md'
LATEST = OUT/'latest_combined.json'
MARKERS = ['mod/neoui/v9/INSTALL_V9_NOW', 'mod/neoui/navstyle/INSTALL_NAV_NOW']


def sha1(data):
    return hashlib.sha1(data).hexdigest()


def kib(size):
    return (size+1023)//1024


def lasting_skin_kib(new_bytes):
    """The install keeps the old file as a unit backup, so the whole new file is extra. Rounded up."""
    return (kib(new_bytes)//1000+1)*1000


def render(name, values):
    text = (SOURCE/name).read_bytes().replace(b'\r\n', b'\n').decode()
    return build_nav_install.render(text, values).encode()


def entry_scripts(skin_entry, nav_entry, old_sha, new_sha, skin_app_kib, release):
    """(combined.sh, command.sh) for exactly these two installer entry scripts."""
    combined = render('combined.sh', dict(RELEASE_ID=release, SKIN_ENTRY_SHA=sha1(skin_entry),
                                          NAV_ENTRY_SHA=sha1(nav_entry), SKIN_OLD_SHA=old_sha,
                                          SKIN_NEW_SHA=new_sha, SKIN_APP_KIB=skin_app_kib))
    return combined, render('command.sh', dict(SCRIPT_SHA=sha1(combined)))


def package():
    skin = package_car_run.package()
    if not skin['installation_enabled']:
        raise ValueError('the v9 skin is not approved')
    nav = build_nav_install.build()
    if not nav['release_approved']:
        raise ValueError('the navigation images are not approved')
    skin_dir = PROJECT/skin['package_directory']
    nav_sd = build_nav_install.OUT/'SD'
    launcher = (skin_dir/'mod/command.sh').read_bytes()
    nav_script = (nav_sd/'mod/neoui/navstyle/navstyle.sh').read_bytes()
    candidate, previous = skin['candidate'], skin['expected_v8']
    extra = lasting_skin_kib(candidate['bytes'])
    release = 'v9-nav-'+sha1(launcher+nav_script+(SOURCE/'combined.sh').read_bytes()
                             + (SOURCE/'command.sh').read_bytes()+(PROJECT/'tools/package_combined.py').read_bytes())[:12]+'-install'
    combined, command = entry_scripts(launcher, nav_script, previous['sha1'], candidate['sha1'], extra, release)
    destination = OUT/release
    with workspace_staging(OUT) as tmp:
        shutil.copytree(skin_dir/'mod/neoui/v9', tmp/'mod/neoui/v9')
        shutil.copytree(nav_sd/'mod/neoui/navstyle', tmp/'mod/neoui/navstyle')
        (tmp/'mod/neoui/combined').mkdir()
        (tmp/'mod/neoui/v9/launcher.sh').write_bytes(launcher)
        (tmp/'mod/neoui/combined/combined.sh').write_bytes(combined)
        (tmp/'mod/command.sh').write_bytes(command)
        for marker in MARKERS:
            (tmp/marker).write_bytes(b'')
        shell = package_car_run.shutil.which('bash')
        git_bash = package_car_run.Path(r'C:\Program Files\Git\bin\bash.exe')
        shell = str(git_bash) if git_bash.is_file() else shell
        for script in sorted((tmp/'mod').rglob('*.sh')):
            result = subprocess.run([shell, '-n', str(script)], capture_output=True, text=True)
            if result.returncode:
                raise ValueError('shell syntax failed: '+result.stderr)
        shutil.copytree(skin_dir/'review', tmp/'review')
        shutil.copyfile(skin_dir/'RELEASE_REVIEW.json', tmp/'review/skin_release_review.json')
        shutil.copyfile(build_nav_install.OUT/'BUILD.json', tmp/'review/nav_build.json')
        shutil.copyfile(skin_dir/'BACKUP_INVENTORY.json', tmp/'review/skin_backup_inventory.json')
        files = sorted(p for p in (tmp/'mod').rglob('*') if p.is_file())
        sums = ''.join('%s  %s\n' % (hashlib.sha256(p.read_bytes()).hexdigest(), p.relative_to(tmp).as_posix()) for p in files)
        (tmp/'SHA256SUMS').write_bytes(sums.encode('ascii'))
        size = sum(p.stat().st_size for p in files)
        info = dict(release=release, files=len(files), bytes=size, skin_app_kib=extra, skin=skin, nav=nav)
        text = review(info, destination)
        (tmp/'RELEASE_REVIEW.md').write_text(text, encoding='utf-8', newline='\n')
        if destination.exists():
            def tree(root):
                return {p.relative_to(root): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            if tree(tmp) != tree(destination):
                raise ValueError('immutable package collision: '+str(destination))
        else:
            # A scanner can briefly hold the freshly copied files open on Windows.
            for attempt in range(20):
                try:
                    tmp.rename(destination)
                    break
                except PermissionError:
                    if attempt == 19:
                        raise
                    time.sleep(3)
    REPORT.write_text(text, encoding='utf-8', newline='\n')
    summary = dict(release=release, package_directory=destination.relative_to(PROJECT).as_posix(),
                   files=len(files), bytes=size, skin_app_kib=extra,
                   sha256sums_sha256=hashlib.sha256(sums.encode('ascii')).hexdigest())
    write_json(LATEST, summary)
    return summary


def review(info, destination):
    skin, nav = info['skin'], info['nav']
    previous, candidate = skin['expected_v8'], skin['candidate']
    areas = ', '.join(f"{k.replace('_', ' ')} {len(v)}" for k, v in skin['changed_ids'].items())
    shared = '\n'.join(f'- {k}: {v}' for k, v in skin['side_effects'].items())
    app_nav = nav['NEW_KIB']+nav['OLD_KIB']+51200
    sd_live = kib(previous['bytes'])+nav['OLD_KIB']+kib(skin['splash']['expected_v8']['bytes'])
    sd_need = nav['OLD_KIB']+skin['sd_required_kib']
    last = skin['app_free_kib_last_seen']
    return f'''# NeoUI v9 + navigation style, one-run INSTALL package {info['release']}

STATUS: ARMED INSTALL package (INSTALL_V9_NOW and INSTALL_NAV_NOW are included). One run of mod/command.sh from
M.I.B. writes to the car. PC-simulated only: neither v9 nor the permanent navigation install has run on the unit.

Firmware MHI2_ER_SKG13_P4526 / MU1440 only. Package: `{destination}` ({info['files']} files, {info['bytes']} bytes).

## Owner approval

2026-12-28: "{skin['install_approval']['approval']}" and, after the shared-image side effects, "Yes, keep as built".

## What changes

1. Skin `{skin['target']}`: {previous['bytes']} bytes SHA1 {previous['sha1']} (v8) becomes
   {candidate['bytes']} bytes SHA1 {candidate['sha1']} SHA256 {candidate['sha256']} (v9).
   {skin['validation']['changed_records']} of {skin['validation']['record_count']} images change ({areas}).
2. Navigation style folder `/net/mmx/mnt/app/navigation/resources/app/sk/eu`: the {nav['OLD_FILES']}-file folder
   (version {nav['OLD_VERSION']}) is renamed to `navigation/neoui_navstyle/eu.before` and a {nav['NEW_FILES']}-file folder
   (the factory style ISO with the new images.cff, SHA1 {nav['images_sha1']}, version {nav['NEW_VERSION']}) takes its place.
   This affects navigation under every skin.

The start animation is verified and never written. No other file on the unit is changed.

Shared images that change elsewhere too (static scan, can miss uses):

{shared}

## Order and behaviour

Skin check, navigation check (counting {info['skin_app_kib']} KiB for the skin), then only if both pass: skin install,
then navigation install only if the skin install succeeded. The checks write nothing on the unit (they write logs and
backups to the SD card). A part already in the wanted state is skipped, so a run can be repeated.

## Space

- Application partition: {skin['app_required_kib']} KiB free needed at the start (skin rule; the navigation rule is
  {app_nav} KiB plus {info['skin_app_kib']} for the skin). Last seen free {last} KiB BEFORE the v8 install left a backup of about
  21600 KiB, so about {last-21600} KiB is expected: a margin of only about {last-21600-skin['app_required_kib']} KiB. If it is not enough, the skin
  check fails and nothing is written. Lasting use: about {kib(candidate['bytes'])} KiB (skin backup) plus {nav['NEW_KIB']} KiB (navigation).
- Persist partition: {skin['persist_required_kib']} KiB (checked; not written).
- SD card: the package, {kib(info['bytes'])} KiB, plus at least {sd_need} KiB free after copying (live backups use about
  {sd_live} KiB; a restore copies the v9 skin too, another {kib(candidate['bytes'])} KiB).

## Run

1. Full unit backup on another drive, external charger, car parked.
2. Copy to the card (commands in the hand-over), eject safely.
3. M.I.B. -> advanced_settings -> run_individual_script. Run once. Run time is unknown: the card files are hashed
   several times and the skin checks alone read about 200 MB twice. Do not press Back, remove the card or switch off.
4. The last line must be:

       NEOUI: FINAL SKIN=INSTALLED NAV=INSTALLED

   Before it, the skin part shows FINAL_STATE SKIN=v9 SPLASH=v8, END=INSTALL_COMPLETED, RUN_EXIT=0, and the navigation
   part shows NEOUI_NAV: RESULT=INSTALL_OK.
5. Delete mod/neoui/v9/INSTALL_V9_NOW and mod/neoui/navstyle/INSTALL_NAV_NOW on the PC, restart the unit and check the
   route options panel, Position window, popups and setting lists, the map (badges, icons, fonts, guidance and junction
   views), MENU, HOME, media, phone, car screens, speed limit sign and warning symbols.

Logs: mod/neoui/combined/combined.log, mod/neoui/v9/NeoUI_v9_result.txt, mod/neoui/navstyle/navstyle.log.

## If it does not end like that

- `SKIN=CHECK_FAILED` or `NAV=CHECK_FAILED`: nothing was written on the unit. Bring the logs back. If only navigation
  failed its check, v9 alone can be installed by deleting INSTALL_NAV_NOW and running again.
- `SKIN=FAILED(...) NAV=NOT_ATTEMPTED`: navigation untouched. Do not rerun; do not reboot after a CRITICAL line.
- `SKIN=INSTALLED NAV=FAILED(...)`: v9 stays installed. Read the NEOUI_NAV lines. The installer puts the previous folder
  back when it can (ROLLBACK_RESULT=previous folder in place and verified). After the cause is understood, running
  again with both markers skips the skin and installs navigation only.
- After a power loss: a leftover mod/neoui/v9/.run-lock must be deleted on the PC (copy the logs first). Leftover skin
  stage files on the unit stop every later skin run and no script removes them. A broken navigation swap is repaired
  with RESTORE_NAV.

## Restore

Delete both INSTALL markers first. Then create one or both empty files and run the same script once:

- `mod/neoui/v9/RESTORE_V8`: skin back to v8. Success: `SKIN=RESTORED`.
- `mod/neoui/navstyle/RESTORE_NAV`: previous navigation folder back (from eu.before, else from the SD backup in
  mod/neoui/navstyle/backup). Success: `NAV=RESTORED`.

With both, the line is `NEOUI: FINAL SKIN=RESTORED NAV=RESTORED`. An install marker together with any restore marker
stops the run. Keep this card: restore needs its live backups. Going further back than v8 uses the older packages'
folders, one at a time.

Installing again after RESTORE_NAV: nothing extra is needed; the kept folder has been moved back.

## Risks

- Whether the unit reads the app style folder instead of the map style ISO has never been seen on the car. The install
  can succeed and the map can look unchanged.
- Some icons and fonts may still come from the ISO.
- Folder rename with mv is untried on this unit. If it fails or power is lost between the two renames, navigation falls
  back to the factory ISO until RESTORE_NAV.
- The permanent navigation installer and this combined script have never run on the unit; no separate car precheck was
  run for v9 or for navigation. The navigation check expects exactly the folder the earlier probe showed and refuses
  anything else.
- No proven recovery if the screen or navigation fails to load or the unit does not boot; restore needs the M.I.B. menu.
- The v9 screens have never been seen on the car.
- Run time is unknown.
'''


if __name__ == '__main__':
    try:
        print(json.dumps(package(), indent=2))
    except (ValueError, OSError, KeyError, AssertionError) as ex:
        raise SystemExit('PACKAGE FAILED: '+str(ex))
