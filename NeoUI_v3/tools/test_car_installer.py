#!/usr/bin/env python3
"""Exercise the exact POSIX engine with synthetic files and faulting QNX utilities.
No production target, SD card, original firmware file or package marker is touched.
"""
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT/'tools/car_run'
# On Windows the first bash on PATH is usually the WSL alias, which fails without a distribution.
GIT_BASH = Path(r'C:\Program Files\Git\bin\bash.exe')
SHELL = str(GIT_BASH) if os.name == 'nt' and GIT_BASH.is_file() else shutil.which('bash')
REPORT = PROJECT/'neoui_build/car_run_test_report.json'


def posix(path):
    text = str(path.resolve()).replace('\\','/')
    return '/'+text[0].lower()+text[2:] if len(text)>1 and text[1]==':' else text


# The unit's /bin/sh is ksh, which predefines these aliases; bash does not. Without them a
# function named e.g. `hash` parses on the PC and is a syntax error in the car.
KSH_ALIASES = 'shopt -s expand_aliases\n'+''.join(f"alias {n}='{v}'\n" for n, v in {
    'autoload': 'typeset -fu', 'functions': 'typeset -f', 'hash': 'alias -t --', 'history': 'fc -l',
    'integer': 'typeset -i', 'local': 'typeset', 'login': 'exec login', 'nohup': 'nohup ',
    'r': 'fc -e -', 'stop': 'kill -STOP', 'suspend': 'kill -STOP $$', 'type': 'whence -v'}.items())


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')
    path.chmod(0o755)


