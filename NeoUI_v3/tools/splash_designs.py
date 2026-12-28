#!/usr/bin/env python3
"""Build NeoUI start-screen candidates from the standard .canim (PC previews only).

Pixels only: the program, image count and image sizes stay as shipped. A, B and C
replace images 0 (background), 4 (second ring glint) and 6 (bottom strip); logo,
text, white glint and the CANTON label are the original bytes.

B2 is B with the horizontal symbol + wordmark lockup (image 1), "Welcome to NeoUI"
(in image 0), a credit line (in image 6) and images 2, 3, 4 fully transparent.
Its text and vector layers are rasterised with Windows System.Drawing.

  python -B splash_designs.py

Writes neoui_build/splash/*.canim (not packaged) and
neoui_previews/splash/options/*.png. Nothing is sent to a vehicle.
"""
import subprocess
import sys
import tempfile
import zlib
from math import exp
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import canim  # noqa: E402
from mcf_inventory import write_png  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SPLASH = ROOT.parent / 'app50_extract/lba0/eso/hmi/splashscreen'
SOURCE = SPLASH / 'skoda_standard_animation.canim'
FONT_FILE = ROOT.parent / 'app50_extract/lba0/eso/hmi/lsd/Resources/skin1/Fonts/SkodaProScreen-Regular.ttf'
BUILD = ROOT / 'neoui_build/splash'
PREVIEW = ROOT / 'neoui_previews/splash/options'
W, H = 1280, 640
SPLIT = 490                     # image 0 covers rows 0..489, image 6 rows 490..639
FACTORY_RANGE = (373700, 887834)  # packed sizes quoted in the task
ICE = (119, 231, 244)
# Ordered dither: hides banding in dark gradients and still compresses well.
BAYER = [[(v + 0.5) / 16 for v in row] for row in
         ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))]


def paint(shader):
    """Full 1280x640 opaque canvas from a float shader(x, y) -> (r, g, b)."""
    out = bytearray(W * H * 4)
    i = 0
    for y in range(H):
        dither = BAYER[y & 3]
        for x in range(W):
            r, g, b = shader(x, y)
            d = dither[x & 3]
            out[i] = min(255, int(r + d))
            out[i + 1] = min(255, int(g + d))
            out[i + 2] = min(255, int(b + d))
            out[i + 3] = 255
            i += 4
    return bytes(out)


def mix(base, rgb, a):
    return tuple(b + (c - b) * a for b, c in zip(base, rgb))


def aurora_canvas(_model):
    """A: the MENU background, two blue clouds (same placement as build_v4.CLOUDS)."""
    clouds = [(230, 90, 620, 340, 0.80), (1070, 450, 600, 280, 0.60)]
    fx = [[exp(-((x - cx) / rx) ** 2 * 2.2) for x in range(W)] for cx, _, rx, _, _ in clouds]
    fy = [[k * exp(-((y - cy) / ry) ** 2 * 2.2) for y in range(H)] for _, cy, _, ry, k in clouds]

    def shader(x, y):
        a = 1 - (1 - fy[0][y] * fx[0][x]) * (1 - fy[1][y] * fx[1][x])
        return mix((2, 4, 8), (6, 72, 168), a * 0.88)

    return paint(shader)


def horizon_canvas(_model):
    """B: flat graphite, one fine ice horizon line below the wording."""
    line_y = 538
    across = [exp(-((x - 640) / 390) ** 4) for x in range(W)]

    def shader(x, y):
        t = y / (H - 1)
        if y < line_y:
            base = (6 + 8 * t, 8 + 9 * t, 11 + 11 * t)
        else:
            k = (y - line_y) / (H - line_y)
            base = (7 - 4 * k, 9 - 5 * k, 12 - 6 * k)
        d = y - line_y
        if d in (0, 1):
            return mix(base, ICE, across[x] * (0.95 if d == 0 else 0.40))
        glow = 0.13 * exp(-d / 14) if d > 0 else 0.07 * exp(d / 5)
        return mix(base, ICE, across[x] * glow)

    return paint(shader)


