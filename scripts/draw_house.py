"""Generate the animated line drawing of a modern mansion used in the hero.

The building is described as simple 3D boxes, projected with a two-point
perspective camera and painted back to front, so nearer walls hide lines behind.
Run:  python scripts/draw_house.py   ->  templates/_house.svg
"""
from math import cos, sin, hypot, radians
from pathlib import Path

CAM, TARGET, WIDTH = (-13, -27, 4.6), (9, 3, 4.6), 680
dx, dy = TARGET[0] - CAM[0], TARGET[1] - CAM[1]
n = hypot(dx, dy)
FWD, RIGHT = (dx / n, dy / n), (dy / n, -dx / n)
items, pts = [], []   # items: (class, delay, [subpaths], closed)


def P(x, y, z):
    rx, ry = x - CAM[0], y - CAM[1]
    d = rx * FWD[0] + ry * FWD[1]
    return ((rx * RIGHT[0] + ry * RIGHT[1]) / d, -(z - CAM[2]) / d)


def add(cls, delay, *lines, closed=True):
    items.append((cls, delay, [[P(*p) for p in l] for l in lines], closed))


def front(x0, x1, z0, z1, y):
    return [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]


def left(y0, y1, z0, z1, x):
    return [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)]


def flat(x0, x1, y0, y1, z):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


def box(x0, x1, y0, y1, z0, z1, delay):
    if CAM[2] > z1: add("f top", delay, flat(x0, x1, y0, y1, z1))
    if CAM[2] < z0: add("f side", delay, flat(x0, x1, y0, y1, z0))
    if CAM[0] < x0: add("f side", delay, left(y0, y1, z0, z1, x0))
    add("f wall", delay, front(x0, x1, z0, z1, y0))


def glass(x0, x1, z0, z1, y, panes, delay):
    add("f t glass", delay, front(x0, x1, z0, z1, y))
    w = (x1 - x0) / panes
    if panes > 1:
        add("t", delay + .2, *[[(x0 + w * i, y, z0), (x0 + w * i, y, z1)] for i in range(1, panes)], closed=False)


# site, terrace and pool
add("s", 0, [(-5.5, 3, 0), (28, 3, 0)], closed=False)
box(-2, 22, -3, 10, 0, .3, .1)
add("f top", .3, flat(1, 14.5, -9.5, -4.4, 0))
add("f t water", .5, flat(1.5, 14, -9, -4.9, 0))
add("w", 1.9, [(3, -6, 0), (6.5, -6, 0)], [(8, -7.2, 0), (12, -7.2, 0)], [(3.6, -8, 0), (5.6, -8, 0)], [(10, -5.8, 0), (12.6, -5.8, 0)], closed=False)
# right wing: garage, entrance, set-back upper room
box(13.2, 20, 1, 9, .3, 3.5, .7)
add("f t side", 1.7, front(15.9, 19.4, .3, 3, 1))
add("t", 1.9, *[[(15.9, 1, z), (19.4, 1, z)] for z in (.75, 1.2, 1.65, 2.1, 2.55)], closed=False)
add("f t glass", 1.7, front(13.6, 15.2, .3, 3.1, 1))
add("t", 1.9, [(14.6, 1, .3), (14.6, 1, 3.1)], [(14.45, 1, 1.2), (14.45, 1, 2.2)], closed=False)
box(13.2, 18, 3, 9, 3.9, 6.7, .9)
glass(13.8, 17.5, 4.2, 6.3, 3, 3, 1.8)
box(12.8, 18.6, 2.2, 9.4, 6.7, 7, 1.0)
box(13.2, 20.6, -.2, 9.4, 3.5, 3.9, 1.0)
add("t", 2.0, [(13.2, -.1, 4.8), (20.5, -.1, 4.8)], *[[(x, -.1, 3.9), (x, -.1, 4.8)] for x in (14.9, 16.75, 18.6, 20.5)], closed=False)
# living room, recessed behind full-height glass
box(2, 12, 2, 10, .3, 3.5, .7)
glass(2.4, 11.8, .3, 3.3, 2, 6, 1.7)
add("t lamp", 2.4, *[[(x, 2, 3.3), (x, 2, 2.5)] for x in (4.9, 5.7, 6.5)], closed=False)
# stone feature wall
box(12, 13.2, -1, 4, .3, 9.2, 1.0)
add("t", 1.9, *[[(12, -1, .3 + .89 * i), (13.2, -1, .3 + .89 * i)] for i in range(1, 10)], closed=False)
# cantilevered upper floor
add("m", .9, [(.1, -.6, .3), (.1, -.6, 3.5)], [(.35, -.6, .3), (.35, -.6, 3.5)], closed=False)
box(-.5, 12, -1, 9.5, 3.5, 3.9, 1.0)
box(0, 12, -.3, 9, 3.9, 7.3, 1.1)
add("t", 2.0, *[[(0, .3 + .62 * i, 3.9), (0, .3 + .62 * i, 7.3)] for i in range(14)], closed=False)
glass(.7, 7.4, 4.2, 7, -.3, 4, 1.8)
glass(8.4, 11.4, 4.2, 7, -.3, 2, 1.9)
add("t", 2.1, [(-.4, -.95, 4.85), (12, -.95, 4.85)], *[[(x, -.95, 3.9), (x, -.95, 4.85)] for x in (-.4, 2.7, 5.8, 8.9)], closed=False)
box(-.6, 12, -1.2, 9.6, 7.3, 7.75, 1.2)


