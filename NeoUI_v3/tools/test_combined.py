#!/usr/bin/env python3
"""Combined run on one fake unit: the real combined script, both real installers, mocked QNX tools.

The fake unit, card and tools are those of the two installer suites. No card, vehicle or original file is written.
"""
import concurrent.futures
import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import build_nav_install as nav_build  # noqa: E402
import package_car_run  # noqa: E402
import package_combined  # noqa: E402
import test_car_installer as car  # noqa: E402
import test_nav_install as nav  # noqa: E402

PROJECT = car.PROJECT
posix = car.posix

# Navigation faults, added in front of the skin suite's tool mock.
NAV_FAULTS = r'''
case "$NAME $*" in
    "cp "*eu.neoui-stage/*) flag nav_copy_fail && exit 1; flag nav_copy_corrupt && { echo BAD > "$2"; exit 0; }
        flag nav_power_loss && kill -KILL "$PPID" ;;
    "mv "*/sk/eu.neoui-stage\ */sk/eu) flag nav_rename_fail && exit 1; flag nav_signal && { kill -TERM "$PPID"; exit 0; } ;;
    "mv "*/sk/eu\ */neoui_navstyle/eu.before) flag nav_first_rename_fail && exit 1 ;;
esac
'''
MOCK_NAV_LS = r'''ls)
    case "$2" in */mnt/app/navigation*)
        T=-; [ -d "$2" ] && T=d
        echo "${T}rwxrwxrwx 1 0 0 1 Nov 12 2026 $2"; exit 0 ;;
    esac
'''
MOCK = car.MOCK.replace('echo "$NAME $*" >> "$FIX/operations.log"\n',
                        'echo "$NAME $*" >> "$FIX/operations.log"\n' + NAV_FAULTS).replace('ls)\n', MOCK_NAV_LS)
assert MOCK.count('nav_copy_fail') == 1 and MOCK.count('*/mnt/app/navigation*') == 1

NEW = {'images.cff': b'new badges', 'version-cfg.txt': b'10.0.1214\n', nav.ZOOM: b'zoom', 'Font/a.ttf': b'font'}
SKIN_KIB = 22000


def swap(text, pairs):
    for old, new in pairs:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


