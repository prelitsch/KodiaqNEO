#!/usr/bin/env python3
"""Exercise the exact POSIX engine with synthetic files and faulting QNX utilities.
No production target, SD card, original firmware file or package marker is touched.
"""
import argparse
import concurrent.futures
import hashlib
import io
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
TIMEOUT = 600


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
meta_move() {
    for SUFFIX in mode owner; do [ ! -f "$FIX/meta/${1##*/}.$SUFFIX" ] || /usr/bin/cp "$FIX/meta/${1##*/}.$SUFFIX" "$FIX/meta/${2##*/}.$SUFFIX"; done
}
# K = S (skin) or N (navigation); loads that target's paths.
paths() {
    eval "K_IMG=\$$1_IMG K_PAYLOAD=\$$1_PAYLOAD K_STAGE=\$$1_STAGE K_RSTAGE=\$$1_RSTAGE K_DEV=\$$1_DEV K_SDB=\$$1_SDB K_SDN=\$$1_SDN"
}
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
    [ "$#" = 0 ] && { echo '/dev/test on /mnt/app type qnx6'; exit 0; }
    [ "$1" = -ur ] && [ "$2" = "$APP" ] && flag signal_at_app_ro && [ ! -f "$FIX/app_signalled" ] && { echo yes > "$FIX/app_signalled"; kill -TERM "$PPID"; }
    [ "$1" = -uw ] && [ "$2" = "$APP" ] && flag rw_fail && exit 1
    [ "$1" = -ur ] && [ "$2" = "$APP" ] && flag ro_fail && exit 1
    [ "$1" = -uw ] && [ "$2" = "$SD/" ] && flag sd_remount_fail && exit 1
    exit 0 ;;
df)
    if [ "$2" = "$APP" ]; then
        if flag df_ambiguous; then echo '/dev/a 100 10 90 10% /mnt/app/'; echo '/dev/b 100 10 90 10% /mnt/app/'; exit 0; fi
        FREE=249803; flag app_low && FREE=1
        echo "/dev/test 1404880 1155077 $FREE 83% /mnt/app/"
    else FREE=400000; flag sd_low && FREE=1; echo "/dev/sda0t12 500000 100000 $FREE 20% /fs/sda0/"; fi ;;
sha1sum)
    for K in S N; do
        paths $K
        [ "$1" = "$K_PAYLOAD" ] && flag ${K}_payload_hash_fail && exit 1
        [ "$1" = "$K_IMG" ] && flag ${K}_target_hash_fail && exit 1
        [ "$1" = "$K_STAGE" ] && flag ${K}_stage_hash_fail && exit 1
        if [ "$1" = "$K_IMG" ] && [ -f "$FIX/renamed_$K" ] && flag ${K}_final_hash_fail && [ ! -f "$FIX/final_failed_$K" ]; then
            echo yes > "$FIX/final_failed_$K"; exit 1
        fi
    done
    exec /usr/bin/sha1sum "$@" ;;
ls)
    FILE=$2; BASE=${FILE##*/}; MODE=777; OWNER='0 0'
    [ "$FILE" = "$S_IMG" ] && MODE=640
    [ -f "$FIX/meta/$BASE.mode" ] && MODE=$(cat "$FIX/meta/$BASE.mode")
    [ -f "$FIX/meta/$BASE.owner" ] && OWNER=$(cat "$FIX/meta/$BASE.owner")
    # Symbolic output reflects the applied numeric permissions; include non-777 tests.
    case "$MODE" in 644) PERM=-rw-r--r-- ;; 640) PERM=-rw-r----- ;; 750) PERM=-rwxr-x--- ;; 777) PERM=-rwxrwxrwx ;; *) PERM=-rw------- ;; esac
    for K in S N; do
        paths $K
        if flag ${K}_final_attrs_wrong && [ -f "$FIX/renamed_$K" ] && [ "$FILE" = "$K_IMG" ] && [ ! -f "$FIX/rollback_done_$K" ]; then PERM=-rw-------; fi
    done
    BYTES=$(/usr/bin/wc -c < "$FILE") || exit 1
    echo "$PERM 1 $OWNER $BYTES Nov 12 2026 $FILE" ;;
chmod)
    for K in S N; do paths $K; [ "$2" = "$K_STAGE" ] && flag ${K}_chmod_fail && exit 1; done
    BASE=${2##*/}; echo "$1" > "$FIX/meta/$BASE.mode" ;;
chown)
    for K in S N; do paths $K; [ "$2" = "$K_STAGE" ] && flag ${K}_chown_fail && exit 1; done
    BASE=${2##*/}; echo "$1" | /usr/bin/tr ':' ' ' > "$FIX/meta/$BASE.owner" ;;
cp)
    for K in S N; do
        paths $K
        [ "$2" = "$K_SDB.partial" ] && flag ${K}_sd_copy_fail && exit 1
        [ "$2" = "$K_SDN.partial" ] && flag ${K}_sd_new_copy_fail && exit 1
        [ "$2" = "$K_DEV.partial" ] && flag ${K}_device_backup_fail && { echo half > "$2"; exit 1; }
        [ "$2" = "$K_STAGE" ] && flag ${K}_stage_copy_fail && { echo half > "$2"; exit 1; }
        [ "$2" = "$K_RSTAGE" ] && flag ${K}_rollback_copy_fail && exit 1
    done
    /usr/bin/cp "$@" || exit 1
    for K in S N; do
        paths $K
        [ "$2" = "$K_STAGE" ] && flag ${K}_stage_corrupt && echo CORRUPT >> "$2"
        [ "$2" = "$K_STAGE" ] && flag ${K}_signal_staging && kill -TERM "$PPID"
        [ "$2" = "$K_STAGE" ] && flag ${K}_power_loss_staging && kill -KILL "$PPID"
    done
    exit 0 ;;
