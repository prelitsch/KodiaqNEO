"""PC tests for tools/nav_sdtest/navtest.sh: fake unit and card, fake QNX tools, restricted PATH."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from build_nav_sdtest import ISO_SHA, script_text
from test_nav_probe import BASH, DASH, KSH_ALIASES, posix, sha1

SCRIPT = script_text('navtest.sh')
COMMAND = script_text('command.sh')
ISO_DATA = b'iso-content' * 1000
TREE = {'images.cff': b'new images' * 500, 'version-cfg.txt': b'10.0.9999\n',
        'pcconfig/zoomlevel_instance0.xml.gz': b'zoom', 'Font/a.ttf': b'font'}
FLAG = 'mnt/app/navigation/LoadStylesFromSDCard'


class Unit:
    def __init__(self, root, missing=(), firmware='MHI2_ER_SKG13_P4526', mu='1440', total=None, iso=ISO_DATA):
        self.root = Path(root)
        self.mmx = self.root / 'mmx'
        self.sd = self.mmx / 'fs' / 'sda0'
        self.bin = self.root / 'bin'
        self.dir = self.sd / 'mod' / 'neoui' / 'navtest'
        self.dir.mkdir(parents=True)
        self.bin.mkdir()
        (self.mmx / 'mnt/app/navigation').mkdir(parents=True)
        self.put('mnt/navdb/database/eu/mapStyles/3/navigation_styles_SK_EU.iso', iso)
        self.put('mnt/app/eso/bin/apps/pc', f'#!/bin/sh\ncase "$1" in *4) echo {firmware};; *) echo {mu};; esac\n'.encode(),
                 True)
        for name, data in TREE.items():
            self.put('fs/sda0/' + name, data)
        manifest = ''.join(f'{sha1(d)} {n}\n' for n, d in TREE.items()).encode()
        (self.dir / 'files.sha1').write_bytes(manifest)
        self.tool('on', 'shift 2\n"$@"')
        self.tool('mount', f'echo "$@" >> "{posix(self.root)}/mounts"')
        self.tool('sha', 'out=$(/usr/bin/sha1sum "$1") || exit 1\necho "${out%% *}  $1"')
        for name in ('cat', 'ls', 'rm', 'sync', 'sh'):
            self.tool(name, 'exit 0' if name == 'sync' else f'exec /usr/bin/{name} "$@"')
        for name in missing:
            (self.bin / name).unlink()
        script = SCRIPT
        for old, new in (('SD=/net/mmx/fs/sda0', f'SD="{posix(self.sd)}"'),
                         ('MMX=/net/mmx\n', f'MMX="{posix(self.mmx)}"\n'),
                         ('SHA=/net/rcc/usr/bin/sha1sum', f'SHA="{posix(self.bin)}/sha"'),
                         ('@ISO_SHA@', sha1(ISO_DATA)), ('@MANIFEST_SHA@', sha1(manifest)),
                         ('@TOTAL@', str(total or len(TREE)))):
            assert old in script, old
            script = script.replace(old, new)
        start = script.index('PATH=/proc/boot')
        end = script.index('\n', start)
        script = script[:start] + f'PATH="{posix(self.bin)}"' + script[end:]
        self.script = self.root / 'navtest.sh'
        self.script.write_bytes(script.encode())

    def put(self, relative, data, executable=False):
        path = self.mmx / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if executable:
            path.chmod(0o755)

    def tool(self, name, body):
        path = self.bin / name
        path.write_bytes(f'#!/bin/sh\n{body}\n'.encode())
        path.chmod(0o755)

    def mark(self, name):
        (self.dir / name).write_bytes(b'')

    def mounts(self):
        path = self.root / 'mounts'
        return path.read_text().splitlines() if path.exists() else []

    def snapshot(self):
        """Everything outside the card."""
        return {p.relative_to(self.mmx).as_posix(): sha1(p.read_bytes()) for p in self.mmx.rglob('*')
                if p.is_file() and self.sd not in p.parents}

    def run(self, shell='bash'):
        wrapper = self.root / 'run.sh'
        prefix = KSH_ALIASES if shell == 'bash' else ''
        wrapper.write_bytes((prefix + f'. "{posix(self.script)}"\n').encode())
        command = [BASH, '--noprofile', '--norc', posix(wrapper)] if shell == 'bash' else [DASH, posix(wrapper)]
        return subprocess.run(command, capture_output=True, text=True, timeout=300)


class NavSdTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.temp.cleanup)

    def unit(self, **kwargs):
        return Unit(tempfile.mkdtemp(dir=self.temp.name), **kwargs)

    def ok(self, unit, text, shell='bash', flag=None):
        before = unit.snapshot()
        result = unit.run(shell)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, '')
        self.assertIn('NAV_SDTEST: RESULT=' + text, result.stdout.splitlines()[-1])
        after = unit.snapshot()
        if flag == 'created':
            self.assertEqual(after, {**before, FLAG: sha1(b'')})
        elif flag == 'removed':
            self.assertEqual({**after, FLAG: before[FLAG]}, before)
            self.assertNotIn(FLAG, after)
        else:
            self.assertEqual(after, before)
        return result

    def failed(self, unit, text):
        before = unit.snapshot()
        result = unit.run()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('NAV_SDTEST: RESULT=FAILED', result.stdout.splitlines()[-1])
        self.assertIn(text, result.stdout)
        self.assertEqual(unit.snapshot(), before, 'unit changed by a failed run')
        return result

    def app_mounts(self, unit):
        return [line.split()[0] for line in unit.mounts() if line.endswith('/mnt/app')]

    def test_check_enable_disable(self):
        for shell in ('bash', 'dash'):
            with self.subTest(shell=shell):
                unit = self.unit()
                result = self.ok(unit, 'CHECK_OK', shell)
                self.assertIn(f'VERIFIED_FILES={len(TREE)}/{len(TREE)}', result.stdout)
                self.assertIn('flag=absent', result.stdout)
                self.assertEqual(unit.mounts(), [])
                unit.mark('ENABLE_NAV_SDTEST')
                self.ok(unit, 'ENABLED flag created', shell, 'created')
                self.assertEqual(self.app_mounts(unit), ['-uw', '-ur'])
                self.ok(unit, 'ENABLED flag was already present', shell)
                (unit.dir / 'ENABLE_NAV_SDTEST').unlink()
                self.assertIn('flag=present', self.ok(unit, 'CHECK_OK', shell).stdout)
                unit.mark('DISABLE_NAV_SDTEST')
                self.ok(unit, 'DISABLED flag removed', shell, 'removed')
                self.assertEqual(self.app_mounts(unit), ['-uw', '-ur'] * 2)
                self.ok(unit, 'DISABLED flag was already absent', shell)
                self.assertIn('RESULT=DISABLED', (unit.dir / 'navtest.log').read_text())

    def test_both_markers(self):
        unit = self.unit()
        unit.mark('ENABLE_NAV_SDTEST')
        unit.mark('DISABLE_NAV_SDTEST')
        self.failed(unit, 'both markers present')
        self.assertEqual(unit.mounts(), [])

    def test_damaged_or_missing_file(self):
        for damage in ('change', 'remove'):
            with self.subTest(damage=damage):
                unit = self.unit()
                unit.mark('ENABLE_NAV_SDTEST')
                path = unit.sd / 'images.cff'
                path.write_bytes(b'broken') if damage == 'change' else path.unlink()
                self.failed(unit, 'BAD_FILE=images.cff')
                self.assertEqual(unit.mounts(), [])

    def test_manifest_and_count(self):
        unit = self.unit(total=len(TREE) + 1)
        unit.mark('ENABLE_NAV_SDTEST')
        self.failed(unit, 'incomplete or damaged')
        unit = self.unit()
        with open(unit.dir / 'files.sha1', 'ab') as handle:
            handle.write(b'x\n')
        self.failed(unit, 'does not belong to this script')

    def test_changed_unit_iso(self):
        unit = self.unit(iso=b'updated')
        unit.mark('ENABLE_NAV_SDTEST')
        self.failed(unit, 'package is outdated')

    def test_wrong_firmware(self):
        for kwargs in ({'firmware': 'OTHER'}, {'mu': '1500'}):
            for marker in ('ENABLE_NAV_SDTEST', 'DISABLE_NAV_SDTEST'):
                with self.subTest(marker=marker, **kwargs):
                    unit = self.unit(**kwargs)
                    unit.put(FLAG, b'')
                    unit.mark(marker)
                    self.failed(unit, 'unsupported firmware')

    def test_unreadable_firmware(self):
        unit = self.unit(missing=('on',))
        unit.mark('ENABLE_NAV_SDTEST')
        self.failed(unit, 'firmware not verified')
        unit = self.unit(missing=('on',))
        unit.put(FLAG, b'')
        unit.mark('DISABLE_NAV_SDTEST')
        self.ok(unit, 'DISABLED flag removed', flag='removed')

    def test_disable_with_damaged_tree(self):
        unit = self.unit()
        unit.put(FLAG, b'')
        (unit.sd / 'images.cff').unlink()
        unit.mark('DISABLE_NAV_SDTEST')
        self.ok(unit, 'DISABLED flag removed', flag='removed')

    def test_remount_failures(self):
        unit = self.unit()
        unit.mark('ENABLE_NAV_SDTEST')
        unit.tool('mount', 'exit 1')
        self.failed(unit, 'cannot remount application writable')
        unit = self.unit()
        unit.mark('ENABLE_NAV_SDTEST')
        unit.tool('mount', 'case "$1" in -ur) exit 1;; esac')
        result = unit.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn('CRITICAL=APP_REMOUNT_RO_FAILED', result.stdout)
        self.assertIn('flag created, but application left writable', result.stdout)

    def test_flag_cannot_be_removed(self):
        unit = self.unit()
        unit.put(FLAG, b'')
        unit.mark('DISABLE_NAV_SDTEST')
        unit.tool('rm', 'case "$1" in *LoadStyles*) exit 1;; esac\nexec /usr/bin/rm "$@"')
        self.failed(unit, 'flag could not be removed')

    def test_missing_command(self):
        for name in ('cat', 'rm', 'mount', 'sha'):
            with self.subTest(missing=name):
                unit = self.unit(missing=(name,))
                unit.mark('ENABLE_NAV_SDTEST')
                self.failed(unit, 'missing command')

    def test_read_only_card(self):
        unit = self.unit()
        probe_dir = posix(unit.dir)
        unit.script.write_bytes(unit.script.read_bytes().replace(
            b'PROBE="$DIR/.probe-$$"', b'PROBE="$DIR/ro/.probe-$$"'))
        unit.tool('mount', f'echo "$@" >> "{posix(unit.root)}/mounts"\n/usr/bin/mkdir "{probe_dir}/ro"')
        self.ok(unit, 'CHECK_OK')
        self.assertEqual(len(unit.mounts()), 1)
        self.assertTrue(unit.mounts()[0].startswith('-uw ') and unit.mounts()[0].endswith('/sda0/'))

    def test_launcher(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'command.sh'
            path.write_bytes(COMMAND.replace('/net/mmx/fs/sda0', posix(temp)).encode())
            run = subprocess.run([BASH, '-c', f'. "{posix(path)}"; echo STILL_HERE'], capture_output=True, text=True)
            self.assertIn('navtest.sh missing', run.stdout)
            self.assertIn('STILL_HERE', run.stdout)

    def test_forbidden_commands_and_syntax(self):
        for text in (SCRIPT, COMMAND):
            code = '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('#'))
            self.assertNotRegex(code, r'\b(printf|rmdir|find|mv|cp|chmod|chown|mkdir|touch)\b|\[\[')
            self.assertNotIn('\r', text)
            for shell in (BASH, DASH):
                subprocess.run([shell, '-n', '-c', text], check=True)
        self.assertEqual(SCRIPT.count('mount -uw "$APP"'), 2)
        self.assertEqual(SCRIPT.count('rm "$FLAG"'), 1)
        self.assertEqual(SCRIPT.count('> "$FLAG"'), 1)


class PackageTest(unittest.TestCase):
    """The built package itself, run end to end against a fake unit."""

    def test_real_package(self):
        package = Path(__file__).resolve().parents[1] / 'neoui_build' / 'nav_sdtest' / 'SD'
        self.assertFalse([p for p in package.rglob('*') if p.name.endswith('_NAV_SDTEST')], 'package must be locked')
        iso = (Path(__file__).resolve().parents[1]
               / 'neoui_workspace/nav_iso/mapStyles/3/navigation_styles_SK_EU.iso').read_bytes()
        self.assertEqual(sha1(iso), ISO_SHA)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            unit = Unit(temp, iso=iso)
            import shutil
            shutil.rmtree(unit.sd)
            shutil.copytree(package, unit.sd)
            script = (package / 'mod/neoui/navtest/navtest.sh').read_text()
            script = script.replace('SD=/net/mmx/fs/sda0', f'SD="{posix(unit.sd)}"')
            script = script.replace('MMX=/net/mmx\n', f'MMX="{posix(unit.mmx)}"\n')
            script = script.replace('SHA=/net/rcc/usr/bin/sha1sum', f'SHA="{posix(unit.bin)}/sha"')
            start = script.index('PATH=/proc/boot')
            script = script[:start] + f'PATH="{posix(unit.bin)}"' + script[script.index('\n', start):]
            unit.script.write_bytes(script.encode())
            unit.mark('ENABLE_NAV_SDTEST')
            result = unit.run()
            self.assertEqual(result.returncode, 0, result.stdout[-3000:] + result.stderr)
            self.assertIn('VERIFIED_FILES=208/208', result.stdout)
            self.assertIn('RESULT=ENABLED', result.stdout.splitlines()[-1])


if __name__ == '__main__':
    unittest.main()