class Base(unittest.TestCase):
    """One fake unit holding the skin, the navigation folder and the card."""

    def setUp(self):
        self.reset()

    def tearDown(self):
        self.car.tearDown()

    def reset(self):
        if hasattr(self, 'car'):
            self.car.tearDown()
        self.car = car.CarInstallerTests('test_default_precheck_writes_only_sd_backups')
        self.car.reset()
        self.build()

    def build(self):
        c = self.car
        self.root, self.sd = c.root, c.sd
        self.mmx = c.root/'net/mmx'
        self.navdir = c.sd/'mod/neoui/navstyle'
        self.target = c.app/'navigation/resources/app/sk/eu'
        self.fallback = c.app/'navigation/neoui_navstyle/eu.before'
        self.combined_dir = c.sd/'mod/neoui/combined'
        self.combined_dir.mkdir(parents=True)
        self.navdir.mkdir(parents=True)
        for name in ['on', 'mount', 'df', 'sha1sum', 'ls', 'chmod', 'chown', 'cp', 'mv', 'rm', 'sync', 'mkdir']:
            car.put(c.bin/name, MOCK)
        shutil.rmtree(c.app/'navigation')
        nav.write_tree(self.target, nav.OLD, nav.OLD_FOLDERS)
        nav.write_tree(self.navdir/'payload', NEW, nav.NEW_FOLDERS)
        self.iso = c.root/'net/mmx/mnt/navdb/database/eu/mapStyles/3/navigation_styles_SK_EU.iso'
        self.iso.parent.mkdir(parents=True)
        self.iso.write_bytes(nav.ISO_DATA)

        # skin: the real entry template and core, then the real launcher
        c.real_runner(unlocked=True)
        launcher = (car.SOURCE/'command.sh').read_text(encoding='utf-8')
        launcher = swap(launcher, [
            ('SD=/net/mmx/fs/sda0\n', 'SD='+shlex.quote(posix(c.sd))+'\n'),
            ('SHA=/net/rcc/usr/bin/sha1sum\n', 'SHA='+shlex.quote(posix(c.paths['SHA']))+'\n'),
            ('@RUN_SHA@', nav.sha1((c.v9/'run.sh').read_bytes()))])
        car.put(c.v9/'launcher.sh', launcher)

        # navigation: the real script with synthetic lists
        tokens, lists = nav_build.values(
            {n: nav.sha1(d) for n, d in NEW.items()}, sorted(nav.NEW_FOLDERS), [len(d) for d in NEW.values()],
            {n: nav.sha1(d) for n, d in nav.OLD.items()}, sorted(nav.OLD_FOLDERS), [len(d) for d in nav.OLD.values()],
            nav.sha1(nav.ISO_DATA))
        for name, data in lists.items():
            (self.navdir/name).write_bytes(data)
        self.write_nav_script(nav_build.render(nav_build.script_text('navstyle.sh'), tokens))
        self.write_entry(nav.sha1(c.old), nav.sha1(c.new))

    def write_nav_script(self, script):
        c = self.car
        script = swap(script, [('SD=/net/mmx/fs/sda0\n', f'SD="{posix(c.sd)}"\n'),
                               ('MMX=/net/mmx\n', f'MMX="{posix(self.mmx)}"\n'),
                               ('SHA=/net/rcc/usr/bin/sha1sum\n', f'SHA="{posix(c.paths["SHA"])}"\n'),
                               ('RELEASE_APPROVED=0\n', 'RELEASE_APPROVED=1\n')])
        start = script.index('PATH=/proc/boot')
        script = script[:start] + f'PATH="{posix(c.bin)}"' + script[script.index('\n', start):]
        car.put(self.navdir/'navstyle.sh', script)

    def write_entry(self, old_sha, new_sha):
        c = self.car
        combined, command = package_combined.entry_scripts(
            (c.v9/'launcher.sh').read_bytes(), (self.navdir/'navstyle.sh').read_bytes(),
            old_sha, new_sha, SKIN_KIB, 'fixture')
        text = swap(combined.decode(), [
            ('SD=/net/mmx/fs/sda0\n', f'SD="{posix(c.sd)}"\n'),
            ('SHA=/net/rcc/usr/bin/sha1sum\n', f'SHA="{posix(c.paths["SHA"])}"\n'),
            ('IMG=/net/mmx/mnt/app/eso/hmi/lsd/Resources/skin3/images.mcf\n', 'IMG='+shlex.quote(posix(c.img))+'\n'),
            ('NAVCFG=/net/mmx/mnt/app/navigation/resources/app/sk/eu/version-cfg.txt\n',
             'NAVCFG='+shlex.quote(posix(self.target/'version-cfg.txt'))+'\n')])
        start = text.index('PATH=/proc/boot')
        text = text[:start] + f'PATH="{posix(c.bin)}"' + text[text.index('\n', start):]
        car.put(self.combined_dir/'combined.sh', text)
        entry = swap(command.decode(), [
            ('NEOUI_ONE_SCRIPT=/net/mmx/fs/sda0/mod/neoui/combined/combined.sh',
             'NEOUI_ONE_SCRIPT='+shlex.quote(posix(self.combined_dir/'combined.sh'))),
            ('/net/rcc/usr/bin/sha1sum', shlex.quote(posix(c.paths['SHA']))),
            (nav.sha1(combined), nav.sha1(text.encode()))])
        car.put(c.sd/'mod/command.sh', entry)

    # ---- driving ----
    def mark(self, *names):
        where = dict(INSTALL_V9_NOW=self.car.v9, RESTORE_V8=self.car.v9, INSTALL_NAV_NOW=self.navdir, RESTORE_NAV=self.navdir)
        for name, folder in where.items():
            (folder/name).unlink(missing_ok=True)
        for name in names:
            (where[name]/name).write_bytes(b'')

    def run_all(self, *markers):
        """Source mod/command.sh the way M.I.B. may, and require the one closing line."""
        self.mark(*markers)
        self.car.forget_renames()
        (self.root/'operations.log').unlink(missing_ok=True)
        wrapper = self.root/'source.sh'
        car.put(wrapper, f'PATH={shlex.quote(posix(self.car.bin))}\n. {shlex.quote(posix(self.sd/"mod/command.sh"))}\necho STILL_HERE\n')
        run = subprocess.run([car.SHELL, posix(wrapper)], env=self.car.env, text=True, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=car.TIMEOUT)
        self.output = run.stdout
        lines = run.stdout.strip().splitlines()
        self.assertEqual(lines[-1], 'STILL_HERE', run.stdout)
        return lines

    def final(self, expected, *markers):
        lines = self.run_all(*markers)
        self.assertEqual(lines[-2], 'NEOUI: FINAL '+expected, self.output)
        log = self.combined_dir/'combined.log'
        self.assertEqual(log.read_text().splitlines()[-1], lines[-2], self.output)
        return self.output

    def skin(self):
        data = self.car.img.read_bytes()
        return 'v8' if data == self.car.old else 'v9' if data == self.car.new else 'other'

    def folder(self):
        tree = nav.read_tree(self.target)
        for name, files, folders in (('old', nav.OLD, nav.OLD_FOLDERS), ('new', NEW, nav.NEW_FOLDERS)):
            if tree == (files, sorted(folders)):
                return name
        return 'missing' if tree is None else 'partial'

    def app_writes(self):
        # Paths contain spaces: the last argument starts at the last mention of the fake root.
        root, app = posix(self.root), posix(self.car.app)
        return [line for line in self.car.ops()
                if line.split()[0] in ('cp', 'mv', 'rm', 'mkdir', 'chmod', 'chown', 'mount')
                and root in line and line[line.rindex(root):].startswith(app)]

    def assert_unit_untouched(self, before):
        self.assertEqual(self.app_writes(), [], self.output)
        self.assertEqual(self.car.snapshot(self.car.app), before, self.output)