mv)
    for K in S N; do
        paths $K
        if [ "$1" = "$K_STAGE" ] && [ "$2" = "$K_IMG" ]; then
            flag ${K}_rename_fail && exit 1
            /usr/bin/mv "$@" || exit 1
            meta_move "$1" "$2"
            echo yes > "$FIX/renamed_$K"
            flag ${K}_rename_corrupt && echo CORRUPT >> "$K_IMG"
            flag ${K}_signal_after_rename && kill -TERM "$PPID"
            flag ${K}_power_loss_after_rename && kill -KILL "$PPID"
            flag ${K}_rename_then_error && exit 1
            exit 0
        fi
        if [ "$1" = "$K_RSTAGE" ]; then
            flag ${K}_rollback_rename_fail && exit 1
            /usr/bin/mv "$@" || exit 1
            echo yes > "$FIX/rollback_done_$K"
            meta_move "$1" "$2"
            flag ${K}_rollback_corrupt && echo CORRUPT >> "$K_IMG"
            flag ${K}_signal_during_rollback && kill -TERM "$PPID"
            exit 0
        fi
    done
    exec /usr/bin/mv "$@" ;;
rm)
    for K in S N; do paths $K; [ "$1" = "$K_STAGE" ] && flag ${K}_leftover_rm_fail && exit 1; done
    exec /usr/bin/rm "$@" ;;
