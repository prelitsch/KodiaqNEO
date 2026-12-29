#!/usr/bin/env python3
"""Build neoui_build/nav_sdtest/: the SD card test package for the restyled navigation icons.

SD tree = the full content of the factory style ISO with neoui_build/nav_v2/images.cff, a
version-cfg.txt of 10.0.9999 at the card root, the M.I.B. launcher mod/command.sh and
mod/neoui/navtest/ (script and SHA1 list). No marker file is shipped: running it only checks.
Off-car: reads the verified ISO copy and writes only neoui_build/nav_sdtest/.
"""
import hashlib
import shutil
import struct
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
ISO = PROJECT/'neoui_workspace/nav_iso/mapStyles/3/navigation_styles_SK_EU.iso'
ISO_SHA = 'bfec02e6e77596ed7924d6a6df22b98bd268d30e'
IMAGES = PROJECT/'neoui_build/nav_v2/images.cff'
MANIFEST_JSON = PROJECT/'neoui_build/nav_v2/manifest.json'
OUT = PROJECT/'neoui_build/nav_sdtest'
VERSION = b'10.0.9999\n'
FACTORY_VERSION = b'10.0.1213\n'


def read_iso(data):
    """ISO9660 with Rock Ridge names -> (files {path: bytes}, directories)."""
    assert data[16*2048+1:16*2048+6] == b'CD001'
    files, folders = {}, []

    def susp(area):
        name = b''
        while len(area) >= 4:
            sig, length = area[:2], area[2]
            if length < 4:
                break
            body = area[4:length]
            if sig == b'NM':
                name += body[1:]
            elif sig == b'SL':
                raise ValueError('symbolic link in the ISO')
            elif sig == b'CE':
                lba, off, size = (struct.unpack_from('<I', body, i)[0] for i in (0, 8, 16))
                name += susp(data[lba*2048+off:lba*2048+off+size])
            area = area[length:]
        return name

    def walk(lba, size, path):
        blob = data[lba*2048:lba*2048+size]
        pos = 0
        while pos < size:
            length = blob[pos]
            if length == 0:
                pos = (pos//2048+1)*2048
                continue
            record = blob[pos:pos+length]
            pos += length
            n = record[32]
            iso_name = record[33:33+n]
            if iso_name in (b'\x00', b'\x01'):
                continue
            name = (susp(record[33+n+(1-n % 2):]) or iso_name.split(b';')[0]).decode('utf-8')
            start, bytes_ = struct.unpack_from('<I', record, 2)[0], struct.unpack_from('<I', record, 10)[0]
            if record[25] & 0x80 or name in ('.', '..') or '/' in name or '\\' in name:
                raise ValueError('unsupported ISO entry: '+name)
            full = path+'/'+name if path else name
            if record[25] & 2:
                folders.append(full)
                walk(start, bytes_, full)
            else:
                files[full] = data[start*2048:start*2048+bytes_]
                if len(files[full]) != bytes_:
                    raise ValueError('truncated: '+full)

    root = data[16*2048+156:16*2048+190]
    walk(struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0], '')
    return files, folders


def tree():
    """{card path: bytes}, [card folders] and the number of files the script verifies."""
    iso = ISO.read_bytes()
    if hashlib.sha1(iso).hexdigest() != ISO_SHA:
        raise ValueError('unexpected style ISO')
    files, folders = read_iso(iso)
    images = IMAGES.read_bytes()
    if hashlib.sha1(images).hexdigest() not in MANIFEST_JSON.read_text(encoding='utf-8'):
        raise ValueError('images.cff does not match its build manifest')
    if files['version-cfg.txt'] != FACTORY_VERSION:
        raise ValueError('unexpected factory version-cfg.txt')
    if 'pcconfig/zoomlevel_instance0.xml.gz' not in files or 'images.cff' not in files:
        raise ValueError('required style files missing in the ISO')
    if any(n.split('/')[0].lower() == 'mod' for n in files):
        raise ValueError('the ISO would collide with the mod folder')
    if len({n.lower() for n in files}) != len(files) or any(c in n for n in files for c in ' :*?"<>|'):
        raise ValueError('names not safe for FAT32 and the shell')
    files['images.cff'] = images
    files['version-cfg.txt'] = VERSION
    return files, folders


def script_text(name):
    return (HERE/'nav_sdtest'/name).read_bytes().replace(b'\r\n', b'\n').decode()


def build(out=OUT):
    files, folders = tree()
    manifest = ''.join('%s %s\n' % (hashlib.sha1(files[n]).hexdigest(), n) for n in sorted(files)).encode()
    script = script_text('navtest.sh')
    for token, value in (('@ISO_SHA@', ISO_SHA), ('@MANIFEST_SHA@', hashlib.sha1(manifest).hexdigest()),
                         ('@TOTAL@', str(len(files)))):
        if token not in script:
            raise ValueError('token missing: '+token)
        script = script.replace(token, value)
    everything = dict(files)
    everything['mod/command.sh'] = script_text('command.sh').encode()
    everything['mod/neoui/navtest/navtest.sh'] = script.encode()
    everything['mod/neoui/navtest/files.sha1'] = manifest
    if out.exists():
        if any(p.name.endswith('_NAV_SDTEST') for p in out.rglob('*')):
            raise ValueError('a marker file is present in the package; remove it first')
        shutil.rmtree(out)
    for folder in folders:
        (out/'SD'/folder).mkdir(parents=True, exist_ok=True)
    for name, data in everything.items():
        path = out/'SD'/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    sums = ''.join('%s  SD/%s\n' % (hashlib.sha256(everything[n]).hexdigest(), n) for n in sorted(everything))
    (out/'SHA256SUMS').write_bytes(sums.encode())
    on_disk = sorted(p.relative_to(out/'SD').as_posix() for p in (out/'SD').rglob('*') if p.is_file())
    if on_disk != sorted(everything) or any((out/'SD'/n).read_bytes() != everything[n] for n in everything):
        raise ValueError('package differs on disk')
    return len(files), len(everything), sum(len(d) for d in everything.values()), folders


def main():
    verified, total, size, folders = build()
    print('verified by the script:', verified, 'files; package:', total, 'files,', size, 'bytes,',
          len(folders), 'folders in', OUT/'SD')


if __name__ == '__main__':
    main()
