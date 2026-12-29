"""PC tests for tools/nav_install/navstyle.sh: fake unit and card, fake QNX tools, restricted PATH.

Every tool that changes the unit is counted, so a failure, a signal or a power cut can be placed
at each single step. Runs under git bash (with ksh's aliases) and dash.
"""
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True

import build_nav_install as build_tool  # noqa: E402
from test_nav_probe import BASH, DASH, KSH_ALIASES, posix  # noqa: E402

SCRIPT = build_tool.script_text('navstyle.sh')
COMMAND = build_tool.script_text('command.sh')
ISO_DATA = b'iso-content' * 100
ZOOM = 'pcconfig/zoomlevel_instance0.xml.gz'
OLD = {'images.cff': b'v6 images', 'images.cff.neoui-original-before-v6': b'factory images',
       'version-cfg.txt': b'10.0.1104\n', ZOOM: b'zoom'}
NEW = {'images.cff': b'new badges', 'version-cfg.txt': b'10.0.1214\n', ZOOM: b'zoom', 'Font/a.ttf': b'font'}
OLD_FOLDERS = ['pcconfig', 'res']
NEW_FOLDERS = ['Font', 'pcconfig']
APPDIR = 'mmx/mnt/app'
TARGET = APPDIR + '/navigation/resources/app/sk/eu'
STAGE = TARGET + '.neoui-stage'
KEEP = APPDIR + '/navigation/neoui_navstyle'
FALLBACK = KEEP + '/eu.before'
REMOVED = KEEP + '/eu.removed'
ISO_PATH = 'mmx/mnt/navdb/database/eu/mapStyles/3/navigation_styles_SK_EU.iso'


def sha1(data):
    return hashlib.sha1(data).hexdigest()


def write_tree(root, files, folders):
    for folder in folders:
        (root / folder).mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(data)


def read_tree(root):
    """(files, folders), or None when the folder is missing."""
    if not root.is_dir():
        return None
    files = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}
    return files, sorted(p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_dir())