sync)
    for K in S N; do
        paths $K
        if flag ${K}_sync_before_rename_fail && [ -f "$K_STAGE" ] && [ ! -f "$FIX/renamed_$K" ]; then exit 1; fi
        if flag ${K}_sync_after_rollback_fail && [ -f "$FIX/rollback_done_$K" ]; then exit 1; fi
    done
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
        self.v6=self.sd/'mod/neoui/v6'; self.skin=self.app/'eso/hmi/lsd/Resources/skin3'; self.img=self.skin/'images.mcf'
        self.navdir=self.app/'navigation/resources/app/sk/eu'; self.nav=self.navdir/'images.cff'; self.config=self.navdir/'resourceConfig.xml'
        # The start animation is not part of v6; nothing may ever touch it.
        self.splash=self.root/'net/mmx/mnt/persist/var/splash.canim'
        self.old=b'SYNTHETIC_KNOWN_V5'; self.new=b'SYNTHETIC_KNOWN_V6'; self.v4=b'SYNTHETIC_V4'; self.v3=b'SYNTHETIC_V3'; self.mib=b'SYNTHETIC_MIB'
        self.navold=b'SYNTHETIC_NAV_ORIGINAL'; self.navnew=b'SYNTHETIC_NAV_NEOUI'; self.navconf=b'SYNTHETIC_RESOURCE_CONFIG'
        backups=self.v6/'backups'
        self.paths=dict(APP=self.app,SD=self.sd,V6=self.v6,SKIN=self.skin,IMG=self.img,NAV=self.nav,NAV_CONFIG=self.config,PC=self.app/'eso/bin/apps/pc',
                        PAYLOAD=self.v6/'payloads/NeoUI_v6_skin3.mcf',NAV_PAYLOAD=self.v6/'payloads/NeoUI_v6_nav_images.cff',
                        REF_V5=self.v6/'references/v5.mcf',REF_V4=self.v6/'references/v4.mcf',REF_V3=self.v6/'references/v3.mcf',REF_MIB=self.v6/'references/mib.mcf',REF_NAV=self.v6/'references/nav.cff',
                        SD_BACKUP=backups/'skin3_live_v5_before_v6.mcf',SD_ATTR=backups/'skin3_live_v5_before_v6.attrs',SD_NEW_BACKUP=backups/'skin3_live_v6_before_restore.mcf',
                        DEV_BACKUP=Path(str(self.img)+'.neoui-v5-before-v6'),STAGE=Path(str(self.img)+'.neoui-v6-stage'),RESTORE_STAGE=Path(str(self.img)+'.neoui-v5-restore-stage'),
                        NAV_SD_BACKUP=backups/'nav_images_live_original_before_v6.cff',NAV_SD_ATTR=backups/'nav_images_live_original_before_v6.attrs',
                        NAV_SD_NEW_BACKUP=backups/'nav_images_live_neoui_before_restore.cff',
                        NAV_DEV_BACKUP=Path(str(self.nav)+'.neoui-original-before-v6'),NAV_STAGE=Path(str(self.nav)+'.neoui-v6-stage'),
                        NAV_RESTORE_STAGE=Path(str(self.nav)+'.neoui-original-restore-stage'))
        for path,data in [(self.splash,b'SYNTHETIC_ANIMATION'),(self.img,self.old),(self.nav,self.navold),(self.config,self.navconf)]:
            path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
        for name,data in self.package_files():
            p=self.paths[name];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        put(self.paths['PC'],'#!/bin/sh\nexit 0\n')
        self.meta={}
        for name in ['images.res','viewhandler.zip','ambienceColorMap.res','info.txt']:
            data=('SYNTHETIC '+name+'\n').encode();(self.skin/name).write_bytes(data);self.meta[name]=hashlib.sha1(data).hexdigest()
        (self.root/'flags').mkdir();(self.root/'meta').mkdir()
        self.bin=self.root/'bin';self.bin.mkdir()
        for name in ['on','mount','df','sha1sum','ls','chmod','chown','cp','mv','rm','sync','mkdir']:
            put(self.bin/name,MOCK)
        # PATH holds nothing else, so a command the unit is not known to have fails the test.
        for name in ['sh','awk','cat','wc']:
            put(self.bin/name,'#!/bin/sh\nexec /usr/bin/'+name+' "$@"\n')
        self.paths['SHA']=self.bin/'sha1sum'
        self.approved=1;self.skin_confirmed=1;self.nav_approved=1
        self.env=os.environ.copy();self.env['FIX']=posix(self.root)
        for n,p in self.paths.items():self.env[n]=posix(p)
        for k,prefix in [('S',''),('N','NAV_')]:
            for short,name in [('IMG','IMG' if k=='S' else 'NAV'),('PAYLOAD',prefix+'PAYLOAD'),('STAGE',prefix+'STAGE'),('RSTAGE',prefix+'RESTORE_STAGE'),
                               ('DEV',prefix+'DEV_BACKUP'),('SDB',prefix+'SD_BACKUP'),('SDN',prefix+'SD_NEW_BACKUP')]:
                self.env[k+'_'+short]=posix(self.paths[name])

    def package_files(self):
        return [('PAYLOAD',self.new),('NAV_PAYLOAD',self.navnew),('REF_V5',self.old),('REF_NAV',self.navold),
                ('REF_V4',self.v4),('REF_V3',self.v3),('REF_MIB',self.mib)]

    def constants(self):
        values={}
        for prefix,data in [('OLD',self.old),('NEW',self.new),('V4',self.v4),('V3',self.v3),('MIB',self.mib),('NAV_OLD',self.navold),('NAV_NEW',self.navnew)]:
            values[prefix+'_SHA']=hashlib.sha1(data).hexdigest();values[prefix+'_BYTES']=str(len(data));values[prefix+'_SHA256']=hashlib.sha256(data).hexdigest()
        values.update(NAV_CONFIG_SHA=hashlib.sha1(self.navconf).hexdigest(),IMAGES_RES_SHA=self.meta['images.res'],VIEW_SHA=self.meta['viewhandler.zip'],
                      AMBIENCE_SHA=self.meta['ambienceColorMap.res'],INFO_SHA=self.meta['info.txt'])
        return values

    def tearDown(self):
        self.temp.cleanup()

    def flag(self,*names):
        for name in names:(self.root/'flags'/name).touch()

    def unflag(self,*names):
        for name in names:(self.root/'flags'/name).unlink()

    def marker(self,name='INSTALL_V6_NOW'):
        (self.v6/name).touch()

    def unmark(self,name='INSTALL_V6_NOW'):
        (self.v6/name).unlink()

    def run_engine(self):
        values={k:posix(v) for k,v in self.paths.items()}
        values.update(self.constants())
        values.update(RELEASE_APPROVED=str(self.approved),SKIN3_CONFIRMED=str(self.skin_confirmed),NAV_APPROVED=str(self.nav_approved))
        text='#!/bin/sh\nexport PATH='+shlex.quote(posix(self.bin))+'\n'
        text+='\n'.join(k+'='+shlex.quote(v) for k,v in values.items())+'\n'
        text+=KSH_ALIASES+'. '+shlex.quote(posix(SOURCE/'installer_core.sh'))+'\nneoui_main\nexit $?\n'
        harness=self.root/'harness.sh';put(harness,text)
        result=subprocess.run([SHELL,posix(harness)],env=self.env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=TIMEOUT)
        self.__class__.runs+=1
        return result

    def ops(self):
        path=self.root/'operations.log'
        return path.read_text().splitlines() if path.exists() else []

    def remounts(self):
        return [line.split()[1] for line in self.ops() if line.startswith('mount -u') and line.endswith(' '+posix(self.app))]

    def passes(self, result):
        self.assertEqual(result.returncode,0,result.stdout)
        return result

    def fails(self, result):
        self.assertNotEqual(result.returncode,0,result.stdout)
        return result

    def assert_no_write(self, result):
        """Failed before any application write: nothing remounted, nothing created on the unit."""
        self.fails(result)
        self.assertEqual(self.remounts(),[],result.stdout)
        for name in ['DEV_BACKUP','NAV_DEV_BACKUP']:
            self.assertFalse(self.paths[name].exists(),result.stdout)

    def assert_untouched(self,result):
        self.assert_no_write(result)
        self.assertEqual(self.img.read_bytes(),self.old,result.stdout);self.assertEqual(self.nav.read_bytes(),self.navold,result.stdout)

    def assert_state(self, result, skin, nav):
        self.assertEqual(self.img.read_bytes(),self.old if skin=='v5' else self.new,result.stdout)
        self.assertEqual(self.nav.read_bytes(),self.navold if nav=='original' else self.navnew,result.stdout)
        self.assertIn(f'FINAL_STATE SKIN={skin} NAV={nav}',result.stdout)

    def assert_no_leftovers(self):
        self.assertFalse([p for name in ['STAGE','RESTORE_STAGE','NAV_STAGE','NAV_RESTORE_STAGE'] for p in [self.paths[name]] if p.exists()])
        self.assertFalse(list(self.app.rglob('*.partial'))+list(self.sd.rglob('*.partial')))

    def assert_app_read_only(self):
        mounts=self.remounts()
        if mounts:self.assertEqual(mounts[-1],'-ur')

    def install(self):
        self.marker();r=self.passes(self.run_engine())
        self.unmark()
        for p in self.root.glob('renamed_*'):p.unlink()
        return r

    def snapshot(self, base):
        return {p.relative_to(base):p.read_bytes() for p in base.rglob('*') if p.is_file()}

    # ---- precheck ----

    def test_default_precheck_never_changes_application(self):
        before=self.snapshot(self.app)
        r=self.passes(self.run_engine())
        for line in ['MODE=PRECHECK','PACKAGE_FILES_VERIFIED','SKIN_TARGET=','STATE=v5','NAV_TARGET=','STATE=original','ATTR=777 0 0',
                     'CURRENT_STATE SKIN=v5 NAV=original','PRECHECK_OK APPLICATION_WRITES=0','END=PRECHECK_COMPLETE_NOT_INSTALL_AUTHORIZATION']:
            self.assertIn(line,r.stdout)
        self.assertEqual(before,self.snapshot(self.app));self.assertEqual(self.remounts(),[])
        self.assertFalse(list((self.v6/'backups').glob('*')) if (self.v6/'backups').exists() else [])

    def test_capacity_budget_covers_both_files(self):
        self.new=b'NEW'*7000;self.paths['PAYLOAD'].write_bytes(self.new)
        self.navnew=b'NAV'*3000;self.paths['NAV_PAYLOAD'].write_bytes(self.navnew)
        k=lambda data:(len(data)+1023)//1024
        r=self.passes(self.run_engine())
        app=102400+sum(k(o)+k(n)+k(max(o,n,key=len)) for o,n in [(self.old,self.new),(self.navold,self.navnew)])
        sd=8192+sum(k(max(o,n,key=len)) for o,n in [(self.old,self.new),(self.navold,self.navnew)])
        self.assertIn(f'APP_REQUIRED_KIB={app}',r.stdout);self.assertIn(f'SD_REQUIRED_KIB={sd}',r.stdout)
        self.install();self.marker('RESTORE_V5');r=self.passes(self.run_engine())
        app=102400+sum(k(o)+k(max(o,n,key=len)) for o,n in [(self.old,self.new),(self.navold,self.navnew)])
        self.assertIn(f'APP_REQUIRED_KIB={app}',r.stdout)

    def test_precheck_reports_installed_and_mixed_states(self):
        for skin,nav in [('v6','neoui'),('v6','original'),('v5','neoui')]:
            with self.subTest(skin=skin,nav=nav):
                self.reset()
                if skin=='v6':self.img.write_bytes(self.new)
                if nav=='neoui':self.nav.write_bytes(self.navnew)
                r=self.passes(self.run_engine());self.assertIn(f'CURRENT_STATE SKIN={skin} NAV={nav}',r.stdout)
                self.marker();r=self.fails(self.run_engine());self.assertIn('use RESTORE_V5 first',r.stdout);self.assertEqual(self.remounts(),[])

    def test_every_missing_command_is_reported_at_once(self):
        (self.bin/'wc').unlink();(self.bin/'on').unlink();r=self.fails(self.run_engine())
        self.assertIn('missing dependency: on wc',r.stdout)

    def test_global_faults_stop_before_any_write(self):
        for failure in ['firmware_fail','firmware_wrong','mu_wrong','app_low','sd_low','df_ambiguous']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag(failure);self.assert_untouched(self.run_engine())

    def test_per_file_faults_stop_before_any_write(self):
        for failure in ['S_payload_hash_fail','N_payload_hash_fail','S_target_hash_fail','N_target_hash_fail','S_sd_copy_fail','N_sd_copy_fail']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag(failure);self.assert_untouched(self.run_engine());self.assert_no_leftovers()

    def test_missing_or_bad_package_files(self):
        for name,_ in self.package_files():
            for kind in ['missing','bad']:
                with self.subTest(name=name,kind=kind):
                    self.reset();self.marker()
                    if kind=='missing':self.paths[name].unlink()
                    else:self.paths[name].write_bytes(b'BAD')
                    self.assert_untouched(self.run_engine())

    def test_unrecognised_targets_and_metadata(self):
        for scenario in ['skin_unknown','skin_missing','nav_unknown','nav_missing','config_changed','config_missing','metadata','reader']:
            for armed in [False,True]:
                with self.subTest(scenario=scenario,armed=armed):
                    self.reset()
                    if armed:self.marker()
                    if scenario=='skin_unknown':self.img.write_bytes(b'UNKNOWN')
                    elif scenario=='skin_missing':self.img.unlink()
                    elif scenario=='nav_unknown':self.nav.write_bytes(b'UNKNOWN')
                    elif scenario=='nav_missing':self.nav.unlink()
                    elif scenario=='config_changed':self.config.write_bytes(b'OTHER')
                    elif scenario=='config_missing':self.config.unlink()
                    elif scenario=='metadata':(self.skin/'images.res').write_bytes(b'UNKNOWN')
                    else:self.paths['PC'].unlink()
                    r=self.run_engine();self.assert_no_write(r);self.assertNotIn('PRECHECK_OK',r.stdout)

    def test_markers_leftovers_and_invalid_backups_stop_install(self):
        files=['STAGE','RESTORE_STAGE','SD_BACKUP.partial','SD_NEW_BACKUP.partial','DEV_BACKUP','SD_BACKUP','SD_NEW_BACKUP']
        for scenario in ['conflict','diagnostic']+files+['NAV_'+f for f in files]:
            with self.subTest(scenario=scenario):
                self.reset();self.marker()
                if scenario=='conflict':self.marker('RESTORE_V5')
                elif scenario=='diagnostic':self.marker('DIAGNOSTIC_ONLY')
                else:
                    name,_,suffix=scenario.partition('.')
                    p=Path(str(self.paths[name])+('.'+suffix if suffix else ''));p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'PARTIAL')
                r=self.run_engine();self.fails(r);self.assertEqual(self.remounts(),[],r.stdout)
                self.assertEqual(self.img.read_bytes(),self.old);self.assertEqual(self.nav.read_bytes(),self.navold)

    def test_differing_sd_attribute_record_is_refused(self):
        for name in ['SD_ATTR','NAV_SD_ATTR']:
            with self.subTest(name=name):
                self.reset();self.marker();self.paths[name].parent.mkdir(parents=True,exist_ok=True);self.paths[name].write_text('755 1 1\n')
                self.assert_untouched(self.run_engine())

    # ---- gates and entry points ----

    def test_each_release_gate_alone_blocks_install_and_restore(self):
        for gate in ['approved','skin_confirmed','nav_approved']:
            with self.subTest(gate=gate,mode='install'):
                self.reset();self.marker();setattr(self,gate,0);r=self.run_engine();self.assert_untouched(r);self.assertIn('RELEASE_LOCKED',r.stdout)
            with self.subTest(gate=gate,mode='restore'):
                self.reset();self.install();setattr(self,gate,0);self.marker('RESTORE_V5');r=self.fails(self.run_engine())
                self.assertIn('RELEASE_LOCKED',r.stdout);self.assertEqual(self.img.read_bytes(),self.new);self.assertEqual(self.nav.read_bytes(),self.navnew)
                self.assertEqual(self.remounts(),['-uw','-ur'])

    def real_runner(self, unlocked=False):
        text=(SOURCE/'run.sh.in').read_text(encoding='utf-8')
        core=self.v6/'installer_core.sh';core.write_bytes((SOURCE/'installer_core.sh').read_bytes())
        for key,value in self.constants().items():text=text.replace(f'@{key}@',value)
        text=text.replace('@CORE_SHA@',hashlib.sha1(core.read_bytes()).hexdigest()).replace('@RELEASE_ID@','fixture')
        self.assertNotRegex(text,r'@[A-Z0-9_]+@')
        names={'PAYLOAD':'payloads/NeoUI_v6_skin3.mcf','NAV_PAYLOAD':'payloads/NeoUI_v6_nav_images.cff',
               'REF_V5':'references/skin3_v5_payload_reference.mcf','REF_V4':'references/skin3_v4_payload_reference.mcf',
               'REF_V3':'references/skin3_v3_payload_reference.mcf','REF_MIB':'references/skin3_MIB_pre_NeoUI_backup.mcf',
               'REF_NAV':'references/nav_images_original_reference.cff'}
        for name,data in self.package_files():(self.v6/names[name]).write_bytes(data)
        # Only device locations are redirected; every relative path comes from the template.
        for line,value in [('SD=/net/mmx/fs/sda0','SD='+shlex.quote(posix(self.sd))),('APP=/net/mmx/mnt/app','APP='+shlex.quote(posix(self.app))),
                           ('SHA=/net/rcc/usr/bin/sha1sum','SHA='+shlex.quote(posix(self.paths['SHA'])))]:
            self.assertIn(line+'\n',text);text=text.replace(line+'\n',value+'\n')
        text=text.replace('export PATH\n','PATH='+shlex.quote(posix(self.bin))+'\nexport PATH\n'+KSH_ALIASES)
        if unlocked:
            import package_car_run
            text=package_car_run.unlock_runner(text)
        run=self.v6/'run.sh';put(run,text)
        def call():
            self.__class__.runs+=1
            return subprocess.run([SHELL,posix(run)],env=self.env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=TIMEOUT)
        return call

    def test_unlocked_entry_installs_only_with_marker_and_restores(self):
        call=self.real_runner(unlocked=True)
        r=self.passes(call());self.assertEqual(self.img.read_bytes(),self.old);self.assertEqual(self.nav.read_bytes(),self.navold)
        self.marker();r=self.passes(call());self.assertIn('INSTALL_COMPLETED',r.stdout);self.assert_state(r,'v6','neoui')
        self.unmark();self.marker('RESTORE_V5')
        r=self.passes(call());self.assertIn('RESTORE_COMPLETED',r.stdout);self.assert_state(r,'v5','original')

    def test_real_run_template_stays_locked(self):
        call=self.real_runner()
        r=self.passes(call());self.assertIn('PRECHECK_COMPLETE_NOT_INSTALL_AUTHORIZATION',r.stdout);self.assertIn('NAV_APPROVED=0',r.stdout)
        self.marker();r=call();self.assert_untouched(r);self.assertIn('RELEASE_LOCKED',r.stdout)

    def test_approval_covers_only_the_exact_skin_and_navigation_file(self):
        import package_car_run as p
        path=self.root/'approval.json'
        self.assertIsNone(p.approval_for('a'*64,'n'*64,path))
        skin=dict(candidate_sha256='a'*64,date='d',approval='a',selected_skin3_evidence='s',precheck_evidence='p')
        # A skin-only approval, as recorded for v5, cannot unlock a package that writes the navigation file.
        path.write_text(json.dumps(skin));self.assertIsNone(p.approval_for('a'*64,'n'*64,path))
        full=dict(skin,nav_sha256='n'*64,nav_approval='yes',nav_precheck_evidence='e')
        path.write_text(json.dumps(full))
        self.assertTrue(p.approval_for('a'*64,'n'*64,path))
        self.assertIsNone(p.approval_for('b'*64,'n'*64,path));self.assertIsNone(p.approval_for('a'*64,'m'*64,path))
        for field in ['approval','precheck_evidence','nav_approval','nav_precheck_evidence']:
            path.write_text(json.dumps(dict(full,**{field:''})))
            with self.assertRaises(ValueError):p.approval_for('a'*64,'n'*64,path)

    def test_v6_never_names_the_start_animation(self):
        for name in ['installer_core.sh','run.sh.in','command.sh']:
            text=(SOURCE/name).read_text(encoding='utf-8').lower()
            for word in ['splash','persist/','canim']:
                self.assertNotIn(word,text,name)

    # ---- install ----

    def test_install_then_restore_and_repeated_install_guard(self):
        self.marker();r=self.passes(self.run_engine());self.assert_state(r,'v6','neoui');self.assert_no_leftovers()
        for name,data in [('SD_BACKUP',self.old),('DEV_BACKUP',self.old),('NAV_SD_BACKUP',self.navold),('NAV_DEV_BACKUP',self.navold)]:
            self.assertEqual(self.paths[name].read_bytes(),data)
        self.assertEqual(self.paths['SD_ATTR'].read_text().strip(),'640 0 0');self.assertEqual(self.paths['NAV_SD_ATTR'].read_text().strip(),'777 0 0')
        self.assertEqual(self.remounts(),['-uw','-ur'])
        # Both files are staged and verified before the first rename, and both backups precede it.
        ops=self.ops();first=ops.index(f'mv {posix(self.paths["STAGE"])} {posix(self.img)}')
        for name in ['STAGE','NAV_STAGE','DEV_BACKUP','NAV_SD_BACKUP']:
            self.assertTrue([i for i,line in enumerate(ops[:first]) if posix(self.paths[name]) in line],name)
        r=self.fails(self.run_engine());self.assertIn('requires the exact v5',r.stdout)
        self.unmark();self.marker('RESTORE_V5')
        r=self.passes(self.run_engine());self.assert_state(r,'v5','original');self.assert_no_leftovers()
        self.assertEqual(self.paths['SD_NEW_BACKUP'].read_bytes(),self.new);self.assertEqual(self.paths['NAV_SD_NEW_BACKUP'].read_bytes(),self.navnew)
        self.assertEqual(self.splash.read_bytes(),b'SYNTHETIC_ANIMATION')
        self.assertFalse([x for x in self.ops() if 'persist' in x or 'splash' in x])
        self.unmark('RESTORE_V5');self.marker();r=self.passes(self.run_engine());self.assert_state(r,'v6','neoui')

    def foreign_stage_owner(self, name='STAGE'):
        (self.root/'meta'/(self.paths[name].name+'.owner')).write_text('5 5\n')

    def test_unit_without_chown_installs_when_owner_already_matches(self):
        (self.bin/'chown').unlink();self.marker();r=self.passes(self.run_engine())
        self.assertIn('CHOWN=missing',r.stdout);self.assert_state(r,'v6','neoui')

    def test_unit_without_chown_refuses_a_differing_owner(self):
        for name in ['STAGE','NAV_STAGE']:
            with self.subTest(name=name):
                self.reset();(self.bin/'chown').unlink();self.foreign_stage_owner(name);self.marker();r=self.fails(self.run_engine())
                self.assert_state(r,'v5','original');self.assert_app_read_only()

    def test_failures_before_the_first_rename_change_neither_file(self):
        for target in 'SN':
            for failure in ['device_backup_fail','stage_copy_fail','stage_corrupt','stage_hash_fail','chmod_fail','chown_fail',
                            'sync_before_rename_fail','signal_staging']:
                with self.subTest(target=target,failure=failure):
                    self.reset();self.marker();self.flag(f'{target}_{failure}')
                    if failure=='chown_fail':self.foreign_stage_owner('STAGE' if target=='S' else 'NAV_STAGE')
                    r=self.fails(self.run_engine());self.assert_state(r,'v5','original');self.assert_no_leftovers()
                    self.assert_app_read_only();self.assertNotIn('renamed',' '.join(p.name for p in self.root.iterdir()))
        with self.subTest('remount refused'):
            self.reset();self.marker();self.flag('rw_fail');r=self.fails(self.run_engine());self.assert_state(r,'v5','original')

    def test_rename_failure_of_either_file_leaves_both_on_the_predecessor(self):
        for target in 'SN':
            for failure in ['rename_fail','rename_corrupt','final_hash_fail','final_attrs_wrong','rename_then_error','signal_after_rename']:
                with self.subTest(target=target,failure=failure):
                    self.reset();self.marker();self.flag(f'{target}_{failure}');r=self.fails(self.run_engine())
                    self.assert_state(r,'v5','original');self.assert_no_leftovers();self.assert_app_read_only()
                    if failure!='rename_fail':
                        self.assertIn(('SKIN' if target=='S' else 'NAV')+'_ROLLBACK_VERIFIED=',r.stdout)
                    if target=='N':
                        self.assertIn('SKIN_RESULT=rolling_back_because_the_other_file_failed',r.stdout)
                        self.assertIn('SKIN_ROLLBACK_VERIFIED=',r.stdout)
                    else:self.assertIn('NAV_RESULT=target_not_replaced',r.stdout)

    def test_signal_or_sync_failure_does_not_break_rollback(self):
        # The navigation file is rolled back first, the skin second.
        for target,failure in [('S','signal_during_rollback'),('S','sync_after_rollback_fail'),('N','signal_during_rollback')]:
            with self.subTest(target=target,failure=failure):
                self.reset();self.marker();self.flag('N_rename_corrupt',f'{target}_{failure}');r=self.fails(self.run_engine())
                self.assert_state(r,'v5','original');self.assertNotIn('ROLLBACK_FAILED',r.stdout)

    def test_sync_that_keeps_failing_stops_the_second_rollback_and_restore_recovers(self):
        # Nothing is renamed over a working file unless sync succeeded; the verified new skin stays, and this is said.
        self.marker();self.flag('N_rename_corrupt','N_sync_after_rollback_fail');r=self.fails(self.run_engine())
        self.assertIn('NAV_ROLLBACK_VERIFIED=',r.stdout);self.assertIn('CRITICAL=SKIN_ROLLBACK_FAILED',r.stdout)
        self.assert_state(r,'v6','original');self.assertIn('MIXED_STATE=',r.stdout)
        self.unflag('N_rename_corrupt','N_sync_after_rollback_fail');self.unmark()
        r=self.passes(self.restore());self.assert_state(r,'v5','original');self.assert_no_leftovers()

    def test_failed_write_leaves_no_partial_file_and_next_run_succeeds(self):
        for failure in ['N_sd_copy_fail','N_device_backup_fail','N_stage_copy_fail','S_rename_fail','N_rename_fail']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag(failure);self.fails(self.run_engine());self.assert_no_leftovers()
                self.unflag(failure);r=self.passes(self.run_engine());self.assert_state(r,'v6','neoui')

    def test_failed_rollback_is_reported_critical_and_the_other_file_still_returns(self):
        for failure in ['rollback_copy_fail','rollback_rename_fail','rollback_corrupt']:
            for target in 'SN':
                with self.subTest(target=target,failure=failure):
                    self.reset();self.marker();self.flag('N_rename_corrupt',f'{target}_{failure}');r=self.fails(self.run_engine())
                    label,other=('SKIN','NAV') if target=='S' else ('NAV','SKIN')
                    self.assertIn(f'CRITICAL={label}_ROLLBACK_FAILED',r.stdout);self.assertIn(f'{other}_ROLLBACK_VERIFIED=',r.stdout)
                    if target=='N':self.assertEqual(self.img.read_bytes(),self.old)
                    else:self.assertEqual(self.nav.read_bytes(),self.navold)
                    for name,data in [('SD_BACKUP',self.old),('DEV_BACKUP',self.old),('NAV_SD_BACKUP',self.navold),('NAV_DEV_BACKUP',self.navold)]:
                        self.assertEqual(self.paths[name].read_bytes(),data)

    def test_read_only_remount_failure_is_distinct_from_no_write(self):
        self.marker();self.flag('ro_fail');r=self.fails(self.run_engine())
        self.assert_state(r,'v6','neoui');self.assertIn('INSTALL_BYTES_VERIFIED_BUT_REMOUNT_FAILED',r.stdout)
        self.assertIn('CRITICAL=APP_REMOUNT_RO_FAILED',r.stdout);self.assertNotIn('ROLLBACK',r.stdout)

    def test_signal_after_both_files_are_committed_keeps_both(self):
        self.marker();self.flag('signal_at_app_ro');r=self.fails(self.run_engine())
        self.assert_state(r,'v6','neoui');self.assertNotIn('ROLLBACK',r.stdout);self.assert_app_read_only()

    # ---- restore ----

    def restore(self):
        self.marker('RESTORE_V5');return self.run_engine()

    def test_restore_from_a_mixed_state(self):
        for reverted,plan in [('img','PLAN SKIN_CHANGE=0 NAV_CHANGE=1'),('nav','PLAN SKIN_CHANGE=1 NAV_CHANGE=0')]:
            with self.subTest(reverted=reverted):
                self.reset();self.install()
                if reverted=='img':self.img.write_bytes(self.old)
                else:self.nav.write_bytes(self.navold)
                r=self.passes(self.restore());self.assertIn(plan,r.stdout);self.assert_state(r,'v5','original')

    def test_restore_with_nothing_changed(self):
        r=self.restore();self.assert_untouched(r);self.assertIn('nothing to restore',r.stdout)

    def test_restore_skips_only_the_file_it_cannot_trust(self):
        skips={'nav_unknown':'NAV','nav_missing':'NAV','nav_sd_missing':'NAV','nav_sd_bad':'NAV','nav_attrs_missing':'NAV','nav_hash_fail':'NAV',
               'skin_unknown':'SKIN','skin_missing':'SKIN','skin_sd_missing':'SKIN','skin_attrs_wrong':'SKIN','metadata':'SKIN'}
        for scenario,label in skips.items():
            with self.subTest(scenario=scenario):
                self.reset();self.install()
                if scenario=='nav_unknown':self.nav.write_bytes(b'SOMEONE_ELSES')
                elif scenario=='nav_missing':self.nav.unlink()
                elif scenario=='nav_sd_missing':self.paths['NAV_SD_BACKUP'].unlink()
                elif scenario=='nav_sd_bad':self.paths['NAV_SD_BACKUP'].write_bytes(b'BAD')
                elif scenario=='nav_attrs_missing':self.paths['NAV_SD_ATTR'].unlink()
                elif scenario=='nav_hash_fail':self.flag('N_target_hash_fail')
                elif scenario=='skin_unknown':self.img.write_bytes(b'SOMEONE_ELSES')
                elif scenario=='skin_missing':self.img.unlink()
                elif scenario=='skin_sd_missing':self.paths['SD_BACKUP'].unlink()
                elif scenario=='skin_attrs_wrong':self.paths['SD_ATTR'].write_text('777 0 0\n')
                else:(self.skin/'images.res').write_bytes(b'CHANGED')
                skipped=self.nav if label=='NAV' else self.img
                before=skipped.read_bytes() if skipped.exists() else None
                r=self.restore();self.assertEqual(r.returncode,2,r.stdout)
                self.assertIn(f'RESTORE_SKIPPED={label}',r.stdout);self.assertIn('END=RESTORE_PARTIAL',r.stdout);self.assertNotIn('RESTORE_COMPLETED',r.stdout)
                self.assertEqual(skipped.read_bytes() if skipped.exists() else None,before,r.stdout)
                if label=='NAV':self.assertEqual(self.img.read_bytes(),self.old,r.stdout)
                else:self.assertEqual(self.nav.read_bytes(),self.navold,r.stdout)
                self.assert_app_read_only()

    def test_restore_with_neither_file_trustworthy_writes_nothing(self):
        self.install();self.img.write_bytes(b'X');self.nav.write_bytes(b'Y');mounts=self.remounts()
        r=self.fails(self.restore());self.assertIn('nothing to restore; not restorable: SKIN NAV',r.stdout)
        self.assertEqual(self.remounts(),mounts);self.assertEqual((self.img.read_bytes(),self.nav.read_bytes()),(b'X',b'Y'))

    def test_restore_warns_about_config_and_unused_unit_backups_but_proceeds(self):
        self.install();self.config.write_bytes(b'OTHER');self.paths['DEV_BACKUP'].write_bytes(b'BAD');self.paths['NAV_DEV_BACKUP'].write_bytes(b'BAD')
        r=self.passes(self.restore());self.assertIn('WARNING=navigation resourceConfig.xml differs',r.stdout);self.assert_state(r,'v5','original')

    def test_restore_failures_keep_what_is_already_restored_and_can_be_repeated(self):
        cases=[('S','stage_copy_fail','v6','neoui'),('N','stage_copy_fail','v6','neoui'),('S','rename_fail','v6','neoui'),
               ('S','rename_corrupt','v6','neoui'),('N','rename_fail','v5','neoui'),('N','rename_corrupt','v5','neoui'),
               ('N','final_hash_fail','v5','neoui'),('N','signal_after_rename','v5','neoui'),('S','signal_after_rename','v6','neoui'),
               ('N','sd_new_copy_fail','v6','neoui')]
        for target,failure,skin,nav in cases:
            with self.subTest(target=target,failure=failure):
                self.reset();self.install();self.flag(f'{target}_{failure}')
                r=self.fails(self.restore());self.assertEqual(self.img.read_bytes(),self.old if skin=='v5' else self.new,r.stdout)
                self.assertEqual(self.nav.read_bytes(),self.navold if nav=='original' else self.navnew,r.stdout)
                self.assert_no_leftovers();self.assert_app_read_only()
                self.unflag(f'{target}_{failure}')
                r=self.passes(self.run_engine());self.assert_state(r,'v5','original')

    def test_restore_requires_live_backups_when_nothing_else_can_be_done(self):
        for name in ['SD_BACKUP','SD_ATTR','NAV_SD_BACKUP','NAV_SD_ATTR']:
            with self.subTest(name=name):
                self.reset();self.install()
                # Put the other file back by hand, so the one without its backup is all that is left to do.
                if name.startswith('NAV'):self.img.write_bytes(self.old)
                else:self.nav.write_bytes(self.navold)
                self.paths[name].unlink();mounts=self.remounts()
                r=self.fails(self.restore());self.assertIn('nothing to restore',r.stdout);self.assertEqual(self.remounts(),mounts)

    # ---- interrupted runs ----

    def test_power_loss_is_recovered_by_restore(self):
        cases=[('S_power_loss_staging','v5','original'),('N_power_loss_staging','v5','original'),
               ('S_power_loss_after_rename','v6','original'),('N_power_loss_after_rename','v6','neoui')]
        for failure,skin,nav in cases:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag(failure);r=self.fails(self.run_engine())
                self.assertNotIn('END=',r.stdout)
                self.assertEqual(self.img.read_bytes(),self.old if skin=='v5' else self.new,r.stdout)
                self.assertEqual(self.nav.read_bytes(),self.navold if nav=='original' else self.navnew,r.stdout)
                self.unflag(failure)
                if (skin,nav)!=('v6','neoui'):self.fails(self.run_engine())
                self.unmark();r=self.passes(self.restore());self.assert_no_leftovers();self.assertIn('FINAL_STATE SKIN=v5 NAV=original',r.stdout)
                self.unmark('RESTORE_V5');self.marker();r=self.passes(self.run_engine());self.assert_state(r,'v6','neoui')

    def test_leftovers_are_cleared_only_by_restore_beside_a_known_file(self):
        for name in ['STAGE','RESTORE_STAGE','NAV_STAGE','NAV_RESTORE_STAGE']:
            with self.subTest(name=name):
                self.reset();self.paths[name].write_bytes(b'PARTIAL')
                self.fails(self.run_engine());self.assertTrue(self.paths[name].exists())
                r=self.passes(self.restore());self.assertIn('LEFTOVER_REMOVED=',r.stdout);self.assert_state(r,'v5','original');self.assert_no_leftovers()
                self.assert_app_read_only()
        with self.subTest('beside an unrecognised file'):
            self.reset();self.install();self.nav.write_bytes(b'SOMEONE_ELSES');self.paths['NAV_STAGE'].write_bytes(b'PARTIAL')
            r=self.restore();self.assertEqual(r.returncode,2,r.stdout);self.assertTrue(self.paths['NAV_STAGE'].exists())
        with self.subTest('removal fails'):
            self.reset();self.paths['STAGE'].write_bytes(b'PARTIAL');self.flag('S_leftover_rm_fail')
            r=self.fails(self.restore());self.assertIn('cannot remove leftover',r.stdout);self.assert_app_read_only()
            self.assertEqual(self.img.read_bytes(),self.old)

    # ---- launcher ----

    def run_launcher(self, extra=''):
        script=(SOURCE/'command.sh').read_text().replace('SD=/net/mmx/fs/sda0','SD='+shlex.quote(posix(self.sd)))
        script=script.replace('#!/bin/sh\n','#!/bin/sh\nexport PATH='+shlex.quote(posix(self.bin))+'\n',1)
        run=self.v6/'run.sh'
        expected=hashlib.sha1(run.read_bytes()).hexdigest() if run.exists() else '0'*40
        if extra=='mismatch':expected='0'*40
        script=script.replace('@RUN_SHA@',expected).replace('SHA=/net/rcc/usr/bin/sha1sum','SHA='+shlex.quote(posix(self.paths['SHA'])))
        if extra:script=script.replace('PROBE="$V6/.log-probe-$$"','PROBE="$V6/probe_fixture"')
        path=self.root/'launcher.sh';put(path,script)
        env=self.env|{'PATH':posix(self.bin)}
        self.__class__.runs+=1
        return subprocess.run([SHELL,posix(path)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=TIMEOUT)

    def test_launcher_logs_stdout_stderr_exit_and_appends_sessions(self):
        put(self.v6/'run.sh','#!/bin/sh\necho STDOUT_SENTINEL\necho STDERR_SENTINEL >&2\nexit 7\n')
        for n in [1,2]:
            r=self.run_launcher();self.assertEqual(r.returncode,7,r.stdout)
            log=(self.v6/f'sessions/session_{n}.log').read_text()
            self.assertIn('STDOUT_SENTINEL',log);self.assertIn('STDERR_SENTINEL',log);self.assertIn('LAUNCHER_CHILD_EXIT=7',log)
        self.assertEqual((self.v6/'NeoUI_v6_result.txt').read_text().count('STDOUT_SENTINEL'),2)
        self.assertEqual(self.img.read_bytes(),self.old)

    def test_launcher_setup_lock_remount_and_missing_run_failures(self):
        for kind in ['lock','sessions','remount','missing']:
            with self.subTest(kind=kind):
                self.reset()
                if kind=='lock':(self.v6/'.run-lock').mkdir()
                elif kind=='sessions':self.flag('sessions_fail')
                elif kind=='remount':(self.v6/'probe_fixture').write_text('EXISTING');self.flag('sd_remount_fail')
                r=self.run_launcher(kind if kind=='remount' else '')
                self.assertNotEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.old)

    def test_launcher_rejects_mixed_package_entry(self):
        put(self.v6/'run.sh','#!/bin/sh\necho SHOULD_NOT_EXECUTE\nexit 0\n')
        r=self.run_launcher('mismatch')
        self.assertNotEqual(r.returncode,0,r.stdout);self.assertNotIn('SHOULD_NOT_EXECUTE',r.stdout)
        log=(self.v6/'sessions/session_1.log').read_text();self.assertIn('entry script checksum mismatch',log)
        self.assertEqual(self.img.read_bytes(),self.old)


