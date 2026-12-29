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
# K = S (skin) or P (start animation); loads that target's paths.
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
    if [ "$#" = 0 ]; then
        echo '/dev/test on /mnt/app type qnx6'
        flag persist_mount_missing || echo '/dev/persist on /mnt/persist type qnx6'
        exit 0
    fi
    [ "$1" = -uw ] && [ "$2" = "$PERSIST" ] && { flag persist_rw_fail && exit 1; echo yes > "$FIX/persist_is_rw"; }
    [ "$1" = -ur ] && [ "$2" = "$PERSIST" ] && flag persist_ro_fail && exit 1
    [ "$1" = -ur ] && [ "$2" = "$APP" ] && flag signal_at_app_ro && [ ! -f "$FIX/app_signalled" ] && { echo yes > "$FIX/app_signalled"; kill -TERM "$PPID"; }
    [ "$1" = -uw ] && [ "$2" = "$APP" ] && flag rw_fail && exit 1
    [ "$1" = -ur ] && [ "$2" = "$APP" ] && flag ro_fail && exit 1
    [ "$1" = -uw ] && [ "$2" = "$SD/" ] && flag sd_remount_fail && exit 1
    exit 0 ;;
df)
    if [ "$2" = "$PERSIST" ]; then
        if flag persist_df_ambiguous; then echo '/dev/a 100 10 90 10% /mnt/persist/'; echo '/dev/b 100 10 90 10% /mnt/persist/'; exit 0; fi
        FREE=60000; flag persist_low && FREE=1; echo "/dev/persist 65536 1000 $FREE 9% /mnt/persist/"
    elif [ "$2" = "$APP" ]; then
        if flag df_ambiguous; then echo '/dev/a 100 10 90 10% /mnt/app/'; echo '/dev/b 100 10 90 10% /mnt/app/'; exit 0; fi
        FREE=249803; flag app_low && FREE=1
        echo "/dev/test 1404880 1155077 $FREE 83% /mnt/app/"
    else FREE=400000; flag sd_low && FREE=1; echo "/dev/sda0t12 500000 100000 $FREE 20% /fs/sda0/"; fi ;;
sha1sum)
    for K in S P; do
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
    [ -d "$FILE" ] && { echo "drwxr-xr-x 2 0 0 1024 Nov 12 2026 $FILE"; exit 0; }
    [ "$FILE" = "$S_IMG" ] && MODE=640
    [ "$FILE" = "$P_IMG" ] && MODE=644
    [ -f "$FIX/meta/$BASE.mode" ] && MODE=$(cat "$FIX/meta/$BASE.mode")
    [ -f "$FIX/meta/$BASE.owner" ] && OWNER=$(cat "$FIX/meta/$BASE.owner")
    # Symbolic output reflects the applied numeric permissions; include non-777 tests.
    case "$MODE" in 644) PERM=-rw-r--r-- ;; 640) PERM=-rw-r----- ;; 750) PERM=-rwxr-x--- ;; 777) PERM=-rwxrwxrwx ;; *) PERM=-rw------- ;; esac
    for K in S P; do
        paths $K
        if flag ${K}_final_attrs_wrong && [ -f "$FIX/renamed_$K" ] && [ "$FILE" = "$K_IMG" ] && [ ! -f "$FIX/rollback_done_$K" ]; then PERM=-rw-------; fi
    done
    BYTES=$(/usr/bin/wc -c < "$FILE") || exit 1
    echo "$PERM 1 $OWNER $BYTES Nov 12 2026 $FILE" ;;
chmod)
    for K in S P; do paths $K; [ "$2" = "$K_STAGE" ] && flag ${K}_chmod_fail && exit 1; done
    BASE=${2##*/}; echo "$1" > "$FIX/meta/$BASE.mode" ;;
chown)
    for K in S P; do paths $K; [ "$2" = "$K_STAGE" ] && flag ${K}_chown_fail && exit 1; done
    BASE=${2##*/}; echo "$1" | /usr/bin/tr ':' ' ' > "$FIX/meta/$BASE.owner" ;;
cp)
    if [ "$2" = "$P_STAGE" ]; then
        flag persist_cp_fail && { echo 'cp: No space left on device' >&2; exit 1; }
        if flag persist_read_only && [ ! -f "$FIX/persist_is_rw" ]; then echo 'cp: Read-only file system' >&2; exit 1; fi
    fi
    for K in S P; do
        paths $K
        [ "$2" = "$K_SDB.partial" ] && flag ${K}_sd_copy_fail && exit 1
        [ "$2" = "$K_SDN.partial" ] && flag ${K}_sd_new_copy_fail && exit 1
        [ "$2" = "$K_DEV.partial" ] && flag ${K}_device_backup_fail && { echo half > "$2"; exit 1; }
        [ "$2" = "$K_STAGE" ] && flag ${K}_stage_copy_fail && { echo half > "$2"; exit 1; }
        [ "$2" = "$K_RSTAGE" ] && flag ${K}_rollback_copy_fail && exit 1
    done
    /usr/bin/cp "$@" || exit 1
    for K in S P; do
        paths $K
        [ "$2" = "$K_STAGE" ] && flag ${K}_stage_corrupt && echo CORRUPT >> "$2"
        [ "$2" = "$K_STAGE" ] && flag ${K}_signal_staging && kill -TERM "$PPID"
        [ "$2" = "$K_STAGE" ] && flag ${K}_power_loss_staging && kill -KILL "$PPID"
    done
    exit 0 ;;
mv)
    for K in S P; do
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
    for K in S P; do paths $K; [ "$1" = "$K_STAGE" ] && flag ${K}_leftover_rm_fail && exit 1; done
    exec /usr/bin/rm "$@" ;;
