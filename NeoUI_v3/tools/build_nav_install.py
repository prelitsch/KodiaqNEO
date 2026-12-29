#!/usr/bin/env python3
"""Build neoui_build/nav_install/: the SD card package for the permanent navigation map style.

New folder = the full content of the factory style ISO with the restyled images.cff and
version-cfg.txt 10.0.1214. Previous folder = the factory resources/app/sk/eu with the v6
images.cff and the v6 backup of the original beside it, as the navigation probe saw it.
The images.cff hash comes from the build manifest next to it (nav_v3, else nav_v2).
Locked (RELEASE_APPROVED=0) unless changesets/install-approval.json names this exact images.cff.
Never writes a marker file.
Off-car: writes only neoui_build/nav_install/.
"""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True

from build_nav_sdtest import FACTORY_VERSION, ISO, ISO_SHA, read_iso  # noqa: E402

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
APP_EU = PROJECT.parent/'app50_extract/lba0/navigation/resources/app/sk/eu'
OUT = PROJECT/'neoui_build/nav_install'
OLD_VERSION = '10.0.1104'
NEW_VERSION = '10.0.1214'
ORIGINAL_CFF = '7ddc1c0545b4077cb904c26b57302925ea10360e'
V6_CFF = 'aa4a8c6e0fdaad82d43e3d1baa65ddaebfa9a5c3'
V6_BYTES = 8627522
ORIGINAL_BACKUP = 'images.cff.neoui-original-before-v6'
APPROVAL = PROJECT/'changesets/install-approval.json'


def approval_for(images_sha256, path=APPROVAL):
    """The owner's approval of one exact images.cff, or None. The rest of the folder comes from the pinned ISO."""
    if not path.exists():
        return None
    record = json.loads(path.read_text(encoding='utf-8'))
    if record.get('nav_sha256') != images_sha256:
        return None
    if not all(record.get(k) for k in ('date', 'nav_approval', 'nav_precheck_evidence')):
        raise ValueError('navigation approval record is incomplete')
    return record


def sha1(data):
    return hashlib.sha1(data).hexdigest()


def images_dir():
    for name in ('nav_v3', 'nav_v2'):
        folder = PROJECT/'neoui_build'/name
        if (folder/'images.cff').is_file() and (folder/'manifest.json').is_file():
            return folder
    raise ValueError('no images.cff build found')


def check_names(files, folders):
    names = list(files) + list(folders)
    if len({n.lower() for n in names}) != len(names):
        raise ValueError('names collide on FAT32')
    if any(c in n for n in names for c in ' :*?"<>|\\\t\n'):
        raise ValueError('names not safe for FAT32 and the shell')


def new_tree(source):
    """({path: bytes}, [folders]) of the folder to install."""
    iso = ISO.read_bytes()
    if sha1(iso) != ISO_SHA:
        raise ValueError('unexpected style ISO')
    files, folders = read_iso(iso)
    manifest = json.loads((source/'manifest.json').read_text(encoding='utf-8'))
    images = (source/'images.cff').read_bytes()
    if sha1(images) != manifest['sha1'] or len(images) != manifest['bytes']:
        raise ValueError('images.cff does not match its build manifest')
    if files['version-cfg.txt'] != FACTORY_VERSION:
        raise ValueError('unexpected factory version-cfg.txt')
    if 'pcconfig/zoomlevel_instance0.xml.gz' not in files or 'images.cff' not in files:
        raise ValueError('required style files missing in the ISO')
    files['images.cff'] = images
    files['version-cfg.txt'] = (NEW_VERSION+'\n').encode()
    return files, sorted(folders)


def old_tree():
    """({path: (sha1, bytes)}, [folders]) of the folder expected on the unit."""
    files, folders = {}, []
    for path in sorted(APP_EU.rglob('*')):
        name = path.relative_to(APP_EU).as_posix()
        if path.is_dir():
            folders.append(name)
        else:
            data = path.read_bytes()
            files[name] = (sha1(data), len(data))
    if files['images.cff'][0] != ORIGINAL_CFF:
        raise ValueError('firmware copy of images.cff is not the original')
    if (APP_EU/'version-cfg.txt').read_bytes().strip().decode() != OLD_VERSION:
        raise ValueError('unexpected application version-cfg.txt')
    files[ORIGINAL_BACKUP] = files['images.cff']
    files['images.cff'] = (V6_CFF, V6_BYTES)
    return files, folders


