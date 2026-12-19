"""D07 主树白模。用分杈、伞冠和枝间负形识别街道，树池座面独立保留。"""

from kit import *
from math import sin, cos, tau, radians, ceil


def _seat_arc(name, section, start, end, material):
    """绕树心旋转台基或座面的径向剖面，扇段两端有独立端盖。"""
    steps = ceil((end - start) / 3.75)
    closed = end - start == 360
    n = len(section)
    verts, faces = [], []
    for i in range(steps if closed else steps + 1):
        a = radians(start + (end - start) * i / steps)
        verts.extend((12 + r * cos(a), 25 + r * sin(a), z) for r, z in section)
    for i in range(steps):
        a = i * n
        b = ((i + 1) % steps if closed else i + 1) * n
        for j in range(n):
            k = (j + 1) % n
            faces.append((a + j, b + j, b + k, a + k))
    if not closed:
        faces.extend([tuple(range(n)), tuple(range(len(verts) - 1, len(verts) - n - 1, -1))])
    mesh(name, verts, faces, material)


def _basin():
    """座面宽约半米，外沿半径三米，临街留出落脚面。"""
    group('Basin')
    _seat_arc('Basin_Shell', [(2.34, 0), (2.77, 0), (2.82, .17), (2.98, .32),
                              (2.98, .38), (2.35, .38)], 0, 360, 'shell')
    bed = [(12 + 2.35 * cos(tau * i / 96), 25 + 2.35 * sin(tau * i / 96)) for i in range(96)]
    slab('Basin_Bed', bed, .01, .33, 'dark')
    seat = [(2.46, .38), (3.0, .38), (3.0, .432), (2.982, .45), (2.46, .45)]
    for index, arc in enumerate(((137, 206), (211, 269), (289, 336), (30, 100))):
        _seat_arc('Basin_Seat_%02d' % index, seat, *arc, 'warm')


def _world(x, y, z):
    """以入口看向树心的方向为纵轴，横轴控制街面所见分杈。"""
    return Vector((12 + .8 * x + .6 * y, 25 - .6 * x + .8 * y, z))


def _taper(verts, faces, path, segments=8):
    """沿折线平移截面，随分杈逐段收细，截面方向连续。"""
    centres = [_world(*node[:3]) for node in path]
    offset = len(verts)
    side = Vector((.8, -.6, 0))
    for i, node in enumerate(path):
        tangent = (centres[min(i + 1, len(path) - 1)] - centres[max(0, i - 1)]).normalized()
        side = side - tangent * side.dot(tangent)
        if side.length < .001:
            side = tangent.orthogonal()
        side.normalize()
        normal = tangent.cross(side)
        for j in range(segments):
            a = tau * j / segments
            verts.append(tuple(centres[i] + node[3] * (cos(a) * side + sin(a) * normal)))
        if i:
            base = offset + (i - 1) * segments
            for j in range(segments):
                k = (j + 1) % segments
                faces.append((base + j, base + k, base + k + segments, base + j + segments))
    faces.append(tuple(range(offset + segments - 1, offset - 1, -1)))
    faces.append(tuple(range(len(verts) - segments, len(verts))))


def _fan(verts, faces, centre, breadth, depth, height, yaw, phase):
    """三道不等高的折线确定冠团下缘和迎光面，沿叶簇外缘留缺口。"""
    x, y, z = centre
    u, v = cos(yaw), sin(yaw)
    count = 16
    base = len(verts)
    verts.append(tuple(_world(x, y, z - height * .46)))
    for band, (scale, dz, lean) in enumerate(((.63, -.27, -.08), (1., .05, 0.), (.67, .34, .04))):
        for j in range(count):
            a = tau * j / count
            rim = scale * (1 + .13 * sin(3 * a + phase) + .09 * cos(5 * a - phase)
                           + .075 * sin(7 * a + .3 * phase))
            dx = breadth * (rim * cos(a) + lean)
            dy = depth * rim * sin(a)
            dh = height * (dz + .1 * sin(a + phase) + .065 * cos(4 * a + phase + band))
            verts.append(tuple(_world(x + u * dx - v * dy, y + v * dx + u * dy, z + dh)))
    peak = len(verts)
    verts.append(tuple(_world(x, y, z + .57 * height)))
    for j in range(count):
        a = base + 1 + j
        b = base + 1 + (j + 1) % count
        faces.append((base, b, a))
        for i in (0, count):
            faces.append((a + i, b + i, b + i + count, a + i + count))
        faces.append((peak, a + 2 * count, b + 2 * count))