MOCK = r'''#!/bin/sh
NAME=${0##*/}
flag() { [ -f "$FIX/flags/$1" ]; }
echo "$NAME $*" >> "$FIX/operations.log"
case "$NAME" in
on)
    flag firmware_fail && exit 1
    if [ "$4" = s:30:1966084 ]; then
        if flag firmware_wrong; then echo WRONG; else echo MHI2_ER_SKG13_P4526; fi
    else
        if flag mu_wrong; then echo 9999; else echo 1440; fi
    fi ;;
mount)
    if [ "$#" = 0 ]; then echo '/dev/test on /mnt/app type qnx6'; exit 0; fi
    [ "$1" = -uw ] && [ "$2" = "$APP" ] && flag rw_fail && exit 1
    [ "$1" = -ur ] && [ "$2" = "$APP" ] && flag ro_fail && exit 1
    [ "$1" = -uw ] && [ "$2" = "$SD/" ] && flag sd_remount_fail && exit 1
    exit 0 ;;
df)
    if [ "$2" = "$APP" ]; then
        if flag df_ambiguous; then echo '/dev/a 100 10 90 10% /mnt/app/'; echo '/dev/b 100 10 90 10% /mnt/app/'; exit 0; fi
        FREE=326097; flag app_low && FREE=1
        echo "/dev/test 1404880 1078783 $FREE 77% /mnt/app/"
    else FREE=400000; flag sd_low && FREE=1; echo "/dev/sda0t12 500000 100000 $FREE 20% /fs/sda0/"; fi ;;
sha1sum)
    [ "$1" = "$PAYLOAD" ] && flag payload_hash_fail && exit 1
    [ "$1" = "$IMG" ] && flag target_hash_fail && exit 1
    [ "$1" = "$STAGE" ] && flag stage_hash_fail && exit 1
    if [ "$1" = "$IMG" ] && [ -f "$FIX/renamed" ] && flag final_hash_fail && [ ! -f "$FIX/final_failed" ]; then
        echo yes > "$FIX/final_failed"; exit 1
    fi
    exec /usr/bin/sha1sum "$@" ;;
ls)
    FILE=$2; BASE=${FILE##*/}; MODE=777; OWNER='0 0'
    [ "$FILE" = "$IMG" ] && MODE=640
    [ -f "$FIX/meta/$BASE.mode" ] && MODE=$(cat "$FIX/meta/$BASE.mode")
    [ -f "$FIX/meta/$BASE.owner" ] && OWNER=$(cat "$FIX/meta/$BASE.owner")
    # Symbolic output reflects the applied numeric permissions; include non-777 tests.
    case "$MODE" in 640) PERM=-rw-r----- ;; 750) PERM=-rwxr-x--- ;; 777) PERM=-rwxrwxrwx ;; *) PERM=-rw------- ;; esac
    if flag final_attrs_wrong && [ -f "$FIX/renamed" ] && [ "$FILE" = "$IMG" ] && [ ! -f "$FIX/rollback_done" ]; then PERM=-rw-------; fi
    BYTES=$(/usr/bin/wc -c < "$FILE") || exit 1
    echo "$PERM 1 $OWNER $BYTES Nov 12 2026 $FILE" ;;
chmod)
    [ "$2" = "$STAGE" ] && flag chmod_fail && exit 1
    BASE=${2##*/}; echo "$1" > "$FIX/meta/$BASE.mode" ;;
chown)
    [ "$2" = "$STAGE" ] && flag chown_fail && exit 1
    BASE=${2##*/}; echo "$1" | /usr/bin/tr ':' ' ' > "$FIX/meta/$BASE.owner" ;;
cp)
    [ "$2" = "$SD_BACKUP.partial" ] && flag sd_copy_fail && exit 1
    [ "$2" = "$DEV_BACKUP.partial" ] && flag device_backup_fail && exit 1
    [ "$2" = "$STAGE" ] && flag stage_copy_fail && exit 1
    [ "$2" = "$RESTORE_STAGE" ] && flag rollback_copy_fail && exit 1
    /usr/bin/cp "$@" || exit 1
    [ "$2" = "$STAGE" ] && flag stage_corrupt && echo CORRUPT >> "$2"
    exit 0 ;;
mv)
    if [ "$1" = "$STAGE" ] && [ "$2" = "$IMG" ]; then
        flag rename_fail && exit 1
        /usr/bin/mv "$@" || exit 1
        BASE=${1##*/}; for SUFFIX in mode owner; do [ ! -f "$FIX/meta/$BASE.$SUFFIX" ] || /usr/bin/cp "$FIX/meta/$BASE.$SUFFIX" "$FIX/meta/images.mcf.$SUFFIX"; done
        echo yes > "$FIX/renamed"
        flag rename_corrupt && echo CORRUPT >> "$IMG"
        flag signal_after_rename && kill -TERM "$PPID"
        flag rename_then_error && exit 1
        exit 0
    fi
    if [ "$1" = "$RESTORE_STAGE" ]; then
        flag rollback_rename_fail && exit 1
        /usr/bin/mv "$@" || exit 1
        echo yes > "$FIX/rollback_done"
        BASE=${1##*/}; for SUFFIX in mode owner; do [ ! -f "$FIX/meta/$BASE.$SUFFIX" ] || /usr/bin/cp "$FIX/meta/$BASE.$SUFFIX" "$FIX/meta/images.mcf.$SUFFIX"; done
        flag rollback_corrupt && echo CORRUPT >> "$IMG"
        flag signal_during_rollback && kill -TERM "$PPID"
        exit 0
    fi
    exec /usr/bin/mv "$@" ;;
sync)
    if flag sync_before_rename_fail && [ -f "$STAGE" ] && [ ! -f "$FIX/renamed" ]; then exit 1; fi
    if flag sync_after_rollback_fail && [ -f "$FIX/rollback_done" ]; then exit 1; fi
    exit 0 ;;
mkdir)
    case "$*" in *sessions*) flag sessions_fail && exit 1 ;; esac
    # Avoid MSYS walking sandbox-denied Windows profile ancestors for mkdir -p.
    # Both device paths have an existing parent; retain mkdir's actual success/failure.
    if [ "$1" = -p ] && [ -d "$2" ]; then exit 0; fi
    if [ "$1" = -p ] && [ -d "${2%/*}" ]; then exec /usr/bin/mkdir "$2"; fi
    exec /usr/bin/mkdir "$@" ;;
*) exit 2 ;;
esac
'''


