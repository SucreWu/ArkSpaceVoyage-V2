"""出杯台。构件用毫米截面绘制，统一换算至街面米制坐标。"""
from form import *
from math import cos, sin, pi, tau, sqrt, radians


def _p(x, y, z):
    return (-14.54 + x / 1000, 16.95 + y / 1000, 1.0 + z / 1000)


def _box(name, a, b, mat, bevel=1):
    return box('Brew_' + name, _p(*a), _p(*b), mat, bevel / 1000)


def _rod(name, a, b, r, mat, bevel=0.5):
    return rod('Brew_' + name, _p(*a), _p(*b), r / 1000, mat, n=40, b=bevel / 1000)


def _tube(name, points, r, mat):
    """折角处留圆弯，端部仍按装配位置收口。"""
    rounded = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        a, b, c = Vector(a), Vector(b), Vector(c)
        d = min((b-a).length * .45, (c-b).length * .45, r * 3.5)
        start = b + d * (a-b).normalized()
        end = b + d * (c-b).normalized()
        for i in range(6):
            t = i / 5
            rounded.append(start*(1-t)**2 + 2*t*(1-t)*b + t*t*end)
    rounded.append(points[-1])
    return path('Brew_' + name, [_p(*pt) for pt in rounded], r / 1000, mat)


def _turn(name, x, y, z, profile, mat, hollow=False, n=48):
    """沿竖轴旋出径向截面。空心件有内外壁，实心件上下封口。"""
    verts, faces = [], []
    for radius, h in profile:
        for i in range(n):
            a = tau * i / n
            verts.append(_p(x + radius * cos(a), y + radius * sin(a), z + h))
    for i in range(len(profile) if hollow else len(profile) - 1):
        lo, hi = n * i, n * ((i + 1) % len(profile))
        for j in range(n):
            k = (j + 1) % n
            faces.append((lo + j, lo + k, hi + k, hi + j))
    if not hollow:
        faces += [tuple(reversed(range(n))), tuple(range(len(verts) - n, len(verts)))]
    return mesh('Brew_' + name, verts, faces, mat, smooth=True)