def _upper_fork(wood, joints, crown, leaves):
    """右主枝上扬后向前后分开，保留高台可见的枝间空隙，避开街口望向列车的视线。"""
    join = (2.29, -.42, 9.18)
    _taper(wood, joints, [(.37, .18, 3.74, .169), (.95, .21, 4.95, .17),
                          (1.68, .18, 5.86, .166), (1.86, -.35, 7.24, .156),
                          (2.18, -.55, 8.12, .151), (*join, .145),
                          (2.36, .74, 9.77, .117), (2.72, 1.13, 10.46, .077),
                          (3.13, 2.01, 11.18, .041)], 10)
    _taper(wood, joints, [(*join, .119), (2.96, -.86, 9.46, .103),
                          (3.70, -.98, 9.92, .088), (4.1, -1.31, 10.48, .057)], 9)
    _taper(wood, joints, [(2.36, .74, 9.77, .092), (2.79, 1.96, 9.92, .063),
                          (3.28, 2.89, 9.96, .042)], 7)
    _taper(wood, joints, [(2.72, 1.13, 10.46, .067), (2.46, .57, 11.06, .052),
                          (2.15, .22, 11.63, .036)], 7)
    _taper(wood, joints, [(3.70, -.98, 9.92, .062), (4.36, -.28, 10.16, .041),
                          (4.95, -.04, 10.25, .03)], 7)
    _taper(wood, joints, [(1.86, -.35, 7.24, .107), (1.52, .13, 8.04, .082),
                          (.77, 1.21, 8.42, .068), (.46, 2.10, 8.71, .047)], 8)
    _taper(wood, joints, [(1.52, .13, 8.04, .082), (1.29, -.55, 8.23, .041)], 7)
    _fan(crown, leaves, (.46, 2.10, 8.89), 1.51, 1.05, 1.29, .51, 1.4)
    _fan(crown, leaves, (1.29, -.55, 8.39), 1.03, .79, .92, -.07, .2)
    _fan(crown, leaves, (2.15, .22, 11.83), 1.22, 1.14, 1.0, .45, .3)
    _fan(crown, leaves, (3.13, 2.01, 11.36), .91, 1.18, 1.09, -.37, 2.1)
    _fan(crown, leaves, (3.28, 2.89, 10.12), .80, 1.17, .89, .22, 4.8)
    _fan(crown, leaves, (4.10, -1.31, 10.67), 1.36, .95, .96, -.27, 2.8)
    _fan(crown, leaves, (4.95, -.04, 10.38), .81, 1.04, .96, -.42, .6)




