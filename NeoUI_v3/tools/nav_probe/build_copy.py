"""Copy the map style copy script into neoui_build/nav_copy/ as an SD card tree with SHA256SUMS."""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / 'neoui_build' / 'nav_copy'
FILES = {'copy_command.sh': 'mod/command.sh', 'copy.sh': 'mod/neoui/navcopy/copy.sh'}


def build():
    sums = []
    for source, target in FILES.items():
        data = (HERE / source).read_bytes().replace(b'\r\n', b'\n')
        path = OUT / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        sums.append(f'{hashlib.sha256(data).hexdigest()}  {target}\n')
    (OUT / 'SHA256SUMS').write_bytes(''.join(sums).encode())
    return sums


if __name__ == '__main__':
    print(''.join(build()), end='')
