"""保留第 2 段已定的站位与手臂尺度，只用于开窗遮挡复核，人物不计入设备交付。"""
from form import *
S,D='linen','coat'
def _loft(name, levels, mat, smooth=False):
    """按逆时针水平截面接合，第一层在下。"""
    n = len(levels[0])
    vertices = [p for level in levels for p in level]
    faces = [tuple(reversed(range(n)))]
    for k in range(len(levels) - 1):
        for i in range(n):
            j = (i + 1) % n
            a = k * n
            faces.append((a + i, a + j, a + n + j, a + n + i))
    faces.append(tuple(range(len(vertices) - n, len(vertices))))
    return mesh(name, vertices, faces, mat, 0 if smooth else .009, smooth=smooth)


def _round(name, sections, mat):
    """用少数截面表示头胸、负重方向与衣物包络。"""
    levels = []
    for x, y, z, rx, ry in sections:
        levels.append([(x + rx*cos(i*pi/8), y + ry*sin(i*pi/8), z) for i in range(16)])
    return _loft(name, levels, mat, True)


def _pad(name, a, b, r, r2, mat):
    """简化的肢体段，末端沿骨轴收窄。"""
    a, b = Vector(a), Vector(b)
    axis = (b-a).normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    levels = []
    for pt, radius in ((a - axis*r*.47, r*.42), (a, r), (b, r2), (b + axis*r2*.48, r2*.46)):
        levels.append([tuple(pt + radius*(u*cos(i*pi/6) + v*sin(i*pi/6))) for i in range(12)])
    return _loft(name, levels, mat, True)


def _person(name, x, y, d, coat, pants):
    """从分立双脚到向柜台探出的头肩，顾客和店员相向。"""
    def p(f, s, z):
        return (x + d*f, y+s, z)
    def trunk(mark, data, mat):
        _round(name + mark, [(*p(f, s, z), rx, ry) for f, s, z, rx, ry in data], mat)

    for side, advance in ((-1, -.092), (1, .092)):
        tag = name + ('_L' if side < 0 else '_R')
        hip = p(0, side*.094, .895)
        knee = p(advance*.65+.036, side*.128, .505)
        ankle = p(advance, side*.149, .115)
        _pad(tag+'_Thigh', hip, knee, .109, .080, pants)
        _pad(tag+'_Leg', knee, ankle, .081, .055, pants)
        _round(tag+'_Foot', [(*p(advance+f, side*.149, z), rx, ry) for f, z, rx, ry in (
            (.056, 0, .134, .056), (.056, .033, .142, .060),
            (.048, .078, .13, .056), (.002, .122, .072, .052))], D)
    drift = .09 if d > 0 else -.056
    trunk('_Chest', [(-.013, 0, .805, .116, .172), (-.01, 0, .956, .126, .18),
                     (.018, drift*.38, 1.085, .107, .154), (.073, drift*.78, 1.26, .138, .183),
                     (.12, drift, 1.399, .125, .203), (.121, drift, 1.467, .090, .154),
                     (.117, drift, 1.504, .062, .086)], coat)
    _pad(name+'_Neck',p(.122,drift,1.43),p(.15,drift,1.565),.067,.058,S)
    trunk('_Head', [(.197,drift,1.503,.058,.048),(.185,drift,1.542,.089,.075),
                    (.168,drift,1.61,.109,.087),(.155,drift,1.685,.101,.082),
                    (.147,drift,1.731,.071,.06),(.147,drift,1.747,.032,.030)], S)
    trunk('_Hair', [(.11,drift,1.56,.053,.076),(.103,drift,1.605,.073,.089),
                    (.124,drift,1.653,.097,.095),(.151,drift,1.70,.105,.086),
                    (.15,drift,1.74,.072,.059),(.143,drift,1.755,.028,.026)], D)
    _pad(name+'_Face',p(.267,drift,1.627),p(.288,drift,1.593),.017,.014,S)
    return p


def _handoff(control=False):
    group('Pose')
    a = _person('Clerk',-14.80,15.95,1,S,D)
    b = _person('Guest',-13.48,16.306,-1,D,S)
    def arm(tag, shoulder, elbow, wrist, palm, mat):
        _pad(tag+'_Sleeve',shoulder,elbow,.077,.058,mat)
        _pad(tag+'_Fore',elbow,wrist,.059,.033,mat)
        _pad(tag+'_Hand',wrist,palm,.034,.028,S)
    arm('Clerk_Pinch',a(.12,.252,1.395),(-14.47,16.265,1.248),(-14.256,16.244,1.438),(-14.189,16.241,1.414),S)
    _pad('Clerk_Grip',(-14.169,16.24,1.411),(-14.161,16.24,1.372),.015,.012,S)
    arm('Clerk_Rest',a(.12,-.077,1.4),(-14.65,15.748,1.165),(-14.493,15.725,1.048),(-14.41,15.723,1.032),S)
    # 对照只改肘部，肩、腕、掌心与接触点不动
    base=(-13.818,16.475,1.115) if control else (-13.785,16.396,1.047)
    side=(-13.81,16.021,1.154) if control else (-13.79,16.086,1.088)
    arm('Guest_Base',b(.108,.108,1.397),base,(-14.075,16.29,1.048),(-14.176,16.252,1.05),D)
    arm('Guest_Side',b(.114,-.216,1.396),side,(-14.041,16.095,1.191),(-14.125,16.11,1.205),D)

def build():
    _handoff()
    bpy.data.collections['Pose'].hide_render=True
    bpy.data.collections['Pose'].hide_viewport=True