def fan_canvas(model):
    """C: the original spotlight and line fan, recoloured to graphite and ice."""
    background = model['images'][0][2]
    strip = model['images'][6][2]
    peak = max(strip[1::4])
    fall = [0.22 + 0.78 * exp(-((x - 640) / 430) ** 2) for x in range(W)]

    def shader(x, y):
        if y < SPLIT:
            v = background[(y * W + x) * 4 + 1] / 79.0  # original spotlight peaks near 79
            return (2 + 30 * v ** 1.35, 4 + 58 * v ** 1.2, 7 + 76 * v ** 1.1)
        v = strip[((y - SPLIT) * W + x) * 4 + 1] / peak
        depth = min(1.0, (y - SPLIT) / 100)
        return mix((2, 4, 7), ICE, min(1.0, v * fall[x] * (0.35 + 0.60 * depth)))

    return paint(shader)


def retint_glint(px, rgb):
    """Keep the alpha (shape of the arc), change only the colour."""
    peak = max(px[1::4]) or 1
    out = bytearray(px)
    for i in range(0, len(out), 4):
        if out[i + 3]:
            k = px[i + 1] / peak
            out[i:i + 3] = bytes(int(c * (0.55 + 0.45 * k)) for c in rgb)
    return bytes(out)


DESIGNS = {
    'A': ('aurora', aurora_canvas, (40, 132, 255)),
    'B': ('horizon', horizon_canvas, ICE),
    'C': ('ice_fan', fan_canvas, ICE),
}


def candidate(model, canvas_of, glint_rgb):
    images = list(model['images'])
    canvas = canvas_of(model)
    images[0] = (W, SPLIT, canvas[:W * SPLIT * 4])
    images[6] = (W, H - SPLIT, canvas[W * SPLIT * 4:])
    images[4] = (images[4][0], images[4][1], retint_glint(images[4][2], glint_rgb))
    return dict(model, images=images)


def verify(path, source_blob, source, expected=(0, 4, 6)):
    raw, blob, model = canim.load(path)
    code_end = 24 + int.from_bytes(source_blob[16:20], 'little')
    assert blob[:code_end + 8] == source_blob[:code_end + 8], 'header or program changed'
    assert len(blob) == len(source_blob), 'payload length changed'
    assert [i[:2] for i in model['images']] == [i[:2] for i in source['images']], 'image sizes changed'
    changed = [n for n, (a, b) in enumerate(zip(source['images'], model['images'])) if a[2] != b[2]]
    assert changed == list(expected), 'unexpected images changed: %r' % changed
    if 4 in expected and 1 not in expected:
        assert source['images'][4][2][3::4] == model['images'][4][2][3::4], 'glint alpha changed'
    return raw, model, changed