INSTALL = ('INSTALL_V9_NOW', 'INSTALL_NAV_NOW')
RESTORE = ('RESTORE_V8', 'RESTORE_NAV')


class Combined(Base):
    def test_install_order_then_rerun_then_restore(self):
        output = self.final('SKIN=INSTALLED NAV=INSTALLED', *INSTALL)
        self.assertEqual((self.skin(), self.folder()), ('v9', 'new'), output)
        self.assertEqual(nav.read_tree(self.fallback), (nav.OLD, sorted(nav.OLD_FOLDERS)))
        for line in ['END=CHECK_ONLY_COMPLETE ACTION=INSTALL', f'OTHER_INSTALLER_KIB={SKIN_KIB}',
                     'END=INSTALL_COMPLETED', 'RESULT=INSTALL_OK']:
            self.assertIn(line, output)
        ops = self.car.ops()
        first = lambda test: next(i for i, line in enumerate(ops) if test(line))
        nav_backup = first(lambda s: s.startswith('cp ') and '/navstyle/backup/eu/' in s)
        rw = first(lambda s: s == 'mount -uw '+posix(self.car.app))
        skin_rename = first(lambda s: s.startswith(f'mv {posix(self.car.paths["STAGE"])} '))
        nav_stage = first(lambda s: s.startswith('cp ') and '/sk/eu.neoui-stage/' in s)
        self.assertEqual(self.app_writes()[0], 'mount -uw '+posix(self.car.app))
        self.assertTrue(nav_backup < rw < skin_rename < nav_stage, ops)

        before = self.car.snapshot(self.car.app)
        self.final('SKIN=ALREADY_INSTALLED NAV=ALREADY_INSTALLED', *INSTALL)
        self.assert_unit_untouched(before)

        output = self.final('SKIN=RESTORED NAV=RESTORED', *RESTORE)
        self.assertEqual((self.skin(), self.folder()), ('v8', 'old'), output)
        before = self.car.snapshot(self.car.app)
        self.final('SKIN=ALREADY_ORIGINAL NAV=ALREADY_ORIGINAL', *RESTORE)
        self.assert_unit_untouched(before)
        self.final('SKIN=INSTALLED NAV=INSTALLED', *INSTALL)
        self.assertEqual((self.skin(), self.folder()), ('v9', 'new'))

    def test_no_marker_checks_both_and_writes_nothing(self):
        before = self.car.snapshot(self.car.app)
        output = self.final('SKIN=CHECK_OK NAV=CHECK_OK')
        self.assert_unit_untouched(before)
        self.assertIn(f'NAV_EXTRA_APP_KIB={SKIN_KIB}', output)

    def test_single_markers(self):
        cases = [(['INSTALL_V9_NOW'], 'SKIN=INSTALLED NAV=NOT_REQUESTED', ('v9', 'old')),
                 (['INSTALL_NAV_NOW'], 'SKIN=NOT_REQUESTED NAV=INSTALLED', ('v9', 'new')),
                 (['RESTORE_NAV'], 'SKIN=NOT_REQUESTED NAV=RESTORED', ('v9', 'old')),
                 (['RESTORE_V8'], 'SKIN=RESTORED NAV=NOT_REQUESTED', ('v8', 'old'))]
        for markers, line, state in cases:
            with self.subTest(markers=markers):
                self.final(line, *markers)
                self.assertEqual((self.skin(), self.folder()), state, self.output)

    def test_conflicting_markers_write_nothing(self):
        for markers in [('INSTALL_V9_NOW', 'RESTORE_V8'), ('INSTALL_NAV_NOW', 'RESTORE_NAV'),
                        ('INSTALL_V9_NOW', 'RESTORE_NAV'), ('INSTALL_NAV_NOW', 'RESTORE_V8'), INSTALL+RESTORE]:
            with self.subTest(markers=markers):
                self.reset()
                before = self.car.snapshot(self.car.app)
                output = self.final('SKIN=NOT_ATTEMPTED NAV=NOT_ATTEMPTED', *markers)
                self.assertIn('conflicting', output)
                self.assert_unit_untouched(before)

    def check_failure(self, line, prepare):
        self.reset()
        prepare()
        before = self.car.snapshot(self.car.app)
        self.final(line, *INSTALL)
        self.assert_unit_untouched(before)

    def test_skin_check_failures_write_nothing(self):
        c = lambda: self.car
        line = 'SKIN=CHECK_FAILED NAV=NOT_ATTEMPTED'
        cases = dict(
            unknown_skin=lambda: c().img.write_bytes(b'OTHER'),
            payload=lambda: (c().v9/'payloads/NeoUI_v9_skin3.mcf').write_bytes(b'BAD'),
            reference=lambda: (c().v9/'references/skin3_v3_payload_reference.mcf').unlink(),
            splash=lambda: c().splash.write_bytes(b'OTHER'),
            metadata=lambda: (c().skin/'info.txt').write_bytes(b'OTHER'),
            lock=lambda: (c().v9/'.run-lock').write_bytes(b''),
            stale_stage=lambda: c().paths['STAGE'].write_bytes(b'HALF'),
            persist=lambda: c().flag('persist_low'),
            sd_copy=lambda: c().flag('P_sd_copy_fail'))
        for name, prepare in cases.items():
            with self.subTest(name=name):
                self.check_failure(line, prepare)

    def test_navigation_check_failures_write_nothing(self):
        line = 'SKIN=NOT_ATTEMPTED NAV=CHECK_FAILED'
        cases = dict(
            iso=lambda: self.iso.write_bytes(b'map update'),
            payload=lambda: (self.navdir/'payload/images.cff').write_bytes(b'broken'),
            lists=lambda: (self.navdir/'new.sha1').write_bytes(b'x\n'),
            unknown_folder=lambda: (self.target/'unknown').write_bytes(b'x'),
            style_flag=lambda: (self.car.app/'navigation/LoadStylesFromSDCard').write_bytes(b''),
            kept_folder=lambda: (self.fallback.mkdir(parents=True), (self.fallback/'x').write_bytes(b'x')))
        for name, prepare in cases.items():
            with self.subTest(name=name):
                self.check_failure(line, prepare)

    def test_shared_check_failures_write_nothing(self):
        for flag in ['firmware_wrong', 'mu_wrong', 'app_low', 'sd_low']:
            with self.subTest(flag=flag):
                self.reset()
                before = self.car.snapshot(self.car.app)
                self.car.flag(flag)
                self.run_all(*INSTALL)
                self.assertRegex(self.output.strip().splitlines()[-2], 'FINAL SKIN=CHECK_FAILED NAV=', self.output)
                self.assert_unit_untouched(before)

    def test_damaged_entry_scripts_write_nothing(self):
        for name in ['launcher', 'navstyle', 'combined']:
            with self.subTest(name=name):
                self.reset()
                path = dict(launcher=self.car.v9/'launcher.sh', navstyle=self.navdir/'navstyle.sh',
                            combined=self.combined_dir/'combined.sh')[name]
                path.write_bytes(path.read_bytes()+b'\n')
                before = self.car.snapshot(self.car.app)
                self.mark(*INSTALL)
                if name == 'combined':
                    lines = self.run_all(*INSTALL)
                    self.assertEqual(lines[-2], 'NEOUI: FINAL SKIN=NOT_ATTEMPTED NAV=NOT_ATTEMPTED')
                else:
                    self.final('SKIN=NOT_ATTEMPTED NAV=NOT_ATTEMPTED', *INSTALL)
                self.assert_unit_untouched(before)

    def test_skin_install_failures_never_touch_navigation(self):
        flags = ['S_device_backup_fail', 'S_stage_copy_fail', 'S_stage_corrupt', 'S_chmod_fail', 'S_sync_before_rename_fail',
                 'S_signal_staging', 'S_rename_fail', 'S_rename_corrupt', 'S_final_hash_fail', 'S_rename_then_error',
                 'S_signal_after_rename', 'rw_fail', 'S_sd_copy_fail', 'ro_fail']
        for flag in flags:
            with self.subTest(flag=flag):
                self.reset()
                self.car.flag(flag)
                state = 'v9' if flag == 'ro_fail' else 'v8'
                self.final(f'SKIN=FAILED(skin_file_now={state}) NAV=NOT_ATTEMPTED', *INSTALL)
                self.assertEqual((self.skin(), self.folder()), (state, 'old'), self.output)
                self.assertFalse(self.fallback.exists())
                self.assertFalse(any('eu.neoui-stage' in line for line in self.car.ops()))

    def test_navigation_failures_keep_v9_and_a_rerun_completes(self):
        flags = ['nav_copy_fail', 'nav_copy_corrupt', 'nav_first_rename_fail', 'nav_rename_fail', 'nav_signal']
        for flag in flags:
            with self.subTest(flag=flag):
                self.reset()
                self.car.flag(flag)
                self.run_all(*INSTALL)
                line = self.output.strip().splitlines()[-2]
                self.assertEqual(line, 'NEOUI: FINAL SKIN=INSTALLED NAV=FAILED(nav_folder_version=10.0.1104)', self.output)
                self.assertIn('NAVIGATION FAILED. The skin on the unit is v9', self.output)
                self.assertEqual((self.skin(), self.folder()), ('v9', 'old'), self.output)
                self.car.unflag(flag)
                self.final('SKIN=ALREADY_INSTALLED NAV=INSTALLED', *INSTALL)
                self.assertEqual((self.skin(), self.folder()), ('v9', 'new'), self.output)

    def test_power_loss_during_navigation_then_rerun(self):
        self.car.flag('nav_power_loss')
        self.run_all(*INSTALL)
        self.assertEqual((self.skin(), self.folder()), ('v9', 'old'), self.output)
        self.car.unflag('nav_power_loss')
        # Only the navigation folder is left to do; the unfinished stage is rebuilt.
        self.final('SKIN=ALREADY_INSTALLED NAV=INSTALLED', *INSTALL)
        self.assertEqual((self.skin(), self.folder()), ('v9', 'new'), self.output)

    def test_restore_failures(self):
        self.final('SKIN=INSTALLED NAV=INSTALLED', *INSTALL)
        self.car.flag('S_stage_copy_fail')
        self.final('SKIN=FAILED(skin_file_now=v9) NAV=NOT_ATTEMPTED', *RESTORE)
        self.assertEqual((self.skin(), self.folder()), ('v9', 'new'), self.output)
        self.car.unflag('S_stage_copy_fail')
        (self.target/'version-cfg.txt').write_bytes(b'10.0.1300\n')
        before = self.car.snapshot(self.car.app)
        self.final('SKIN=NOT_ATTEMPTED NAV=CHECK_FAILED', *RESTORE)
        self.assert_unit_untouched(before)


