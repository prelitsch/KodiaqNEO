#!/usr/bin/env python3
"""Fine line source icons and covers (USB, SD, CD, AUX, WLAN, iPod, hard disk) in every size.

Which record shows which source comes from the firmware's own symbol names.
"""
from pathlib import Path
import json
import re

from fine_line_icons import (ALERT, CARD_EDGE, CARD_FILL, DIM, INK, NOTES, RUNE, Canvas, arc, bounds, box,
                             closed, fit, line, place, rect)
from floating_glass import WHITE, blank, panel

PROJECT = Path(__file__).resolve().parents[1]
SYMBOL = re.compile(r'ICONS_(?:PREMIUM_)?AUDIO_(.*?SOURCE[A-Z_]*?)_(AUXILIARY|BT_AUDIO|BT|CD_CHANGER|CD_DVD|CD|DVD|I_POD|'
                    r'JUKEBOX|NOT_PLUGGED|SD_CARD_1|SD_CARD_2|SD_CARD|SOURCE_DEFAULT|USB_1|USB_2|USB_3|USB_4|USB|WLAN)_')
DONE_ELSEWHERE = {1034, 1055, 1772, 1782, 2202, 2214, 2217}   # Bluetooth and default cards already redrawn
DIMMED = {1043, 1045}
REFERENCE_CARD = 2217

# Stroke letters on a 10 x 20 grid.
FONT = {
    '1': [line((2, 4), (6, 0), (6, 20))], '2': [line((0, 4), (3, 0), (8, 0), (10, 4), (10, 7), (0, 20), (10, 20))],
    '3': [line((0, 0), (10, 0), (4, 8), (8, 9), (10, 13), (10, 16), (7, 20), (2, 20), (0, 17))],
    '4': [line((8, 20), (8, 0), (0, 14), (11, 14))], 'A': [line((0, 20), (5, 0), (10, 20)), line((2, 13), (8, 13))],
    'B': [line((0, 0), (0, 20)), line((0, 0), (7, 0), (9, 3), (9, 7), (7, 10), (0, 10)),
          line((7, 10), (10, 13), (10, 17), (8, 20), (0, 20))],
    'C': [line((10, 3), (7, 0), (3, 0), (0, 4), (0, 16), (3, 20), (7, 20), (10, 17))],
    'D': [closed((0, 0), (5, 0), (10, 5), (10, 15), (5, 20), (0, 20))],
    'F': [line((0, 20), (0, 0), (10, 0)), line((0, 10), (7, 10))],
    'H': [line((0, 0), (0, 20)), line((10, 0), (10, 20)), line((0, 10), (10, 10))],
    'P': [line((0, 20), (0, 0), (7, 0), (10, 3), (10, 8), (7, 11), (0, 11))],
    'S': [line((10, 3), (7, 0), (3, 0), (0, 3), (0, 7), (3, 10), (7, 10), (10, 13), (10, 17), (7, 20), (3, 20), (0, 17))],
    'U': [line((0, 0), (0, 16), (3, 20), (7, 20), (10, 16), (10, 0))],
    'V': [line((0, 0), (5, 20), (10, 0))], 'W': [line((0, 0), (3, 20), (7, 6), (11, 20), (14, 0))],
    'X': [line((0, 0), (10, 20)), line((10, 0), (0, 20))],
    'i': [line((1, 8), (1, 20)), line((1, 2), (1, 3))],
    'o': [arc(5, 14, 5, 6)],
    'd': [arc(5, 14, 5, 6), line((10, 0), (10, 20))],
}
LABELS = {'USB': 'USB', 'USB_1': 'USB1', 'USB_2': 'USB2', 'USB_3': 'USB3', 'USB_4': 'USB4', 'WLAN': 'WiFi',
          'CD': 'CD', 'DVD': 'DVD', 'JUKEBOX': 'HDD', 'AUXILIARY': 'AUX', 'I_POD': 'iPod'}


def text(value, x, y, scale):
    shapes, at = [], x
    for letter in value:
        strokes = FONT[letter]
        width = bounds(strokes)[2]
        shapes += place(strokes, scale, at, y)
        at += (width+5)*scale
    return shapes


def digit(number, cx, cy, height):
    scale = height/20
    width = bounds(FONT[number])[2]*scale
    return place(FONT[number], scale, cx-width/2, cy-height/2)


def usb(number=''):
    body = [rect(13, 17, 35, 46, 5), line((17, 17), (17, 4), (31, 4), (31, 17)), box(20.5, 9, 22, 11), box(26, 9, 27.5, 11)]
    return body+(digit(number, 24, 32, 14) if number else [])


def sd(number=''):
    body = [closed((11, 6), (30, 6), (39, 15), (39, 44), (11, 44)), line((16, 11), (16, 17)), line((22, 11), (22, 17)),
            line((28, 11), (28, 17))]
    return body+(digit(number, 25, 31, 15) if number else [])


DISC = [arc(24, 24, 20, 20), arc(24, 24, 5, 5)]
SWAP = [arc(24, 24, 18, 18, -75, 15), arc(24, 24, 18, 18, 45, 135), arc(24, 24, 18, 18, 165, 255),
        line((38, 24), (41.4, 29), (46, 24)), line((14, 39), (11.3, 36.7), (13, 31)),
        line((14, 9), (20, 6.6), (19, 13)), arc(24, 24, 2.5, 2.5)]