# B2 overlays: lockup layer, welcome line and credit line, all on transparency.
# The wordmark is traced from the owner's reference lockup (coordinates are in
# that image enlarged 8x); the symbol pixels come from the factory logo layer.
OVERLAY_PS1 = r'''
param([string]$Dir, [string]$Font)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$fonts = New-Object System.Drawing.Text.PrivateFontCollection
$fonts.AddFontFile($Font)
$family = $fonts.Families[0]

function New-Layer($w, $h) {
    $bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = 'AntiAlias'
    $g.PixelOffsetMode = 'HighQuality'
    $g.InterpolationMode = 'HighQualityBicubic'
    return $bmp, $g
}
function Color($r, $gr, $b) { [System.Drawing.Color]::FromArgb(255, $r, $gr, $b) }
function Silver($top, $bottom) {
    New-Object System.Drawing.Drawing2D.LinearGradientBrush(
        (New-Object System.Drawing.PointF(0, ($top - 1))), (New-Object System.Drawing.PointF(0, ($bottom + 1))),
        (Color 246 248 250), (Color 188 194 202))
}
function Polygon($path, [double[]]$xy) {
    $points = for ($i = 0; $i -lt $xy.Count; $i += 2) { New-Object System.Drawing.PointF($xy[$i], $xy[$i + 1]) }
    $path.AddPolygon([System.Drawing.PointF[]]$points)
}
# Rectangle with separate left and right corner radii.
function RoundRect($path, $x0, $y0, $x1, $y1, $rl, $rr) {
    $path.StartFigure()
    $path.AddArc(($x1 - 2 * $rr), $y0, (2 * $rr), (2 * $rr), 270, 90)
    $path.AddArc(($x1 - 2 * $rr), ($y1 - 2 * $rr), (2 * $rr), (2 * $rr), 0, 90)
    $path.AddArc($x0, ($y1 - 2 * $rl), (2 * $rl), (2 * $rl), 90, 90)
    $path.AddArc($x0, $y0, (2 * $rl), (2 * $rl), 180, 90)
    $path.CloseFigure()
}
function TextPath($text, $size) {
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $path.AddString($text, $family, 0, $size, (New-Object System.Drawing.PointF(0, 0)),
        [System.Drawing.StringFormat]::GenericTypographic)
    return $path
}
function Move-Path($path, $dx, $dy) {
    $m = New-Object System.Drawing.Drawing2D.Matrix
    $m.Translate($dx, $dy)
    $path.Transform($m)
}
function Add-Weight($g, $path, $brush, $width) {
    $g.FillPath($brush, $path)
    if ($width -gt 0) {
        $pen = New-Object System.Drawing.Pen($brush, $width)
        $pen.LineJoin = 'Round'
        $g.DrawPath($pen, $path)
    }
}

# ---- lockup, 460x460 layer (screen x 410..869, y 24..483) ----
$diameter = 96.0
$s = $diameter / 334.0                      # reference symbol is 334 units wide
$left = (460 - (1697 - 108) * $s) / 2
$midY = 240 - 24                            # screen y 240
$bmp, $g = New-Layer 460 460
$logo = [System.Drawing.Image]::FromFile((Join-Path $Dir 'factory_logo.png'))
# Factory chrome ring: centre (230.5, 230.5), diameter 278 in the 460x460 layer.
$big = [int][math]::Round($diameter)
$small = New-Object System.Drawing.Bitmap($big, $big, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$sg = [System.Drawing.Graphics]::FromImage($small)
$sg.InterpolationMode = 'HighQualityBicubic'
$sg.PixelOffsetMode = 'HighQuality'
$wrap = New-Object System.Drawing.Imaging.ImageAttributes
$wrap.SetWrapMode('TileFlipXY')
$sg.DrawImage($logo, (New-Object System.Drawing.Rectangle(0, 0, $big, $big)), 91.5, 91.5, 278, 278, 'Pixel', $wrap)
$texture = New-Object System.Drawing.TextureBrush($small, [System.Drawing.Drawing2D.WrapMode]::Clamp)
$texture.TranslateTransform([single]$left, [single]($midY - $diameter / 2))
$g.FillEllipse($texture, [single]$left, [single]($midY - $diameter / 2), [single]$diameter, [single]$diameter)

$word = New-Object System.Drawing.Drawing2D.GraphicsPath
# S
$word.StartFigure()
$word.AddLine(747, 835, 747, 870)
$word.AddLine(747, 870, 610, 870)
$word.AddBezier(610, 870, 597, 870, 597, 874, 597, 884)
$word.AddBezier(597, 884, 597, 896, 600, 898, 612, 898)
$word.AddLine(612, 898, 708, 898)
$word.AddBezier(708, 898, 742, 898, 752, 912, 752, 940)
$word.AddLine(752, 940, 752, 955)
$word.AddBezier(752, 955, 752, 988, 738, 1000, 705, 1000)
$word.AddLine(705, 1000, 551, 1000)
$word.AddLine(551, 1000, 551, 964)
$word.AddLine(551, 964, 690, 964)
$word.AddBezier(690, 964, 704, 964, 706, 960, 706, 949)
$word.AddBezier(706, 949, 706, 938, 702, 935, 690, 935)
$word.AddLine(690, 935, 594, 935)
$word.AddBezier(594, 935, 560, 935, 550, 922, 550, 895)
$word.AddLine(550, 895, 550, 878)
$word.AddBezier(550, 878, 550, 846, 566, 835, 598, 835)
$word.CloseFigure()
Polygon $word @(607,793, 642,793, 656,805, 670,793, 705,793, 676,822, 636,822)          # caron
Polygon $word @(781,835, 831,835, 831,904, 922,835, 985,835, 896,908, 989,1000, 925,1000, 858,933, 831,954, 831,1000, 781,1000)  # K
RoundRect $word 996 833 1213 1001 52 52                                                 # O
RoundRect $word 1048 871 1161 965 20 20
RoundRect $word 1247 835 1451 1000 2 54                                                 # D
RoundRect $word 1297 872 1399 964 2 22
Polygon $word @(1457,1000, 1544,835, 1614,835, 1698,1000, 1640,1000, 1626,971, 1528,971, 1513,1000)  # A
Polygon $word @(1545,938, 1578,872, 1610,938)
$m = New-Object System.Drawing.Drawing2D.Matrix
$m.Translate([single]($left - 108 * $s), [single]($midY - 917.5 * $s))
$m.Scale([single]$s, [single]$s)
$word.Transform($m)
$g.FillPath((Silver ($midY - 24) ($midY + 24)), $word)
$g.Dispose(); $bmp.Save((Join-Path $Dir 'lockup.png'))

# ---- "Welcome to NeoUI", overlay for image 0 ----
$bmp, $g = New-Layer 1280 490
$a = TextPath 'Welcome to' 46
$b = TextPath 'NeoUI' 46
$ab = $a.GetBounds(); $bb = $b.GetBounds()
$gap = 15
$x = 640 - ($ab.Width + $gap + $bb.Width) / 2
$dy = 352 - ($bb.Y + $bb.Height / 2)
Move-Path $a ($x - $ab.X) $dy
Move-Path $b ($x + $ab.Width + $gap - $bb.X) $dy
$brush = Silver 335 370
Add-Weight $g $a $brush 0.3
Add-Weight $g $b $brush 1.9
$g.Dispose(); $bmp.Save((Join-Path $Dir 'welcome.png'))

# ---- credit line, overlay for image 6 (screen rows 490..639) ----
$bmp, $g = New-Layer 1280 150
$a = TextPath 'Developed with' 26
$b = TextPath 'by Prelitsch' 26
$cap = (TextPath 'D' 26).GetBounds()
$ab = $a.GetBounds(); $bb = $b.GetBounds()
$heartW = 22.0; $heartH = 19.0; $gap = 9
$x = 640 - ($ab.Width + $gap + $heartW + $gap + $bb.Width) / 2
$mid = 596 - 490                            # same centre line as the CANTON label
$dy = $mid - ($cap.Y + $cap.Height / 2)
Move-Path $a ($x - $ab.X) $dy
$hx = $x + $ab.Width + $gap
Move-Path $b ($hx + $heartW + $gap - $bb.X) $dy
$grey = New-Object System.Drawing.SolidBrush((Color 178 186 196))
Add-Weight $g $a $grey 0.3
Add-Weight $g $b $grey 0.3
$heart = New-Object System.Drawing.Drawing2D.GraphicsPath
$heart.AddBezier(11, 19, 5, 14.5, 0, 10.5, 0, 5.5)
$heart.AddBezier(0, 5.5, 0, 2.2, 2.6, 0, 5.7, 0)
$heart.AddBezier(5.7, 0, 8.2, 0, 10.2, 1.6, 11, 3.8)
$heart.AddBezier(11, 3.8, 11.8, 1.6, 13.8, 0, 16.3, 0)
$heart.AddBezier(16.3, 0, 19.4, 0, 22, 2.2, 22, 5.5)
$heart.AddBezier(22, 5.5, 22, 10.5, 17, 14.5, 11, 19)
$heart.CloseFigure()
Move-Path $heart $hx ($mid - $heartH / 2)
$g.FillPath((New-Object System.Drawing.SolidBrush((Color 232 40 62))), $heart)
$g.Dispose(); $bmp.Save((Join-Path $Dir 'credit.png'))
'''