class Unit:
    def __init__(self, root, approved=True, firmware='MHI2_ER_SKG13_P4526', mu='1440', free=200000,
                 sd_free=5000000, new=NEW, old=OLD, new_folders=NEW_FOLDERS, old_folders=OLD_FOLDERS,
                 iso=ISO_DATA):
        self.root = Path(root)
        self.sd = self.root / 'mmx/fs/sda0'
        self.dir = self.sd / 'mod/neoui/navstyle'
        self.bin = self.root / 'bin'
        self.dir.mkdir(parents=True)
        self.bin.mkdir()
        self.new, self.old = (new, sorted(new_folders)), (old, sorted(old_folders))
        write_tree(self.root / TARGET, old, old_folders)
        write_tree(self.dir / 'payload', new, new_folders)
        self.put(ISO_PATH, iso)
        self.put(APPDIR + '/eso/bin/apps/pc',
                 f'#!/bin/sh\ncase "$1" in *4) echo {firmware};; *) echo {mu};; esac\n'.encode(), True)
        tokens, lists = build_tool.values(
            {n: sha1(d) for n, d in new.items()}, self.new[1], [len(d) for d in new.values()],
            {n: sha1(d) for n, d in old.items()}, self.old[1], [len(d) for d in old.values()], sha1(ISO_DATA))
        for name, data in lists.items():
            (self.dir / name).write_bytes(data)
        self.tools(free, sd_free)
        script = build_tool.render(SCRIPT, tokens)
        unit = posix(self.root)
        swaps = [('SD=/net/mmx/fs/sda0\n', f'SD="{unit}/mmx/fs/sda0"\n'),
                 ('MMX=/net/mmx\n', f'MMX="{unit}/mmx"\n'),
                 ('SHA=/net/rcc/usr/bin/sha1sum\n', f'SHA="{unit}/bin/sha"\n')]
        if approved:
            swaps.append(('RELEASE_APPROVED=0\n', 'RELEASE_APPROVED=1\n'))
        for old_text, new_text in swaps:
            assert script.count(old_text) == 1, old_text
            script = script.replace(old_text, new_text)
        start = script.index('PATH=/proc/boot')
        end = script.index('\n', start)
        script = script[:start] + f'PATH="{unit}/bin"' + script[end:]
        self.script = self.dir / 'navstyle.sh'
        self.script.write_bytes(script.encode())

    def put(self, relative, data, executable=False):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if executable:
            path.chmod(0o755)

    def tool(self, name, body):
        path = self.bin / name
        path.write_bytes(f'#!/bin/sh\n{body}\n'.encode())
        path.chmod(0o755)

    def gated(self, name, real):
        """A tool whose calls on the unit are numbered and can be made to go wrong."""
        unit = posix(self.root)
        self.tool(name, f'''R="{unit}"
real() {{
{real}
}}
ON=0
LAST=
for A in "$@"; do LAST=$A; done
case "$LAST" in "$R/mmx/mnt/"*) ON=1;; esac
[ {name} = sync ] && [ -f "$R/rw" ] && ON=1
if [ $ON = 1 ]; then
    [ ! -f "$R/dead" ] || exit 1
    echo "{name} $*" >> "$R/ops"
    if [ -f "$R/fault" ]; then
        read KIND AT < "$R/fault"
        N=$(/usr/bin/wc -l < "$R/ops")
        if [ "$N" -eq "$AT" ]; then
            case $KIND in
                fail) exit 1;;
                cut) : > "$R/dead"; [ {name} = cp ] && /usr/bin/head -c 2 "$1" > "$2"; exit 1;;
                term) real "$@"; kill -TERM $PPID; exit 0;;
            esac
        fi
    fi
fi
real "$@"''')

    def tools(self, free, sd_free):
        unit = posix(self.root)
        self.gated('cp', '/usr/bin/cp "$@"')
        self.gated('mv', '/usr/bin/mv "$@"')
        self.gated('rm', '/usr/bin/rm "$@"')
        self.gated('mkdir', '/usr/bin/mkdir "$@"')
        self.gated('chmod', 'return 0')
        self.gated('sync', 'return 0')
        self.gated('mount', f'''echo "$*" >> "$R/mounts"
case "$*" in
    "-uw $R/mmx/mnt/app") : > "$R/rw";;
    "-ur $R/mmx/mnt/app") /usr/bin/rm -f "$R/rw";;
esac''')
        self.tool('on', 'shift 2\n"$@"')
        self.tool('cat', 'exec /usr/bin/cat "$@"')
        self.tool('awk', 'exec /usr/bin/awk "$@"')
        self.tool('sha', 'out=$(/usr/bin/sha1sum "$1") || exit 1\necho "${out%% *}  $1"')
        self.tool('df', f'''echo 'Filesystem 1K-blocks Used Available Use% Mounted on'
case "$2" in
    */fs/sda0) echo '/dev/sda0t12 15618048 1 {sd_free} 6% /fs/sda0/';;
    *) echo '/dev/mnand0t177 1404880 1203083 {free} 86% /mnt/app/';;
esac''')
        # NTFS has no Unix owners or modes: report the unit's 777 root:root, or an odd one on request.
        self.tool('ls', f'''if [ "$1" = -ldn ]; then
    T=-; [ -d "$2" ] && T=d
    M=rwxrwxrwx
    if [ -f "{unit}/odd_mode" ]; then case "$2" in *"$(/usr/bin/cat "{unit}/odd_mode")") M=rw-r--r--;; esac; fi
    echo "$T$M 1 0 0 1 Jan 01 00:00 $2"
    exit 0
fi
exec /usr/bin/ls "$@"''')

    # ---- driving ----
    def mark(self, *names):
        for marker in ('INSTALL_NAV_NOW', 'RESTORE_NAV'):
            (self.dir / marker).unlink(missing_ok=True)
        for name in names:
            (self.dir / name).write_bytes(b'')

    def fault(self, kind=None, at=0):
        for name in ('ops', 'dead', 'fault', 'rw', 'mounts'):
            (self.root / name).unlink(missing_ok=True)
        if kind:
            (self.root / 'fault').write_bytes(f'{kind} {at}\n'.encode())

    def run(self, shell='bash', entry='auto', env=''):
        wrapper = self.root / 'wrapper.sh'
        prefix = KSH_ALIASES if shell == 'bash' else ''
        wrapper.write_bytes((prefix + f'{env}\nset -- {entry}\n. "{posix(self.script)}"\n').encode())
        command = [BASH, '--noprofile', '--norc', posix(wrapper)] if shell == 'bash' else [DASH, posix(wrapper)]
        return subprocess.run(command, capture_output=True, text=True, timeout=600)

    def ops(self):
        path = self.root / 'ops'
        return path.read_text().splitlines() if path.exists() else []

    def state(self, relative=TARGET):
        tree = read_tree(self.root / relative)
        if tree is None:
            return 'missing'
        for name, expected in (('old', self.old), ('new', self.new)):
            if tree == (expected[0], expected[1]):
                return name
        return 'partial'

    def app(self):
        return read_tree(self.root / APPDIR / 'navigation')

    def install(self, shell='bash'):
        self.fault()
        self.mark('INSTALL_NAV_NOW')
        return self.run(shell)

    def restore(self, shell='bash'):
        self.fault()
        self.mark('RESTORE_NAV')
        return self.run(shell)


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.temp.cleanup)

    def unit(self, **kwargs):
        return Unit(tempfile.mkdtemp(dir=self.temp.name), **kwargs)

    def result(self, run, text, code=0):
        output = run.stdout + run.stderr
        self.assertEqual(run.returncode, code, output)
        self.assertIn('NEOUI_NAV: RESULT=' + text, run.stdout.strip().splitlines()[-1], output)
        return run

    def untouched(self, unit, run, text):
        """A failed run that wrote nothing on the unit."""
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn(text, run.stdout)
        self.assertIn('NEOUI_NAV: RESULT=FAILED', run.stdout)
        self.assertEqual(unit.ops(), [])