def run_one(name):
    """One test method in its own process; every test already uses its own fixture folder."""
    stream=io.StringIO()
    CarInstallerTests.runs=0
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(CarInstallerTests(name))
    return dict(name=name,output=stream.getvalue(),tests=result.testsRun,runs=CarInstallerTests.runs,
                failures=len(result.failures),errors=len(result.errors))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--jobs',type=int,default=min(8,os.cpu_count() or 1))
    parser.add_argument('-k',help='run only tests whose name contains this; writes no report')
    args=parser.parse_args()
    sources=[SOURCE/'installer_core.sh',SOURCE/'command.sh',SOURCE/'run.sh.in',Path(__file__)]
    before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    names=unittest.defaultTestLoader.getTestCaseNames(CarInstallerTests)
    if args.k:names=[n for n in names if args.k in n]
    results=[]
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for future in concurrent.futures.as_completed([pool.submit(run_one,n) for n in names]):
            r=future.result();results.append(r)
            state='ok' if not r['failures'] and not r['errors'] else 'FAIL'
            print(f"[{len(results)}/{len(names)}] {state} {r['name']} ({r['runs']} engine runs)",flush=True)
            if state!='ok':print(r['output'],flush=True)
    total={k:sum(r[k] for r in results) for k in ['tests','runs','failures','errors']}
    sources_stable=all(hashlib.sha256(p.read_bytes()).hexdigest()==h for p,h in before.items())
    passed=not total['failures'] and not total['errors'] and total['tests']==len(names)
    print('TOTAL',json.dumps(total),'sources_stable',sources_stable,flush=True)
    if args.k:return 0 if passed else 1
    report=dict(status='PASS' if passed and sources_stable else 'FAIL',test_methods=total['tests'],
                engine_invocations=total['runs'],failures=total['failures'],errors=total['errors'],
                context='Git for Windows POSIX shell; synthetic files; mocked QNX firmware/mount/df/ownership/faults; not QNX hardware validation',
                core_sha256=hashlib.sha256((SOURCE/'installer_core.sh').read_bytes()).hexdigest(),
                launcher_sha256=hashlib.sha256((SOURCE/'command.sh').read_bytes()).hexdigest(),
                runner_template_sha256=hashlib.sha256((SOURCE/'run.sh.in').read_bytes()).hexdigest(),
                test_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                source_files_stable_during_suite=sources_stable,
                release_approved=False,vehicle_writes_performed=False)
    REPORT.parent.mkdir(parents=True,exist_ok=True);REPORT.write_text(json.dumps(report,indent=2)+'\n')
    return 0 if passed and sources_stable else 1


if __name__=='__main__':raise SystemExit(main())
