"""Reader/writer for the navigation "images.cff" image archive (standard library only).

Layout (all integers little-endian):

  header, 32 bytes, 8 x u32
      [0] magic 0x0000BEAF
      [1] 0x00020018 (version words, preserved)
      [2] 0x000000FF (preserved)
      [3] total size of the data section
      [4] same value again
      [5] 1 (preserved)
      [6] bucket count B
      [7] entry count N
  bucket table, B x u32
      low 24 bits  = position of the bucket's first key record, in 4-byte words
      high 8 bits  = number of records in the bucket; 0 = empty bucket
  key records, N x 20 bytes
      16 bytes     = MD5 of the lower-cased entry name (backslash separators)
      u32          = absolute offset of the entry header
  entry table, N variable records, in data order
      u32 name length, u32 0x00800000, u32 0, u32 data size, u32 absolute data offset,
      name bytes (no terminator)
  data section, N blobs (PNG) back to back, same order as the entry table, to end of file

No checksum or size of the image data is stored other than the fields above. Because the
names never change, a repack keeps the bucket table and key records and only rewrites
header words 3/4 and each entry's size and offset.

Usage:
  python cff.py list    images.cff
  python cff.py extract images.cff out_dir
  python cff.py pack    images.cff replacement_dir out.cff
  python cff.py verify  images.cff
"""
import hashlib
import struct
import sys
from pathlib import Path, PureWindowsPath

MAGIC = 0x0000BEAF
ENTRY = struct.Struct("<5I")


class CffError(ValueError):
    pass


def _need(condition, message):
    if not condition:
        raise CffError(message)


class Cff:
    def __init__(self, raw):
        _need(len(raw) >= 32, "file too short")
        self.header = list(struct.unpack_from("<8I", raw, 0))
        magic, _, _, size_a, size_b, _, buckets, count = self.header
        _need(magic == MAGIC, "bad magic")
        records_at = 32 + buckets * 4
        entries_at = records_at + count * 20
        _need(entries_at <= len(raw), "tables exceed file")
        self.index = raw[32:entries_at]  # bucket table and key records, kept verbatim
        self.entries = []  # [name bytes, flags, reserved, data]
        entry_offsets = []
        position = entries_at
        spans = []
        for _ in range(count):
            length, flags, reserved, size, offset = ENTRY.unpack_from(raw, position)
            name = raw[position + 20:position + 20 + length]
            _need(len(name) == length, "truncated name")
            entry_offsets.append(position)
            spans.append((offset, size))
            self.entries.append([name, flags, reserved, raw[offset:offset + size]])
            position += 20 + length
        expected = position
        for offset, size in spans:
            _need(offset == expected, "data is not contiguous")
            expected += size
        _need(expected == len(raw), "data does not end at end of file")
        _need(size_a == size_b == len(raw) - position, "header data size mismatch")

        keys = {}
        for i in range(count):
            at = records_at + i * 20
            keys[struct.unpack_from("<I", raw, at + 16)[0]] = raw[at:at + 16]
        _need(sorted(keys) == entry_offsets, "key records do not match entries")
        for entry, offset in zip(self.entries, entry_offsets):
            _need(keys[offset] == hashlib.md5(entry[0].lower()).digest(), "key is not MD5 of name")
        covered = []
        for value in struct.unpack_from("<%dI" % buckets, raw, 32):
            if value:
                first, remainder = divmod((value & 0xFFFFFF) * 4 - records_at, 20)
                _need(remainder == 0, "bucket offset not on a record")
                covered.extend(range(first, first + (value >> 24)))
        _need(covered == list(range(count)), "buckets do not cover the records")

    @classmethod
    def load(cls, path):
        return cls(Path(path).read_bytes())

    def names(self):
        return [e[0].decode("latin-1") for e in self.entries]

    def files(self):
        return {e[0].decode("latin-1"): e[3] for e in self.entries}

    def replace(self, name, data):
        for entry in self.entries:
            if entry[0].decode("latin-1") == name:
                entry[3] = data
                return
        raise CffError("unknown entry (entries cannot be added): " + name)

    def pack(self):
        buckets, count = self.header[6], self.header[7]
        position = 32 + len(self.index) + sum(20 + len(e[0]) for e in self.entries)
        total = sum(len(e[3]) for e in self.entries)
        header = list(self.header)
        header[3] = header[4] = total
        out = [struct.pack("<8I", *header), self.index]
        for name, flags, reserved, data in self.entries:
            out.append(ENTRY.pack(len(name), flags, reserved, len(data), position))
            out.append(name)
            position += len(data)
        out.extend(e[3] for e in self.entries)
        return b"".join(out)


def safe_path(root, name):
    parts = PureWindowsPath(name).parts
    _need(parts and all(p not in ("..", ".") and ":" not in p and "\\" not in p for p in parts),
          "unsafe entry name: " + name)
    return Path(root).joinpath(*parts)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    command, source = argv[0], argv[1]
    raw = Path(source).read_bytes()
    archive = Cff(raw)
    if command == "list":
        for name, data in archive.files().items():
            print(len(data), name)
    elif command == "extract":
        for name, data in archive.files().items():
            target = safe_path(argv[2], name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    elif command == "pack":
        for name in archive.names():
            candidate = safe_path(argv[2], name)
            if candidate.is_file():
                archive.replace(name, candidate.read_bytes())
        out = Path(argv[3])
        _need(not out.exists(), "refusing to overwrite " + str(out))
        out.write_bytes(archive.pack())
    elif command == "verify":
        _need(archive.pack() == raw, "round trip differs")
        print("OK round trip byte-exact", len(raw), "bytes", len(archive.entries),
              "entries sha1", hashlib.sha1(raw).hexdigest())
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