class Behaviour(Base):
    def test_check_install_restore_reinstall(self):
        for shell in ('bash', 'dash'):
            with self.subTest(shell=shell):
                unit = self.unit()
                before = unit.app()
                unit.fault()
                run = self.result(unit.run(shell), 'CHECK_OK ACTION=CHECK')
                self.assertEqual(run.stderr, '')
                self.assertEqual((unit.ops(), unit.app()), ([], before))
                self.assertEqual(read_tree(unit.dir / 'backup/eu'), (OLD, sorted(OLD_FOLDERS)))
                unit.mark('INSTALL_NAV_NOW')
                self.result(unit.run(shell, 'check'), 'CHECK_OK ACTION=INSTALL')
                self.assertEqual((unit.ops(), unit.app()), ([], before))
                run = self.result(unit.run(shell, 'install'), 'INSTALL_OK')
                self.assertEqual(run.stderr, '')
                self.assertEqual((unit.state(), unit.state(FALLBACK), unit.state(STAGE)), ('new', 'old', 'missing'))
                self.assertFalse((unit.root / 'rw').exists())
                # version-cfg.txt is the last file written into the stage
                copies = [o for o in unit.ops() if o.startswith('cp ')]
                self.assertTrue(copies[-1].endswith('eu.neoui-stage/version-cfg.txt'), copies)
                unit.fault()
                self.result(unit.run(shell), 'ALREADY_INSTALLED')
                self.assertEqual(unit.ops(), [])
                self.result(unit.restore(shell), 'RESTORE_OK')
                self.assertEqual((unit.state(), unit.state(FALLBACK), unit.state(REMOVED)), ('old', 'missing', 'new'))
                self.assertFalse((unit.root / 'rw').exists())
                unit.fault()
                self.result(unit.run(shell), 'ALREADY_ORIGINAL')
                self.assertEqual(unit.ops(), [])
                self.result(unit.install(shell), 'INSTALL_OK')
                self.assertEqual((unit.state(), unit.state(FALLBACK), unit.state(REMOVED)), ('new', 'old', 'missing'))
                log = (unit.dir / 'navstyle.log').read_text()
                self.assertEqual(log.count('SESSION BEGIN'), 7)

    def test_locked_and_markers(self):
        unit = self.unit(approved=False)
        unit.fault()
        self.result(unit.run(), 'CHECK_OK ACTION=CHECK')
        for marker, entry in (('INSTALL_NAV_NOW', 'auto'), ('INSTALL_NAV_NOW', 'check'), ('RESTORE_NAV', 'auto')):
            unit.mark(marker)
            run = unit.run(entry=entry)
            if marker == 'RESTORE_NAV':
                self.result(run, 'ALREADY_ORIGINAL')
                self.assertEqual(unit.ops(), [])
            else:
                self.untouched(unit, run, 'RELEASE_LOCKED')
        unit = self.unit()
        unit.fault()
        unit.mark('INSTALL_NAV_NOW', 'RESTORE_NAV')
        self.untouched(unit, unit.run(), 'both INSTALL_NAV_NOW and RESTORE_NAV')
        for entry, marker in (('install', 'RESTORE_NAV'), ('restore', 'INSTALL_NAV_NOW'), ('install', None)):
            unit.mark(*([marker] if marker else []))
            self.untouched(unit, unit.run(entry=entry), 'needs the')
        run = unit.run(entry='wipe')
        self.assertEqual((run.returncode, unit.ops()), (1, []))

    def refuse(self, text, prepare, marker='INSTALL_NAV_NOW', **kwargs):
        unit = self.unit(**kwargs)
        prepare(unit)
        before = unit.app()
        unit.fault()
        unit.mark(marker)
        self.untouched(unit, unit.run(), text)
        self.assertEqual(unit.app(), before)
        return unit

    def test_prechecks_refuse(self):
        def none(unit):
            pass
        self.refuse('unsupported firmware', none, firmware='OTHER')
        self.refuse('unsupported firmware', none, mu='1500')
        self.refuse('ISO is missing or changed', none, iso=b'map update')
        self.refuse('insufficient application space', none, free=1000)
        self.refuse('insufficient SD card space', none, sd_free=10)
        self.refuse('SD payload incomplete', lambda u: (u.dir / 'payload/images.cff').write_bytes(b'broken'))
        self.refuse('SD payload incomplete', lambda u: (u.dir / 'payload/Font/a.ttf').unlink())
        self.refuse('SD payload incomplete', lambda u: (u.dir / 'payload/extra').write_bytes(b'x'))
        self.refuse('file lists missing', lambda u: (u.dir / 'new.sha1').write_bytes(b'x\n'))
        self.refuse('test flag', lambda u: u.put(APPDIR + '/navigation/LoadStylesFromSDCard', b''))
        for change in (lambda u: u.put(TARGET + '/images.cff', b'other'),
                       lambda u: u.put(TARGET + '/unknown', b'x'),
                       lambda u: u.put(TARGET + '/.hidden', b'x'),
                       lambda u: (u.root / TARGET / 'res').rmdir(),
                       lambda u: u.put(TARGET + '/version-cfg.txt', b'10.0.9000\n'),
                       lambda u: (u.root / 'odd_mode').write_bytes(b'images.cff')):
            self.refuse('not the expected previous folder', change)
        self.refuse('already kept', lambda u: u.put(FALLBACK + '/x', b'x'))

    def test_extra_space_of_another_installer(self):
        unit = self.unit(free=60000)
        unit.fault()
        unit.mark('INSTALL_NAV_NOW')
        self.result(unit.run(entry='check'), 'CHECK_OK')
        self.untouched(unit, unit.run(entry='check', env='NAV_EXTRA_APP_KIB=30000'), 'insufficient application')

    def test_leftover_stage_is_replaced(self):
        unit = self.unit()
        unit.put(STAGE + '/images.cff', b'half')
        self.result(unit.install(), 'INSTALL_OK')
        self.assertEqual((unit.state(), unit.state(STAGE)), ('new', 'missing'))

    def test_restore_from_card(self):
        for damage in ('remove', 'change'):
            with self.subTest(damage=damage):
                unit = self.unit()
                self.result(unit.install(), 'INSTALL_OK')
                if damage == 'remove':
                    shutil.rmtree(unit.root / FALLBACK)
                else:
                    unit.put(FALLBACK + '/images.cff', b'rot')
                run = self.result(unit.restore(), 'RESTORE_OK')
                self.assertIn('RESTORE_SOURCE=card', run.stdout)
                self.assertEqual((unit.state(), unit.state(STAGE)), ('old', 'missing'))

    def test_restore_damaged_own_folder_but_not_foreign(self):
        unit = self.unit()
        self.result(unit.install(), 'INSTALL_OK')
        unit.put(TARGET + '/images.cff', b'rot')
        self.result(unit.restore(), 'RESTORE_OK')
        self.assertEqual(unit.state(), 'old')
        unit = self.unit()
        self.result(unit.install(), 'INSTALL_OK')
        unit.put(TARGET + '/version-cfg.txt', b'10.0.1300\n')
        before = unit.app()
        unit.fault()
        unit.mark('RESTORE_NAV')
        self.untouched(unit, unit.run(), 'not one this package installed')
        self.assertEqual(unit.app(), before)

    def test_restore_without_any_source(self):
        unit = self.unit()
        self.result(unit.install(), 'INSTALL_OK')
        shutil.rmtree(unit.root / FALLBACK)
        shutil.rmtree(unit.dir / 'backup')
        unit.fault()
        unit.mark('RESTORE_NAV')
        self.untouched(unit, unit.run(), 'neither the kept folder nor the SD backup')
        self.assertEqual(unit.state(), 'new')

    def test_launcher(self):
        unit = self.unit()
        rendered = build_tool.render(COMMAND, {'SCRIPT_SHA': sha1(unit.script.read_bytes())})
        rendered = rendered.replace('/net/mmx/fs/sda0', posix(unit.sd)).replace(
            '/net/rcc/usr/bin/sha1sum', posix(unit.bin / 'sha'))
        launcher = unit.root / 'command.sh'
        launcher.write_bytes(rendered.encode())
        wrapper = unit.root / 'source.sh'
        wrapper.write_bytes(f'PATH="{posix(unit.bin)}:/usr/bin"\n. "{posix(launcher)}"\necho STILL_HERE\n'.encode())
        run = subprocess.run([DASH, posix(wrapper)], capture_output=True, text=True, timeout=600)
        self.assertIn('RESULT=CHECK_OK', run.stdout, run.stdout + run.stderr)
        self.assertIn('STILL_HERE', run.stdout)
        unit.script.write_bytes(unit.script.read_bytes() + b'\n')
        run = subprocess.run([DASH, posix(wrapper)], capture_output=True, text=True, timeout=600)
        self.assertIn('missing or damaged', run.stdout)
        self.assertIn('STILL_HERE', run.stdout)

    def test_syntax(self):
        for name in ('navstyle.sh', 'command.sh'):
            for shell in (BASH, DASH):
                subprocess.run([shell, '-n', posix(build_tool.HERE / 'nav_install' / name)], check=True)