def overlays(model):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        w, h, px = model['images'][1]
        write_png(tmp / 'factory_logo.png', w, h, px, 'RGBA')
        script = tmp / 'overlays.ps1'
        script.write_text(OVERLAY_PS1, encoding='ascii')
        subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script),
                        '-Dir', str(tmp), '-Font', str(FONT_FILE)], check=True)
        return {name: canim.read_png(tmp / (name + '.png')) for name in ('lockup', 'welcome', 'credit')}


def over(base, layer):
    '''Source-over of a straight-alpha layer onto opaque pixels of the same size.'''
    out = bytearray(base)
    for i in range(0, len(out), 4):
        a = layer[i + 3]
        if a:
            for c in range(3):
                out[i + c] = (layer[i + c] * a + out[i + c] * (255 - a) + 127) // 255
    return bytes(out)


def lockup_candidate(model):
    base = candidate(model, horizon_canvas, ICE)
    layers = overlays(model)
    images = list(base['images'])
    images[0] = (W, SPLIT, over(images[0][2], layers['welcome'][2]))
    images[6] = (W, H - SPLIT, over(images[6][2], layers['credit'][2]))
    images[1] = layers['lockup']
    for n in (2, 3, 4):     # factory wording and both ring glints: fully transparent
        w, h, px = images[n]
        images[n] = (w, h, bytes(len(px)))
    return dict(model, images=images)


