#!/usr/bin/env python3
"""Fine line animations: loading and progress spinners, swipe hints and the speech dialog.

Frame order and angles follow the original symbol names: every step is 15 degrees clockwise.
Not redrawn: 195/196 (solid placeholder swipe frames) and the fully transparent spinner frames.
"""
from math import atan2, degrees, hypot

from fine_line_icons import DIM, INK, Canvas, arc, line, place, rect
from phone_icons import ICE

CLEAR = (255, 255, 255)     # colour of the transparent pixels in the originals
DISC = (9, 14, 21)
RIM = (52, 64, 76)


def clamp(value):
    return min(1.0, max(0.0, value))


def mix(a, b, t):
    return tuple(a[c]+(b[c]-a[c])*t for c in range(3))


def disc(canvas, cx, cy, r, color, strength=1.0):
    canvas.paint(canvas.coverage([line((cx, cy), (cx, cy))], r, strength), color)


def glow(canvas, cx, cy, r, color, strength):
    """Soft light around the head of a spinner."""
    coverage = {}
    for y in range(max(0, int(cy-r)), min(canvas.h, int(cy+r)+1)):
        for x in range(max(0, int(cx-r)), min(canvas.w, int(cx+r)+1)):
            a = clamp(1-hypot(x+0.5-cx, y+0.5-cy)/r)**1.6*strength
            if a:
                coverage[y*canvas.w+x] = a
    canvas.paint(coverage, color)


def ring(canvas, cx, cy, r, half, shade):
    """Anti-aliased ring; shade(angle) gives (colour, alpha), angle clockwise from 3 o'clock."""
    for y in range(canvas.h):
        for x in range(canvas.w):
            edge = clamp(half+0.5-abs(hypot(x+0.5-cx, y+0.5-cy)-r))
            if not edge:
                continue
            color, a = shade(degrees(atan2(y+0.5-cy, x+0.5-cx)) % 360)
            if a*edge > 0:
                canvas.paint({y*canvas.w+x: a*edge}, color)


def point(cx, cy, r, angle):
    shape = arc(cx, cy, r, r, angle, angle)[1][0]
    return shape


def head(canvas, x, y, radius):
    glow(canvas, x, y, radius*3, ICE, 0.6)
    disc(canvas, x, y, radius, ICE)
    disc(canvas, x, y, radius*0.45, (230, 252, 255))


def loading(width, height, turn):
    """Two comets half a turn apart, so twelve 15 degree steps close the loop."""
    canvas = Canvas(width, height, CLEAR)
    c, size = width/2, width/72
    r, half = 20*size, max(0.8, 1.25*size)
    ring(canvas, c, c, r, half*0.7, lambda angle: (INK, 0.16))

    def tail(angle):
        behind = (turn-angle) % 180
        t = clamp(1-behind/150)
        return mix(INK, ICE, t), t**1.4

    ring(canvas, c, c, r, half, tail)
    for angle in (turn, turn+180):
        head(canvas, *point(c, c, r, angle), max(1.4, 2.5*size))
    return canvas.bytes(CLEAR)


def progress(width, height, turn, dot):
    """Ring filling clockwise from 12 o'clock."""
    canvas = Canvas(width, height, CLEAR)
    c, size = width/2, width/72
    r, half = 24.5*size, max(0.9, 1.3*size)
    ring(canvas, c, c, r, half*0.75, lambda angle: (DIM, 1.0))

    def filled(angle):
        along = (angle+90) % 360
        if turn >= 360:
            return ICE, 1.0
        # half a degree per pixel of soft edge at both ends
        a = clamp((turn-along)/3+0.5) if along <= turn+3 else 0.0
        return mix(mix(DIM, ICE, 0.45), ICE, clamp(along/turn) if turn else 0), a

    if turn:
        ring(canvas, c, c, r, half, filled)
    if dot:
        head(canvas, *point(c, c, r, turn-90), max(1.8, 3.0*size))
    return canvas.bytes(CLEAR)


# Speech dialog glyphs on a disc of radius 40 centred on the origin.
PROFILE = [line((-9, -35), (-6, -29), (-7, -21), (-4, -14), (3, -5), (2, -2), (-3, -1), (-2, 3), (-5, 5),
                (-2, 8), (-4, 11), (-3, 16), (-7, 19), (-15, 18), (-19, 21), (-21, 27), (-25, 32))]
WAVES = [arc(-3, 4, r, r, -30, 30) for r in (11, 19, 27)]
CAR = [line((-22, -4), (-17, -17), (-13, -20), (13, -20), (17, -17), (22, -4)),
       rect(-25, -4, 25, 15, 6),
       line((-22, -5), (-29, -8), (-29, -4), (-24, -2)), line((22, -5), (29, -8), (29, -4), (24, -2)),
       line((-21, 3), (-12, 5)), line((21, 3), (12, 5)), line((-6, 4), (6, 4)), line((-15, 10), (15, 10)),
       line((-21, 15), (-21, 20), (-15, 20), (-15, 15)), line((21, 15), (21, 20), (15, 20), (15, 15))]