GLYPHS = {
    'USB': usb(), 'USB_1': usb('1'), 'USB_2': usb('2'), 'USB_3': usb('3'), 'USB_4': usb('4'), 'USB_P': usb('P'),
    'SD_CARD': sd(), 'SD_CARD_1': sd('1'), 'SD_CARD_2': sd('2'),
    'CD': DISC, 'DVD': DISC, 'CD_DVD': DISC,
    'CD_CHANGER': [arc(18, 24, 16, 18), arc(18, 24, 4, 4.5), arc(24, 24, 16, 18, -68, 68), arc(31, 24, 16, 18, -68, 68)],
    'AUXILIARY': [line((24, 3), (21, 8), (21, 16), (27, 16), (27, 8), (24, 3)), line((21, 11.5), (27, 11.5)),
                  rect(18, 16, 30, 35, 3), line((24, 35), (24, 46))],
    'WLAN': [arc(24, 40, 30, 28, 228, 312), arc(24, 40, 20, 19, 226, 314), arc(24, 40, 10, 10, 224, 316),
             arc(24, 39, 1.5, 1.5)],
    'I_POD': [rect(12, 3, 36, 45, 5), rect(17, 8, 31, 21, 1), arc(24, 33, 7.5, 7.5), arc(24, 33, 2, 2)],
    'JUKEBOX': [rect(8, 5, 40, 43, 4), line((8, 36), (40, 36)), box(33, 39, 35, 40)]+place(NOTES, 0.55, 12, 8),
    'NOT_PLUGGED': [arc(10, 24, 10, 12, 120, 240), arc(10, 24, 17, 19, 125, 235), line((20, 24), (44, 24)),
                    line((28, 17), (20, 24), (28, 31))],
    'SOURCE_DEFAULT': SWAP,
    'BT': RUNE, 'BT_AUDIO': RUNE,
}


def small_icon(width, height, source, color, jack_missing=False):
    """List and control bar icon: thin strokes with a soft dark halo."""
    canvas = Canvas(width, height, (0, 0, 0))
    side = min(height-10, 38)
    shapes = fit(GLYPHS[source], ((width-side)/2, (height-side)/2, (width+side)/2, (height+side)/2))
    canvas.paint(canvas.coverage(shapes, 2.6, 0.45), (0, 0, 0))
    canvas.paint(canvas.coverage(shapes, 1.25), color)
    if jack_missing:
        canvas.paint(canvas.coverage([line((width/2-14, height-9), (width/2+14, 9))], 1.45), ALERT)
    return canvas.bytes((0, 0, 0))


def plate(width, height, source, color):
    """Square tile on HOME and split screen: the same glass as the Bluetooth cover."""
    tile = blank(width, height)
    panel(tile, width, (3, 3, width-3, height-3, round(width*0.15)), WHITE, 30, 18, border=70)
    canvas = Canvas(width, height, (0, 0, 0))
    cx, cy, half = width/2, height/2, width*0.29
    canvas.paint(canvas.coverage(fit(GLYPHS[source], (cx-half, cy-half, cx+half, cy+half)), width/62), color)
    top = canvas.bytes((0, 0, 0))
    for i in range(0, len(tile), 4):
        a = top[i+3]/255
        if a:
            below = tile[i+3]/255
            out = a+below*(1-a)
            for c in range(3):
                tile[i+c] = round((top[i+c]*a+tile[i+c]*below*(1-a))/out)
            tile[i+3] = round(out*255)
    return bytes(tile)


def card(width, height, frame, source, color):
    """Large cover: the flat card already used for Bluetooth on the media screen, with a label."""
    x0, y0, x1, y1 = frame
    surface = blank(width, height)
    panel(surface, width, (x0+2, y0+2, x1-2, y1-2, 28), CARD_FILL, 255)
    canvas = Canvas(width, height, (0, 0, 0))
    for i in range(width*height):
        if surface[i*4+3]:
            canvas.px[i] = [*surface[i*4:i*4+3], surface[i*4+3]/255]
    canvas.paint(canvas.coverage([rect(x0+2, y0+2, x1-2, y1-2, 28)], 1.2), CARD_EDGE)
    cx, cy = (x0+x1)/2, (y0+y1)/2
    canvas.paint(canvas.coverage(fit(GLYPHS[source], (cx-85, cy-95, cx+85, cy+75)), 4.5), color)
    canvas.paint(canvas.coverage(text(LABELS[source], x0+34, y1-60, 1.3), 1.8), color)
    return canvas.bytes((0, 0, 0))


def records():
    """Record id -> (firmware family, source) for every source picture."""
    catalog = json.loads((PROJECT/'neoui_workspace/skin3_catalog/records.json').read_text(encoding='utf-8'))
    found = {}
    for record in catalog['records']:
        for alias in record.get('logical_aliases', []):
            match = SYMBOL.match(alias['symbol'])
            if match and record['mcf_id'] not in DONE_ELSEWHERE:
                found[record['mcf_id']] = (match[1], match[2])
    return found


def sources(old):
    reference = old[REFERENCE_CARD]
    width, raw = reference['width'], reference['raw']
    visible = [(i//4 % width, i//4//width) for i in range(0, len(raw), 4) if raw[i+3] > 200]
    xs, ys = zip(*visible)
    frame = (min(xs)-2, min(ys)-2, max(xs)+3, max(ys)+3)
    out = {}
    for ident, (family, source) in records().items():
        w, h = old[ident]['width'], old[ident]['height']
        color = DIM if ident in DIMMED or '_OFF' in family else INK
        if ident == 760:
            source = 'USB_P'
        if w >= 400:
            out[ident] = card(w, h, frame, source, color)
        elif w >= 100:
            out[ident] = plate(w, h, source, color)
        else:
            out[ident] = small_icon(w, h, source, color, jack_missing=ident == 753)
    return out