class CarInstallerTests(unittest.TestCase):
    runs = 0

    def setUp(self):
        self.reset()

    def reset(self):
        if hasattr(self,'temp'):
            self.temp.cleanup()
        base=PROJECT/'neoui_workspace/installer_tests'; base.mkdir(parents=True,exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(prefix='fixture-',dir=base)
        self.root=Path(self.temp.name); self.app=self.root/'net/mmx/mnt/app'; self.sd=self.root/'net/mmx/fs/sda0'
        self.v5=self.sd/'mod/neoui/v5'; self.skin=self.app/'eso/hmi/lsd/Resources/skin3'; self.img=self.skin/'images.mcf'
        self.old=b'SYNTHETIC_KNOWN_V4'; self.new=b'SYNTHETIC_KNOWN_V5'; self.v3=b'SYNTHETIC_V3'; self.mib=b'SYNTHETIC_MIB'
        self.paths=dict(APP=self.app,SD=self.sd,V5=self.v5,SKIN=self.skin,IMG=self.img,PC=self.app/'eso/bin/apps/pc',
                        PAYLOAD=self.v5/'payloads/NeoUI_v5_skin3.mcf',REF_V4=self.v5/'references/v4.mcf',REF_V3=self.v5/'references/v3.mcf',REF_MIB=self.v5/'references/mib.mcf',
                        SD_BACKUP=self.v5/'backups/skin3_live_v4_before_v5.mcf',SD_ATTR=self.v5/'backups/skin3_live_v4_before_v5.attrs',
                        SD_V5_BACKUP=self.v5/'backups/skin3_live_v5_before_restore.mcf',DEV_BACKUP=Path(str(self.img)+'.neoui-v4-before-v5'),
                        STAGE=Path(str(self.img)+'.neoui-v5-stage'),RESTORE_STAGE=Path(str(self.img)+'.neoui-v4-restore-stage'))
        for name,data in [('IMG',self.old),('PAYLOAD',self.new),('REF_V4',self.old),('REF_V3',self.v3),('REF_MIB',self.mib)]:
            p=self.paths[name];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        put(self.paths['PC'],'#!/bin/sh\nexit 0\n')
        self.meta={}
        for name in ['images.res','viewhandler.zip','ambienceColorMap.res','info.txt']:
            data=('SYNTHETIC '+name+'\n').encode();(self.skin/name).write_bytes(data);self.meta[name]=hashlib.sha1(data).hexdigest()
        (self.root/'flags').mkdir();(self.root/'meta').mkdir()
        self.bin=self.root/'bin';self.bin.mkdir()
        for name in ['on','mount','df','sha1sum','ls','chmod','chown','cp','mv','sync','mkdir']:
            put(self.bin/name,MOCK)
        # PATH holds nothing else, so a command the unit is not known to have fails the test.
        for name in ['sh','awk','rm','cat','wc']:
            put(self.bin/name,'#!/bin/sh\nexec /usr/bin/'+name+' "$@"\n')
        self.paths['SHA']=self.bin/'sha1sum'
        self.approved=1;self.skin_confirmed=1
        self.env=os.environ.copy();self.env['FIX']=posix(self.root)
        for n,p in self.paths.items():self.env[n]=posix(p)

    def tearDown(self):
        self.temp.cleanup()

    def flag(self,*names):
        for name in names:(self.root/'flags'/name).touch()

    def marker(self,name='INSTALL_V5_NOW'):
        (self.v5/name).touch()

    def run_engine(self):
        values={k:posix(v) for k,v in self.paths.items()}
        for prefix,data in [('OLD',self.old),('NEW',self.new),('V3',self.v3),('MIB',self.mib)]:
            values[prefix+'_SHA']=hashlib.sha1(data).hexdigest();values[prefix+'_BYTES']=str(len(data));values[prefix+'_SHA256']=hashlib.sha256(data).hexdigest()
        values.update(IMAGES_RES_SHA=self.meta['images.res'],VIEW_SHA=self.meta['viewhandler.zip'],AMBIENCE_SHA=self.meta['ambienceColorMap.res'],INFO_SHA=self.meta['info.txt'],RELEASE_APPROVED=str(self.approved),SKIN3_CONFIRMED=str(self.skin_confirmed))
        text='#!/bin/sh\nexport PATH='+shlex.quote(posix(self.bin))+'\n'
        text+='\n'.join(k+'='+shlex.quote(v) for k,v in values.items())+'\n'
        text+=KSH_ALIASES+'. '+shlex.quote(posix(SOURCE/'installer_core.sh'))+'\nneoui_main\nexit $?\n'
        harness=self.root/'harness.sh';put(harness,text)
        result=subprocess.run([SHELL,posix(harness)],env=self.env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45)
        self.__class__.runs+=1
        return result

    def assert_untouched(self,result):
        self.assertNotEqual(result.returncode,0,result.stdout)
        self.assertEqual(self.img.read_bytes(),self.old,result.stdout)
        ops=(self.root/'operations.log').read_text() if (self.root/'operations.log').exists() else ''
        self.assertNotIn('mount -uw '+posix(self.app),ops,result.stdout)

    def test_default_precheck_never_changes_application(self):
        before={p.relative_to(self.app):p.read_bytes() for p in self.app.rglob('*') if p.is_file()}
        r=self.run_engine();self.assertEqual(r.returncode,0,r.stdout)
        self.assertIn('PRECHECK_COMPLETE_NOT_INSTALL_AUTHORIZATION',r.stdout)
        self.assertEqual(before,{p.relative_to(self.app):p.read_bytes() for p in self.app.rglob('*') if p.is_file()})

    def test_capacity_budget_handles_future_payload_larger_than_v4(self):
        self.new=b'NEW'*7000;self.paths['PAYLOAD'].write_bytes(self.new)
        r=self.run_engine();self.assertEqual(r.returncode,0,r.stdout)
        expected=(len(self.old)+1023)//1024+2*((len(self.new)+1023)//1024)+102400
        self.assertIn('APP_REQUIRED_KIB='+str(expected),r.stdout)
        self.assertIn('SD_REQUIRED_KIB='+str((len(self.new)+1023)//1024+8192),r.stdout)

    def test_install_then_restore_and_repeated_install_guard(self):
        self.marker();r=self.run_engine();self.assertEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.new)
        self.assertEqual(self.paths['SD_BACKUP'].read_bytes(),self.old);self.assertEqual(self.paths['DEV_BACKUP'].read_bytes(),self.old)
        self.assertEqual(self.paths['SD_ATTR'].read_text().strip(),'640 0 0')
        r=self.run_engine();self.assertNotEqual(r.returncode,0,r.stdout);self.assertIn('requires exact v4',r.stdout)
        (self.v5/'INSTALL_V5_NOW').unlink();self.marker('RESTORE_V4')
        r=self.run_engine();self.assertEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.old)
        self.assertEqual(self.paths['SD_V5_BACKUP'].read_bytes(),self.new)

    def foreign_stage_owner(self):
        (self.root/'meta'/(self.paths['STAGE'].name+'.owner')).write_text('5 5\n')

    def test_unit_without_chown_installs_when_owner_already_matches(self):
        (self.bin/'chown').unlink();self.marker();r=self.run_engine()
        self.assertEqual(r.returncode,0,r.stdout);self.assertIn('CHOWN=missing',r.stdout);self.assertEqual(self.img.read_bytes(),self.new)

    def test_unit_without_chown_refuses_a_differing_owner(self):
        (self.bin/'chown').unlink();self.foreign_stage_owner();self.marker();r=self.run_engine()
        self.assertNotEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.old,r.stdout)

    def test_every_missing_command_is_reported_at_once(self):
        (self.bin/'wc').unlink();(self.bin/'on').unlink();r=self.run_engine()
        self.assertNotEqual(r.returncode,0,r.stdout);self.assertIn('missing dependency: on wc',r.stdout)

    def test_release_and_skin_gates_cannot_write(self):
        for gate in ['approved','skin_confirmed']:
            with self.subTest(gate=gate):
                self.reset();self.marker();setattr(self,gate,0);r=self.run_engine();self.assert_untouched(r);self.assertIn('RELEASE_LOCKED',r.stdout)

    def test_prewrite_faults(self):
        for failure in ['firmware_fail','firmware_wrong','mu_wrong','payload_hash_fail','target_hash_fail','app_low','sd_low','df_ambiguous','sd_copy_fail']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag(failure);self.assert_untouched(self.run_engine())

    def test_marker_and_stale_stage_failures(self):
        for scenario in ['conflict','diagnostic','stage','restore_stage','sd_partial']:
            with self.subTest(scenario=scenario):
                self.reset();self.marker()
                if scenario=='conflict':self.marker('RESTORE_V4')
                elif scenario=='diagnostic':self.marker('DIAGNOSTIC_ONLY')
                else:
                    p={'stage':self.paths['STAGE'],'restore_stage':self.paths['RESTORE_STAGE'],'sd_partial':Path(str(self.paths['SD_BACKUP'])+'.partial')}[scenario]
                    p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'PARTIAL')
                self.assert_untouched(self.run_engine())

    def test_missing_payload_unknown_target_metadata_and_dependency(self):
        for scenario in ['payload','target','metadata','dependency','reader','backup']:
            with self.subTest(scenario=scenario):
                self.reset();self.marker()
                if scenario=='payload':self.paths['PAYLOAD'].unlink()
                elif scenario=='target':self.img.write_bytes(b'UNKNOWN')
                elif scenario=='metadata':(self.skin/'images.res').write_bytes(b'UNKNOWN')
                elif scenario=='dependency':(self.bin/'on').unlink()
                elif scenario=='reader':self.paths['PC'].unlink()
                else:self.paths['DEV_BACKUP'].write_bytes(b'BADBACKUP')
                r=self.run_engine();self.assertNotEqual(r.returncode,0,r.stdout)
                expected=b'UNKNOWN' if scenario=='target' else self.old
                self.assertEqual(self.img.read_bytes(),expected)
                self.assertNotIn('mount -uw '+posix(self.app),(self.root/'operations.log').read_text())

    def test_app_write_failures_preserve_target_and_attempt_ro(self):
        for failure in ['rw_fail','device_backup_fail','stage_copy_fail','stage_corrupt','stage_hash_fail','chmod_fail','chown_fail','sync_before_rename_fail','rename_fail']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag(failure)
                if failure=='chown_fail':self.foreign_stage_owner()
                r=self.run_engine()
                self.assertNotEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.old,r.stdout)
                self.assertIn('mount -ur '+posix(self.app),(self.root/'operations.log').read_text())

    def test_postwrite_failures_roll_back_exact_bytes(self):
        for failure in ['rename_corrupt','final_hash_fail','final_attrs_wrong','rename_then_error','signal_after_rename']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag(failure);r=self.run_engine()
                self.assertNotEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.old,r.stdout)
                self.assertIn('ROLLBACK_VERIFIED=',r.stdout)
                self.assertEqual(self.paths['DEV_BACKUP'].read_bytes(),self.old)

    def test_signal_or_sync_failure_does_not_break_rollback(self):
        for failure in ['signal_during_rollback','sync_after_rollback_fail']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag('rename_corrupt',failure);r=self.run_engine()
                self.assertEqual(self.img.read_bytes(),self.old,r.stdout)
                self.assertNotIn('CRITICAL=ROLLBACK_FAILED',r.stdout)

    def test_failed_write_leaves_no_partial_file_and_next_run_succeeds(self):
        for failure in ['sd_copy_fail','device_backup_fail','stage_copy_fail','stage_corrupt','rename_fail']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag(failure);self.assertNotEqual(self.run_engine().returncode,0)
                self.assertFalse(list(self.app.rglob('*.partial'))+list(self.sd.rglob('*.partial')))
                self.assertFalse(self.paths['STAGE'].exists())
                (self.root/'flags'/failure).unlink()
                r=self.run_engine();self.assertEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.new)

    def real_runner(self, unlocked=False):
        values={k:posix(v) for k,v in self.paths.items()}
        text=(SOURCE/'run.sh.in').read_text(encoding='utf-8')
        core=self.v5/'installer_core.sh';core.write_bytes((SOURCE/'installer_core.sh').read_bytes())
        for prefix,data in [('OLD',self.old),('NEW',self.new),('V3',self.v3),('MIB',self.mib)]:
            for suffix,value in [('SHA',hashlib.sha1(data).hexdigest()),('BYTES',str(len(data))),('SHA256',hashlib.sha256(data).hexdigest())]:
                text=text.replace(f'@{prefix}_{suffix}@',value)
        for token,name in [('IMAGES_RES_SHA','images.res'),('VIEW_SHA','viewhandler.zip'),('AMBIENCE_SHA','ambienceColorMap.res'),('INFO_SHA','info.txt')]:
            text=text.replace(f'@{token}@',self.meta[name])
        text=text.replace('@CORE_SHA@',hashlib.sha1(core.read_bytes()).hexdigest()).replace('@RELEASE_ID@','fixture')
        self.assertNotRegex(text,r'@[A-Z0-9_]+@')
        for name,source in [('payloads/NeoUI_v5_skin3.mcf','PAYLOAD'),('references/skin3_v4_payload_reference.mcf','REF_V4'),
                            ('references/skin3_v3_payload_reference.mcf','REF_V3'),('references/skin3_MIB_pre_NeoUI_backup.mcf','REF_MIB')]:
            target=self.v5/name;target.write_bytes(self.paths[source].read_bytes())
        # Only device locations are redirected; every relative path comes from the template.
        for line,value in [('SD=/net/mmx/fs/sda0','SD='+shlex.quote(values['SD'])),('APP=/net/mmx/mnt/app','APP='+shlex.quote(values['APP'])),
                           ('SHA=/net/rcc/usr/bin/sha1sum','SHA='+shlex.quote(values['SHA']))]:
            self.assertIn(line+'\n',text);text=text.replace(line+'\n',value+'\n')
        text=text.replace('export PATH\n','PATH='+shlex.quote(posix(self.bin))+'\nexport PATH\n'+KSH_ALIASES)
        if unlocked:
            import package_car_run
            text=package_car_run.unlock_runner(text)
        run=self.v5/'run.sh';put(run,text)
        self.env.update({k:values[k] for k in ['SD','APP','IMG','PAYLOAD','STAGE','RESTORE_STAGE','DEV_BACKUP','SD_BACKUP']})
        return lambda:subprocess.run([SHELL,posix(run)],env=self.env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45)

    def test_unlocked_entry_installs_only_with_marker_and_restores(self):
        call=self.real_runner(unlocked=True)
        r=call();self.assertEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.old)
        self.marker();r=call();self.assertEqual(r.returncode,0,r.stdout);self.assertIn('INSTALL_COMPLETED',r.stdout);self.assertEqual(self.img.read_bytes(),self.new)
        (self.v5/'INSTALL_V5_NOW').unlink();self.marker('RESTORE_V4')
        r=call();self.assertEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.old)

    def test_approval_covers_only_the_exact_candidate(self):
        import package_car_run as p
        path=self.root/'approval.json'
        self.assertIsNone(p.approval_for('a'*64,path))
        record=dict(candidate_sha256='a'*64,date='d',approval='a',selected_skin3_evidence='s',precheck_evidence='p')
        path.write_text(json.dumps(record))
        self.assertTrue(p.approval_for('a'*64,path));self.assertIsNone(p.approval_for('b'*64,path))
        path.write_text(json.dumps(dict(record,approval='')))
        with self.assertRaises(ValueError):p.approval_for('a'*64,path)

    def test_real_run_template_stays_locked(self):
        call=self.real_runner()
        r=call();self.assertEqual(r.returncode,0,r.stdout);self.assertIn('PRECHECK_COMPLETE_NOT_INSTALL_AUTHORIZATION',r.stdout)
        self.marker();r=call();self.assert_untouched(r);self.assertIn('RELEASE_LOCKED',r.stdout)

    def test_failed_rollback_is_reported_critical(self):
        for failure in ['rollback_copy_fail','rollback_rename_fail','rollback_corrupt']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag('rename_corrupt',failure);r=self.run_engine()
                self.assertNotEqual(r.returncode,0,r.stdout);self.assertIn('CRITICAL=ROLLBACK_FAILED',r.stdout)
                self.assertEqual(self.paths['SD_BACKUP'].read_bytes(),self.old);self.assertEqual(self.paths['DEV_BACKUP'].read_bytes(),self.old)

    def test_ro_failure_is_distinct_from_no_write(self):
        self.marker();self.flag('ro_fail');r=self.run_engine()
        self.assertNotEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.new)
        self.assertIn('INSTALL_BYTES_VERIFIED_BUT_REMOUNT_FAILED',r.stdout)

    def test_restore_postwrite_failure_rolls_back_v5(self):
        self.marker();r=self.run_engine();self.assertEqual(r.returncode,0,r.stdout)
        (self.v5/'INSTALL_V5_NOW').unlink();self.marker('RESTORE_V4');self.flag('rename_corrupt')
        r=self.run_engine();self.assertNotEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.new,r.stdout)
        self.assertIn('ROLLBACK_VERIFIED=',r.stdout)

    def test_corrupt_existing_sd_backup_and_attrs_refused(self):
        for kind in ['backup','attrs']:
            self.reset();self.marker();self.paths['SD_BACKUP'].parent.mkdir(parents=True)
            self.paths['SD_BACKUP'].write_bytes(b'BAD' if kind=='backup' else self.old)
            if kind=='attrs':self.paths['SD_ATTR'].write_text('777 0 0\n')
            self.assert_untouched(self.run_engine())

    def run_launcher(self, extra=''):
        script=(SOURCE/'command.sh').read_text().replace('SD=/net/mmx/fs/sda0','SD='+shlex.quote(posix(self.sd)))
        script=script.replace('#!/bin/sh\n','#!/bin/sh\nexport PATH='+shlex.quote(posix(self.bin))+'\n',1)
        run=self.v5/'run.sh'
        expected=hashlib.sha1(run.read_bytes()).hexdigest() if run.exists() else '0'*40
        if extra=='mismatch':expected='0'*40
        script=script.replace('@RUN_SHA@',expected).replace('SHA=/net/rcc/usr/bin/sha1sum','SHA='+shlex.quote(posix(self.paths['SHA'])))
        if extra:script=script.replace('PROBE="$V5/.log-probe-$$"','PROBE="$V5/probe_fixture"')
        path=self.root/'launcher.sh';put(path,script)
        env=self.env|{'PATH':posix(self.bin)}
        return subprocess.run([SHELL,posix(path)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=30)

    def test_launcher_logs_stdout_stderr_exit_and_appends_sessions(self):
        put(self.v5/'run.sh','#!/bin/sh\necho STDOUT_SENTINEL\necho STDERR_SENTINEL >&2\nexit 7\n')
        for n in [1,2]:
            r=self.run_launcher();self.assertEqual(r.returncode,7,r.stdout)
            log=(self.v5/f'sessions/session_{n}.log').read_text()
            self.assertIn('STDOUT_SENTINEL',log);self.assertIn('STDERR_SENTINEL',log);self.assertIn('LAUNCHER_CHILD_EXIT=7',log)
        self.assertEqual((self.v5/'NeoUI_v5_result.txt').read_text().count('STDOUT_SENTINEL'),2)
        self.assertEqual(self.img.read_bytes(),self.old)

    def test_launcher_setup_lock_remount_and_missing_run_failures(self):
        for kind in ['lock','sessions','remount','missing']:
            with self.subTest(kind=kind):
                self.reset()
                if kind=='lock':(self.v5/'.run-lock').mkdir()
                elif kind=='sessions':self.flag('sessions_fail')
                elif kind=='remount':(self.v5/'probe_fixture').write_text('EXISTING');self.flag('sd_remount_fail')
                r=self.run_launcher(kind if kind=='remount' else '')
                self.assertNotEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.old)

    def test_launcher_rejects_mixed_package_entry(self):
        put(self.v5/'run.sh','#!/bin/sh\necho SHOULD_NOT_EXECUTE\nexit 0\n')
        r=self.run_launcher('mismatch')
        self.assertNotEqual(r.returncode,0,r.stdout);self.assertNotIn('SHOULD_NOT_EXECUTE',r.stdout)
        log=(self.v5/'sessions/session_1.log').read_text();self.assertIn('entry script checksum mismatch',log)
        self.assertEqual(self.img.read_bytes(),self.old)

    def test_restore_requires_live_backup_and_saved_attributes(self):
        for scenario in ['backup_missing','attrs_missing','attrs_wrong']:
            with self.subTest(scenario=scenario):
                self.reset();self.img.write_bytes(self.new);self.marker('RESTORE_V4')
                self.paths['SD_BACKUP'].parent.mkdir(parents=True,exist_ok=True)
                if scenario!='backup_missing':self.paths['SD_BACKUP'].write_bytes(self.old)
                if scenario=='attrs_wrong':self.paths['SD_ATTR'].write_text('777 0 0\n')
                r=self.run_engine();self.assertNotEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.new)
                self.assertNotIn('mount -uw '+posix(self.app),(self.root/'operations.log').read_text())


