"""D07 近浪与主浪共用一个连续、封闭的白模海体。"""

from kit import *
from math import cos, sin, exp, hypot, radians, ceil


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def _slope(a, b):
    """分量单调插值，在折返和最低点将切线压平，避免越过剖面极值。"""
    return 2.0 * a * b / (a + b) if a * b > 0.0 else 0.0


def _profile(knots):
    """第一列只是沿面顺序，不能用 t 排序，否则会抹平回折。"""
    widths = [b[0] - a[0] for a, b in zip(knots, knots[1:])]
    tangent = []
    for k in (1, 2):
        slopes = [(b[k] - a[k]) / du for a, b, du in zip(knots, knots[1:], widths)]
        tangent.append([1.0 if k == 1 else 0.0] +
                       [_slope(a, b) for a, b in zip(slopes, slopes[1:])] +
                       [1.0 if k == 1 else 0.0])
    for i, du in enumerate(widths):
        a, b = knots[i:i + 2]
        count = max(4, ceil(du / 0.6))
        for j in range(count):
            q = j / count
            blend = _ease(q)
            row = [a[0] + q * du]
            for k, slopes in enumerate(tangent, 1):
                row.append(a[k] + blend * (b[k] - a[k]) +
                           q * (1 - q) * du * ((1 - q) * slopes[i] - q * slopes[i + 1]))
            yield tuple(row)
    yield tuple(knots[-1])


def _point(s, sample, centre, angle, span):
    """沿脊先收回折口，再收浪腹。面外环按半径逐渐转回直角舱边。"""
    u, t, h = sample
    # 两端的起伏、弧度不同。中央截面不再增加 W1 的一米偏移。
    d = abs(s) / span
    main = 1.0 - _ease((d - 0.10) / 0.90)
    core = 1.0 - _ease((abs(u) - 8.0) / 15.0)
    # C 的近浪在同一参数网格上，薄沿斜向街心舒展。
    v = s + 69.0
    near = 1.0 - _ease(abs(v) / 31.0)
    sweep = 1.0 - _ease((abs(u) - 10.0) / 31.0)
    bend = main * core * d * d * (15.0 - 4.0 * sin(s / 8.0))
    bend -= near * sweep * (1.65 + 15.0 * sin(v / 15.0))
    fold = main * main + near * near
    depth = u + fold * (t - u) + bend
    a = angle * (1.0 - _ease((hypot(s, depth) - 29.0) / 18.0))
    x = centre[0] + s * sin(a) - depth * cos(a)
    y = centre[1] + s * cos(a) + depth * sin(a)
    # 把大块涌浪引向右舷，低频起伏在两处截面的中心让位给实尺控制点。
    cross = x + 0.42 * y + 6.0 * sin(y / 16.0)
    swell = (0.92 * sin(cross / 8.6 + sin(y / 14.0))
             + 0.58 * cos(y / 6.7 - x / 12.0)
             + 0.26 * sin(0.43 * cross - 0.16 * y + sin(x / 5.5))
             - 1.40 * exp(-((cross - 28.0) / 4.7) ** 2))
    amplitude = main + near * (3.40 / 3.47)
    mask = 1.0 - (main + near) * (1.0 - _ease((abs(u) - 15.0) / 12.0))
    return x, y, centre[2] + amplitude * h + mask * swell


def _geometry(config):
    """返回海腹、外壁和顶盖的共边网格。短景两端与左右舷各留一米收边。"""
    centre = config["中心"]
    angle = radians(config["切向角"])
    span = config["投影半宽"]
    strip = [(u, u, 0.0) for u in range(-97, -15)]
    strip.extend(_profile(config["W1"]))
    strip.extend((u, u, 0.0) for u in range(16, 50))
    rows = list(range(-117, -100, 1)) + [i / 2 for i in range(-200, 53)] + list(range(27, 66))
    width = len(strip)
    verts = [_point(s, sample, centre, angle, span) for s in rows for sample in strip]
    faces = []
    for row in range(len(rows) - 1):
        for i in range(row * width, (row + 1) * width - 1):
            faces.append((i, i + 1, i + 1 + width, i + width))
    underside = len(faces)
    n = len(verts)
    rim = (list(range(width)) + list(range(width * 2 - 1, n, width)) +
           list(range(n - 2, n - width - 1, -1)) + list(range(n - 2 * width, 0, -width)))
    verts.extend((verts[i][0], verts[i][1], 54.0) for i in rim)
    crown = len(verts)
    verts.append((0.0, 54.0, 54.0))
    for j, i in enumerate(rim):
        k = (j + 1) % len(rim)
        faces.append((rim[k], i, n + j, n + k))
        faces.append((n + k, n + j, crown))
    return verts, faces, underside


def build():
    """建立单个不透明海体，区分光滑海腹和封口。"""
    group('Ocean')
    verts, faces, underside = _geometry(CFG["浪形起稿"])
    ocean = mesh('Ocean_W1', verts, faces, 'sea', smooth=True)
    for i in range(underside, len(faces)):
        ocean.data.polygons[i].use_smooth = False
    ocean["内凹P"] = CFG["浪形起稿"]["内凹P"]
    ocean["薄沿L"] = CFG["浪形起稿"]["W1薄沿L"]
    return ocean