# ---- 2D finishing: fit to width, add palms ----
pts = [p for it in items for l in it[2] for p in l]
x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
K = WIDTH / (x1 - x0)
scr = lambda p: ((p[0] - x0) * K, p[1] * K)
out = []


def palm(base, height, size, lean, delay):
    bx, by = scr(P(*base))
    tx, ty = bx + lean, by - height
    w = size * .035
    out.append(("f s", delay, f"M{bx-w*1.5:.1f} {by:.1f}Q{bx+lean*.1-w:.1f} {by-height*.55:.1f} {tx-w*.7:.1f} {ty:.1f}L{tx+w*.7:.1f} {ty:.1f}Q{bx+lean*.1+w*1.6:.1f} {by-height*.5:.1f} {bx+w*1.5:.1f} {by:.1f}Z"))
    for i, (a, r) in enumerate([(100, .8), (60, .9), (135, .9), (25, 1), (165, 1), (-8, .95), (192, .95), (-38, .75), (222, .75)]):
        ca, sa = cos(radians(a)), sin(radians(a))
        ex, ey = tx + size * r * ca, ty - size * r * sa * .75 + size * .28
        cx, cy = tx + size * r * .6 * ca, ty - size * r * .75 * sa - size * .26
        out.append(("f s", delay + .25 + i * .05, f"M{tx:.1f} {ty:.1f}Q{cx:.1f} {cy:.1f} {ex:.1f} {ey:.1f}Q{cx:.1f} {cy+size*.24:.1f} {tx:.1f} {ty:.1f}Z"))


palm((23.5, 12, 0), 150, 46, 10, 2.1)
palm((26.5, 9, 0), 112, 38, -6, 2.3)
for cls, delay, lines, closed in items:
    d = "".join("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in map(scr, l)) + ("Z" if closed else "") for l in lines)
    out.append((cls, delay, d))
palm((-4.5, 1, 0), 185, 58, -12, 2.2)

ys = [scr(p)[1] for p in pts]
top, bottom = min(ys) - 26, max(ys) + 6
body = "\n".join(f'  <path pathLength="1" class="{c}" style="--d:{t:.2f}s" d="{d}"/>' for c, t, d in out)
svg = (f'<svg class="house" viewBox="-6 {top:.0f} {WIDTH + 12} {bottom - top:.0f}" role="img" '
       f'aria-label="Line drawing of a modern mansion with a pool and palm trees">\n{body}\n</svg>\n')
dest = Path(__file__).resolve().parent.parent / "templates" / "_house.svg"
dest.write_text(svg, encoding="utf-8", newline="\n")
print(f"{len(out)} paths, {len(svg) / 1024:.1f} KB -> templates/_house.svg")
