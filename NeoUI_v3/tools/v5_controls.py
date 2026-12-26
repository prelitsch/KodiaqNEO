#!/usr/bin/env python3
"""v5 controls: square buttons, popup and push panels, underline frames, grey panels, tune arrows.

Editable master. Every picture keeps its size and the position of its outline, so the firmware's
stretch insets still apply. Corner radii stay at 8 px or less and inside the fixed edge zones.
Running this file writes the before/after sheet neoui_previews/v5/controls.png.

Left alone on purpose: alpha masks and blanks (182, 184, 186, 188, 189, 191, 969, 970, 1112, 1115,
1370), records already redrawn (183, 185, 190, 1118, 1125, 1128, 1373), turn indicator telltales
(129, 130, 732, 733), M.I.B. main menu frames (2323-2325) and 1571 (light key, label colour unknown).
"""
from floating_glass import ICE, POPUP_EDGE, POPUP_FILL, WHITE, blank, over, panel, popup, recolour, strokes

BASE = (5, 8, 12)
OK_GREEN = (92, 224, 128)    # the checkmark means "OK", so it stays green

# Popup pointers: same shape, popup colours.
POINTERS = (187, 968, 971, 1113)
# Popup and push panels: id -> (left, top, right, bottom, radius).
POPUPS = {1371: (9, 9, 67, 67, 8), 1372: (9, 9, 67, 67, 8), 1374: (9, 9, 67, 67, 7),
          1375: (9, 9, 67, 67, 6), 1376: (0, 0, 76, 76, 8), 1557: (14, 14, 86, 86, 8),
          1558: (14, 14, 86, 86, 8), 1556: (14, 14, 86, 86, 8), 1569: (11, 11, 93, 93, 8)}
HOLE = {1556: (23, 23, 77, 77)}    # map-in-map window stays see-through
DIVIDER = {1569: (12, 71, 92)}     # left, row, right of the line above the range popup footer
# Square buttons: id -> (box, edge strength taken from the original frame, open side).
BUTTONS = {909: ((10, 10, 50, 50, 8), 230, 'bottom'), 910: ((10, 10, 50, 50, 8), 230, None),
           911: ((10, 10, 50, 50, 8), 128, None), 912: ((10, 10, 50, 50, 8), 230, 'bottom'),
           913: ((10, 10, 50, 50, 8), 230, None), 914: ((10, 10, 50, 50, 8), 191, None),
           915: ((10, 10, 50, 50, 8), 255, None), 916: ((10, 10, 50, 50, 8), 255, None),
           1152: ((0, 1, 73, 69, 8), 132, 'right'), 1153: ((0, 1, 72, 69, 8), 132, None),
           1154: ((1, 1, 72, 69, 8), 132, None), 1389: ((5, 5, 76, 76, 4), 132, None),
           1390: ((5, 5, 76, 76, 4), 66, None), 1391: ((10, 10, 71, 71, 5), 115, None),
           1515: ((19, 9, 59, 78, 3), 132, None)}
ENTRY_FIELD = {1155: (1, 1, 72, 69, 8)}
# Thin underline frames and separators.
LINES = (1114, 1119, 1120, 1121, 1122, 1123, 1124, 1126, 1127, 1129, 1130)
# Tune arrows: id -> (outline source, pressed). The dim ones give the outline without the glow.
ARROWS = {1157: (1158, True), 1158: (1158, False), 1159: (1160, True), 1160: (1160, False)}
CHECK = 206


def button(w, h, box, level, open_side):
    x0, y0, x1, y1, r = box
    if open_side == 'bottom':
        y1 += r+2
    if open_side == 'right':
        x1 += r+2
    out = blank(w, h)
    panel(out, w, (x0, y0, x1, y1, r), POPUP_FILL, 255, border=round(level*0.8), border_rgb=WHITE)
    if open_side == 'bottom':
        out[box[3]*w*4:] = bytes(len(out)-box[3]*w*4)
    if open_side == 'right':
        for y in range(h):
            out[(y*w+box[2])*4:(y+1)*w*4] = bytes((w-box[2])*4)
    return out


def popup_panel(row, box):
    w, h = row['width'], row['height']
    out = popup(w, h, box)
    i = row['id']
    if i in DIVIDER:
        x0, y, x1 = DIVIDER[i]
        for x in range(x0, x1):
            over(out, (y*w+x)*4, POPUP_EDGE, 110)
    if i in HOLE:
        x0, y0, x1, y1 = HOLE[i]
        for y in range(y0, y1):
            out[(y*w+x0)*4:(y*w+x1)*4] = bytes((x1-x0)*4)
    return out