def kib(sizes, folders):
    return sum((size+1023)//1024 for size in sizes) + 2*(len(folders)+1)


def lists(hashes, folders):
    return (''.join('%s %s\n' % (hashes[n], n) for n in sorted(hashes)).encode(),
            ''.join(n+'\n' for n in folders).encode())


def render(text, values):
    for token, value in values.items():
        marker = '@%s@' % token
        if marker not in text:
            raise ValueError('token missing: '+token)
        text = text.replace(marker, str(value))
    return text


def script_text(name):
    return (HERE/'nav_install'/name).read_bytes().replace(b'\r\n', b'\n').decode()


def values(new_hashes, new_folders, new_sizes, old_hashes, old_folders, old_sizes, iso_sha):
    """Tokens of navstyle.sh plus the four list files."""
    new_list, new_dirs = lists(new_hashes, new_folders)
    old_list, old_dirs = lists(old_hashes, old_folders)
    tokens = {
        'ISO_SHA': iso_sha, 'OLD_VERSION': OLD_VERSION, 'NEW_VERSION': NEW_VERSION,
        'OLD_LIST_SHA': sha1(old_list), 'OLD_DIRLIST_SHA': sha1(old_dirs),
        'NEW_LIST_SHA': sha1(new_list), 'NEW_DIRLIST_SHA': sha1(new_dirs),
        'OLD_FILES': len(old_hashes), 'OLD_DIRS': len(old_folders),
        'NEW_FILES': len(new_hashes), 'NEW_DIRS': len(new_folders),
        'OLD_KIB': kib(old_sizes, old_folders), 'NEW_KIB': kib(new_sizes, new_folders),
        'RELEASE_ID': 'navstyle-'+sha1(new_list+old_list)[:12],
    }
    return tokens, {'new.sha1': new_list, 'new.dirs': new_dirs, 'old.sha1': old_list, 'old.dirs': old_dirs}


def build(out=OUT, source=None, approval=APPROVAL):
    source = source or images_dir()
    files, folders = new_tree(source)
    old, old_folders = old_tree()
    check_names(files, folders)
    check_names(old, old_folders)
    tokens, list_files = values(
        {n: sha1(d) for n, d in files.items()}, folders, [len(d) for d in files.values()],
        {n: h for n, (h, _) in old.items()}, old_folders, [s for _, s in old.values()], ISO_SHA)
    text = render(script_text('navstyle.sh'), tokens)
    approved = bool(approval_for(hashlib.sha256(files['images.cff']).hexdigest(), approval))
    if approved:
        if text.count('RELEASE_APPROVED=0\n') != 1:
            raise ValueError('release gate not found exactly once')
        text = text.replace('RELEASE_APPROVED=0\n', 'RELEASE_APPROVED=1\n')
    script = text.encode()
    command = render(script_text('command.sh'), {'SCRIPT_SHA': sha1(script)}).encode()
    everything = {'mod/neoui/navstyle/payload/'+n: d for n, d in files.items()}
    everything.update({'mod/neoui/navstyle/'+n: d for n, d in list_files.items()})
    everything['mod/neoui/navstyle/navstyle.sh'] = script
    everything['mod/command.sh'] = command
    if out.exists():
        if any(p.name in ('INSTALL_NAV_NOW', 'RESTORE_NAV') or p.name == 'backup' for p in out.rglob('*')):
            raise ValueError('a marker or backup is present in the package folder; move it away first')
        shutil.rmtree(out)
    for folder in folders:
        (out/'SD/mod/neoui/navstyle/payload'/folder).mkdir(parents=True, exist_ok=True)
    for name, data in everything.items():
        path = out/'SD'/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    sums = ''.join('%s  SD/%s\n' % (hashlib.sha256(everything[n]).hexdigest(), n) for n in sorted(everything))
    (out/'SHA256SUMS').write_bytes(sums.encode())
    info = dict(tokens, images_build=source.name, images_sha1=sha1(files['images.cff']),
                images_sha256=hashlib.sha256(files['images.cff']).hexdigest(),
                release_approved=approved, package_files=len(everything),
                package_bytes=sum(len(d) for d in everything.values()))
    (out/'BUILD.json').write_text(json.dumps(info, indent=1)+'\n', encoding='utf-8', newline='\n')
    on_disk = sorted(p.relative_to(out/'SD').as_posix() for p in (out/'SD').rglob('*') if p.is_file())
    if on_disk != sorted(everything) or any((out/'SD'/n).read_bytes() != everything[n] for n in everything):
        raise ValueError('package differs on disk')
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--images', type=Path, help='folder with images.cff and manifest.json')
    info = build(source=parser.parse_args().images)
    print(json.dumps(info, indent=1))


if __name__ == '__main__':
    main()
