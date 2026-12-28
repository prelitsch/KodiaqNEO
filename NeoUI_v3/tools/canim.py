#!/usr/bin/env python3
"""Decode, encode, round-trip check and render MIB2 ANIM1 start-screen files (.canim).

Offline PC tool. Reads the firmware extract only; writes only to the folders given.

  python canim.py info   FILE...
  python canim.py decode FILE OUTDIR          -> program.json + image_N.png
  python canim.py encode INDIR OUTFILE        <- program.json + image_N.png
  python canim.py roundtrip FILE...           decode to disk, re-encode, compare
  python canim.py render SPLASHDIR OUTDIR     contact sheets (approximate renderer)

Container: zlib stream (level 6) holding
  "ANIM1   " u32 width, u32 height, u32 code_bytes, u32 instruction_count,
  code_bytes of little-endian u32 words, u32 image_count, u32 pixel_bytes,
  pixel_bytes of straight-alpha RGBA8888.
The code is a small postfix stack machine; see SPLASH_FORMAT.md.
"""
import argparse, json, math, struct, sys, tempfile, zlib
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcf_inventory import write_png  # noqa: E402

MAGIC = b'ANIM1   '
ZLIB_LEVEL = 6

# opcode: (mnemonic, operand words). Names marked "?" in the report are inferred.
OPS = {
    1: ('show', 0), 3: ('set_position', 0), 4: ('set_size', 0), 5: ('set_opacity', 0),
    6: ('set_rotation', 0), 8: ('animate_rotation', 0), 10: ('animate_opacity', 0),
    14: ('wait_animation', 0), 15: ('sleep_ms', 0), 16: ('new_sprite', 0),
    17: ('image', 5), 161: ('push_int', 1), 162: ('push_float', 1), 165: ('pop', 0),
    176: ('mul', 0), 181: ('eq', 0), 187: ('lt', 0), 201: ('load_i', 1),
    202: ('load_f', 1), 204: ('store_i', 1), 205: ('store_f', 1), 209: ('jz', 1),
    210: ('jmp', 1), 224: ('image_width', 0), 225: ('image_height', 0),
    226: ('host_value', 1), 227: ('begin', 0), 228: ('end', 0), 230: ('int_to_float', 0),
    232: ('host_query', 0), 233: ('sync', 0),
}
BY_NAME = {name: (code, n) for code, (name, n) in OPS.items()}


def u2f(u):
    return struct.unpack('<f', struct.pack('<I', u))[0]


def f2u(f):
    return struct.unpack('<I', struct.pack('<f', f))[0]