def _bank(name, section, y0, y1, mat, bevel):
    """侧剖面沿街延伸，承力部分与可拆的两侧护板分开。"""
    verts = [_p(x, y, z) for y in (y0, y1) for x, z in section]
    n = len(section)
    faces = [tuple(range(n)), tuple(reversed(range(n, n*2)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i+n, j+n, j))
    return mesh('Brew_' + name, verts, faces, mat, bevel / 1000)


def _rack(name, x0, x1, y0, y1, z, count, r):
    """一组平行栅条，截面下留连续的排水空间。"""
    verts, faces = [], []
    for i in range(count):
        y = y0 + i * (y1 - y0) / (count - 1)
        off = len(verts)
        for x in (x0, x1):
            for j in range(10):
                a = tau * (j + .5) / 10
                verts.append(_p(x, y + r * cos(a), z + r * sin(a)))
        for j in range(10):
            k = (j + 1) % 10
            faces.append((off+j, off+k, off+k+10, off+j+10))
        faces += [tuple(range(off+9, off-1, -1)), tuple(range(off+10, off+20))]
    mesh('Brew_' + name, verts, faces, 'steel', smooth=True)


def _chassis():
    for i, x in enumerate((76, 382)):
        for j, y in enumerate((465, 1085)):
            _rod('Pad_%i%i' % (i,j), (x,y,0), (x,y,21), 24, 'rubber', 2)
    _box('Plinth', (24,407,19), (448,1143,61), 'graphite', 13)
    _box('Pan', (39,502,56), (436,1051,63), 'steel', 3)
    _turn('Drain', 167, 776, 63, [(20,0),(19.5,1),(17,2),(16,0)], 'graphite', True)
    for i, x in enumerate((42,425)):
        _box('DrainLip_%i'%i, (x,497,60), (x+13,1055,85), 'steel', 3)
    _rack('Tray', 54, 426, 515, 1035, 81, 46, 4)
    # 双侧承力柱托起上桥。中间留后取杯通路，左后开检修门，右后留进水接口。
    cheek = [(32,57),(412,57),(412,82),(316,103),(255,143),(230,208),
             (232,264),(271,314),(338,360),(303,455),(54,455),(32,429)]
    for label, y in [('L',411), ('R',1046)]:
        _bank('Yoke_'+label, cheek, y, y+91, 'graphite', 10)
        _bank('Cheek_'+label, [(48,81),(277,81),(218,129),(194,203),
                              (208,284),(257,337),(48,337)],
              y-4 if label=='L' else y+84, y+7 if label=='L' else y+95, 'sage', 5)
        _box('Hatch_'+label,(24,y+9,97),(33,y+82,295),'steel',4)
        _box('Latch_'+label,(20,y+25,271),(27,y+65,280),'rubber',2)
    _rod('Inlet', (13,1091,140),(28,1091,140),15,'brass')
    _rod('Seal',(11,1091,140),(14,1091,140),10,'rubber')
    _bank('Bridge', [(22,351),(46,322),(355,322),(396,344),(407,369),
                     (407,461),(383,492),(82,515),(32,493),(22,464)], 398,1150,'porcelain',13)
    _box('Manifold', (97,474,313), (359,1067,333), 'graphite', 7)
    _box('Panel', (392,415,353),(418,1133,471),'graphite',10)
    _box('Warmer', (64,445,496),(288,1101,520),'steel',6)
    _rack('CupShelf', 76,276,466,1080,523,39,3.5)
    for i, x in enumerate((76,276)):
        _tube('Guard_%i'%i, [(x,452,511),(x,452,541),(x,458,547),
                             (x,1088,547),(x,1094,541),(x,1094,511)], 5,'steel')
    _box('RearFace',(15,436,362),(26,1110,456),'graphite',6)
    for i, y in enumerate((644,848)):
        _box('RearLever_%i'%i, (6,y-24,390),(17,y+24,421),'steel',4)
    # 后部检修板与通风百叶分隔管路。
    for i in range(6):
        z=378+11*i
        _box('Vent_%i'%i, (10,923,z),(17,1071,z+4),'steel',1)


def _panel():
    for side, y in [('L',515), ('R',1034)]:
        for desc,x0,x1,r,mat in [('Base',414,422,37,'steel'),('Knob',421,449,30,'rubber'),
                                ('Face',448,453,27,'brass')]:
            _rod('Valve_'+side+desc,(x0,y,413),(x1,y,413),r,mat,1.6)
        _box('Index_'+side,(452,y-1.5,423),(454,y+1.5,438),'ink',.4)
    for desc,x0,x1,r,mat in [('Seat',416,425,47,'steel'),('Bezel',423,429,42,'brass'),
                             ('Dial',428,430,38,'cream')]:
        _rod('Gauge_'+desc,(x0,774,412),(x1,774,412),r,mat)
    for i in range(11):
        a = radians(-34+24.8*i)
        pt=lambda r:(430.4,774+r*cos(a),412+r*sin(a))
        _rod('Tick_%02d'%i,pt(26 if not i%5 else 30),pt(34),.76,'ink',.08)
    _rod('Needle',(431,774,412),(431,790,435),1.3,'graphite')
    _rod('Pin',(430,774,412),(433,774,412),4.2,'brass')
    for side,y in [('L',639),('R',858)]:
        _rod('Key_'+side,(417,y,411),(423,y,411),16,'steel')
        _rod('KeyCap_'+side,(422,y,411),(426,y,411),11,'sage')


def _cup(name, x, y, z, sign):
    """口缘回转至内壁，底足落在接水栅最上方，杯耳朝外侧。"""
    _turn(name, x,y,z, [(24,0),(27,0),(28,2),(28,6),(32,9),(39,18),(43,31),
                       (47,53),(48,72),(47.6,76),(46,77.5),(44,77),(43,75),
                       (42,52),(38,32),(34,22),(28,16),(20,13)], 'porcelain')
    ear = [(44,61),(55,67),(67,67),(74,61),(75,52),(70,40),(59,30),(39,25)]
    _tube(name+'_Ear',[(x,y+sign*r,z+h) for r,h in ear],5.6,'porcelain')


def _socket(name, x, y, sign):
    """双耳杯座。沿锁紧位置放两段承台，转至缺口后可下移取出。"""
    _turn(name+'_Seat', x,y,0, [(48,274),(55,274),(56,275),(56,277),(54,279),(48,279)],
          'rubber',True)
    _turn(name+'_Race', x,y,0, [(55.5,263),(58,263),(58,275),(55.5,275)],'steel',True)
    for j in (0,1):
        rings = []
        for i in range(31):
            a = radians(90 - sign*28 + 15 + j*180 + i*5)
            rings.append([_p(x+r*cos(a), y+r*sin(a), z) for r,z in
                           ((48,262),(56,262),(56,266.3),(48,266.3))])
        loft('Brew_'+name+'_Keeper_%i'%j, rings, 'steel', .0003)


def _head(name, y, sign):
    x = 289
    _turn(name+'_Flange',x,y,0,[(52,277),(56,280),(56,298),(63,302),(64,315)],'steel')
    _socket(name,x,y,sign)
    basket = _turn(name+'_Filter',x,y,0,[(19,217),(30,220),(40,226),(47,240),(47,276.5),
                                      (41,276.5),(41,244),(36,233),(23,226),(19,226)],'steel',True)
    basket['旋转轴心'] = _p(x,y,270)
    basket['绕竖轴解锁角度'] = -sign*28
    basket['解锁后下移米'] = .019
    for j in (-1,1):
        _box(name+'_Tab'+str(j+1),(x-10,y+j*49-5,267),(x+10,y+j*49+5,273),'brass',1)
    _turn(name+'_Outlet',x,y,0,[(8,193),(12,193),(13,201),(21,215),(21,220),(8,220)],
          'brass',True)
    # 手柄从侧面卡入，杯耳在手柄下方，后方可沿负 X 方向平移取杯。
    def handle(t):
        return (x+.654*t, y+sign*.75*t, 242-.105*t)
    _rod(name+'_Neck',handle(41),handle(81),10,'steel',1)
    _rod(name+'_Collar',handle(70),handle(84),16,'brass',1.8)
    _rod(name+'_Grip',handle(82),handle(182),17,'oak',5)
    _rod(name+'_Stop',handle(180),handle(185),15,'steel',1.6)
    _cup(name+'_Cup', x, y, 85, sign)


def _steam():
    _rod('Swivel',(361,1069,318),(361,1069,345),21,'steel',2)
    ball('Brew_Socket',_p(361,1069,310),(.017,.017,.017),'brass')
    _tube('Pipe',[(361,1069,303),(376,1083,278),(388,1093,259),
                  (397,1093,244),(402,1089,221),(411,1047,153)],6,'steel')
    _rod('Sleeve',(396,1093,245),(402,1089,220),11,'rubber',3)
    _rod('Jet',(411,1047,153),(414,1038,139),8,'steel',1)

def _mill():
    """磨豆筒收至锥口，左侧钢杯从台前抽取。"""
    x, y = 161, 190
    _box('MillFoot',(34,49,0),(435,331,14),'rubber',6)
    _box('MillBase',(23,35,11),(446,345,44),'graphite',15)
    _turn('MillCase', x,y,0,[(114,43),(116,52),(114,67),(101,93),(91,246),
                            (90,267),(108,276),(110,284),(108,300)],'steel')
    _turn('MillMotor',x,y,0,[(107,298),(111,306),(111,423),(108,432),(81,446),
                            (75,456),(74,489)],'graphite')
    _rod('Coarse',(x,y,458),(x,y,479),93,'brass',2)
    _rod('FeedGate',(x,y,478),(x,y,502),71,'rubber',2)
    _turn('Hopper',x,y,0,[(54,497),(57,497),(61,528),(101,586),(129,649),
                           (137,746),(136,752),(133,752),(132,748),(124,650),
                           (97,589),(57,531),(52,509)],'glass',True,72)
    _turn('Beans',x,y,0,[(47,498),(51,530),(91,590),(115,646),(116,668),
                         (101,678),(48,692)],'coffee')
    _turn('Lid',x,y,0,[(138,743),(141,748),(141,757),(136,764),(62,772),(26,774)],'graphite')
    _rod('LidTop',(x,y,771),(x,y,793),27,'oak',4)
    # 切断挡板位于料斗根部，抽出方向朝后场。
    _box('MillSlide',(20,167,484),(103,213,492),'steel',2)
    _box('MillLip',(15,164,478),(26,216,498),'rubber',3)
    _bank('MillSpout',[(240,327),(312,327),(340,283),(390,283),
                       (390,344),(355,392),(240,392)],143,237,'graphite',10)
    _turn('PowderChute',360,y,0,[(23,253),(27,253),(35,283),(33,299),
                                 (27,299),(24,282)],'steel',True)
    _turn('DosingSeat',361,y,44,[(50,0),(76,0),(76,14),(72,16),(58,16),(56,5),(50,5)],'rubber',True)
    _turn('DosingCup',361,y,49,[(48,0),(54,3),(54,15),(53,26),(49,104),(47,123),
                               (51,133),(50,136),(46,135),(43,125),(46,102),
                               (50,26),(49,7),(43,5)],'steel')
    _tube('DosingHandle',[(361,144,154),(361,112,161),(361,99,146),
                          (361,99,99),(361,111,84),(361,138,84)],5,'steel')
    _rod('RearSwitch',(43,y,360),(57,y,360),24,'steel',2)
    _rod('RearPush',(37,y,360),(44,y,360),18,'sage',2)
    _seeds(x,y)


def _seeds(x, y):
    """只给玻璃边和料面上露出的豆粒做起伏轮廓，内部沿用实体料芯。"""
    verts, faces = [], []
    def seed(px, py, h, a):
        base = len(verts)
        for dz, radius in ((-4,.52),(0,1),(3,.68)):
            for j in range(8):
                b = j * tau/8
                dx, dy = 7.9*radius*cos(b), 5.5*radius*sin(b)
                verts.append(_p(x+px+dx*cos(a)-dy*sin(a),y+py+dy*cos(a)+dx*sin(a),h+dz))
        for row in (base,base+8):
            for j in range(8):
                a0,b0 = row+j,row+(j+1)%8
                faces.append((a0,b0,b0+8,a0+8))
        faces.extend([tuple(range(base+7,base-1,-1)),tuple(range(base+16,base+24))])
    for n in range(140):
        a = 2.399963*n
        r = 111*sqrt((n+.5)/140)
        seed(r*cos(a), r*sin(a), 701-29*(r/111)**2+2*sin(n), 1.6*a)
    # 沿锥壁螺旋填充，避免一圈圈水平排列，靠近喉口时按截面缩小半径。
    for i in range(448):
        a = i * 2.39996323
        h = 542 + 127 * (i/447)**.84
        radius = min(117, 51+.665*(h-530), 91+.421*(h-590)) - .85*cos(3*i)
        seed(radius*cos(a), radius*sin(a), h, a+1.57+.65*cos(i*.38))
    mesh('Brew_SeedSurface',verts,faces,'coffee',smooth=True)


def build():
    """建立磨豆、萃取、蒸汽和取杯工位，前沿给卷帘让位。"""
    group('Brew')
    _chassis()
    _panel()
    _head('Left',639,-1)
    _head('Right',858,1)
    _steam()
    _mill()