class EveryStep(Base):
    """One fault at each numbered step on the unit."""

    def scenario(self, name, shell):
        unit = self.unit()
        if name != 'install':
            run = unit.install(shell)
            assert run.returncode == 0, run.stdout + run.stderr
            if name == 'restore-card':
                shutil.rmtree(unit.root / FALLBACK)
                unit.mark()
                unit.fault()
        unit.mark('INSTALL_NAV_NOW' if name == 'install' else 'RESTORE_NAV')
        return unit

    def steps(self, name, shell):
        unit = self.scenario(name, shell)
        unit.fault()
        run = unit.run(shell)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return unit.ops()

    def one(self, name, shell, kind, at, step):
        where = f'{name} {shell} {kind} at {at}: {step}'
        unit = self.scenario(name, shell)
        unit.fault(kind, at)
        run = unit.run(shell)
        output = where + '\n' + run.stdout + run.stderr
        start, goal = ('old', 'new') if name == 'install' else ('new', 'old')
        state = unit.state()
        # Never a half-written style folder where navigation looks.
        self.assertIn(state, (start, goal, 'missing'), output)
        # The previous folder is never lost.
        if name != 'restore-card':
            self.assertIn('old', (state, unit.state(FALLBACK)), output)
        else:
            self.assertEqual(read_tree(unit.dir / 'backup/eu'), (OLD, sorted(OLD_FOLDERS)), output)
        if kind != 'cut':
            self.assertNotEqual(state, 'missing', output)
            if not (step.startswith('mount -ur') and kind == 'fail'):
                self.assertFalse((unit.root / 'rw').exists(), 'application left writable: ' + output)
        if run.returncode == 0 and kind != 'cut':
            self.assertEqual(state, goal, output)
        # The next run with the restore marker always gets the previous folder back.
        again = unit.restore(shell)
        self.assertEqual(again.returncode, 0, output + '\nRESTORE\n' + again.stdout + again.stderr)
        self.assertEqual(unit.state(), 'old', output + '\nRESTORE\n' + again.stdout)
        # And a later install still works.
        if unit.state(FALLBACK) == 'missing':
            later = unit.install(shell)
            self.assertEqual(later.returncode, 0, output + '\nREINSTALL\n' + later.stdout + later.stderr)
            self.assertEqual(unit.state(), 'new', output)

    def sweep(self, name, shell, kinds):
        steps = self.steps(name, shell)
        self.assertGreater(len(steps), 4)
        cases = [(name, shell, kind, at, step) for kind in kinds for at, step in enumerate(steps, 1)]
        with ThreadPoolExecutor(8) as pool:
            for future in [pool.submit(self.one, *case) for case in cases]:
                future.result()
        print(f'\n{name} {shell}: {len(steps)} steps x {"/".join(kinds)} = {len(cases)} cases passed', flush=True)

    def test_install_bash(self):
        self.sweep('install', 'bash', ('fail', 'term', 'cut'))

    def test_install_dash(self):
        self.sweep('install', 'dash', ('fail', 'term', 'cut'))

    def test_restore_bash(self):
        self.sweep('restore', 'bash', ('fail', 'term', 'cut'))

    def test_restore_dash(self):
        self.sweep('restore', 'dash', ('cut',))

    def test_restore_card_bash(self):
        self.sweep('restore-card', 'bash', ('fail', 'term', 'cut'))

    def test_restore_card_dash(self):
        self.sweep('restore-card', 'dash', ('cut',))