def main():
    sources=[SOURCE/'installer_core.sh',SOURCE/'command.sh',SOURCE/'run.sh.in',Path(__file__)]
    before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(CarInstallerTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    sources_stable=all(hashlib.sha256(p.read_bytes()).hexdigest()==h for p,h in before.items())
    report=dict(status='PASS' if result.wasSuccessful() and sources_stable else 'FAIL',test_methods=result.testsRun,
                engine_invocations=CarInstallerTests.runs,failures=len(result.failures),errors=len(result.errors),
                context='Git for Windows POSIX shell; synthetic files; mocked QNX firmware/mount/df/ownership/faults; not QNX hardware validation',
                core_sha256=hashlib.sha256((SOURCE/'installer_core.sh').read_bytes()).hexdigest(),
                launcher_sha256=hashlib.sha256((SOURCE/'command.sh').read_bytes()).hexdigest(),
                runner_template_sha256=hashlib.sha256((SOURCE/'run.sh.in').read_bytes()).hexdigest(),
                test_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                source_files_stable_during_suite=sources_stable,
                release_approved=False,vehicle_writes_performed=False)
    REPORT.parent.mkdir(parents=True,exist_ok=True);REPORT.write_text(json.dumps(report,indent=2)+'\n')
    return 0 if result.wasSuccessful() and sources_stable else 1


if __name__=='__main__':raise SystemExit(main())