def parse(blob):
    """Parse an inflated ANIM1 payload. Fails closed on anything unexpected."""
    if blob[:8] != MAGIC:
        raise ValueError('not an ANIM1 payload')
    width, height, code_bytes, count = struct.unpack_from('<4I', blob, 8)
    if code_bytes % 4 or 24 + code_bytes + 8 > len(blob):
        raise ValueError('bad code length')
    words = struct.unpack_from('<%dI' % (code_bytes // 4), blob, 24)
    n_images, pixel_bytes = struct.unpack_from('<2I', blob, 24 + code_bytes)
    base = 32 + code_bytes
    if base + pixel_bytes != len(blob):
        raise ValueError('pixel block length mismatch')
    code, images, i, offset = [], [], 0, 0
    while i < len(words):
        op = words[i]
        if op not in OPS:
            raise ValueError('unknown opcode %d at word %d' % (op, i))
        name, n = OPS[op]
        args = list(words[i + 1:i + 1 + n])
        if len(args) != n:
            raise ValueError('truncated instruction')
        if name == 'image':
            index, w, h, bpp, off = args
            if index != len(images) or bpp != 4 or off != offset:
                raise ValueError('unexpected image record %r' % args)
            size = w * h * bpp
            images.append((w, h, blob[base + off:base + off + size]))
            offset += size
            args = [index]
        elif name == 'push_float':
            value = u2f(args[0])
            args = [value if f2u(value) == args[0] else {'bits': args[0]}]
        code.append([name] + args)
        i += 1 + n
    if len(code) != count or len(images) != n_images or offset != pixel_bytes:
        raise ValueError('header counts do not match contents')
    return {'width': width, 'height': height, 'code': code, 'images': images}


def build(model):
    """Serialise a model back to the inflated payload. Jump targets are word offsets."""
    images = model['images']
    offsets, total = [], 0
    for w, h, px in images:
        if len(px) != w * h * 4:
            raise ValueError('image byte count does not match its size')
        offsets.append(total)
        total += len(px)
    words, used = [], 0
    for ins in model['code']:
        name, args = ins[0], ins[1:]
        code, n = BY_NAME[name]
        words.append(code)
        if name == 'image':
            index = args[0]
            if index != used:
                raise ValueError('images must be declared in index order')
            used += 1
            w, h, _ = images[index]
            words += [index, w, h, 4, offsets[index]]
            continue
        if len(args) != n:
            raise ValueError('wrong operand count for %s' % name)
        for a in args:
            if name == 'push_float':
                words.append(a['bits'] if isinstance(a, dict) else f2u(a))
            else:
                words.append(a)
    if used != len(images):
        raise ValueError('every image must be declared exactly once')
    return b''.join([
        MAGIC,
        struct.pack('<4I', model['width'], model['height'], len(words) * 4, len(model['code'])),
        struct.pack('<%dI' % len(words), *words),
        struct.pack('<2I', len(images), total),
    ] + [px for _, _, px in images])


def load(path):
    raw = Path(path).read_bytes()
    inflater = zlib.decompressobj()
    blob = inflater.decompress(raw)
    if not inflater.eof or inflater.unused_data:
        raise ValueError('zlib stream truncated or has trailing data')
    return raw, blob, parse(blob)


def read_png(path):
    """Minimal reader for 8-bit, non-interlaced RGBA PNG files."""
    data = Path(path).read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('not a PNG')
    pos, idat, w, h = 8, [], 0, 0
    while pos < len(data):
        length, tag = struct.unpack_from('>I4s', data, pos)
        body = data[pos + 8:pos + 8 + length]
        if tag == b'IHDR':
            w, h, depth, colour, _, _, interlace = struct.unpack('>IIBBBBB', body)
            if (depth, colour, interlace) != (8, 6, 0):
                raise ValueError('PNG must be 8-bit RGBA, not interlaced')
        elif tag == b'IDAT':
            idat.append(body)
        pos += 12 + length
    scan = zlib.decompress(b''.join(idat))
    stride, out, prev = w * 4, bytearray(), bytearray(w * 4)
    for y in range(h):
        kind = scan[y * (stride + 1)]
        row = bytearray(scan[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if kind:
            for x in range(stride):
                a = row[x - 4] if x >= 4 else 0
                b = prev[x]
                c = prev[x - 4] if x >= 4 else 0
                if kind == 1:
                    pred = a
                elif kind == 2:
                    pred = b
                elif kind == 3:
                    pred = (a + b) // 2
                else:
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pred = a if pa <= pb and pa <= pc else b if pb <= pc else c
                row[x] = (row[x] + pred) & 255
        out += row
        prev = row
    return w, h, bytes(out)


def export(model, outdir):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    for i, (w, h, px) in enumerate(model['images']):
        write_png(outdir / ('image_%d.png' % i), w, h, px, 'RGBA')
    doc = {'width': model['width'], 'height': model['height'],
           'image_count': len(model['images']), 'code': model['code']}
    (outdir / 'program.json').write_text(json.dumps(doc), encoding='utf-8')


def assemble(indir):
    indir = Path(indir)
    doc = json.loads((indir / 'program.json').read_text(encoding='utf-8'))
    images = [read_png(indir / ('image_%d.png' % i)) for i in range(doc['image_count'])]
    return {'width': doc['width'], 'height': doc['height'], 'code': doc['code'], 'images': images}


def roundtrip(path):
    raw, blob, model = load(path)
    with tempfile.TemporaryDirectory() as tmp:
        export(model, tmp)
        rebuilt = build(assemble(tmp))
    packed = zlib.compress(rebuilt, ZLIB_LEVEL)
    return rebuilt == blob, packed == raw, len(raw), len(blob)


# ---------------------------------------------------------------- simulation

def simulate(model, host_value=0, limit_ms=20000):
    """Run the program. Returns (sprites in draw order, animations, timeline length).

    host_value is what the unknown host query returns. 0 takes the branch that adds
    the small extra sprite (the last 205x28 image).
    """
    words_to_ins, word = {}, 0
    for n, ins in enumerate(model['code']):
        words_to_ins[word] = n
        word += 1 + BY_NAME[ins[0]][1]
    stack, ints, floats, sprites, order, anims = [], {}, {}, [], [], []
    pc, t, steps = 0, 0, 0
    code, images = model['code'], model['images']
    pop = stack.pop
    while pc < len(code) and t <= limit_ms and steps < 100000:
        steps += 1
        name, args = code[pc][0], code[pc][1:]
        pc += 1
        if name == 'image':
            stack.append(args[0])
        elif name in ('push_int', 'push_float'):
            stack.append(args[0])
        elif name == 'load_i':
            stack.append(ints.get(args[0], 0))
        elif name == 'load_f':
            stack.append(floats.get(args[0], 0.0))
        elif name == 'store_i':
            ints[args[0]] = pop()
        elif name == 'store_f':
            floats[args[0]] = pop()
        elif name in ('image_width', 'image_height'):
            stack.append(images[pop()][0 if name == 'image_width' else 1])
        elif name == 'int_to_float':
            stack.append(float(pop()))
        elif name == 'new_sprite':
            img, x, y, w, h = pop(), pop(), pop(), pop(), pop()
            sprites.append({'img': img, 'src': (x, y, w, h), 'pos': (0.0, 0.0),
                            'size': (w, h), 'opacity': 100.0, 'rotation': 0.0, 'shown': None})
            stack.append(len(sprites) - 1)
        elif name in ('set_position', 'set_size'):
            s, a, b = sprites[pop()], pop(), pop()
            s['pos' if name == 'set_position' else 'size'] = (a, b)
            stack.append(0)
        elif name in ('set_opacity', 'set_rotation'):
            s, a = sprites[pop()], pop()
            s['opacity' if name == 'set_opacity' else 'rotation'] = a
            stack.append(0)
        elif name in ('animate_opacity', 'animate_rotation'):
            sid, target, duration = pop(), pop(), pop()
            prop = 'opacity' if name == 'animate_opacity' else 'rotation'
            anims.append((sid, prop, t, duration, value_at(sprites, anims, sid, prop, t), target))
            stack.append(len(anims) - 1)
        elif name == 'show':
            sid = pop()
            sprites[sid]['shown'] = t
            order.append(sid)
            stack.append(0)
        elif name == 'wait_animation':
            a = anims[pop()]
            t = max(t, a[2] + a[3])
            stack.append(0)
        elif name == 'sleep_ms':
            t += pop()
            stack.append(0)
        elif name == 'pop':
            pop()
        elif name == 'mul':
            b, a = pop(), pop()
            stack.append(a * b)
        elif name in ('eq', 'lt'):
            b, a = pop(), pop()
            stack.append(int(a == b) if name == 'eq' else int(a < b))
        elif name == 'jz':
            if not pop():
                pc = words_to_ins[args[0]]
        elif name == 'jmp':
            pc = words_to_ins[args[0]]
        elif name == 'host_value':
            stack.append(args[0])
        elif name == 'host_query':
            pop()
            stack.append(host_value)
        elif name == 'end':
            break
    return sprites, order, anims, min(t, limit_ms)


def value_at(sprites, anims, sid, prop, t):
    value = sprites[sid][prop]
    for a_sid, a_prop, start, duration, a_from, a_to in anims:
        if a_sid == sid and a_prop == prop and t >= start:
            k = 1.0 if duration <= 0 else min(1.0, (t - start) / duration)
            value = a_from + (a_to - a_from) * k  # linear easing is an assumption
    return value


# ---------------------------------------------------------------- rendering

def render(model, sim, t):
    """Composite one frame as RGBA bytes on black. Approximation of the car renderer."""
    W, H = model['width'], model['height']
    sprites, order, anims, _ = sim
    canvas = bytearray(b'\0\0\0\xff') * (W * H)
    for sid in order:
        s = sprites[sid]
        if s['shown'] > t:
            continue
        opacity = max(0.0, min(1.0, value_at(sprites, anims, sid, 'opacity', t) / 100.0))
        if opacity <= 0:
            continue
        angle = value_at(sprites, anims, sid, 'rotation', t) % (2 * math.pi)
        iw, ih, px = model['images'][s['img']]
        w, h = s['size']
        cx, cy = s['pos']
        blit(canvas, W, H, px, iw, ih, cx, cy, int(w), int(h), angle, int(round(opacity * 255)))
    return bytes(canvas)


def blit(canvas, W, H, px, iw, ih, cx, cy, w, h, angle, alpha):
    left, top = int(math.floor(cx - w / 2)), int(math.floor(cy - h / 2))
    turned = min(angle, 2 * math.pi - angle) > 1e-3
    cos, sin = math.cos(angle), math.sin(angle)
    for y in range(max(0, top), min(H, top + h)):
        dy = y - top
        row = y * W * 4
        for x in range(max(0, left), min(W, left + w)):
            sx, sy = x - left, dy
            if turned:
                rx, ry = sx + 0.5 - w / 2, sy + 0.5 - h / 2
                sx = int(cos * rx - sin * ry + w / 2)
                sy = int(sin * rx + cos * ry + h / 2)
                if not (0 <= sx < w and 0 <= sy < h):
                    continue
            i = (sy * ih // h * iw + sx * iw // w) * 4
            a = px[i + 3] * alpha // 255
            if not a:
                continue
            j = row + x * 4
            if a == 255:
                canvas[j:j + 3] = px[i:i + 3]
            else:
                inv = 255 - a
                canvas[j] = (px[i] * a + canvas[j] * inv) // 255
                canvas[j + 1] = (px[i + 1] * a + canvas[j + 1] * inv) // 255
                canvas[j + 2] = (px[i + 2] * a + canvas[j + 2] * inv) // 255


def shrink(frame, w, h, k):
    out = bytearray()
    for y in range(0, h, k):
        row = frame[y * w * 4:(y + 1) * w * 4]
        for x in range(0, w, k):
            out += row[x * 4:x * 4 + 4]
    return bytes(out), w // k, h // k


def sheet(tiles, cols, path, gap=8):
    """Tiles are (rgba, w, h), all the same size; magenta gaps separate them."""
    tw, th = tiles[0][1], tiles[0][2]
    rows = (len(tiles) + cols - 1) // cols
    W, H = cols * tw + (cols + 1) * gap, rows * th + (rows + 1) * gap
    out = bytearray(b'\xff\x00\xff\xff') * (W * H)
    for n, (rgba, _, _) in enumerate(tiles):
        x0, y0 = gap + (n % cols) * (tw + gap), gap + (n // cols) * (th + gap)
        for y in range(th):
            j = ((y0 + y) * W + x0) * 4
            out[j:j + tw * 4] = rgba[y * tw * 4:(y + 1) * tw * 4]
    write_png(Path(path), W, H, bytes(out), 'RGBA')


def config_entries(splashdir):
    entries = []
    for line in (Path(splashdir) / 'StartupImageConfig.txt').read_text().splitlines():
        parts = line.split(';')
        if len(parts) >= 3 and parts[0].strip().isdigit():
            entries.append((int(parts[0]), parts[2]))
    return entries


def render_all(splashdir, outdir):
    outdir = Path(outdir)
    finals = []
    for index, filename in config_entries(splashdir):
        _, _, model = load(Path(splashdir) / filename)
        sim = simulate(model)
        length = max(a[2] + a[3] for a in sim[2])  # the program then idles forever
        stem = Path(filename).stem
        times = [int(length * n / 11) for n in range(12)]
        frames = [render(model, sim, t) for t in times]
        W, H = model['width'], model['height']
        sheet([shrink(f, W, H, 4) for f in frames], 3, outdir / ('%02d_%s_contact.png' % (index, stem)))
        write_png(outdir / ('%02d_%s_final.png' % (index, stem)), W, H, frames[-1], 'RGBA')
        finals.append(shrink(frames[-1], W, H, 2))
        print('%d %s: settles at about %d ms; sheet times %s' % (index, filename, length, times))
    sheet(finals, 2, outdir / 'all_final_frames.png')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('info').add_argument('files', nargs='+')
    p = sub.add_parser('decode'); p.add_argument('file'); p.add_argument('outdir')
    p = sub.add_parser('encode'); p.add_argument('indir'); p.add_argument('outfile')
    sub.add_parser('roundtrip').add_argument('files', nargs='+')
    p = sub.add_parser('render'); p.add_argument('splashdir'); p.add_argument('outdir')
    a = ap.parse_args()
    if a.cmd == 'info':
        for f in a.files:
            raw, blob, m = load(f)
            print('%s packed=%d inflated=%d %dx%d instructions=%d images=%s' % (
                Path(f).name, len(raw), len(blob), m['width'], m['height'], len(m['code']),
                ' '.join('%dx%d' % i[:2] for i in m['images'])))
    elif a.cmd == 'decode':
        export(load(a.file)[2], a.outdir)
    elif a.cmd == 'encode':
        out = Path(a.outfile)
        if out.exists():
            raise SystemExit('refusing to overwrite %s' % out)
        blob = build(assemble(a.indir))
        parse(blob)
        out.write_bytes(zlib.compress(blob, ZLIB_LEVEL))
    elif a.cmd == 'roundtrip':
        ok = True
        for f in a.files:
            same_payload, same_file, packed, inflated = roundtrip(f)
            ok &= same_payload and same_file
            print('%s payload_identical=%s file_identical=%s (%d/%d bytes)' % (
                Path(f).name, same_payload, same_file, packed, inflated))
        raise SystemExit(0 if ok else 1)
    else:
        render_all(a.splashdir, a.outdir)


if __name__ == '__main__':
    main()