sync)
    for K in S P; do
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
        self.persist=self.root/'net/mmx/mnt/persist'; self.splash=self.persist/'var/splash.canim'
        self.v9=self.sd/'mod/neoui/v9'; self.skin=self.app/'eso/hmi/lsd/Resources/skin3'; self.img=self.skin/'images.mcf'
        # The navigation image file is not part of v9; nothing may ever touch it.
        self.nav=self.app/'navigation/resources/app/sk/eu/images.cff'
        self.old=b'SYNTHETIC_KNOWN_V8'; self.new=b'SYNTHETIC_KNOWN_V9'; self.v7=b'SYNTHETIC_V7'; self.v6=b'SYNTHETIC_V6'; self.v5=b'SYNTHETIC_V5'; self.v4=b'SYNTHETIC_V4'; self.v3=b'SYNTHETIC_V3'; self.mib=b'SYNTHETIC_MIB'
        self.oldanim=b'SYNTHETIC_ANIMATION_V8'; self.anim=b'SYNTHETIC_ANIMATION_V9'
        backups=self.v9/'backups'
        self.paths=dict(APP=self.app,SD=self.sd,V9=self.v9,PERSIST=self.persist,SKIN=self.skin,IMG=self.img,PC=self.app/'eso/bin/apps/pc',
                        PAYLOAD=self.v9/'payloads/NeoUI_v9_skin3.mcf',SPLASH=self.splash,SPLASH_PAYLOAD=self.v9/'payloads/NeoUI_v9_splash.canim',
                        REF_V8=self.v9/'references/v8.mcf',REF_V7=self.v9/'references/v7.mcf',REF_V6=self.v9/'references/v6.mcf',REF_V5=self.v9/'references/v5.mcf',REF_V4=self.v9/'references/v4.mcf',
                        REF_V3=self.v9/'references/v3.mcf',REF_MIB=self.v9/'references/mib.mcf',REF_SPLASH=self.v9/'references/v8.canim',
                        SD_BACKUP=backups/'skin3_live_v8_before_v9.mcf',SD_ATTR=backups/'skin3_live_v8_before_v9.attrs',SD_V9_BACKUP=backups/'skin3_live_v9_before_restore.mcf',
                        DEV_BACKUP=Path(str(self.img)+'.neoui-v8-before-v9'),STAGE=Path(str(self.img)+'.neoui-v9-stage'),RESTORE_STAGE=Path(str(self.img)+'.neoui-v8-restore-stage'),
                        SD_SPLASH_BACKUP=backups/'splash_live_v8_before_v9.canim',SD_SPLASH_ATTR=backups/'splash_live_v8_before_v9.attrs',
                        SPLASH_STAGE=Path(str(self.splash)+'.neoui-v9-stage'),SPLASH_RESTORE_STAGE=Path(str(self.splash)+'.neoui-restore-stage'))
        for path,data in [(self.splash,self.oldanim),(self.img,self.old),(self.nav,b'SYNTHETIC_NAV')]:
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
        self.approved=1;self.skin_confirmed=1
        self.env=os.environ.copy();self.env['FIX']=posix(self.root)
        for n,p in self.paths.items():self.env[n]=posix(p)
        unused=posix(self.root/'unused')
        for k,names in [('S',['IMG','PAYLOAD','STAGE','RESTORE_STAGE','DEV_BACKUP','SD_BACKUP','SD_V9_BACKUP']),
                        ('P',['SPLASH','SPLASH_PAYLOAD','SPLASH_STAGE','SPLASH_RESTORE_STAGE',None,'SD_SPLASH_BACKUP',None])]:
            for short,name in zip(['IMG','PAYLOAD','STAGE','RSTAGE','DEV','SDB','SDN'],names):
                self.env[k+'_'+short]=posix(self.paths[name]) if name else unused

    def package_files(self):
        return [('PAYLOAD',self.new),('SPLASH_PAYLOAD',self.anim),('REF_V8',self.old),('REF_V7',self.v7),('REF_V6',self.v6),('REF_V5',self.v5),('REF_V4',self.v4),
                ('REF_V3',self.v3),('REF_MIB',self.mib),('REF_SPLASH',self.oldanim)]

    def constants(self):
        values={}
        for prefix,data in [('OLD',self.old),('NEW',self.new),('V7',self.v7),('V6',self.v6),('V5',self.v5),('V4',self.v4),('V3',self.v3),('MIB',self.mib),
                            ('SPLASH_OLD',self.oldanim),('SPLASH_NEW',self.anim)]:
            values[prefix+'_SHA']=hashlib.sha1(data).hexdigest();values[prefix+'_BYTES']=str(len(data))
            if prefix in ('OLD','NEW'):values[prefix+'_SHA256']=hashlib.sha256(data).hexdigest()
        values.update(IMAGES_RES_SHA=self.meta['images.res'],VIEW_SHA=self.meta['viewhandler.zip'],
                      AMBIENCE_SHA=self.meta['ambienceColorMap.res'],INFO_SHA=self.meta['info.txt'])
        return values

    def tearDown(self):
        self.temp.cleanup()

    def flag(self,*names):
        for name in names:(self.root/'flags'/name).touch()

    def unflag(self,*names):
        for name in names:(self.root/'flags'/name).unlink()

    def marker(self,name='INSTALL_V9_NOW'):
        (self.v9/name).touch()

    def unmark(self,name='INSTALL_V9_NOW'):
        (self.v9/name).unlink()

    def run_engine(self):
        values={k:posix(v) for k,v in self.paths.items()}
        values.update(self.constants())
        values.update(RELEASE_APPROVED=str(self.approved),SKIN3_CONFIRMED=str(self.skin_confirmed))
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

    def remounts(self, path=None):
        return [line.split()[1] for line in self.ops() if line.startswith('mount -u') and line.endswith(' '+posix(path or self.app))]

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
        self.assertFalse(self.paths['DEV_BACKUP'].exists(),result.stdout)

    def assert_untouched(self,result):
        self.assert_no_write(result)
        self.assertEqual(self.img.read_bytes(),self.old,result.stdout);self.assertEqual(self.splash.read_bytes(),self.oldanim,result.stdout)

    def assert_files(self, result, skin, splash):
        self.assertEqual(self.img.read_bytes(),self.old if skin=='v8' else self.new,result.stdout)
        self.assertEqual(self.splash.read_bytes(),self.oldanim if splash=='v8' else self.anim,result.stdout)

    def assert_state(self, result, skin, splash):
        self.assert_files(result,skin,splash)
        self.assertIn(f'FINAL_STATE SKIN={skin} SPLASH={splash}',result.stdout)

    def assert_no_leftovers(self):
        self.assertFalse([p for name in ['STAGE','RESTORE_STAGE','SPLASH_STAGE','SPLASH_RESTORE_STAGE'] for p in [self.paths[name]] if p.exists()])
        self.assertFalse(list(self.app.rglob('*.partial'))+list(self.sd.rglob('*.partial'))+list(self.persist.rglob('*.partial')))

    def assert_app_read_only(self):
        mounts=self.remounts()
        if mounts:self.assertEqual(mounts[-1],'-ur')

    def forget_renames(self):
        for p in list(self.root.glob('renamed_*'))+list(self.root.glob('persist_is_rw')):p.unlink()

    def install(self):
        self.marker();r=self.passes(self.run_engine())
        self.unmark();self.forget_renames()
        return r

    def restore(self):
        self.marker('RESTORE_V8');return self.run_engine()

    def snapshot(self, base):
        return {p.relative_to(base):p.read_bytes() for p in base.rglob('*') if p.is_file()}

    # ---- precheck ----

    def test_default_precheck_writes_only_sd_backups(self):
        before=self.snapshot(self.app),self.snapshot(self.persist)
        r=self.passes(self.run_engine())
        for line in ['MODE=PRECHECK','TARGET='+posix(self.img),'ATTR=640 0 0','STATE=v8','ATTR=644 0 0',
                     'PERSIST_MOUNT=','SPLASH_SD_BACKUP_VERIFIED=','PRECHECK_OK APPLICATION_WRITES=0','END=PRECHECK_COMPLETE_NOT_INSTALL_AUTHORIZATION']:
            self.assertIn(line,r.stdout)
        self.assertEqual(before,(self.snapshot(self.app),self.snapshot(self.persist)))
        self.assertEqual(self.remounts()+self.remounts(self.persist),[])
        self.assertEqual(sorted(p.name for p in (self.v9/'backups').iterdir()),
                         ['splash_live_v8_before_v9.attrs','splash_live_v8_before_v9.canim'])
        self.assertEqual(self.paths['SD_SPLASH_BACKUP'].read_bytes(),self.oldanim)

    def test_capacity_budget_covers_both_files(self):
        self.new=b'NEW'*7000;self.paths['PAYLOAD'].write_bytes(self.new)
        self.anim=b'ANI'*3000;self.paths['SPLASH_PAYLOAD'].write_bytes(self.anim)
        k=lambda data:(len(data)+1023)//1024
        r=self.passes(self.run_engine())
        self.assertIn(f'APP_REQUIRED_KIB={102400+k(self.old)+k(self.new)+k(self.new)}',r.stdout)
        self.assertIn(f'SD_REQUIRED_KIB={8192+k(self.new)}',r.stdout)
        self.assertIn(f'PERSIST_REQUIRED_KIB={512+k(self.oldanim)+k(self.anim)}',r.stdout)

    def test_precheck_accepts_installed_and_mixed_states(self):
        for skin,splash in [('v9','v9'),('v9','v8'),('v8','v9')]:
            with self.subTest(skin=skin,splash=splash):
                self.reset()
                if skin=='v9':self.img.write_bytes(self.new)
                if splash=='v9':self.splash.write_bytes(self.anim)
                r=self.passes(self.run_engine());self.assertIn('PRECHECK_OK',r.stdout)
                self.marker();r=self.fails(self.run_engine())
                self.assertIn('INSTALL requires exact v8 predecessor' if skin=='v9' else 'INSTALL requires the v8 start animation',r.stdout)
                self.assertEqual(self.remounts(),[]);self.assert_files(r,skin,splash)

    def test_every_missing_command_is_reported_at_once(self):
        (self.bin/'wc').unlink();(self.bin/'on').unlink();r=self.fails(self.run_engine())
        self.assertIn('missing dependency: on wc',r.stdout)

    def test_global_faults_stop_before_any_write(self):
        for failure in ['firmware_fail','firmware_wrong','mu_wrong','app_low','sd_low','df_ambiguous','persist_low',
                        'persist_df_ambiguous','persist_mount_missing']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag(failure);self.assert_untouched(self.run_engine())

    def test_per_file_faults_stop_before_any_write(self):
        for failure in ['S_payload_hash_fail','P_payload_hash_fail','S_target_hash_fail','P_target_hash_fail','S_sd_copy_fail','P_sd_copy_fail']:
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
        for scenario in ['skin_unknown','skin_missing','splash_unknown','splash_factory','splash_b2','splash_missing','metadata','reader']:
            for armed in [False,True]:
                with self.subTest(scenario=scenario,armed=armed):
                    self.reset()
                    if armed:self.marker()
                    if scenario=='skin_unknown':self.img.write_bytes(b'UNKNOWN')
                    elif scenario=='skin_missing':self.img.unlink()
                    elif scenario=='splash_unknown':self.splash.write_bytes(b'UNKNOWN')
                    # The factory animation is not a known state of this release.
                    elif scenario=='splash_factory':self.splash.write_bytes(b'SYNTHETIC_FACTORY')
                    # Nor is the older B2 animation.
                    elif scenario=='splash_b2':self.splash.write_bytes(b'SYNTHETIC_ANIMATION_B2')
                    elif scenario=='splash_missing':self.splash.unlink()
                    elif scenario=='metadata':(self.skin/'images.res').write_bytes(b'UNKNOWN')
                    else:self.paths['PC'].unlink()
                    r=self.run_engine();self.assert_no_write(r);self.assertNotIn('PRECHECK_OK',r.stdout)

    def test_markers_leftovers_and_invalid_backups_stop_install(self):
        files=['STAGE','RESTORE_STAGE','SD_BACKUP.partial','SD_V9_BACKUP.partial','DEV_BACKUP','SD_BACKUP','SD_V9_BACKUP',
               'SPLASH_STAGE','SPLASH_RESTORE_STAGE','SD_SPLASH_BACKUP.partial','SD_SPLASH_BACKUP']
        for scenario in ['conflict','diagnostic']+files:
            with self.subTest(scenario=scenario):
                self.reset();self.marker()
                if scenario=='conflict':self.marker('RESTORE_V8')
                elif scenario=='diagnostic':self.marker('DIAGNOSTIC_ONLY')
                else:
                    name,_,suffix=scenario.partition('.')
                    p=Path(str(self.paths[name])+('.'+suffix if suffix else ''));p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'PARTIAL')
                # A planted unit backup exists by definition, so only the targets and remounts are checked.
                r=self.fails(self.run_engine());self.assertEqual(self.remounts(),[],r.stdout);self.assert_files(r,'v8','v8')

    def test_differing_sd_attribute_record_is_refused(self):
        for name in ['SD_ATTR','SD_SPLASH_ATTR']:
            with self.subTest(name=name):
                self.reset();self.marker();self.paths[name].parent.mkdir(parents=True,exist_ok=True);self.paths[name].write_text('755 1 1\n')
                self.assert_untouched(self.run_engine())

    def test_check_only_runs_the_armed_precheck_and_stops(self):
        self.env['NEOUI_CHECK_ONLY']='1'
        for marker in ['INSTALL_V9_NOW','RESTORE_V8']:
            with self.subTest(marker=marker):
                self.reset();self.env['NEOUI_CHECK_ONLY']='1'
                if marker=='RESTORE_V8':self.img.write_bytes(self.new)
                before=self.snapshot(self.app),self.snapshot(self.persist)
                self.marker(marker);r=self.passes(self.run_engine())
                self.assertIn('END=CHECK_ONLY_COMPLETE ACTION='+('INSTALL' if marker=='INSTALL_V9_NOW' else 'RESTORE'),r.stdout)
                self.assertEqual(before,(self.snapshot(self.app),self.snapshot(self.persist)))
                self.assertEqual(self.remounts()+self.remounts(self.persist),[])
        self.reset();self.env['NEOUI_CHECK_ONLY']='1';self.img.write_bytes(self.new);self.marker()
        r=self.fails(self.run_engine());self.assertIn('requires exact v8',r.stdout)
        del self.env['NEOUI_CHECK_ONLY']

    # ---- gates and entry points ----

    def test_each_release_gate_alone_blocks_install_and_restore(self):
        for gate in ['approved','skin_confirmed']:
            with self.subTest(gate=gate,mode='install'):
                self.reset();self.marker();setattr(self,gate,0);r=self.run_engine();self.assert_untouched(r);self.assertIn('RELEASE_LOCKED',r.stdout)
            with self.subTest(gate=gate,mode='restore'):
                self.reset();self.install();setattr(self,gate,0);self.marker('RESTORE_V8');r=self.fails(self.run_engine())
                self.assertIn('RELEASE_LOCKED',r.stdout);self.assert_files(r,'v9','v9')
                self.assertEqual(self.remounts(),['-uw','-ur'])

    def real_runner(self, unlocked=False):
        text=(SOURCE/'run.sh.in').read_text(encoding='utf-8')
        core=self.v9/'installer_core.sh';core.write_bytes((SOURCE/'installer_core.sh').read_bytes())
        for key,value in self.constants().items():text=text.replace(f'@{key}@',value)
        text=text.replace('@CORE_SHA@',hashlib.sha1(core.read_bytes()).hexdigest()).replace('@RELEASE_ID@','fixture')
        self.assertNotRegex(text,r'@[A-Z0-9_]+@')
        names={'PAYLOAD':'payloads/NeoUI_v9_skin3.mcf','SPLASH_PAYLOAD':'payloads/NeoUI_v9_splash.canim',
               'REF_V8':'references/skin3_v8_payload_reference.mcf','REF_V7':'references/skin3_v7_payload_reference.mcf','REF_V6':'references/skin3_v6_payload_reference.mcf','REF_V5':'references/skin3_v5_payload_reference.mcf',
               'REF_V4':'references/skin3_v4_payload_reference.mcf','REF_V3':'references/skin3_v3_payload_reference.mcf',
               'REF_MIB':'references/skin3_MIB_pre_NeoUI_backup.mcf','REF_SPLASH':'references/splash_v8_reference.canim'}
        for name,data in self.package_files():(self.v9/names[name]).write_bytes(data)
        # Only device locations are redirected; every relative path comes from the template.
        for line,value in [('SD=/net/mmx/fs/sda0','SD='+shlex.quote(posix(self.sd))),('APP=/net/mmx/mnt/app','APP='+shlex.quote(posix(self.app))),
                           ('PERSIST=/net/mmx/mnt/persist','PERSIST='+shlex.quote(posix(self.persist))),
                           ('SHA=/net/rcc/usr/bin/sha1sum','SHA='+shlex.quote(posix(self.paths['SHA'])))]:
            self.assertIn(line+'\n',text);text=text.replace(line+'\n',value+'\n')
        text=text.replace('export PATH\n','PATH='+shlex.quote(posix(self.bin))+'\nexport PATH\n'+KSH_ALIASES)
        if unlocked:
            import package_car_run
            text=package_car_run.unlock_runner(text)
        run=self.v9/'run.sh';put(run,text)
        def call():
            self.__class__.runs+=1
            return subprocess.run([SHELL,posix(run)],env=self.env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=TIMEOUT)
        return call

    def test_unlocked_entry_installs_only_with_marker_and_restores(self):
        call=self.real_runner(unlocked=True)
        r=self.passes(call());self.assert_files(r,'v8','v8')
        self.marker();r=self.passes(call());self.assertIn('INSTALL_COMPLETED',r.stdout);self.assert_state(r,'v9','v9')
        self.unmark();self.marker('RESTORE_V8')
        r=self.passes(call());self.assertIn('RESTORE_COMPLETED',r.stdout);self.assert_state(r,'v8','v8')

    def test_real_run_template_stays_locked(self):
        call=self.real_runner()
        r=self.passes(call());self.assertIn('PRECHECK_COMPLETE_NOT_INSTALL_AUTHORIZATION',r.stdout);self.assertIn('RELEASE_APPROVED=0',r.stdout)
        self.marker();r=call();self.assert_untouched(r);self.assertIn('RELEASE_LOCKED',r.stdout)

    def test_approval_covers_only_the_exact_skin_and_start_animation(self):
        import package_car_run as p
        path=self.root/'approval.json'
        self.assertIsNone(p.approval_for('a'*64,'s'*64,path))
        skin=dict(candidate_sha256='a'*64,date='d',approval='a',selected_skin3_evidence='s',precheck_evidence='p')
        path.write_text(json.dumps(skin));self.assertIsNone(p.approval_for('a'*64,'s'*64,path))
        # A record of an earlier release, which names a navigation file, unlocks nothing.
        path.write_text(json.dumps(dict(skin,nav_sha256='s'*64,nav_approval='y')));self.assertIsNone(p.approval_for('a'*64,'s'*64,path))
        full=dict(skin,splash_sha256='s'*64)
        path.write_text(json.dumps(full))
        self.assertTrue(p.approval_for('a'*64,'s'*64,path))
        self.assertIsNone(p.approval_for('b'*64,'s'*64,path));self.assertIsNone(p.approval_for('a'*64,'t'*64,path))
        for field in ['date','approval','selected_skin3_evidence','precheck_evidence']:
            path.write_text(json.dumps(dict(full,**{field:''})))
            with self.assertRaises(ValueError):p.approval_for('a'*64,'s'*64,path)

    def test_v9_never_names_the_navigation_file(self):
        for name in ['installer_core.sh','run.sh.in','command.sh']:
            text=(SOURCE/name).read_text(encoding='utf-8').lower()
            for word in ['navigation','images.cff','nav_','factory']:
                self.assertNotIn(word,text,name)

    # ---- install ----

    def test_install_then_restore_and_repeated_install_guard(self):
        self.marker();r=self.passes(self.run_engine());self.assert_state(r,'v9','v9');self.assert_no_leftovers()
        for name,data in [('SD_BACKUP',self.old),('DEV_BACKUP',self.old),('SD_SPLASH_BACKUP',self.oldanim)]:
            self.assertEqual(self.paths[name].read_bytes(),data)
        self.assertEqual(self.paths['SD_ATTR'].read_text().strip(),'640 0 0');self.assertEqual(self.paths['SD_SPLASH_ATTR'].read_text().strip(),'644 0 0')
        self.assertEqual(self.remounts(),['-uw','-ur']);self.assertEqual(self.remounts(self.persist),[])
        self.assertIn('PERSIST_STATE=writable_without_remount',r.stdout)
        # The animation is staged before the skin is touched and renamed only after the skin.
        ops=self.ops();index=lambda text:next(i for i,line in enumerate(ops) if line.startswith(text))
        stage=index(f'cp {posix(self.paths["SPLASH_PAYLOAD"])} ');rw=index('mount -uw '+posix(self.app))
        skin=index(f'mv {posix(self.paths["STAGE"])} ');anim=index(f'mv {posix(self.paths["SPLASH_STAGE"])} ')
        self.assertTrue(stage<rw<skin<anim,ops)
        r=self.fails(self.run_engine());self.assertIn('requires exact v8',r.stdout)
        self.unmark();self.forget_renames();self.marker('RESTORE_V8')
        r=self.passes(self.run_engine());self.assert_state(r,'v8','v8');self.assert_no_leftovers()
        self.assertEqual(self.paths['SD_V9_BACKUP'].read_bytes(),self.new)
        self.assertEqual(self.nav.read_bytes(),b'SYNTHETIC_NAV')
        self.assertFalse([x for x in self.ops() if 'images.cff' in x])
        self.unmark('RESTORE_V8');self.forget_renames();self.marker();r=self.passes(self.run_engine());self.assert_state(r,'v9','v9')

    def foreign_stage_owner(self, name='STAGE'):
        (self.root/'meta'/(self.paths[name].name+'.owner')).write_text('5 5\n')

    def test_unit_without_chown_installs_when_owner_already_matches(self):
        (self.bin/'chown').unlink();self.marker();r=self.passes(self.run_engine())
        self.assertIn('CHOWN=missing',r.stdout);self.assert_state(r,'v9','v9')

    def test_unit_without_chown_refuses_a_differing_owner(self):
        for name in ['STAGE','SPLASH_STAGE']:
            with self.subTest(name=name):
                self.reset();(self.bin/'chown').unlink();self.foreign_stage_owner(name);self.marker();r=self.fails(self.run_engine())
                self.assert_state(r,'v8','v8');self.assert_app_read_only()

    def test_failures_before_the_skin_rename_change_neither_file(self):
        cases=[('S',f) for f in ['device_backup_fail','stage_copy_fail','stage_corrupt','stage_hash_fail','chmod_fail','chown_fail',
                                 'sync_before_rename_fail','signal_staging','rename_fail']]
        cases+=[('P',f) for f in ['stage_copy_fail','stage_corrupt','stage_hash_fail','chmod_fail','chown_fail','signal_staging']]
        for target,failure in cases:
            with self.subTest(target=target,failure=failure):
                self.reset();self.marker();self.flag(f'{target}_{failure}')
                if failure=='chown_fail':self.foreign_stage_owner('STAGE' if target=='S' else 'SPLASH_STAGE')
                r=self.fails(self.run_engine());self.assert_state(r,'v8','v8');self.assert_no_leftovers();self.assert_app_read_only()
        with self.subTest('remount refused'):
            self.reset();self.marker();self.flag('rw_fail');r=self.fails(self.run_engine());self.assert_state(r,'v8','v8');self.assert_no_leftovers()

    def test_skin_failures_after_rename_roll_back_exact_bytes(self):
        for failure in ['rename_corrupt','final_hash_fail','final_attrs_wrong','rename_then_error','signal_after_rename']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag('S_'+failure);r=self.fails(self.run_engine())
                self.assert_state(r,'v8','v8');self.assertIn('ROLLBACK_VERIFIED=',r.stdout);self.assert_no_leftovers();self.assert_app_read_only()
                self.assertEqual(self.paths['DEV_BACKUP'].read_bytes(),self.old)

    def test_animation_failure_keeps_the_new_skin_and_restore_returns_it(self):
        # As in v5: the two files are not one transaction once the skin is committed.
        for failure in ['rename_fail','rename_corrupt','final_hash_fail','final_attrs_wrong','rename_then_error','signal_after_rename']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag('P_'+failure);r=self.fails(self.run_engine())
                self.assert_state(r,'v9','v8');self.assert_no_leftovers();self.assert_app_read_only()
                self.assertIn('REPLACEMENT_RESULT=new_bytes_verified_in_place',r.stdout)
                if failure!='rename_fail':self.assertIn('SPLASH_ROLLBACK_VERIFIED=',r.stdout)
                self.unflag('P_'+failure);self.unmark();self.forget_renames()
                r=self.passes(self.restore());self.assert_state(r,'v8','v8')

    def test_signal_or_sync_failure_does_not_break_rollback(self):
        for flags in [('S_rename_corrupt','S_signal_during_rollback'),('S_rename_corrupt','S_sync_after_rollback_fail'),
                      ('P_rename_corrupt','P_signal_during_rollback')]:
            with self.subTest(flags=flags):
                self.reset();self.marker();self.flag(*flags);r=self.fails(self.run_engine())
                self.assert_files(r,'v8' if flags[0].startswith('S') else 'v9','v8');self.assertNotIn('ROLLBACK_FAILED',r.stdout)

    def test_failed_write_leaves_no_partial_file_and_next_run_succeeds(self):
        for failure in ['P_sd_copy_fail','S_sd_copy_fail','S_device_backup_fail','S_stage_copy_fail','S_rename_fail','P_stage_copy_fail']:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag(failure);self.fails(self.run_engine());self.assert_no_leftovers()
                self.unflag(failure);r=self.passes(self.run_engine());self.assert_state(r,'v9','v9')

    def test_failed_rollback_is_reported_critical(self):
        for failure in ['rollback_copy_fail','rollback_rename_fail','rollback_corrupt']:
            for target,label in [('S','CRITICAL=ROLLBACK_FAILED'),('P','CRITICAL=SPLASH_ROLLBACK_FAILED')]:
                with self.subTest(target=target,failure=failure):
                    self.reset();self.marker();self.flag(f'{target}_rename_corrupt',f'{target}_{failure}');r=self.fails(self.run_engine())
                    self.assertIn(label,r.stdout)
                    for name,data in [('SD_BACKUP',self.old),('DEV_BACKUP',self.old),('SD_SPLASH_BACKUP',self.oldanim)]:
                        self.assertEqual(self.paths[name].read_bytes(),data)

    def test_read_only_application_remount_failure_is_distinct_from_no_write(self):
        self.marker();self.flag('ro_fail');r=self.fails(self.run_engine())
        # The skin is in place; the animation is not renamed after this failure.
        self.assert_state(r,'v9','v8');self.assertIn('INSTALL_BYTES_VERIFIED_BUT_REMOUNT_FAILED',r.stdout)
        self.assertIn('CRITICAL=APP_REMOUNT_RO_FAILED',r.stdout);self.assertNotIn('ROLLBACK',r.stdout)

    def test_signal_after_skin_commit_keeps_the_new_skin(self):
        self.marker();self.flag('signal_at_app_ro');r=self.fails(self.run_engine())
        self.assert_state(r,'v9','v8');self.assertNotIn('ROLLBACK',r.stdout);self.assert_app_read_only();self.assert_no_leftovers()

    # ---- persist filesystem ----

    def test_read_only_persist_is_remounted_and_returned_read_only(self):
        self.marker();self.flag('persist_read_only');r=self.passes(self.run_engine());self.assert_state(r,'v9','v9')
        self.assertIn('PERSIST_STATE=read_only',r.stdout);self.assertEqual(self.remounts(self.persist),['-uw','-ur'])

    def test_persist_faults_leave_the_application_untouched(self):
        for flags in [('persist_read_only','persist_rw_fail'),('persist_cp_fail',)]:
            with self.subTest(flags=flags):
                self.reset();self.marker();self.flag(*flags);r=self.fails(self.run_engine());self.assert_state(r,'v8','v8')
                self.assertEqual(self.remounts(),[],r.stdout);self.assert_no_leftovers()

    def test_persist_remount_read_only_failure_is_critical(self):
        self.marker();self.flag('persist_read_only','persist_ro_fail');r=self.fails(self.run_engine())
        self.assert_state(r,'v9','v9');self.assertIn('INSTALL_BYTES_VERIFIED_BUT_REMOUNT_FAILED',r.stdout)
        self.assertIn('CRITICAL=PERSIST_REMOUNT_RO_FAILED',r.stdout)

    # ---- restore ----

    def test_restore_from_a_mixed_state(self):
        for reverted,plan in [('img','PLAN SKIN_CHANGE=0 SPLASH_CHANGE=1'),('splash','PLAN SKIN_CHANGE=1 SPLASH_CHANGE=0')]:
            with self.subTest(reverted=reverted):
                self.reset();self.install()
                if reverted=='img':self.img.write_bytes(self.old)
                else:self.splash.write_bytes(self.oldanim)
                r=self.passes(self.restore());self.assertIn(plan,r.stdout);self.assert_state(r,'v8','v8')

    def test_restore_with_nothing_changed(self):
        r=self.restore();self.assert_untouched(r);self.assertIn('nothing to restore',r.stdout)

    def test_restore_refuses_both_files_if_one_cannot_be_trusted(self):
        # As in v5: there is no partial restore.
        for scenario in ['skin_unknown','skin_missing','splash_unknown','splash_missing','skin_sd_missing','skin_sd_bad','skin_attrs_missing',
                         'skin_attrs_wrong','splash_sd_missing','splash_sd_bad','splash_attrs_wrong','metadata']:
            with self.subTest(scenario=scenario):
                self.reset();self.install();mounts=self.remounts()
                if scenario=='skin_unknown':self.img.write_bytes(b'SOMEONE_ELSES')
                elif scenario=='skin_missing':self.img.unlink()
                elif scenario=='splash_unknown':self.splash.write_bytes(b'SOMEONE_ELSES')
                elif scenario=='splash_missing':self.splash.unlink()
                elif scenario=='skin_sd_missing':self.paths['SD_BACKUP'].unlink()
                elif scenario=='skin_sd_bad':self.paths['SD_BACKUP'].write_bytes(b'BAD')
                elif scenario=='skin_attrs_missing':self.paths['SD_ATTR'].unlink()
                elif scenario=='skin_attrs_wrong':self.paths['SD_ATTR'].write_text('777 0 0\n')
                elif scenario=='splash_sd_missing':self.paths['SD_SPLASH_BACKUP'].unlink()
                elif scenario=='splash_sd_bad':self.paths['SD_SPLASH_BACKUP'].write_bytes(b'BAD')
                elif scenario=='splash_attrs_wrong':self.paths['SD_SPLASH_ATTR'].write_text('777 0 0\n')
                else:(self.skin/'images.res').write_bytes(b'CHANGED')
                files=[p.read_bytes() if p.exists() else None for p in [self.img,self.splash]]
                r=self.fails(self.restore());self.assertEqual(self.remounts(),mounts,r.stdout)
                self.assertEqual([p.read_bytes() if p.exists() else None for p in [self.img,self.splash]],files,r.stdout)

    def test_restore_failures_can_be_repeated(self):
        cases=[('S','stage_copy_fail','v9','v9'),('S','rename_fail','v9','v9'),('S','rename_corrupt','v9','v9'),('S','sd_new_copy_fail','v9','v9'),
               ('S','signal_after_rename','v9','v9'),('P','stage_copy_fail','v9','v9'),('P','rename_fail','v8','v9'),
               ('P','rename_corrupt','v8','v9'),('P','final_hash_fail','v8','v9'),('P','signal_after_rename','v8','v9')]
        for target,failure,skin,splash in cases:
            with self.subTest(target=target,failure=failure):
                self.reset();self.install();self.flag(f'{target}_{failure}')
                r=self.fails(self.restore());self.assert_files(r,skin,splash);self.assert_no_leftovers();self.assert_app_read_only()
                self.unflag(f'{target}_{failure}');self.forget_renames()
                r=self.passes(self.run_engine());self.assert_state(r,'v8','v8')

    # ---- interrupted runs ----

    def test_power_loss_leftovers_block_every_run_until_removed(self):
        # As in v5: a restore does not clear temporary files of an interrupted run.
        cases=[('P_power_loss_staging','v8','v8'),('S_power_loss_staging','v8','v8'),('S_power_loss_after_rename','v9','v8')]
        for failure,skin,splash in cases:
            with self.subTest(failure=failure):
                self.reset();self.marker();self.flag(failure);r=self.fails(self.run_engine())
                self.assertNotIn('END=',r.stdout);self.assert_files(r,skin,splash)
                self.unflag(failure);self.forget_renames();self.fails(self.run_engine())
                self.unmark();r=self.fails(self.restore());self.assertIn('staging file exists',r.stdout);self.assert_files(r,skin,splash)
                self.unmark('RESTORE_V8')
                for name in ['STAGE','SPLASH_STAGE']:self.paths[name].unlink(missing_ok=True)
                if skin=='v9':r=self.passes(self.restore());self.assert_state(r,'v8','v8')
                else:self.marker();r=self.passes(self.run_engine());self.assert_state(r,'v9','v9')

    def test_power_loss_after_the_last_rename_can_be_restored(self):
        self.marker();self.flag('P_power_loss_after_rename');r=self.fails(self.run_engine())
        self.assertNotIn('END=',r.stdout);self.assert_files(r,'v9','v9')
        self.unflag('P_power_loss_after_rename');self.unmark();self.forget_renames()
        r=self.passes(self.restore());self.assert_state(r,'v8','v8')

    # ---- the v9 release itself: the animation is the same before and after ----
    # The tests above keep two different animations so that the unchanged splash code stays covered.

    def same_splash(self):
        self.reset();self.anim=self.oldanim;self.paths['SPLASH_PAYLOAD'].write_bytes(self.anim)

    def splash_writes(self):
        targets=[posix(self.paths[n]) for n in ['SPLASH','SPLASH_STAGE','SPLASH_RESTORE_STAGE']]
        # Paths may contain spaces, so match the whole last argument.
        return [line for line in self.ops() if line.split()[0] in ('cp','mv','rm','chmod','chown') and any(line.endswith(' '+t) for t in targets)]

    def assert_splash_not_written(self, result):
        self.assertEqual(self.splash_writes(),[],result.stdout);self.assertEqual(self.remounts(self.persist),[],result.stdout)
        self.assertNotIn('SPLASH_STAGING_BEGIN',result.stdout);self.assertNotIn('SPLASH_RENAME_BEGIN',result.stdout)

    def test_same_splash_precheck(self):
        self.same_splash();before=self.snapshot(self.app),self.snapshot(self.persist)
        r=self.passes(self.run_engine())
        self.assertIn('STATE=v8 SHA1=',r.stdout);self.assertIn('PRECHECK_OK APPLICATION_WRITES=0',r.stdout)
        self.assertEqual(before,(self.snapshot(self.app),self.snapshot(self.persist)));self.assert_splash_not_written(r)
        self.assertEqual(self.paths['SD_SPLASH_BACKUP'].read_bytes(),self.oldanim)

    def test_same_splash_install_and_restore_write_the_skin_only(self):
        self.same_splash();stamp=self.splash.stat().st_mtime_ns
        self.marker();r=self.passes(self.run_engine())
        self.assertIn('PLAN SKIN_CHANGE=1 SPLASH_CHANGE=0',r.stdout);self.assert_state(r,'v9','v8')
        self.assertIn('END=INSTALL_COMPLETED',r.stdout);self.assert_splash_not_written(r);self.assert_no_leftovers()
        self.assertEqual(self.remounts(),['-uw','-ur']);self.assertEqual(self.paths['DEV_BACKUP'].read_bytes(),self.old)
        r=self.fails(self.run_engine());self.assertIn('requires exact v8',r.stdout)
        self.unmark();self.forget_renames();r=self.passes(self.restore())
        self.assertIn('PLAN SKIN_CHANGE=1 SPLASH_CHANGE=0',r.stdout);self.assert_state(r,'v8','v8')
        self.assert_splash_not_written(r);self.assertEqual(self.splash.stat().st_mtime_ns,stamp)
        self.unmark('RESTORE_V8');r=self.restore();self.assert_no_write_after(r)

    def assert_no_write_after(self, result):
        self.fails(result);self.assertIn('nothing to restore',result.stdout);self.assertEqual(self.remounts(),['-uw','-ur','-uw','-ur'])

    def test_same_splash_wrong_animation_stops_every_write(self):
        for data in [b'SYNTHETIC_ANIMATION_V7',b'UNKNOWN',None]:
            for mode in ['INSTALL_V9_NOW','RESTORE_V8']:
                with self.subTest(data=data,mode=mode):
                    self.same_splash()
                    if mode=='RESTORE_V8':self.install()
                    mounts=self.remounts()
                    if data is None:self.splash.unlink()
                    else:self.splash.write_bytes(data)
                    self.marker(mode);r=self.fails(self.run_engine());self.assertEqual(self.remounts(),mounts,r.stdout)
                    self.assertEqual(self.img.read_bytes(),self.old if mode=='INSTALL_V9_NOW' else self.new,r.stdout)

    def test_same_splash_skin_failures_keep_both_files(self):
        for failure in ['device_backup_fail','stage_copy_fail','stage_corrupt','stage_hash_fail','chmod_fail','sync_before_rename_fail',
                        'signal_staging','rename_fail','rename_corrupt','final_hash_fail','final_attrs_wrong','rename_then_error',
                        'signal_after_rename']:
            with self.subTest(failure=failure):
                self.same_splash();self.marker();self.flag('S_'+failure);r=self.fails(self.run_engine())
                self.assert_state(r,'v8','v8');self.assert_splash_not_written(r);self.assert_no_leftovers();self.assert_app_read_only()
                self.assertNotIn('ROLLBACK_FAILED',r.stdout)

    def test_same_splash_persist_write_faults_do_not_matter(self):
        self.same_splash();self.marker();self.flag('persist_read_only','persist_rw_fail','persist_ro_fail','persist_cp_fail')
        r=self.passes(self.run_engine());self.assert_state(r,'v9','v8');self.assert_splash_not_written(r)

    def test_same_splash_unlocked_entry(self):
        self.same_splash();call=self.real_runner(unlocked=True)
        self.marker();r=self.passes(call());self.assert_state(r,'v9','v8');self.assert_splash_not_written(r)
        self.unmark();self.marker('RESTORE_V8');r=self.passes(call());self.assert_state(r,'v8','v8');self.assert_splash_not_written(r)

    # ---- launcher ----

    def run_launcher(self, extra=''):
        script=(SOURCE/'command.sh').read_text().replace('SD=/net/mmx/fs/sda0','SD='+shlex.quote(posix(self.sd)))
        script=script.replace('#!/bin/sh\n','#!/bin/sh\nexport PATH='+shlex.quote(posix(self.bin))+'\n',1)
        run=self.v9/'run.sh'
        expected=hashlib.sha1(run.read_bytes()).hexdigest() if run.exists() else '0'*40
        if extra=='mismatch':expected='0'*40
        script=script.replace('@RUN_SHA@',expected).replace('SHA=/net/rcc/usr/bin/sha1sum','SHA='+shlex.quote(posix(self.paths['SHA'])))
        if extra:script=script.replace('PROBE="$V9/.log-probe-$$"','PROBE="$V9/probe_fixture"')
        path=self.root/'launcher.sh';put(path,script)
        env=self.env|{'PATH':posix(self.bin)}
        self.__class__.runs+=1
        return subprocess.run([SHELL,posix(path)],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=TIMEOUT)

    def test_launcher_logs_stdout_stderr_exit_and_appends_sessions(self):
        put(self.v9/'run.sh','#!/bin/sh\necho STDOUT_SENTINEL\necho STDERR_SENTINEL >&2\nexit 7\n')
        for n in [1,2]:
            r=self.run_launcher();self.assertEqual(r.returncode,7,r.stdout)
            log=(self.v9/f'sessions/session_{n}.log').read_text()
            self.assertIn('STDOUT_SENTINEL',log);self.assertIn('STDERR_SENTINEL',log);self.assertIn('LAUNCHER_CHILD_EXIT=7',log)
        self.assertEqual((self.v9/'NeoUI_v9_result.txt').read_text().count('STDOUT_SENTINEL'),2)
        self.assertEqual(self.img.read_bytes(),self.old)

    def test_launcher_setup_lock_remount_and_missing_run_failures(self):
        for kind in ['lock','sessions','remount','missing']:
            with self.subTest(kind=kind):
                self.reset()
                if kind=='lock':(self.v9/'.run-lock').mkdir()
                elif kind=='sessions':self.flag('sessions_fail')
                elif kind=='remount':(self.v9/'probe_fixture').write_text('EXISTING');self.flag('sd_remount_fail')
                r=self.run_launcher(kind if kind=='remount' else '')
                self.assertNotEqual(r.returncode,0,r.stdout);self.assertEqual(self.img.read_bytes(),self.old)

    def test_launcher_rejects_mixed_package_entry(self):
        put(self.v9/'run.sh','#!/bin/sh\necho SHOULD_NOT_EXECUTE\nexit 0\n')
        r=self.run_launcher('mismatch')
        self.assertNotEqual(r.returncode,0,r.stdout);self.assertNotIn('SHOULD_NOT_EXECUTE',r.stdout)
        log=(self.v9/'sessions/session_1.log').read_text();self.assertIn('entry script checksum mismatch',log)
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