# 5x7 labels for the comparison sheet (there is no font library here).
FONT = {
    'N': ('10001', '11001', '10101', '10101', '10011', '10001', '10001'),
    'O': ('01110', '10001', '10001', '10001', '10001', '10001', '01110'),
    'W': ('10001', '10001', '10001', '10101', '10101', '11011', '10001'),
    'A': ('01110', '10001', '10001', '11111', '10001', '10001', '10001'),
    'B': ('11110', '10001', '10001', '11110', '10001', '10001', '11110'),
    'C': ('01110', '10001', '10000', '10000', '10000', '10001', '01110'),
}


def label(tile, text, scale=3):
    rgba, w, h = tile
    out = bytearray(rgba)
    for n, char in enumerate(text):
        for row, bits in enumerate(FONT[char]):
            for col, bit in enumerate(bits):
                if bit != '1':
                    continue
                for dy in range(scale):
                    for dx in range(scale):
                        i = ((12 + row * scale + dy) * w + 14 + (n * 6 + col) * scale + dx) * 4
                        out[i:i + 4] = b'\xff\xff\xff\xff'
    return bytes(out), w, h


def frames(model):
    sim = canim.simulate(model)
    length = max(a[2] + a[3] for a in sim[2])
    times = [int(length * n / 11) for n in range(12)]
    return times, [canim.render(model, sim, t) for t in times]


def main():
    source_raw, source_blob, source = canim.load(SOURCE)
    BUILD.mkdir(parents=True, exist_ok=True)
    PREVIEW.mkdir(parents=True, exist_ok=True)
    sim = canim.simulate(source)
    current = canim.render(source, sim, max(a[2] + a[3] for a in sim[2]))
    tiles = [label(canim.shrink(current, W, H, 2), 'NOW')]
    print('original: %d bytes' % len(source_raw))
    for key, (name, canvas_of, glint) in DESIGNS.items():
        path = BUILD / ('splash_%s_%s.canim' % (key, name))
        blob = canim.build(candidate(source, canvas_of, glint))
        path.write_bytes(zlib.compress(blob, canim.ZLIB_LEVEL))
        raw, model, changed = verify(path, source_blob, source)
        times, rendered = frames(model)
        write_png(PREVIEW / ('%s_%s_final.png' % (key, name)), W, H, rendered[-1], 'RGBA')
        canim.sheet([canim.shrink(f, W, H, 4) for f in rendered], 3,
                    PREVIEW / ('%s_%s_contact.png' % (key, name)))
        tiles.append(label(canim.shrink(rendered[-1], W, H, 2), key))
        print('%s %s: %d bytes (%+d vs original), %s factory range, changed images %s, '
              'program and sizes identical; sheet times %s' % (
                  key, name, len(raw), len(raw) - len(source_raw),
                  'inside' if FACTORY_RANGE[0] <= len(raw) <= FACTORY_RANGE[1] else 'OUTSIDE',
                  changed, times))
    canim.sheet(tiles, 2, PREVIEW / 'comparison.png')

    path = BUILD / 'splash_B2_neoui.canim'
    path.write_bytes(zlib.compress(canim.build(lockup_candidate(source)), canim.ZLIB_LEVEL))
    raw, model, changed = verify(path, source_blob, source, (0, 1, 2, 3, 4, 6))
    times, rendered = frames(model)
    write_png(PREVIEW / 'B2_neoui_final.png', W, H, rendered[-1], 'RGBA')
    canim.sheet([canim.shrink(f, W, H, 4) for f in rendered], 3, PREVIEW / 'B2_neoui_contact.png')
    print('B2 neoui: %d bytes (%+d vs original), %s factory range, changed images %s, '
          'program and sizes identical; sheet times %s' % (
              len(raw), len(raw) - len(source_raw),
              'inside' if FACTORY_RANGE[0] <= len(raw) <= FACTORY_RANGE[1] else 'OUTSIDE',
              changed, times))


if __name__ == '__main__':
    main()
