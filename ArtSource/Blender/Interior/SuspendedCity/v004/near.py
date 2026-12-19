"""街角白模，坐标单位为米。可见轮廓与运动净空用于复核，不含精模构造。"""
from kit import *
from math import cos, pi, sin
S, D, L = 'shell', 'dark', 'warm'


def _box(name, x1, x2, y1, y2, z1, z2, m=S, bevel=.02):
    return box(name, (x1, y1, z1), (x2, y2, z2), m, bevel)


def _chamfer(x1, x2, y1, y2, z, r):
    return [(x1+r,y1,z), (x2-r,y1,z), (x2,y1+r,z), (x2,y2-r,z),
            (x2-r,y2,z), (x1+r,y2,z), (x1,y2-r,z), (x1,y1+r,z)]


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
    group('People')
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
    # 纸袋的下缘 1.08，手掌上端 1.078。仅表达支承关系。
    _loft('Bag_Body', [[(-14.18 + x*dx, 16.24 + y*dy, z) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
           for z,dx,dy in ((1.08,.081,.108),(1.275,.082,.108),(1.345,.022,.100),(1.38,.021,.10))], L)
    _box('Bag_Fold',-14.209,-14.15,16.139,16.341,1.347,1.382,S,.005)


def _kiosk():
    group('Kiosk')
    def k(tag, *args):
        return _box('Kiosk_'+tag,*args)
    k('Back',-19,-18.78,13,19,0,3.23)
    k('South',-18.78,-14.48,13,13.21,0,3.23)
    k('NorthBack',-18.78,-18.4,18.8,19,0,3.23)
    k('NorthFront',-17.35,-14.48,18.8,19,0,3.23)
    k('DoorHead',-18.4,-17.35,18.8,19,2.28,3.23,D)
    k('StaffDoor',-17.30,-16.25,18.716,18.79,.014,2.27,D,.013)
    # 后厨仍有整片屋面。出餐柜上方留出贯通采光口，南北两端保留承重侧翼。
    _loft('KioskRoof_Back',[_chamfer(-19,-16.28,13,19,3.10,.14),
                            _chamfer(-19,-16.28,13,19,3.36,.19),
                            _chamfer(-18.74,-16.52,13.26,18.74,4.11,.235),
                            _chamfer(-18.58,-16.69,13.40,18.60,4.20,.26)],S)
    k('WellBeam',-16.45,-16.26,13.1,18.9,2.92,3.20,D,.04)
    for label,a,b in [('South',13.00,13.64),('North',17.98,19.00)]:
        _loft('KioskRoof_'+label,[_chamfer(-16.54,-14,a,b,3.10,.10),
                                  _chamfer(-16.52,-14,a,b,3.36,.11),
                                  _chamfer(-16.72,-14.48,a+.13,b-.13,3.85,.14)],S)
        k('Shoulder'+label,-16.39,-14.08,a+.12,b-.05,2.79,3.13,D,.045)
    # 跨窗梁和卷帘前移到两侧斜撑上方，沿街一侧仍有连续遮檐。
    k('Header',-14.05,-13.72,13.41,18.59,2.66,3.10,D)
    k('Roll',-13.73,-13.51,13.85,18.15,2.625,2.84,S,.086)
    _loft('KioskEave_Cap',[_chamfer(-14.065,-12.80,13.34,18.66,2.82,.1),
                           _chamfer(-14.065,-12.8,13.34,18.66,2.96,.1),
                           _chamfer(-14.065,-13.81,13.44,18.56,3.21,.08)],S)
    for tag,y1,y2,post,dirn in [('L',13,13.85,13.716,1),('R',18.15,19,18.284,-1)]:
        k('Pier'+tag,-14.74,-14.27,y1,y2,0,3.19,S,.065)
        k('Core'+tag,-14.28,-14,y1+.03,y2-.03,0,3.1,D,.025)
        _loft('Kiosk_Splay'+tag,[ _chamfer(-14.48,-13.98,min(s,s+dirn*.38),max(s,s+dirn*.38),z,.044)
                                  for s,z in ((post-dirn*.68,0),(post-dirn*.67,.28),(post-dirn*.434,2.90))],S)
        k('Jamb'+tag,-14.145,-13.983,post-.074,post+.074,.93,2.87,S,.018)
        beam('Kiosk_Bracket'+tag,(-14.03,post,2.138),(-13.02,post,2.8),.066,D,sides=8)
        k('Arm'+tag,-14.06,-12.96,post-.073,post+.073,2.72,2.82,D)
        beam('Kiosk_Hub'+tag,(-14,post-.098,2.138),(-14,post+.098,2.138),.104,L,sides=12)
    k('Toe',-14.50,-14.17,13.85,18.15,0,.135,D)
    k('Counter',-14.5,-14.044,13.85,18.15,.135,.919,S,.036)
    k('Top',-14.538,-14,13.831,18.169,.919,1,D,.022)
    for tag,level in [('Base',1),('Tray',1.32),('Top',1.7)]:
        k('Case'+tag,-14.548,-14.12,13.87,15.5,level,level+.04,S,.011)
    for i,y in enumerate((13.89,15.463)):
        for j,x in enumerate((-14.52,-14.156)):
            k('CasePost%d%d'%(i,j),x,x+.036,y,y+.035,1.04,1.7,D,.009)
    k('Machine',-14.543,-14.278,17.08,17.98,1,1.595,D,.054)
    k('Brew',-14.46,-14.055,17.08,17.98,1.379,1.601,S,.049)
    k('Drip',-14.36,-14.062,17.08,17.98,1,1.052,S,.012)
    beam('Kiosk_Hopper',(-14.335,17.74,1.57),(-14.335,17.74,1.815),.126,D,sides=14)
    beam('Kiosk_Cup',(-14.164,17.321,1.052),(-14.164,17.321,1.167),.054,L,sides=12)
    k('Prep',-18.78,-18.16,13.25,17.82,0,.98,D,.048)
    k('Interior',-18.77,-18.70,13.3,17.92,1.01,2.62,L)
    k('Shelf',-18.69,-18.35,13.3,17.92,1.88,1.985,D)


def _home():
    group('Home')
    def h(tag, *a):
        return _box('Home_'+tag,*a)
    h('Slab',-32,-22,12,24,4.08,4.5,S,.058)
    h('Rear',-32,-31.59,12,24,0,4.08)
    h('South',-31.59,-22,12,12.46,0,4.08)
    h('Side',-31.59,-27.25,23.56,24,0,4.08)
    h('SideSill',-27.25,-22.49,23.56,24,0,.55)
    h('SideHead',-27.25,-22.49,23.56,24,3,4.08)
    h('Corner',-22.49,-22,23.63,24,0,4.08,D)
    h('Beam',-22.65,-22,12.46,23.63,3.34,4.08,S,.045)
    h('Lintel',-22.65,-22.055,12.46,23.63,3,3.34,D)
    h('Rib',-22.58,-22.06,12.46,13.3,0,3.34,D)
    _loft('Home_Skew',[_chamfer(-22.48,-22,y,y+.78,z,.038)
                        for y,z in ((12.08,0),(12.08,.34),(12.49,3.39))],S)
    h('StreetSill',-22.55,-22,13.3,17,0,.55)
    h('CornerSill',-22.55,-22,21.6,23.63,0,.55)
    # 左实墙分开内皮和外皮，夹层留给两片错轨收门。
    h('PocketEnd',-22.64,-22,17,17.4,0,3)
    h('PocketStreet',-22.18,-22,17.4,18.8,0,3)
    h('PocketInner',-22.64,-22.46,17.4,18.8,0,3,D)
    for tag,x,y,offset in [('A',-22.301,17.55,1.25),('B',-22.424,17.47,2.53)]:
        door = _box('HomeDoor_'+tag,x,x+.094,y,y+1.20,.012,2.984,D,.009)
        door['close_y'] = offset
    h('Stop',-22.48,-22,21.2,21.6,0,3,D)
    _loft('Home_Reveal', [[(-22.48,21.54,z),(-22,21.54,z),(-22,21.60,z),(-22.48,21.84,z)]
                           for z in (.55,3)],S)
    for tag,ya,yb in [('Front',13.30,17),('Return',21.84,23.63)]:
        for i,y in enumerate((ya,(ya+yb)/2-.0425,yb-.085)):
            h(tag+'Mullion'+str(i),-22.56,-22.48,y,y+.085,.55,3,D,.007)
        for i,z in enumerate((.55,2.915)):
            h(tag+'Rail'+str(i),-22.56,-22.48,ya,yb,z,z+.085,D,.008)
    for i,x in enumerate((-27.25,-24.94,-22.574)):
        h('SidePost'+str(i),x,x+.085,23.52,23.61,.55,3,D,.008)
    h('EntryBack',-26.42,-26.13,17,22.42,0,4.08,D)
    h('ReturnWall',-26.13,-22.65,17.02,17.28,0,4.08)
    h('OtherWall',-26.13,-23.8,22.2,22.42,0,4.08)
    h('RoomDepth',-28.31,-28.04,12.46,17,0,4.08,L)
    h('ReturnDepth',-28.31,-28.04,22.42,23.56,0,4.08,L)
    for i,y in enumerate((18.91,19.66,20.41)):
        h('Album'+str(i),-26.13,-26.056,y,y+.615,1.19,2.014,L,.028)


def build(control=False):
    """只创建眼前样段，地面由主街提供。"""
    _kiosk()
    _handoff(control)
    _home()