#!/usr/bin/env python3
"""Floating glass artwork (style B): bottom dock, bar buttons, list rows, tiles and Bluetooth tab icon.

Every picture keeps the size of the record it replaces. Corner radii stay inside the firmware's
stretch insets, so stretched rows and buttons keep their rounded shape.
"""
from math import exp, hypot

WHITE = (232, 244, 250)
ICE = (119, 231, 244)
NEUTRAL = (225, 225, 225)    # glow layers: the car multiplies these by the ambient colour
DOCK = (14, 4, 1266, 88, 30)  # inside the 92 px bar: left, top, right, bottom, radius
CARD = (8, 8, 399, 292, 26)   # HOME panel inside its 407 x 300 picture


def over(dst, i, rgb, alpha):
    """Source-over blend of one straight-alpha pixel; alpha is 0..255."""
    if alpha <= 0:
        return
    s, d = min(alpha, 255)/255, dst[i+3]/255
    out = s+d*(1-s)
    for c in range(3):
        dst[i+c] = round((rgb[c]*s+dst[i+c]*d*(1-s))/out)
    dst[i+3] = round(out*255)


def panel(dst, w, box, rgb, top, bottom=None, border=0, border_rgb=None, width=1.6):
    """Anti-aliased rounded rectangle with a vertical fill fade and a soft edge."""
    x0, y0, x1, y1, r = box
    bottom = top if bottom is None else bottom
    height = len(dst)//4//w
    for y in range(max(0, y0-1), min(height, y1+1)):
        fill = top+(bottom-top)*(y-y0)/max(1, y1-y0)
        for x in range(max(0, x0-1), min(w, x1+1)):
            qx = abs(x+.5-(x0+x1)/2)-((x1-x0)/2-r)
            qy = abs(y+.5-(y0+y1)/2)-((y1-y0)/2-r)
            d = hypot(max(qx, 0), max(qy, 0))+min(max(qx, qy), 0)-r
            inside = max(0.0, min(1.0, .5-d))
            if not inside:
                continue
            i = (y*w+x)*4
            over(dst, i, rgb, fill*inside)
            edge = max(0.0, min(1.0, (width+.5)+d))*inside
            over(dst, i, border_rgb or rgb, border*edge)


def blank(w, h, rgba=(0, 0, 0, 0)):
    return bytearray(bytes(rgba)*(w*h))


def shifted(box, dy):
    return (box[0], box[1]+dy, box[2], box[3]+dy, box[4])


def strokes(dst, w, lines, rgb, width):
    """Rounded line segments, used for the Bluetooth symbol."""
    height = len(dst)//4//w
    for y in range(height):
        for x in range(w):
            best = 99.0
            for (ax, ay), (bx, by) in lines:
                dx, dy = bx-ax, by-ay
                t = max(0.0, min(1.0, ((x+.5-ax)*dx+(y+.5-ay)*dy)/(dx*dx+dy*dy)))
                best = min(best, hypot(x+.5-ax-t*dx, y+.5-ay-t*dy))
            over(dst, (y*w+x)*4, rgb, 255*max(0.0, min(1.0, width/2+.5-best)))


def bluetooth(w, h, rgb):
    cx, cy, s = w/2, h/2, 1.0
    points = [(-9, -9), (9, 9), (0, 18), (0, -18), (9, -9), (-9, 9)]
    path = [(cx+x*s, cy+y*s) for x, y in points]
    out = blank(w, h)
    strokes(out, w, list(zip(path, path[1:])), rgb, 2.6)
    return bytes(out)


def dock_glow(layer, w, dy):
    panel(layer, w, shifted(DOCK, dy), NEUTRAL, 62, 30, border=120)


def home_panel():
    """One HOME panel in the media screen style: soft Aurora light behind a thin glass edge."""
    w, h = 407, 300
    base = blank(w, h, (5, 8, 12, 255))
    panel(base, w, CARD, WHITE, 16, 7, border=52)
    mask = blank(w, h)
    panel(mask, w, CARD, NEUTRAL, 255)
    light = blank(w, h)
    for y in range(h):
        for x in range(w):
            a = exp(-(((x-70)/200)**2+((y-40)/165)**2)*2.2)*0.55
            b = exp(-(((x-345)/190)**2+((y-245)/135)**2)*2.2)*0.40
            dither = ((x*7+y*13) % 16)/16-0.47
            over(light, (y*w+x)*4, NEUTRAL,
                 max(0, round((1-(1-a)*(1-b))*mask[(y*w+x)*4+3]*0.75+dither)))
    panel(light, w, CARD, NEUTRAL, 0, border=60)
    return base, light


def cover_tile(w, h, rgb):
    """Square Bluetooth cover on HOME, matching the media screen card."""
    out = blank(w, h)
    panel(out, w, (3, 3, w-3, h-3, 24), WHITE, 30, 18, border=70)
    cx, cy, s = w/2, h/2, 2.5
    path = [(cx+x*s, cy+y*s) for x, y in [(-9, -9), (9, 9), (0, 18), (0, -18), (9, -9), (-9, 9)]]
    strokes(out, w, list(zip(path, path[1:])), rgb, 4.6)
    return out


POPUP_FILL = (13, 19, 28)
POPUP_EDGE = (150, 170, 186)


def popup(w, h, box):
    """Popup panel: same outline position as the original, rounded inside the stretch insets."""
    x0, y0, x1, y1, r = box
    out = blank(w, h)
    panel(out, w, (x0-2, y0+1, x1+2, y1+3, r+2), (0, 0, 0), 70)
    panel(out, w, box, POPUP_FILL, 242, 236, border=150, border_rgb=POPUP_EDGE)
    return out


