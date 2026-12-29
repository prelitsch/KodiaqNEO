"""PC tests for tools/nav_probe/copy.sh: fake unit tree, fake QNX tools, restricted PATH."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_nav_probe import BASH, DASH, KSH_ALIASES, posix, sha1

HERE = Path(__file__).resolve().parent
SCRIPT = (HERE / 'nav_probe' / 'copy.sh').read_text(encoding='utf-8')
COMMAND = (HERE / 'nav_probe' / 'copy_command.sh').read_text(encoding='utf-8')
EXPECTED_ISO = 'bfec02e6e77596ed7924d6a6df22b98bd268d30e'
SOURCES = {'3/navigation_styles_SK_EU.iso': b'iso-content' * 5000, '3/navigation_styles_SK_EU.txt': b'10.0.1104\n',
           'content.pkg': b'pkg' * 100, 'content.sig': b'sig' * 100, 'hashes.txt': b'hashes' * 100}
OK = 'NAV_COPY: RESULT=OK 5 files copied and verified'


class Unit:
    def __init__(self, root, missing=(), firmware='MHI2_ER_SKG13_P4526', free_kb=14000000, expected=None):
        self.root = Path(root)
        self.mmx = self.root / 'mmx'
        self.sd = self.mmx / 'fs' / 'sda0'
        self.bin = self.root / 'bin'
        self.out = self.sd / 'mod' / 'neoui' / 'navcopy'
        self.out.mkdir(parents=True)
        self.bin.mkdir()
        for name, data in SOURCES.items():
            self.put(f'mnt/navdb/database/eu/mapStyles/{name}', data)
        self.put('mnt/app/eso/bin/apps/pc', f'#!/bin/sh\ncase "$1" in *4) echo {firmware};; *) echo 1440;; esac\n'.encode(), True)
        self.tool('on', 'shift 2\n"$@"')
        self.tool('mount', 'exit 0')
        self.tool('df', f'echo "/dev/sda0t12  15618048  798776  {free_kb}  6%  /fs/sda0/"')
        self.tool('sha', 'out=$(/usr/bin/sha1sum "$1") || exit 1\necho "${out%% *}  $1"')
        for name in ('awk', 'cat', 'cp', 'ls', 'mkdir', 'rm', 'sync', 'sh'):
            self.tool(name, 'exit 0' if name == 'sync' else f'exec /usr/bin/{name} "$@"')
        for name in missing:
            (self.bin / name).unlink()
        script = SCRIPT
        for old, new in (('SD=/net/mmx/fs/sda0', f'SD="{posix(self.sd)}"'), ('MMX=/net/mmx\n', f'MMX="{posix(self.mmx)}"\n'),
                         ('SHA=/net/rcc/usr/bin/sha1sum', f'SHA="{posix(self.bin)}/sha"'),
                         (EXPECTED_ISO, expected or sha1(SOURCES['3/navigation_styles_SK_EU.iso']))):
            assert old in script
            script = script.replace(old, new)
        start = script.index('PATH=/proc/boot')
        end = script.index('\n', start)
        script = script[:start] + f'PATH="{posix(self.bin)}"' + script[end:]
        self.script = self.root / 'copy.sh'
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

    def snapshot(self):
        return {str(p.relative_to(self.mmx)): sha1(p.read_bytes()) for p in self.mmx.rglob('*')
                if p.is_file() and self.sd not in p.parents}

    def run(self, shell='bash'):
        wrapper = self.root / 'run.sh'
        prefix = KSH_ALIASES if shell == 'bash' else ''
        wrapper.write_bytes((prefix + f'. "{posix(self.script)}"\n').encode())
        command = [BASH, '--noprofile', '--norc', posix(wrapper)] if shell == 'bash' else [DASH, posix(wrapper)]
        return subprocess.run(command, capture_output=True, text=True, timeout=300)

    def copied(self, run=1):
        base = self.out / f'results_{run}' / 'mapStyles'
        return {p.relative_to(base).as_posix(): p.read_bytes() for p in base.rglob('*') if p.is_file()}


class NavCopyTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.temp.cleanup)

    def unit(self, **kwargs):
        return Unit(tempfile.mkdtemp(dir=self.temp.name), **kwargs)

    def run_unit(self, unit, shell='bash'):
        before = unit.snapshot()
        result = unit.run(shell)
        self.assertEqual(unit.snapshot(), before, 'unit tree changed')
        return result

    def failed(self, unit, text):
        result = self.run_unit(unit)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertNotIn('RESULT=OK', result.stdout)
        self.assertIn(text, result.stdout)
        self.assertIn('NAV_COPY: RESULT=FAILED', result.stdout.splitlines()[-1])
        return result

    def test_full_run_twice(self):
        for shell in ('bash', 'dash'):
            with self.subTest(shell=shell):
                unit = self.unit()
                for run in (1, 2):
                    result = self.run_unit(unit, shell)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(result.stderr, '')
                    self.assertIn(OK, result.stdout.splitlines()[-1])
                    self.assertIn('STEP=5/5', result.stdout)
                    self.assertIn('WARNINGS=0', result.stdout)
                    self.assertEqual(unit.copied(run), SOURCES)
                    sums = (unit.out / f'results_{run}' / 'SHA1SUMS').read_text().splitlines()
                    self.assertEqual(sums, [f'{sha1(d)}  mapStyles/{n}' for n, d in SOURCES.items()])
                    self.assertIn(OK, (unit.out / f'results_{run}' / 'copy.log').read_text())

    def test_changed_iso_is_reported_and_copied(self):
        unit = self.unit(expected=EXPECTED_ISO)
        result = self.run_unit(unit)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('WARNING ISO differs', result.stdout)
        self.assertEqual(unit.copied(), SOURCES)

    def test_not_enough_space(self):
        unit = self.unit(free_kb=20000)
        self.failed(unit, 'not enough free space')
        self.assertEqual(unit.copied(), {})

    def test_unreadable_space(self):
        unit = self.unit(free_kb='x')
        self.failed(unit, 'cannot determine SD free space')
        self.assertEqual(unit.copied(), {})

    def test_missing_source(self):
        unit = self.unit()
        (unit.mmx / 'mnt/navdb/database/eu/mapStyles/content.sig').unlink()
        self.failed(unit, '1 of 5 files not copied')
        self.assertEqual(set(unit.copied()), set(SOURCES) - {'content.sig'})

    def test_bad_copy_is_removed(self):
        unit = self.unit()
        unit.tool('cp', '/usr/bin/cp "$1" "$2"\necho extra >> "$2"')
        self.failed(unit, 'does not match; removed')
        self.assertEqual(unit.copied(), {})

    def test_failing_copy_is_removed(self):
        unit = self.unit()
        unit.tool('cp', 'echo part > "$2"\nexit 1')
        self.failed(unit, '5 of 5 files not copied')
        self.assertEqual(unit.copied(), {})

    def test_missing_required_command(self):
        for name in ('awk', 'cp', 'df', 'sha'):
            with self.subTest(missing=name):
                unit = self.unit(missing=(name,))
                self.failed(unit, 'missing command')
                self.assertEqual(list(unit.out.iterdir()), [])

    def test_wrong_firmware(self):
        unit = self.unit(firmware='OTHER')
        self.failed(unit, 'unsupported firmware')
        self.assertEqual(unit.copied(), {})

    def test_forbidden_commands_and_syntax(self):
        for text in (SCRIPT, COMMAND):
            code = '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('#'))
            self.assertNotRegex(code, r'\b(printf|rmdir|find|mv|chmod|chown)\b|\[\[')
            self.assertNotIn('\r', text)
        self.assertEqual(SCRIPT.count('mount -u'), 1)
        self.assertIn('mount -uw "$SD/"', SCRIPT)
        for name in ('copy.sh', 'copy_command.sh'):
            for shell in (BASH, DASH):
                subprocess.run([shell, '-n', posix(HERE / 'nav_probe' / name)], check=True)


if __name__ == '__main__':
    unittest.main()
