#!/usr/bin/env python3
"""Now/proposed preview of the navigation route panel, the map side window and the POI stack.

Preview only. Reads the v8 skin payload and the restyled images.cff, draws proposed bitmaps in memory and
writes one self-contained page: neoui_previews/nav_panel/compare.html. No build, no packaging, no SD.
"""
import base64
import struct
import sys
import zlib
from pathlib import Path

sys.dont_write_bytecode = True

from cff import Cff
from fine_line_icons import Canvas, arc, line, place
from mcf_inventory import parse
from nav_icons import ECO, FASTEST, HIGHWAY, MERIDIANS, MOUNTAINS, PARALLELS, SATELLITE, SHORTEST, TOLL, TUNNEL
from nav_v2_design import BADGES, EDGE, Art, balloon, head

PROJECT = Path(__file__).resolve().parents[1]
SKIN = PROJECT/'neoui_build/v8/NeoUI_v8_skin3.mcf'
IMAGES = PROJECT/'neoui_build/nav_v2/images.cff'
OUT = PROJECT/'neoui_previews/nav_panel/compare.html'

PANEL = (22, 22, 24)        # the v8 popup graphite
PANEL_EDGE = (52, 52, 58)
SECONDARY = (174, 174, 178)
WHITE = (242, 242, 247)
GREEN, RED, ORANGE = (48, 209, 88), (255, 69, 58), (255, 159, 10)


def png(width, height, rgba):
    def chunk(tag, data):
        return struct.pack('>I', len(data))+tag+data+struct.pack('>I', zlib.crc32(tag+data))
    scan = b''.join(b'\0'+rgba[y*width*4:(y+1)*width*4] for y in range(height))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(scan, 9))+chunk(b'IEND', b''))


def uri(data):
    return 'data:image/png;base64,'+base64.b64encode(data).decode('ascii')


# ---- proposed skin bitmaps ---------------------------------------------------------------------

def rounded(width, height, box, radii, fill, alpha=1.0, edge=None):
    """Rounded rectangle; radii = (top left, top right, bottom right, bottom left)."""
    x0, y0, x1, y1 = box
    out = bytearray(width*height*4)
    for y in range(y0, y1):
        for x in range(x0, x1):
            px, py = x+.5, y+.5
            left, top = px < (x0+x1)/2, py < (y0+y1)/2
            r = radii[(0 if left else 1) if top else (3 if left else 2)]
            dx = max((x0+r)-px, px-(x1-r), 0)
            dy = max((y0+r)-py, py-(y1-r), 0)
            d = (dx*dx+dy*dy)**.5-r if r else -min(px-x0, x1-px, py-y0, y1-py)
            cover = max(0.0, min(1.0, .5-d))
            if cover:
                colour = edge if edge and d > -1.5 else fill
                out[(y*width+x)*4:(y*width+x)*4+4] = bytes((*colour, int(255*alpha*cover+.5)))
    return out


def header(divider):
    out = rounded(71, 71, (0, 0, 71, 71), (0, 14, 0, 0) if divider else (14, 0, 0, 0), PANEL, .96)
    for x in range(71):                     # hairline under the title
        if out[(70*71+x)*4+3]:
            out[(70*71+x)*4:(70*71+x)*4+3] = bytes(PANEL_EDGE)
    if divider:
        for y in range(16, 55):             # short, quiet divider instead of the full-height white one
            out[y*71*4:y*71*4+4] = bytes((72, 72, 78, 255))
    return bytes(out)


def strokes(width, height, shapes, colour, half, factor=.86):
    """Shapes of the 48 unit grid, centred, one colour."""
    scale = min(width, height)/48*factor
    canvas = Canvas(width, height, (0, 0, 0))
    canvas.paint(canvas.coverage(place(shapes, scale, width/2-24*scale, height/2-24*scale), half), colour)
    return bytes(canvas.bytes((0, 0, 0)))


def route_badge(glyph, centre, colour):
    """Filled circle in the route type colour with the same symbol (without the road) in white."""
    canvas = Canvas(72, 72, (0, 0, 0))
    canvas.paint(canvas.coverage([arc(36, 36, 14, 14)], 14.5), colour)
    scale = 1.35
    canvas.paint(canvas.coverage(place(glyph, scale, 36-centre[0]*scale, 36-centre[1]*scale), 1.7), (255, 255, 255))
    return bytes(canvas.bytes((0, 0, 0)))