def entry_field(w, h, box):
    out = blank(w, h)
    panel(out, w, box, POPUP_FILL, 140, 165, border=110, border_rgb=WHITE)
    return out


def hairlines(row):
    """Lines stay on their pixels: grey becomes glass white of the same weight, black turns soft."""
    raw = row['raw']
    out = bytearray(raw)
    for k in range(0, len(raw), 4):
        r, g, b, a = raw[k:k+4]
        if not a:
            continue
        if max(r, g, b) < 20:
            out[k:k+4] = bytes((0, 0, 0, a*90//255))
        else:
            out[k:k+4] = bytes(WHITE+(a*g//255,))
    return out


def slab(w, h, box, rgb, top, bottom, edge_rgb, edge):
    """Dark opaque base with a tinted glass layer, so white text stays readable."""
    out = blank(w, h)
    panel(out, w, box, BASE, 255)
    panel(out, w, box, rgb, top, bottom, border=edge, border_rgb=edge_rgb)
    return out


def field_column(row):
    """Display settings column (four fields): dark panel, the two separators kept."""
    w, h, raw = row['width'], row['height'], row['raw']
    out = slab(w, h, (5, 5, 113, 453, 8), WHITE, 30, 18, WHITE, 80)
    for y in range(12, h-12):
        for x in range(12, w-12):
            k = (y*w+x)*4
            if raw[k+3] == 255 and max(raw[k:k+3]) < 20:
                over(out, k, WHITE, 60)
    return out


def ambient_slider(row):
    """One dark glass bar replaces the light frame; the see-through window and its track are kept."""
    w, h, raw = row['width'], row['height'], row['raw']
    out = slab(w, h, (2, 3, w-2, h-3, 8), WHITE, 34, 20, WHITE, 90)
    for y in range(3, h-3):
        for x in range(82, w-82):
            k = (y*w+x)*4
            a = raw[k+3]
            if 0 < a < 255:    # translucent window, track and its highlight
                out[k:k+4] = raw[k:k+4] if raw[k+1] < 180 else bytes(ICE+(a*3//4,))
    return out


def display_slider(row):
    """Wide slider bar: soft edge lines, navy glass fill, ice track."""
    raw = row['raw']
    out = bytearray(raw)
    for k in range(0, len(raw), 4):
        r, g, b, a = raw[k:k+4]
        if not a:
            continue
        if g > 200:
            out[k:k+4] = bytes(POPUP_EDGE+(a*120//255,))
        elif g > 40:
            out[k:k+4] = bytes(ICE+(a*150//255,))
        elif a >= 179:
            out[k:k+4] = bytes(POPUP_FILL+(a*205//179 if a < 200 else a,))
    return out


def shape(row, floor=200):
    """Box of the solid part of the picture."""
    w, raw = row['width'], row['raw']
    xs = [k//4 % w for k in range(0, len(raw), 4) if raw[k+3] > floor]
    ys = [k//4//w for k in range(0, len(raw), 4) if raw[k+3] > floor]
    return min(xs), min(ys), max(xs)+1, max(ys)+1


def triangle(dst, w, points, rgb, alpha):
    """Anti-aliased filled triangle (4 x 4 samples per pixel)."""
    (ax, ay), (bx, by), (cx, cy) = points
    for y in range(len(dst)//4//w):
        for x in range(w):
            hit = 0
            for sy in range(4):
                for sx in range(4):
                    px, py = x+(sx+.5)/4, y+(sy+.5)/4
                    d1 = (bx-ax)*(py-ay)-(by-ay)*(px-ax)
                    d2 = (cx-bx)*(py-by)-(cy-by)*(px-bx)
                    d3 = (ax-cx)*(py-cy)-(ay-cy)*(px-cx)
                    hit += (d1 >= 0 and d2 >= 0 and d3 >= 0) or (d1 <= 0 and d2 <= 0 and d3 <= 0)
            if hit:
                over(dst, (y*w+x)*4, rgb, alpha*hit/16)


def arrow(row, outline_row, pressed):
    w, h = row['width'], row['height']
    x0, y0, x1, y1 = shape(outline_row)
    x0, y0, x1, y1 = x0+2, y0+2, x1-2, y1-2
    src = outline_row['raw']
    ow = outline_row['width']
    # The arrow points away from its tall side.
    left = sum(src[(y*ow+x0+1)*4+3] > 200 for y in range(outline_row['height']))
    right = sum(src[(y*ow+x1-2)*4+3] > 200 for y in range(outline_row['height']))
    back, tip = (x0, x1) if left > right else (x1, x0)
    points = [(back, y0), (tip, (y0+y1)/2), (back, y1)]
    out = blank(w, h)
    triangle(out, w, points, ICE if pressed else WHITE, 120 if pressed else 24)
    edges = list(zip(points, points[1:]+points[:1]))
    if pressed:
        strokes(out, w, edges, ICE, 7)
        out[3::4] = bytes(v*2//5 for v in out[3::4])
        triangle(out, w, points, ICE, 150)
    strokes(out, w, edges, ICE if pressed else WHITE, 2.6)
    return out


def checkmark(row):
    w, h = row['width'], row['height']
    x0, y0, x1, y1 = shape(row)
    dx, dy = x1-x0, y1-y0
    points = [(x0+3, y0+dy*0.55), (x0+dx*0.36, y1-3), (x1-3, y0+3)]
    out = blank(w, h)
    strokes(out, w, list(zip(points, points[1:])), OK_GREEN, 4.6)
    return out


def icons(old):
    """old: id -> record. Returns id -> new pixels."""
    out = {i: recolour(old[i]['raw']) for i in POINTERS}
    out.update({i: popup_panel(old[i], box) for i, box in POPUPS.items()})
    for i, (box, level, open_side) in BUTTONS.items():
        out[i] = button(old[i]['width'], old[i]['height'], box, level, open_side)
    for i, box in ENTRY_FIELD.items():
        out[i] = entry_field(old[i]['width'], old[i]['height'], box)
    out.update({i: hairlines(old[i]) for i in LINES})
    # Grey panels. The lighter original of each pair stays the brighter one.
    for i, box, rgb, top, bottom, edge_rgb, edge in (
            (1116, (3, 5, 47, 89, 4), WHITE, 26, 40, WHITE, 90),
            (1117, (3, 5, 47, 89, 4), ICE, 62, 88, ICE, 220),
            (944, (2, 3, 41, 84, 4), WHITE, 48, 66, WHITE, 150),
            (1962, (6, 6, 160, 465, 8), WHITE, 22, 36, WHITE, 80)):
        out[i] = slab(old[i]['width'], old[i]['height'], box, rgb, top, bottom, edge_rgb, edge)
    out[1927] = field_column(old[1927])
    out[1928] = ambient_slider(old[1928])
    out[2132] = display_slider(old[2132])
    for i, (source, pressed) in ARROWS.items():
        out[i] = arrow(old[i], old[source], pressed)
    out[CHECK] = checkmark(old[CHECK])
    return {i: bytes(v) for i, v in out.items()}


def sheet():
    """Before (left) and after (right) of every changed picture over a mid-dark backdrop."""
    from pathlib import Path
    from mcf_inventory import parse, write_png
    project = Path(__file__).resolve().parents[1]
    _, rows = parse(project/'neoui_build/v4/NeoUI_v4_skin3.mcf')
    old = {r['id']: r for r in rows}
    new = icons(old)
    width, gap = 1600, 14
    cells, x, y, line = [], gap, gap, 0
    for i in sorted(new):
        w, h = old[i]['width'], old[i]['height']
        zoom = 2 if max(w, h) <= 104 else 1
        stacked = w > 700
        cw = w*zoom if stacked else 2*w*zoom+6
        ch = 2*h+6 if stacked else h*zoom
        if x+cw > width-gap:
            x, y, line = gap, y+line+gap, 0
        cells.append((i, x, y, zoom, stacked))
        x, line = x+cw+2*gap, max(line, ch)
    height = y+line+gap
    canvas = bytearray()
    for cy in range(height):
        for cx in range(width):
            canvas += bytes((70, 82, 96, 255) if (cx//8+cy//8) % 2 else (60, 72, 86, 255))
    for i, x, y, zoom, stacked in cells:
        w, h = old[i]['width'], old[i]['height']
        for n, raw in enumerate((old[i]['raw'], new[i])):
            left = x if stacked else x+n*(w*zoom+6)
            top = y+n*(h+6) if stacked else y
            for py in range(h*zoom):
                for px in range(w*zoom):
                    s = (py//zoom*w+px//zoom)*4
                    a = raw[s+3]
                    if a:
                        d = ((top+py)*width+left+px)*4
                        for c in range(3):
                            canvas[d+c] = (raw[s+c]*a+canvas[d+c]*(255-a))//255
    target = project/'neoui_previews/v5/controls.png'
    write_png(target, width, height, bytes(canvas), 'RGBA')
    print(f'{len(new)} records -> {target} {width}x{height}')
    print(sorted(new))


if __name__ == '__main__':
    sheet()
