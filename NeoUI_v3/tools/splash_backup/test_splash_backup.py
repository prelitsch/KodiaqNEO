#!/usr/bin/env python3
"""Off-car tests of backup.sh: unit paths are redirected into a temporary directory and
the QNX utilities are mocked. No SD card or vehicle is touched."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parent
PACKAGE = SOURCE.parents[1]/'neoui_build/car_packages/splash-backup'
GIT = Path(r'C:\Program Files\Git')
if os.name == 'nt' and GIT.is_dir():
    SHELLS = {'bash': str(GIT/'bin/bash.exe'), 'dash': str(GIT/'usr/bin/dash.exe')}
else:
    SHELLS = {n: shutil.which(n) for n in ('bash', 'dash')}
SHELLS = {n: p for n, p in SHELLS.items() if p and Path(p).is_file()}
# The unit's /bin/sh is ksh, which predefines these aliases; bash does not.
KSH_ALIASES = 'shopt -s expand_aliases\n'+''.join(f"alias {n}='{v}'\n" for n, v in {
    'autoload': 'typeset -fu', 'functions': 'typeset -f', 'hash': 'alias -t --', 'history': 'fc -l',
    'integer': 'typeset -i', 'local': 'typeset', 'login': 'exec login', 'nohup': 'nohup ',
    'r': 'fc -e -', 'stop': 'kill -STOP', 'suspend': 'kill -STOP $$', 'type': 'whence -v'}.items())

MOCK = r'''#!/bin/sh
NAME=${0##*/}
flag() { [ -f "$FIX/flags/$1" ]; }
echo "$NAME $*" >> "$FIX/operations.log"
case "$NAME" in
mount)
    flag mount_fail && exit 1
    flag sd_ro && rmdir "$FIX/sd/mod/neoui/splash/.probe-test"
    exit 0 ;;
on)
    if [ "$4" = s:30:1966084 ]; then
        if flag firmware_wrong; then echo WRONG; else echo MHI2_ER_SKG13_P4526; fi
    else
        if flag mu_wrong; then echo 9999; else echo 1440; fi
    fi ;;
sha1sum)
    case "$1" in *.partial*) flag hash_mismatch && { echo "0000000000000000000000000000000000000000 $1"; exit 0; } ;; esac
    exec /usr/bin/sha1sum "$@" ;;
cp)
    flag copy_fail && { echo half > "$2"; exit 1; }
    /usr/bin/cp "$@" || exit 1
    flag copy_corrupt && echo CORRUPT >> "$2"
    exit 0 ;;
esac
'''


def posix(path):
    text = str(path.resolve()).replace('\\', '/')
    return '/'+text[0].lower()+text[2:] if len(text) > 1 and text[1] == ':' else text


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)
    path.chmod(0o755)


class Unit:
    def __init__(self, root, shell):
        self.root, self.shell = root, shell
        self.sd, self.app, self.persist, self.plain = (root/n for n in ('sd', 'app', 'persist', 'plain'))
        self.dir = self.sd/'mod/neoui/splash'
        self.src = self.persist/'var/splash.canim'
        self.factory = self.app/'eso/hmi/splashscreen'
        put(self.src, b'ANIM-current\x00\x01')
        put(self.factory/'StartupImageConfig.txt', 'max_count=7;\n')
        put(self.factory/'skoda_standard_animation.canim', b'factory')
        put(self.app/'eso/bin/apps/pc', '#!/bin/sh\n')
        for name in ('on', 'sha1sum', 'cp', 'mount'):
            put(root/'bin'/name, MOCK)
        (root/'flags').mkdir()
        self.dir.mkdir(parents=True)
        self.log = self.dir/'splash_backup.log'
        text = (SOURCE/'backup.sh').read_text(encoding='utf-8')
        values = {'PATH': f'"{posix(root/"bin")}:/usr/bin:/bin"', 'SD': f"'{posix(self.sd)}'",
                  'APP': f"'{posix(self.app)}'", 'PERSIST': f"'{posix(self.persist)}'",
                  'PLAIN_PERSIST': f"'{posix(self.plain)}'", 'SHA': f"'{posix(root/'bin/sha1sum')}'"}
        for key, value in values.items():
            text, count = re.subn(rf'^{key}=.*$', lambda m: f'{key}={value}', text, flags=re.M)
            assert count == 1, key
        prefix = KSH_ALIASES if Path(shell).stem == 'bash' else ''
        put(root/'backup.sh', prefix+text)

    def flag(self, name):
        put(self.root/'flags'/name, '')

    def run(self):
        env = dict(os.environ, FIX=posix(self.root))
        return subprocess.run([self.shell, posix(self.root/'backup.sh')], env=env,
                              capture_output=True, text=True, timeout=60)

    def unit_state(self):
        return {str(p.relative_to(self.root)): hashlib.sha1(p.read_bytes()).hexdigest()
                for base in (self.app, self.persist, self.plain) for p in base.rglob('*') if p.is_file()}


class SplashBackupTest(unittest.TestCase):
    def units(self):
        self.assertEqual({'bash', 'dash'}, set(SHELLS))
        for name, shell in SHELLS.items():
            with self.subTest(shell=name), tempfile.TemporaryDirectory() as tmp:
                yield Unit(Path(tmp), shell)

    def check(self, unit, ok, text):
        before = unit.unit_state()
        done = unit.run()
        out = done.stdout+done.stderr
        self.assertEqual(before, unit.unit_state(), 'unit files changed')
        ops = unit.root/'operations.log'
        if ops.exists():
            lines = ops.read_text().splitlines()
            # The only remount allowed is the SD card's.
            self.assertFalse([x for x in lines if x.startswith('mount') and x != f'mount -uw {posix(unit.sd)}/'])
            for line in lines:
                if line.startswith('cp '):
                    self.assertIn(posix(unit.dir), line.split(' ', 2)[2])
        self.assertEqual(0 if ok else 1, done.returncode, out)
        self.assertIn('RESULT=OK' if ok else 'RESULT=FAILED', out)
        self.assertIn(text, out)
        return out

    def test_success(self):
        for u in self.units():
            self.check(u, True, 'RESULT=OK splash backup verified')
            self.assertEqual(u.src.read_bytes(), (u.dir/'splash.canim').read_bytes())
            self.assertEqual('max_count=7;\n', (u.dir/'StartupImageConfig.txt').read_text())
            log = u.log.read_text()
            self.assertIn(f'SHA1={hashlib.sha1(u.src.read_bytes()).hexdigest()} BYTES=14 VERIFIED', log)
            self.assertIn('skoda_standard_animation.canim', log)
            self.assertFalse(list(u.dir.glob('*.partial*')))

    def test_existing_identical_and_different_backup(self):
        for u in self.units():
            self.check(u, True, 'VERIFIED')
            self.check(u, True, 'already present, not rewritten')
            self.assertFalse((u.dir/'splash_2.canim').exists())
            first = u.src.read_bytes()
            put(u.src, b'another animation')
            self.check(u, True, 'KEPT_DIFFERENT_BACKUP')
            self.assertEqual(first, (u.dir/'splash.canim').read_bytes())
            self.assertEqual(b'another animation', (u.dir/'splash_2.canim').read_bytes())
            self.assertEqual(3, u.log.read_text().count('SESSION BEGIN'))

    def test_missing_source(self):
        for u in self.units():
            u.src.unlink()
            put(u.persist/'var/other.bin', b'x')
            self.check(u, False, 'splash.canim not found on either path')
            self.assertIn('other.bin', u.log.read_text())
            self.assertFalse(list(u.dir.glob('*.canim')))

    def test_plain_path_fallback(self):
        for u in self.units():
            u.src.unlink()
            put(u.plain/'var/splash.canim', b'plain')
            self.check(u, True, 'WARNING=taken from plain path')
            self.assertEqual(b'plain', (u.dir/'splash_plainpath.canim').read_bytes())
            self.assertFalse((u.dir/'splash.canim').exists())

    def test_missing_config_is_not_fatal(self):
        for u in self.units():
            (u.factory/'StartupImageConfig.txt').unlink()
            self.check(u, True, 'CONFIG_NOT_FOUND')

    def test_wrong_firmware(self):
        for flag in ('firmware_wrong', 'mu_wrong'):
            for u in self.units():
                u.flag(flag)
                self.check(u, False, 'unsupported firmware/MU; nothing copied')
                self.assertEqual(['splash_backup.log'], [p.name for p in u.dir.iterdir()])

    def read_only_card(self, u):
        script = u.root/'backup.sh'
        text = script.read_text(encoding='utf-8')
        self.assertIn('PROBE="$DIR/.probe-$$"', text)
        put(script, text.replace('PROBE="$DIR/.probe-$$"', 'PROBE="$DIR/.probe-test"'))
        (u.dir/'.probe-test').mkdir()

    def test_read_only_sd_is_remounted(self):
        for u in self.units():
            self.read_only_card(u)
            u.flag('sd_ro')
            self.check(u, True, 'remounting the SD card only')
            self.assertEqual(u.src.read_bytes(), (u.dir/'splash.canim').read_bytes())

    def test_remount_failure(self):
        for u in self.units():
            self.read_only_card(u)
            u.flag('mount_fail')
            self.check(u, False, 'SD remount failed; nothing copied')
            self.assertFalse(list(u.dir.glob('*.canim')))

    def test_unwritable_sd(self):
        for u in self.units():
            # A directory in place of the log makes the append fail.
            u.log.mkdir()
            self.check(u, False, 'SD card not writable; nothing copied')
            self.assertNotIn('cp ', (u.root/'operations.log').read_text() if (u.root/'operations.log').exists() else '')

    def test_missing_sd_folder(self):
        for u in self.units():
            u.dir.rmdir()
            self.check(u, False, 'SD folder missing')

    def test_copy_failures_leave_no_backup(self):
        for flag, text in (('hash_mismatch', 'hash mismatch'), ('copy_corrupt', 'hash mismatch'),
                           ('copy_fail', 'copy to SD failed')):
            for u in self.units():
                u.flag(flag)
                self.check(u, False, text)
                self.assertEqual(['splash_backup.log'], [p.name for p in u.dir.iterdir()])
                self.assertIn('RESULT=FAILED', u.log.read_text())

    def test_scripts_parse_and_are_lf(self):
        for name in ('command.sh', 'backup.sh'):
            data = (SOURCE/name).read_bytes()
            self.assertNotIn(b'\r', data)
            for shell in SHELLS.values():
                done = subprocess.run([shell, '-n', posix(SOURCE/name)], capture_output=True, text=True)
                self.assertEqual(0, done.returncode, done.stderr)
        self.assertNotRegex((SOURCE/'command.sh').read_text(), r'(?m)^\s*exit\b')

    def test_package_matches_sources(self):
        for name, target in (('command.sh', 'mod/command.sh'), ('backup.sh', 'mod/neoui/splash/backup.sh')):
            self.assertEqual((SOURCE/name).read_bytes(), (PACKAGE/target).read_bytes())


if __name__ == '__main__':
    unittest.main(verbosity=2)