def close_button():
    canvas = Canvas(78, 52, (0, 0, 0))
    canvas.paint(canvas.coverage([arc(39, 26, 9.5, 9.5)], 9.8), (58, 58, 64))
    canvas.paint(canvas.coverage([line((33, 20), (45, 32)), line((45, 20), (33, 32))], 1.2), WHITE)
    return bytes(canvas.bytes((0, 0, 0)))


def chevron():
    canvas = Canvas(78, 52, (0, 0, 0))
    canvas.paint(canvas.coverage([line((30, 22), (39, 31), (48, 22))], 1.3), SECONDARY)
    return bytes(canvas.bytes((0, 0, 0)))


def proposed():
    """Record id -> (width, height, rgba)."""
    new = {
        1247: (72, 72, route_badge(ECO, (14, 16), GREEN)),
        1246: (72, 72, route_badge(FASTEST, (14, 13.5), RED)),
        1245: (72, 72, route_badge(SHORTEST, (8, 16), ORANGE)),
        2298: (8, 8, bytes((*PANEL, 255))*64),      # real record is 800x480, one flat colour either way
        1680: (100, 160, bytes(rounded(100, 160, (14, 14, 86, 146), (16, 16, 16, 16), PANEL, .96, PANEL_EDGE))),
        1151: (71, 71, header(False)),
        1150: (71, 71, header(True)),
        1001: (78, 52, chevron()),
        1002: (78, 52, close_button()),
    }
    for ident, shapes in ((133, TUNNEL), (135, TOLL), (136, HIGHWAY)):
        new[ident] = (40, 40, strokes(40, 40, shapes, SECONDARY, .95))
    for ident, shapes in ((310, SATELLITE), (311, MERIDIANS), (312, PARALLELS), (313, MOUNTAINS)):
        new[ident] = (52, 52, strokes(52, 52, shapes, SECONDARY, 1.0))
    return new


# ---- POI stack ---------------------------------------------------------------------------------

def subtle_stack(light):
    """One smaller, translucent disc behind the badge (the v2 design has two solid ones)."""
    size = (66, 66)
    cx, cy, r, tip, _, ring_w = BADGES[(58, 58)]
    front = balloon('A', cx, cy+8, r, tip+8)
    disc = head('A', cx+6, cy+8-6, r*.80)

    def behind(x, y):
        return max(disc(x, y), -front(x, y)+.8)
    art = Art(*size)
    art.fill(behind, (255, 255, 255) if light else (176, 182, 194), .45)
    art.fill(lambda x, y: max(behind(x, y), -disc(x, y)-ring_w*.6), (255, 255, 255), .35)
    return art.png()


# ---- page --------------------------------------------------------------------------------------

def img(source, x, y, w, h, extra=''):
    return f'<img src="{source}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{extra}">'


def nine(source, x, y, w, h, insets):
    """Stretched record with fixed edges, insets = (top, right, bottom, left)."""
    top, right, bottom, left = insets
    return (f'<i style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-style:solid;'
            f'border-width:{top}px {right}px {bottom}px {left}px;'
            f'border-image:url({source}) {top} {right} {bottom} {left} fill stretch"></i>')


def text(value, x, y, size, width=None, align='left'):
    box = f'width:{width}px;text-align:{align};' if width else ''
    return f'<b style="left:{x}px;top:{y}px;font-size:{size}px;{box}">{value}</b>'


def route_panel(pic):
    out = [nine(pic[1372], 0, 0, 360, 443, (20, 20, 20, 20)), img(pic[2298], 11, 11, 338, 421)]
    cards = ((1247, '420', '5:10'), (1246, '431', '4:45'), (1245, '398', '5:32'))
    for n, (icon, distance, time) in enumerate(cards):
        y = 11+n*143
        out.append(img(pic[icon], 11+41, y+28, 72, 72))
        out.append(text(f'{distance}<small>km</small>', 11+123, y+14, 36, 150, 'right'))
        out.append(text(f'{time}<small>h</small>', 11+123, y+67, 36, 150, 'right'))
        for k, hint in enumerate((135, 133, 136)):
            out.append(img(pic[hint], 11+283, y+4+k*40, 40, 40))
        out.append(f'<s style="left:14px;top:{y+129}px;width:332px;height:3px"></s>')
    return f'<div class="stage" style="width:360px;height:443px">{"".join(out)}</div>'