def recolour(raw):
    """Popup pointer: keep its shape, move black to the panel colour and grey to the edge colour."""
    out = bytearray(raw)
    for i in range(0, len(out), 4):
        if out[i+3]:
            t = min(1.0, max(out[i:i+3])/56)
            out[i:i+3] = bytes(round(f+(e-f)*t) for f, e in zip(POPUP_FILL, POPUP_EDGE))
    return out


def radio(w, h, on):
    out = blank(w, h)
    c, edge = w//2, ICE if on else WHITE
    panel(out, w, (c-18, h//2-18, c+18, h//2+18, 18), edge, 20, border=235, width=2.6)
    if on:
        panel(out, w, (c-9, h//2-9, c+9, h//2+9, 9), ICE, 255)
    return out


def checkbox(w, h, state):
    out = blank(w, h)
    cx, cy = w//2, h//2
    box = (cx-17, cy-17, cx+17, cy+17, 8)
    if state == 'empty':
        panel(out, w, box, WHITE, 20, border=235, width=2.6)
        return out
    panel(out, w, box, ICE, 255 if state == 'on' else 90, border=255, width=2.6)
    mark = [(cx-9, cy+1), (cx-3, cy+7), (cx+9, cy-6)] if state == 'on' else [(cx-8, cy), (cx+8, cy)]
    strokes(out, w, list(zip(mark, mark[1:])), (8, 16, 24) if state == 'on' else WHITE, 4.2)
    return out


def artwork(old, backgrounds):
    """old: id -> record; backgrounds: id -> pixels already changed by Aurora. Returns id -> pixels."""
    out = {}

    def size(i):
        return old[i]['width'], old[i]['height']

    def new(i, rgba=(0, 0, 0, 0)):
        return blank(*size(i), rgba)

    # Bottom bar: the two layers of the control bar, and the opaque variants.
    glow = new(2092)
    dock_glow(glow, 1280, 0)
    out[2092] = glow
    shade = new(2095)
    panel(shade, 1280, DOCK, (0, 0, 0), 70, 110)
    out[2095] = shade
    out[2093] = new(2093, (4, 7, 11, 255))
    solid = new(2094, (4, 7, 11, 255))
    panel(solid, 1280, DOCK, WHITE, 30, 14, border=55)
    out[2094] = solid
    # Full screen backgrounds that have the bar painted into them.
    for i in (2328, 2340):
        layer = bytearray(backgrounds[i])
        layer[541*1280*4:] = bytes(len(layer)-541*1280*4)
        dock_glow(layer, 1280, 548)
        out[i] = layer
    for i in (2329, 2341):
        layer = bytearray(backgrounds[i])
        layer[541*1280*4:] = bytes((0, 0, 0, 255))*(1280*(640-541))
        out[i] = layer
    # Bar buttons: no separators; selected and pressed become a rounded pill.
    pill = (10, 11, 172, 81, 29)
    for i in (1707, 1717, 1718, 1720):
        out[i] = new(i)
    for i in (1712, 1713, 1714, 1719):
        layer = new(i)
        panel(layer, size(i)[0], pill, ICE, 46, 30, border=120)
        out[i] = layer
    for i in (1715, 1716):
        layer = new(i)
        panel(layer, size(i)[0], pill, ICE, 105, 80, border=200)
        out[i] = layer
    # List rows (50 x 94, stretched with 24 px insets).
    row = (3, 5, 47, 89, 22)
    for i, fill, edge, rgb in ((1131, 14, 34, WHITE), (1134, 8, 18, WHITE), (1133, 62, 130, ICE),
                               (1132, 62, 130, ICE), (1128, 62, 130, ICE), (1125, 62, 130, ICE), (1118, 62, 130, ICE)):
        layer = new(i)
        panel(layer, size(i)[0], row, rgb, fill, fill*2//3, border=edge)
        out[i] = layer
    # Square tiles: normal, selected, pressed.
    for i, inset, fill, edge, rgb in ((1807, 3, 34, 80, WHITE), (1805, 3, 52, 230, ICE), (1806, 3, 104, 210, ICE),
                                      (1786, 3, 34, 80, WHITE), (1785, 3, 104, 210, ICE)):
        w, h = size(i)
        layer = new(i)
        panel(layer, w, (inset, inset, w-inset, h-inset, 24), rgb, fill, fill//3, border=edge)
        out[i] = layer
    w, h = size(1799)
    sheen = new(1799)
    panel(sheen, w, (3, 3, w-3, h-3, 24), WHITE, 30, 0, border=0)
    out[1799] = sheen
    # HOME: both panels, the Bluetooth cover (connected and off) and the pressed highlight.
    out[2127], out[2126] = home_panel()
    out[1772] = cover_tile(*size(1772), WHITE)
    out[1782] = cover_tile(*size(1782), (125, 140, 153))
    layer = new(1135)
    panel(layer, size(1135)[0], (3, 4, 47, 90, 21), ICE, 62, 42, border=150)
    out[1135] = layer
    # Popups such as the map view menu: panels, pointer arrows, radio buttons and checkboxes.
    for i, box in ((1373, (2, 9, 67, 74, 14)), (1559, (8, 15, 85, 92, 8)), (1788, (18, 25, 145, 152, 14))):
        out[i] = popup(*size(i), box)
    for i in (183, 185, 190, 192):
        out[i] = recolour(old[i]['raw'])
    out[498] = radio(*size(498), False)
    out[499] = radio(*size(499), True)
    out[598] = checkbox(*size(598), 'on')
    out[599] = checkbox(*size(599), 'empty')
    out[600] = checkbox(*size(600), 'partly')
    # Bluetooth tab icon, active and dimmed.
    out[1034] = bluetooth(*size(1034), ICE)
    out[1055] = bluetooth(*size(1055), (125, 140, 153))
    return {i: bytes(v) for i, v in out.items()}
