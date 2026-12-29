"""PC tests for tools/nav_probe: fake unit tree, fake QNX tools, restricted PATH."""
import hashlib
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROBE = (HERE / 'nav_probe' / 'probe.sh').read_text(encoding='utf-8')
COMMAND = (HERE / 'nav_probe' / 'command.sh').read_text(encoding='utf-8')
GIT = Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Git'
BASH = str(GIT / 'usr' / 'bin' / 'bash.exe') if os.name == 'nt' else shutil.which('bash')
DASH = str(GIT / 'usr' / 'bin' / 'dash.exe') if os.name == 'nt' else shutil.which('dash')
# The unit's /bin/sh is ksh, which predefines these aliases; bash does not.
KSH_ALIASES = 'shopt -s expand_aliases\n' + ''.join(f"alias {n}='{v}'\n" for n, v in {
    'autoload': 'typeset -fu', 'functions': 'typeset -f', 'hash': 'alias -t --', 'history': 'fc -l',
    'integer': 'typeset -i', 'local': 'typeset', 'login': 'exec login', 'nohup': 'nohup ',
    'r': 'fc -e -', 'stop': 'kill -STOP', 'type': 'whence -v'}.items())


def posix(path):
    text = Path(path).resolve().as_posix()
    return f'/{text[0].lower()}{text[2:]}' if len(text) > 1 and text[1] == ':' else text


def sha1(data):
    return hashlib.sha1(data).hexdigest()


class Unit:
    def __init__(self, root, missing=(), firmware='MHI2_ER_SKG13_P4526', tool_exit=None):
        self.root = Path(root)
        self.mmx = self.root / 'mmx'
        self.sd = self.mmx / 'fs' / 'sda0'
        self.bin = self.root / 'bin'
        (self.sd / 'mod' / 'neoui' / 'navprobe').mkdir(parents=True)
        self.bin.mkdir()
        self.original = b'installed-images' * 100
        self.styles = b'style-images' * 200
        nav = 'mnt/app/navigation/resources'
        self.put(f'{nav}/app/sk/eu/images.cff', self.original)
        self.put(f'{nav}/app/sk/eu/resourceConfig.xml', b'<bitmaps count="1"/>')
        self.put(f'{nav}/app/sk/eu/version-cfg.txt', b'10.0.1104\n')
        self.put(f'{nav}/app/sk/eu/revision.txt', b'Revision 1104\n')
        self.put(f'{nav}/app/sk/za/images.cff', self.original)
        self.put(f'{nav}/iso/sk/eu/images.cff', self.styles)
        self.put(f'{nav}/iso/sk/eu/resourceConfig.xml', b'<bitmaps count="2"/>')
        self.put(f'{nav}/iso/sk/eu/version-cfg.txt', b'10.0.2000\n')
        self.put(f'{nav}/iso/sk/eu/sub dir/info.txt', b'info\n')
        self.put('mnt/navdb/database/eu/mapStyles/3/navigation_styles_SK_EU.iso', b'iso' * 50)
        self.put('mnt/navdb/speech/sr/x/images.cff', b'speech')
        self.put('mnt/gecache/navigation/paths.blob', b'\x00\x01/navigation/resources/iso/sk/eu\x00 Secretstreet 5\x00')
        self.put('mnt/persist/var/other/images.cff', b'persist-copy')
        self.put('mnt/system/etc/nothing.conf', b'x')
        self.put('mnt/app/eso/bin/apps/pc', f'#!/bin/sh\ncase "$1" in *4) echo {firmware};; *) echo 1440;; esac\n'.encode(), True)
        self.tool('on', 'shift 2\n"$@"')
        self.tool('mount', 'if [ "$1" = -uw ]; then exit 0; fi\necho "/x/navigation_styles_SK_EU.iso on /navigation/resources/iso/sk/eu type cd"')
        self.tool('df', 'echo "/dev/sda0t12  15618048  798776  14819272  6%  /fs/sda0/"')
        self.tool('pidin', 'echo "     pid name"\necho "  77 usr/apps/PresentationController"\n'
                           'echo "       5 0 r /navigation/resources/iso/sk/eu/images.cff"\n'
                           'echo "  90 usr/apps/media"\necho "       3 0 r /mnt/media/private song.mp3"')
        self.tool('sha', 'out=$(/usr/bin/sha1sum "$1") || exit 1\necho "${out%% *}  $1"')
        for name in ('cat', 'cp', 'ls', 'mkdir', 'rm', 'sync', 'awk', 'sh'):
            real = 'exec /usr/bin/' + name + ' "$@"'
            self.tool(name, 'exit 0' if name == 'sync' else real)
        for name in missing:
            (self.bin / name).unlink()
        script = PROBE
        for old, new in (('SD=/net/mmx/fs/sda0', f'SD="{posix(self.sd)}"'), ('MMX=/net/mmx\n', f'MMX="{posix(self.mmx)}"\n'),
                         ('SHA=/net/rcc/usr/bin/sha1sum', f'SHA="{posix(self.bin)}/sha"')):
            assert old in script
            script = script.replace(old, new)
        start = script.index('PATH=/proc/boot')
        end = script.index('\n', start)
        script = script[:start] + f'PATH="{posix(self.bin)}"' + script[end:]
        self.script = self.root / 'probe.sh'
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

    def log(self):
        return (self.sd / 'mod/neoui/navprobe/results_1/probe.log').read_text(errors='replace')

    def copies(self):
        return [p.read_bytes() for p in (self.sd / 'mod/neoui/navprobe/results_1/files').iterdir()]


class NavProbeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.temp.cleanup)

    def unit(self, **kwargs):
        return Unit(tempfile.mkdtemp(dir=self.temp.name), **kwargs)

    def ok(self, unit, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('NAV_PROBE: RESULT=OK', result.stdout)
        self.assertEqual(result.stderr, '')

    def test_full_run(self):
        for shell in ('bash', 'dash'):
            with self.subTest(shell=shell):
                unit = self.unit()
                before = unit.snapshot()
                self.ok(unit, unit.run(shell))
                self.assertEqual(unit.snapshot(), before, 'unit tree changed')
                log = unit.log()
                self.assertIn(f'SHA1={sha1(unit.styles)} FOLDER_VERSION=10.0.2000', log)
                self.assertIn('FOLDER_VERSION=10.0.1104', log)
                self.assertIn('navigation_styles_SK_EU.iso BYTES=150', log)
                self.assertIn('CACHED_PATH_IN=', log)
                self.assertIn('/navigation/resources/iso/sk/eu', log)
                self.assertNotIn('Secretstreet', log)
                self.assertIn('PresentationController', log)
                self.assertNotIn('private song', log)
                self.assertNotIn('speech/sr', log)
                copies = unit.copies()
                self.assertEqual(copies.count(unit.styles), 1)
                self.assertIn(b'persist-copy', copies)
                self.assertNotIn(unit.original, copies)

    def test_missing_optional_commands(self):
        for name in ('on', 'awk', 'df', 'mount', 'pidin', 'sha'):
            with self.subTest(missing=name):
                unit = self.unit(missing=(name,))
                before = unit.snapshot()
                self.ok(unit, unit.run())
                self.assertEqual(unit.snapshot(), before)
                self.assertIn('navigation_styles_SK_EU.iso', unit.log())

    def test_missing_required_command(self):
        unit = self.unit(missing=('cp',))
        result = unit.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn('missing command: cp', result.stdout)
        self.assertEqual(list((unit.sd / 'mod/neoui/navprobe').iterdir()), [])

    def test_wrong_firmware(self):
        unit = self.unit(firmware='OTHER')
        result = unit.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn('RESULT=FAILED unsupported firmware', result.stdout)
        self.assertEqual(unit.copies(), [])

    def test_no_style_image_and_second_run(self):
        unit = self.unit()
        shutil.rmtree(unit.mmx / 'mnt/app/navigation/resources/iso')
        self.ok(unit, unit.run())
        self.ok(unit, unit.run())
        self.assertIn('WALK_MISSING', unit.log())
        self.assertTrue((unit.sd / 'mod/neoui/navprobe/results_2/probe.log').is_file())

    def test_forbidden_commands_and_syntax(self):
        for text in (PROBE, COMMAND):
            code = '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('#'))
            self.assertNotRegex(code, r'\b(printf|rmdir|find|mv|chmod|chown)\b|\[\[')
            self.assertNotIn('\r', text)
        self.assertEqual(PROBE.count('mount -u'), 1)
        for name in ('probe.sh', 'command.sh'):
            for shell in (BASH, DASH):
                subprocess.run([shell, '-n', posix(HERE / 'nav_probe' / name)], check=True)


if __name__ == '__main__':
    unittest.main()