def build():
    _basin()
    group('Tree')
    wood, joints, crown, leaves = [], [], [], []
    # 主干偏左后回正。左下枝伸向路心，后方高枝从主杈露出。
    trunk = [(0, 0, .26, .49), (.05, 0, .57, .35), (.08, .02, 1.18, .27),
             (-.13, .08, 2.05, .245), (-.05, 0, 2.82, .217), (.37, .18, 3.74, .163),
             (.38, .36, 4.7, .116), (.05, .14, 5.84, .08), (0, 0, 6.76, .045)]
    _taper(wood, joints, trunk, 11)
    for angle, reach in ((.19, 1.06), (1.51, .97), (2.65, .82), (3.9, 1.12), (5.28, .95)):
        u, v = reach * cos(angle), reach * sin(angle)
        _taper(wood, joints, [(0, 0, .83, .17), (.39*u, .39*v, .46, .14),
                              (u, v, .31, .035)], 6)
    # 每条骨枝末端给一组展开方向和冠幅。空隙由分枝高度与错位自然形成。
    limbs = [
        ([(-.1, .08, 2.18, .19), (-.58, -.12, 2.92, .158), (-1.36, -.26, 3.49, .124),
          (-2.48, -.08, 3.75, .098), (-3.2, .07, 4.28, .059), (-4.1, .11, 4.48, .036)], 1.53, 1.06, .97, .06),
        ([(-1.36, -.26, 3.49, .104), (-1.85, -.51, 4.52, .075), (-2.64, -.82, 5.37, .041)], 1.38, 1.15, 1.07, .26),
        ([(-2.48, -.08, 3.75, .07), (-2.87, .95, 4.16, .046), (-3.12, 1.91, 4.85, .027)], 1.4, .84, .83, -.49),
        ([(-.05, 0, 2.82, .157), (.91, -.18, 3.35, .135), (1.82, -.36, 3.42, .116),
          (2.7, -.62, 4.13, .085), (3.87, -.83, 4.59, .042)], 1.56, 1.21, .92, .24),
        ([(1.82, -.36, 3.42, .092), (2.16, -.21, 4.44, .059), (2.82, .48, 5.33, .038)], 1.54, 1.1, 1.23, .13),
        ([(.37, .18, 3.74, .125), (1.22, 1.36, 4.25, .092), (2.08, 2.45, 4.51, .068),
          (2.65, 2.88, 5.09, .032)], 1.42, 1.21, 1.01, .82),
        ([(-.13, .08, 2.05, .149), (-.38, 1.14, 3.1, .11), (-.9, 1.66, 4.05, .08),
          (-1.02, 2.64, 4.44, .042)], 1.61, .99, .86, -.45),
        ([(-.9, 1.66, 4.05, .063), (.21, 1.98, 5.28, .049), (.85, 2.67, 5.73, .033)], 1.82, .99, 1.29, .18),
        ([(.37, .18, 3.74, .108), (-.72, .29, 4.73, .086), (-1.08, .34, 5.67, .054),
          (-1.82, .76, 6.25, .037)], 1.34, 1.24, 1.06, -.34),
        ([(.38, .36, 4.7, .09), (1.33, .02, 5.39, .074), (1.81, -.38, 6.14, .038)], 1.33, 1.01, 1.05, -.53),
        ([(-.05, 0, 2.82, .128), (.36, -.88, 3.42, .11), (.55, -1.74, 4.16, .085),
          (1.37, -2.76, 4.55, .031)], 1.57, .97, .9, .51),
        ([(.55, -1.74, 4.16, .064), (-.29, -2.43, 4.61, .053), (-1.15, -2.76, 5.21, .033)], 1.22, 1.13, 1.02, -.13),
        ([(.38, .36, 4.7, .077), (.34, -.64, 5.62, .061), (-.29, -1.27, 6.12, .032)], 1.34, 1.06, .89, .28)
    ]
    for path, width, depth, height, yaw in limbs:
        _taper(wood, joints, path)
    limbs.append((trunk, 1.4, 1.16, 1.28, .06))
    for i, (path, width, depth, height, yaw) in enumerate(limbs):
        x, y, z = path[-1][:3]
        phase = i * 2.31
        top = (7.8 - .57 * height) if path is trunk else z + height * .27
        thickness = height if path is trunk else .86 * height
        _fan(crown, leaves, (x, y, top), .84 * width, .83 * depth, thickness, yaw, phase)
        for j, direction in enumerate((yaw + .38 + .35 * sin(phase), yaw + 3.5 + .65 * cos(phase))):
            # 前后枝叠合处只保留一侧小杈，让两侧树冠之间透出天光。
            if i in (2, 6, 7, 8, 9, 11, 12) and j == i % 2:
                continue
            dx, dy = width * .86 * cos(direction), width * .88 * sin(direction)
            dz = height * (.17 + .21 * sin(phase + j))
            _taper(wood, joints, [(*path[-2][:3], .048), (x + .35 * dx, y + .35 * dy, z - .09, .036),
                                 (x + dx, y + dy, z + dz, .017)], 6)
            _fan(crown, leaves, (x + dx, y + dy, z + dz + .12),
                 .41 * width, .49 * depth, height * .58, direction, phase + j + .6)
    _upper_fork(wood, joints, crown, leaves)
    mesh('Tree_Trunk', wood, joints, 'dark', smooth=True)
    mesh('Tree_Crown', crown, leaves, 'sea')