def side_window(pic):
    out = [nine(pic[1680], 0, 0, 426, 423, (85, 30, 30, 30)),
           nine(pic[1151], 16, 16, 314, 65, (30, 20, 20, 20)),
           nine(pic[1150], 330, 16, 80, 65, (30, 20, 20, 20)),
           text('Position', 48, 26, 40),
           img(pic[1001], 244, 23, 78, 52), img(pic[1002], 331, 22, 78, 52)]
    rows = ((312, '12°34\'56.7"N'), (311, '012°34\'56.7"O'), (313, '123m'), (310, '8/12'))
    for n, (icon, value) in enumerate(rows):
        y = 92+n*74
        out.append(img(pic[icon], 36, y+8, 52, 52))
        out.append(text(value, 108, y+12, 36, 272, 'right'))
    out.append(text('GPS', 210, 92+3*74+16, 30))
    return f'<div class="stage" style="width:426px;height:423px">{"".join(out)}</div>'


FINDINGS = '''
<h2>What draws each element (skin3 = v8 record ids)</h2>
<table><tr><th>Element</th><th>Drawn by</th><th>Colour</th><th>Can change</th></tr>
<tr><th colspan="4">Route options panel (view Nmn, initWidgets_120/180)</th></tr>
<tr><td>Outer frame, rounded</td><td>MCF 1372 (logical 317, push-up window), stretched, 20 px edges</td><td>in bitmap</td><td>yes; used by this logical image only</td></tr>
<tr><td>Body fill</td><td>MCF 2298 (logical 258, button container gradient), flat black 800x480</td><td>in bitmap</td><td>yes; same record also feeds flying window, push-up and subspeller gradients</td></tr>
<tr><td>Route type icons eco / fastest / shortest</td><td>MCF 1247 / 1246 / 1245, 72x72</td><td>green, red, orange are pixels in the bitmap; drawn untinted</td><td>yes</td></tr>
<tr><td>Toll / tunnel / motorway icons (also ferry 134, vignette 132)</td><td>MCF 135 / 133 / 136, 40x40</td><td>near-white mask; the view sets a widget colour on them</td><td>shape and alpha yes; tint is firmware</td></tr>
<tr><td>Colour bars 12x72</td><td>MCF 65 / 64 / 63 (eco / fastest / shortest)</td><td>grey (v7), red, orange in bitmap</td><td>yes; wired in the view but not visible in the photo</td></tr>
<tr><td>White separators 332x3</td><td>widget with the fully transparent dummy record 145; the line itself is painted by firmware code</td><td>firmware colour constant (white)</td><td><b class="no">no</b> (inferred from the view code, not proven on the car)</td></tr>
<tr><td>km, h, figures</td><td>font glyphs, 36 px</td><td>firmware constant white</td><td><b class="no">no</b></td></tr>
<tr><td>Card size, positions, icon column</td><td>view code: cards 338x132, pitch 143</td><td></td><td><b class="no">no</b></td></tr>
<tr><th colspan="4">Map side window "Position" (view Nmn, initWidgets_600; Nmg and Nwm have the same parts)</th></tr>
<tr><td>Body and thin border (square)</td><td>MCF 1680 (logical 368, interactive mode), 426x423</td><td>in bitmap (black, grey edge)</td><td>yes. The passive mode record 1557 is already rounded graphite; 1680 was never restyled</td></tr>
<tr><td>Title area gradient</td><td>MCF 1151 (title button) and 1150 (close button), pressed 1721</td><td>bluish gradient in bitmap</td><td>yes</td></tr>
<tr><td>Vertical divider</td><td>painted into the left column of MCF 1150</td><td>in bitmap</td><td>yes</td></tr>
<tr><td>Chevron / close X</td><td>MCF 1001 (logical 1346; also two other dropdown arrows) / MCF 1002</td><td>in bitmap</td><td>yes; the chevron change shows in settings dropdowns too</td></tr>
<tr><td>Latitude / longitude / altitude / satellite</td><td>MCF 312 / 311 / 313 / 310, 52x52</td><td>near-white in bitmap</td><td>yes</td></tr>
<tr><td>Title, coordinates, "GPS", 8/12</td><td>font glyphs, title 40 px</td><td>firmware</td><td><b class="no">no</b></td></tr>
<tr><th colspan="4">Map (left unchanged here)</th></tr>
<tr><td>Road shields (A1, E-70, M-16)</td><td>images.cff, roadicon\\streetlabels\\&lt;country&gt;\\*.png, placed by resourceConfig.xml</td><td>in bitmap</td><td>technically yes</td></tr>
<tr><td>Road and terrain colours</td><td>MapConfigs\\mapconfig_*.mxf.gz (for example motorway 0xFF872D16 / 0xFFE3DDD5)</td><td>config value</td><td>technically yes</td></tr>
<tr><td>Route line</td><td>same files, route_*_subtour_* entries (route_custom1 0xFFF8B905, economic 0xFF279D2F, fast 0xFF041FC7, short 0xFF004ED0)</td><td>config value</td><td>technically yes; which entry drew the line in the photo is not verified</td></tr>
</table>
<p>images.cff and MapConfigs live in the navigation style ISO, not in the skin. Delivering a changed ISO
has its own test package (neoui_build/nav_sdtest) and is not covered by a skin release. Text uses the car
font; the font here is only a stand-in. Panel positions come from the view code, but nesting offsets are
partly estimated, so treat this as a render approximation, not a screenshot.</p>'''