@unittest.skipUnless((build_tool.PROJECT / 'neoui_build/navpoi/style_A/eu/images.cff').is_file(),
                     'v6 images.cff not available')
class RealTrees(Base):
    def test_full_size_rehearsal(self):
        source = build_tool.images_dir()
        new, new_folders = build_tool.new_tree(source)
        old = {p.relative_to(build_tool.APP_EU).as_posix(): p.read_bytes()
               for p in build_tool.APP_EU.rglob('*') if p.is_file()}
        old_folders = [p.relative_to(build_tool.APP_EU).as_posix() for p in build_tool.APP_EU.rglob('*') if p.is_dir()]
        old[build_tool.ORIGINAL_BACKUP] = old['images.cff']
        old['images.cff'] = (build_tool.PROJECT / 'neoui_build/navpoi/style_A/eu/images.cff').read_bytes()
        self.assertEqual({n: (sha1(d), len(d)) for n, d in old.items()}, build_tool.old_tree()[0])
        unit = self.unit(new=new, new_folders=new_folders, old=old, old_folders=old_folders)
        self.result(unit.install(), 'INSTALL_OK')
        self.assertEqual((unit.state(), unit.state(FALLBACK)), ('new', 'old'))
        self.result(unit.restore(), 'RESTORE_OK')
        self.assertEqual(unit.state(), 'old')


if __name__ == '__main__':
    unittest.main(verbosity=2)