PAUSE = [line((-7, -14), (-7, 14)), line((7, -14), (7, 14))]


def bubble(canvas, cx, cy, r, edge, width):
    disc(canvas, cx, cy, r, DISC)
    ring(canvas, cx, cy, r-2, width, lambda angle: (edge, 1.0))


def glyph(canvas, shapes, cx, cy, r, color, half):
    canvas.paint(canvas.coverage(place(shapes, r/40, cx, cy), half), color)


def speech(width, height, state, turn=0):
    canvas = Canvas(width, height, CLEAR)
    big, small, cy = 42.5, 29, 48.5
    if state in ('speak', 'pause'):
        front, back = 47.5, 102.5
        bubble(canvas, back, cy, small, RIM, 1.0)
        glyph(canvas, CAR, back, cy, small, DIM, 0.9)
        if state == 'speak':
            glow(canvas, front, cy, big+5, ICE, 0.18)
            bubble(canvas, front, cy, big, ICE, 1.6)
            glyph(canvas, PROFILE, front, cy, big, INK, 1.3)
            glyph(canvas, WAVES, front, cy, big, ICE, 1.3)
        else:
            bubble(canvas, front, cy, big, RIM, 1.3)
            glyph(canvas, PROFILE+WAVES, front, cy, big, (58, 70, 82), 1.1)
            glyph(canvas, PAUSE, front, cy, big, INK, 2.8)
    else:
        back, front = 34.5, 89.5
        bubble(canvas, back, cy, small, RIM, 1.0)
        glyph(canvas, PROFILE+WAVES, back, cy, small, DIM, 0.9)
        bubble(canvas, front, cy, big, RIM, 1.3)
        if state == 'answer':
            glow(canvas, front, cy, big+5, ICE, 0.12)
            bubble(canvas, front, cy, big, ICE, 1.6)
        else:
            def sweep(angle):
                t = 1-((turn-angle) % 360)/360
                return mix(mix(RIM, ICE, t), (230, 252, 255), clamp(t*8-7)), clamp(t*1.3)

            ring(canvas, front, cy, big-2, 1.6, sweep)
        glyph(canvas, CAR, front, cy, big, INK, 1.25)
    return canvas.bytes(CLEAR)


def swipe(width, height, mirrored):
    """A rising curve that fades in along the finger's path and ends in two chevrons."""
    canvas = Canvas(width, height, CLEAR)
    start, control, end = (20, 49), (58, 48), (92, 20)

    def at(t):
        x, y = ((1-t)**2*start[i]+2*t*(1-t)*control[i]+t*t*end[i] for i in (0, 1))
        return (width-x if mirrored else x, y)

    steps = 40
    path = [at(i/steps) for i in range(steps+1)]
    canvas.paint(canvas.coverage([line(*path[12:])], 3.0, 0.3), (0, 0, 0))
    for i in range(steps):
        t = (i+1)/steps
        canvas.paint(canvas.coverage([line(path[i], path[i+1])], 0.7+1.0*t, clamp(t*1.25)**1.5), mix(INK, ICE, t))
    dx, dy = end[0]-control[0], end[1]-control[1]
    length = hypot(dx, dy)
    dx, dy = dx/length, dy/length

    def chevron(ahead):
        def corner(back, side):
            x = end[0]+dx*(ahead-back)-dy*side
            y = end[1]+dy*(ahead-back)+dx*side
            return (width-x if mirrored else x, y)
        return line(corner(9, -8), corner(0, 0), corner(9, 8))

    for ahead, color in ((3, mix(ICE, DIM, 0.25)), (11, ICE)):
        shape = [chevron(ahead)]
        canvas.paint(canvas.coverage(shape, 2.8, 0.35), (0, 0, 0))
        canvas.paint(canvas.coverage(shape, 1.5), color)
    return canvas.bytes(CLEAR)


def icons(old):
    result = {}

    def size(ident):
        return old[ident]['width'], old[ident]['height']

    # (frame 000, last frame); record ids count down as the angle goes up.
    for first, last in ((128, 117), (540, 529), (1294, 1283)):
        for ident in range(last, first+1):
            result[ident] = loading(*size(ident), (first-ident)*15)
    for first, last, dot_at_zero in ((524, 500, True), (1282, 1258, False)):
        for ident in range(last, first+1):
            turn = (first-ident)*15
            result[ident] = progress(*size(ident), turn, turn < 360 and (turn > 0 or dot_at_zero))
    result[1585] = speech(*size(1585), 'speak')
    for ident in range(1586, 1610):
        result[ident] = speech(*size(ident), 'processing', (1609-ident)*15)
    result[1610] = speech(*size(1610), 'pause')
    result[1611] = speech(*size(1611), 'answer')
    result[1516] = swipe(*size(1516), False)
    result[1517] = swipe(*size(1517), True)
    return result