STYLE = '''body{background:#101216;color:#e8ebf0;font:15px/1.45 Segoe UI,sans-serif;margin:24px;max-width:1100px}
h2{margin:34px 0 8px}.pair{display:flex;gap:36px;flex-wrap:wrap}.pair>div>p{margin:0 0 6px;color:#9aa3b2}
.map{background:#55655a;padding:26px;border-radius:8px}
.stage{position:relative;color:#fff;font-family:"Segoe UI",sans-serif}
.stage img,.stage i,.stage b,.stage s{position:absolute;margin:0;display:block;box-sizing:border-box}
.stage b{font-weight:400;font-style:normal;white-space:nowrap;line-height:1.2}.stage small{font-size:.65em}
.stage s{background:#fff}
table{border-collapse:collapse;font-size:13.5px}td,th{border-bottom:1px solid #2c2e35;padding:4px 10px;text-align:left;vertical-align:top}
tr th[colspan]{padding-top:18px;color:#8fd19e}.no{color:#ff6b61}.note{color:#9aa3b2}
.poi{position:relative;width:132px;height:132px}.poi img{position:absolute;image-rendering:auto}'''


def pair(now, new):
    return (f'<div class="pair"><div><p>Now (v8)</p><div class="map">{now}</div></div>'
            f'<div><p>Proposed</p><div class="map">{new}</div></div></div>')


def stack_section():
    files = Cff.load(IMAGES).files()
    root = 'poi\\1\\skoda\\'
    badge = uri(files[root+'Gas_Station-06.png'])
    blocks = []
    for label, name, light in (('Dark', 'POI_Stack-06.png', False), ('Light', 'POI_Stack_White-06.png', True)):
        stacks = (('now (images.cff v2)', uri(files[root+'POI_Stack\\'+name])),
                  ('subtler option', uri(subtle_stack(light))))
        for title, stack in stacks:
            blocks.append(f'<div><p>{label}: {title}</p><div class="map"><div class="poi">{img(stack, 0, 0, 132, 132)}'
                          f'{img(badge, 0, 16, 116, 116)}</div></div></div>')
    return ('<h2>Separate option: subtler grouped-POI stack (shown at 2x)</h2><div class="pair">'+''.join(blocks) +
            '</div><p class="note">One disc instead of two, radius 80 percent, about 45 percent opacity, same 66x66 '
            'canvas, so the anchor does not move. The smaller 44 px size and the stack shadows would follow the same '
            'rule. This is in images.cff, independent of the two panels above.</p>')


def main():
    _, rows = parse(SKIN)
    records = {r['id']: r for r in rows}
    ids = (1372, 2298, 1680, 1151, 1150, 1001, 1002, 1247, 1246, 1245, 135, 133, 136, 310, 311, 312, 313)
    now = {i: uri(png(records[i]['width'], records[i]['height'], records[i]['raw'])) for i in ids}
    new = dict(now)
    new.update({i: uri(png(*value)) for i, value in proposed().items()})
    page = ('<!doctype html><html lang="en"><meta charset="utf-8"><title>Navigation panels: now and proposed</title>'
            f'<style>{STYLE}</style><h1>Navigation panels: now and proposed</h1>'
            '<p class="note">Preview only, nothing is built or packaged. All values are dummy data.</p>'
            '<h2>Route options</h2>'+pair(route_panel(now), route_panel(new)) +
            '<p class="note">Changes: body 2298 matches the frame (no black box), route icons become filled colour '
            'badges with the same symbol, hint icons thinner and grey. Separators, text and layout cannot change. '
            'Separate cards are not possible: the buttons have no background image of their own.</p>'
            '<h2>Map side window</h2>'+pair(side_window(now), side_window(new)) +
            '<p class="note">Changes: rounded graphite body and flat title (1680, 1151, 1150), short quiet divider, '
            'round close button, thinner chevron, grey row icons. Rounded corners where the title meets the body '
            'need a check on the car.</p>'+stack_section()+FINDINGS)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding='utf-8')
    print(OUT, OUT.stat().st_size)


if __name__ == '__main__':
    main()