class Package(Base):
    """The built package itself: checksums, markers, and a full run with its real files on a fake unit."""

    def setUp(self):
        if not package_combined.LATEST.is_file():
            self.skipTest('no combined package built')
        summary = json.loads(package_combined.LATEST.read_text())
        self.package = PROJECT/summary['package_directory']
        self.summary = summary
        super().setUp()

    def test_checksums_and_markers(self):
        listed = {}
        for line in (self.package/'SHA256SUMS').read_text().splitlines():
            digest, name = line.split('  ', 1)
            listed[name] = digest
        files = {p.relative_to(self.package).as_posix(): p for p in (self.package/'mod').rglob('*') if p.is_file()}
        self.assertEqual(sorted(listed), sorted(files))
        for name, path in files.items():
            self.assertEqual(package_car_run.digest(path), listed[name], name)
        for marker in package_combined.MARKERS:
            self.assertIn(marker, files)
        self.assertFalse([n for n in files if n.endswith(('RESTORE_V8', 'RESTORE_NAV'))])
        runner = (self.package/'mod/neoui/v9/run.sh').read_text()
        script = (self.package/'mod/neoui/navstyle/navstyle.sh').read_text()
        for text, gate in [(runner, 'RELEASE_APPROVED=1\n'), (runner, 'SKIN3_CONFIRMED=1\n'), (script, 'RELEASE_APPROVED=1\n')]:
            self.assertEqual(text.count(gate), 1)
        self.assertIn(nav.sha1((self.package/'mod/neoui/combined/combined.sh').read_bytes()),
                      (self.package/'mod/command.sh').read_text())

    def test_full_size_install_rerun_restore(self):
        c = self.car
        shutil.rmtree(c.sd/'mod')
        shutil.copytree(self.package/'mod', c.sd/'mod')
        self.navdir, self.combined_dir = c.sd/'mod/neoui/navstyle', c.sd/'mod/neoui/combined'
        root = PROJECT.parent
        v8 = (c.v9/'references/skin3_v8_payload_reference.mcf').read_bytes()
        v9 = (c.v9/'payloads/NeoUI_v9_skin3.mcf').read_bytes()
        anim = (c.v9/'references/splash_v8_reference.canim').read_bytes()
        c.old, c.new = v8, v9
        c.img.write_bytes(v8)
        c.splash.write_bytes(anim)
        stock = root/'app50_extract/lba0/eso/hmi/lsd/Resources/skin1'
        for name in ['images.res', 'viewhandler.zip', 'ambienceColorMap.res']:
            shutil.copyfile(stock/name, c.skin/name)
        info = root/'Complete initial SD Card Data/mod/images/SKG13_P4526/skin3/info.txt'
        if info.exists():
            shutil.copyfile(info, c.skin/'info.txt')
        else:
            import zipfile
            with zipfile.ZipFile(root/'M.I.B._More-Incredible-Bash-3.6.0.zip') as z:
                name = next(n for n in z.namelist() if n.replace('\\', '/').endswith('mod/images/SKG13_P4526/skin3/info.txt'))
                (c.skin/'info.txt').write_bytes(z.read(name))
        # the unit's navigation folder and map style ISO
        shutil.rmtree(self.target)
        shutil.copytree(nav_build.APP_EU, self.target)
        shutil.copyfile(self.target/'images.cff', self.target/nav_build.ORIGINAL_BACKUP)
        shutil.copyfile(PROJECT/'neoui_build/navpoi/style_A/eu/images.cff', self.target/'images.cff')
        shutil.copyfile(nav_build.ISO, self.iso)
        old_tree = nav.read_tree(self.target)
        new_tree = nav.read_tree(self.navdir/'payload')

        # Only device locations are redirected; the checksum chain is then rebuilt over the changed bytes.
        runner = c.v9/'run.sh'
        text = runner.read_text()
        text = swap(text, [('SD=/net/mmx/fs/sda0\n', 'SD='+shlex.quote(posix(c.sd))+'\n'),
                           ('APP=/net/mmx/mnt/app\n', 'APP='+shlex.quote(posix(c.app))+'\n'),
                           ('PERSIST=/net/mmx/mnt/persist\n', 'PERSIST='+shlex.quote(posix(c.persist))+'\n'),
                           ('SHA=/net/rcc/usr/bin/sha1sum\n', 'SHA='+shlex.quote(posix(c.paths['SHA']))+'\n'),
                           ('export PATH\n', 'PATH='+shlex.quote(posix(c.bin))+'\nexport PATH\n'+car.KSH_ALIASES)])
        old_runner_sha = nav.sha1(runner.read_bytes())
        car.put(runner, text)
        for key, path in [('S_IMG', c.img), ('S_STAGE', c.paths['STAGE'])]:
            c.env[key] = posix(path)
        launcher = swap((c.v9/'launcher.sh').read_text(), [
            ('SD=/net/mmx/fs/sda0\n', 'SD='+shlex.quote(posix(c.sd))+'\n'),
            ('SHA=/net/rcc/usr/bin/sha1sum\n', 'SHA='+shlex.quote(posix(c.paths['SHA']))+'\n'),
            (old_runner_sha, nav.sha1(runner.read_bytes()))])
        car.put(c.v9/'launcher.sh', launcher)
        script = swap((self.navdir/'navstyle.sh').read_text(), [('RELEASE_APPROVED=1\n', 'RELEASE_APPROVED=0\n')])
        self.write_nav_script(script)
        self.write_entry(nav.sha1(v8), nav.sha1(v9))
        self.assertEqual(self.summary['skin_app_kib'], SKIN_KIB)

        self.final('SKIN=INSTALLED NAV=INSTALLED', *INSTALL)
        self.assertEqual((c.img.read_bytes(), nav.read_tree(self.target), nav.read_tree(self.fallback)), (v9, new_tree, old_tree))
        self.final('SKIN=ALREADY_INSTALLED NAV=ALREADY_INSTALLED', *INSTALL)
        self.final('SKIN=RESTORED NAV=RESTORED', *RESTORE)
        self.assertEqual((c.img.read_bytes(), nav.read_tree(self.target), c.splash.read_bytes()), (v8, old_tree, anim))


def run_one(test_id):
    """One test method in its own process; every test uses its own fixture folder."""
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromName(test_id, sys.modules[__name__])
    result = unittest.TextTestRunner(stream=stream).run(suite)
    return test_id, result.wasSuccessful(), len(result.skipped), stream.getvalue()


def main():
    names = [f'{cls.__name__}.{name}' for cls in (Combined, Package)
             for name in unittest.defaultTestLoader.getTestCaseNames(cls)]
    names = [n for n in names if len(sys.argv) < 2 or sys.argv[1] in n]
    failed = skipped = 0
    with concurrent.futures.ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as pool:
        for future in concurrent.futures.as_completed([pool.submit(run_one, n) for n in names]):
            test_id, ok, skips, output = future.result()
            failed += not ok
            skipped += skips
            print(('ok   ' if ok else 'FAIL ') + test_id, flush=True)
            if not ok:
                print(output[-6000:], flush=True)
    print(f'TOTAL tests={len(names)} failed={failed} skipped={skipped}', flush=True)
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
