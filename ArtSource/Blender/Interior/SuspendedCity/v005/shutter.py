"""早餐亭卷帘机械校核。实体帘片沿切线接入螺旋，开闭行程烘成普通位置和角度键。"""
from form import *


# 每片中性线 27.5 毫米。径向层距包含折边和层间余量。核心处仍留一圈以上。
PITCH = .0275
COUNT = 90
LENGTH = COUNT * PITCH
CORE = .078
RISE = .0106 / tau
GUIDE_X = -14.025
GUIDE_Z = 2.716
AXIS_X = -13.905
AXIS_Z = 2.882
Y0, Y1 = 13.828, 18.172
FRAME_COUNT = 193
BAR_HEIGHT = .055


def _primitive(r):
    """阿基米德螺线弧长原函数，以半径作为自变量。"""
    return (r*math.hypot(r, RISE) + RISE**2 * math.asinh(r/RISE)) / (2*RISE)


def _tangent(r):
    """求导槽出口至卷体的外公切线，计入螺旋径向变化。"""
    dx = AXIS_X - GUIDE_X
    dz = AXIS_Z - GUIDE_Z
    slope = math.atan2(RISE, r)
    angle = math.acos(r*cos(slope)/math.hypot(dx,dz)) - math.atan2(dz,dx) - slope
    tx = AXIS_X - r*cos(angle)
    tz = AXIS_Z + r*sin(angle)
    return angle, tx, tz, math.hypot(tx-GUIDE_X,tz-GUIDE_Z)


def _path(bottom):
    """每次由直段、导入段与盘卷段的总长守恒反求切入半径。"""
    foot = bottom + BAR_HEIGHT
    straight = GUIDE_Z - foot
    lo, hi = CORE, .140
    for _ in range(42):
        r = (lo+hi)*.5
        paid = straight + _tangent(r)[3] + _primitive(r) - _primitive(CORE)
        if paid > LENGTH:
            hi = r
        else:
            lo = r
    angle, tx, tz, bridge = _tangent(r)
    phase = angle + (r-CORE)/RISE

    def at(length):
        if length <= straight:
            return GUIDE_X, foot + length, 0
        tail = length - straight
        if tail <= bridge:
            f = tail/bridge
            return GUIDE_X + (tx-GUIDE_X)*f, GUIDE_Z + (tz-GUIDE_Z)*f, angle
        target = _primitive(r) - (tail-bridge)
        radius = math.sqrt(r*r - 2*RISE*(tail-bridge))
        for _ in range(3):
            radius -= (_primitive(radius)-target)*RISE/math.hypot(radius,RISE)
        a = angle + (r-radius)/RISE
        return AXIS_X-radius*cos(a), AXIS_Z+radius*sin(a), a

    points = [at(i*PITCH) for i in range(COUNT+1)]
    return points, phase, r, straight, bridge


def _curve(o, channel, axis, values):
    """直接填充普通动作曲线，关闭脚本自动执行后也能播放。"""
    getattr(o, channel)[axis] = values[0]
    o.keyframe_insert(data_path=channel, index=axis, frame=1)
    f = o.animation_data.action.fcurves.find(channel, index=axis)
    f.keyframe_points.add(len(values)-1)
    f.keyframe_points.foreach_set("co", [a for i,v in enumerate(values,1) for a in (i,v)])
    for key in f.keyframe_points:
        key.interpolation = 'LINEAR'
    f.update()


def _annulus(name, y0, y1, outer, inner, mat):
    """轴套留真孔，承力座与传动轴分开。"""
    n = 64
    verts, faces = [], []
    for y,r in ((y0,outer),(y1,outer),(y1,inner),(y0,inner)):
        verts.extend((AXIS_X + r*cos(i*tau/n), y, AXIS_Z + r*sin(i*tau/n)) for i in range(n))
    for layer in range(4):
        a,b = layer*n, (layer+1)%4*n
        for i in range(n):
            j = (i+1)%n
            faces.append((a+i,a+j,b+j,b+i))
    o = mesh(name,verts,faces,mat,.0007)
    for f in o.data.polygons:
        f.use_smooth = abs(f.normal.y)<.01
    return o


def _sides():
    """两端采用向净开口敞开的槽钢，帘边各入槽 22 毫米。"""
    for tag, y, side in (("L",13.85,-1),("R",18.15,1)):
        def cap(key,x1,x2,d0,d1,z1,z2,mat,b=.001):
            a,c = sorted((y+side*d0,y+side*d1))
            return box("Roll_"+key+"_"+tag,(x1,a,z1),(x2,c,z2),mat,b)
        def sleeve(key,d0,d1,outer,inner,mat):
            a,c = sorted((y+side*d0,y+side*d1))
            return _annulus("Roll_"+key+"_"+tag,a,c,outer,inner,mat)
        cap("GuideWeb",-14.065,-13.99,.042,.050,1,GUIDE_Z,"graphite",.0015)
        cap("GuideRear",-14.065,-14.049,0,.042,1,GUIDE_Z,"graphite",.0016)
        cap("GuideFace",-14.001,-13.99,0,.042,1,GUIDE_Z,"steel",.0018)
        cap("WiperRear",-14.049,-14.043,.003,.038,1.001,GUIDE_Z-.003,"rubber")
        cap("WiperFace",-14.007,-14.001,.003,.038,1.001,GUIDE_Z-.003,"rubber")
        # 轴承外圈接端板，内圈与轴之间留径向间隙。两端挡盘与导轨另有净距。
        cap("Cheek",-14.064,-13.736,.052,.070,2.662,3.04,"graphite",.004)
        cap("Shim",-14.052,-13.748,.052,.070,3.04,3.05,"steel",.001)
        sleeve("Bearing",.036,.052,.058,.030,"steel")
        sleeve("Bushing",.036,.052,.02995,.02225,"brass")
        sleeve("Flange",.027,.034,.132,.0222,"graphite")


def _case():
    """独立前盖、背板和上下折边。底部留出帘口，顶盖不跨后厨采光井。"""
    y0,y1=13.798,18.202
    def wall(label,profile,mat,b=.001):
        return section("Roll_"+label,profile,y0,y1,mat,b)
    wall("Cap",[(-14.064,3.019),(-14.055,3.019),(-14.055,3.030),
                (-13.762,3.030),(-13.752,3.020),(-13.752,3.012),
                (-13.739,3.012),(-13.739,3.024),(-13.755,3.04),(-14.064,3.04)],"steel")
    wall("Back",[(-14.064,2.720),(-14.048,2.720),(-14.048,2.730),
                 (-14.055,2.730),(-14.055,3.019),(-14.064,3.019)],"graphite")
    wall("Access",[(-14.001,2.718),(-13.766,2.718),(-13.736,2.748),
                   (-13.736,3.011),(-13.748,3.011),(-13.748,2.754),
                   (-13.772,2.730),(-14.001,2.730)],"graphite",.0018)
    wall("Seat",[(-13.961,2.709),(-13.774,2.709),(-13.768,2.718),
                 (-13.961,2.718)],"steel",.001)
    # 抓取下缘和折回的橡胶唇分件，拆前盖时可从下方伸手。
    box("Roll_AccessLip",(-13.959,14.02,2.702),(-13.945,17.98,2.709),"brass",.0015)


def _bar():
    """底条与台面靠橡胶压边相接，钢骨比密封唇退高 11 毫米。"""
    return [
        section("Roll_Seal",[(-.013,0),(.013,0),(.014,.004),(.011,.011),
                             (-.011,.011),(-.014,.004)],Y0,Y1,"rubber",.0008),
        section("Roll_Bar",[(-.016,.014),(-.011,.011),(.011,.011),(.016,.015),
                            (.016,.045),(.010,.052),(-.010,.052),(-.016,.046)],
                Y0,Y1,"graphite",.0014),
        box("Roll_GripEdge",(.016,13.869,.034),(.018,18.131,.042),"brass",.0008),
        box("Roll_Shoulder",(-.006,Y0,.052),(.006,Y1,.055),"rubber",.0007)
    ]


def _drive(paths):
    """钢轴、卷芯和固定端压条同轴转动。滚动轴承以静态轴套代替滚珠。"""
    shaft = rod("Roll_Shaft",(0,13.798,0),(0,18.202,0),.022,"steel",48,.0006)
    drum = _annulus("Roll_Drum",13.826,18.174,.073,.02212,"graphite")
    drum.data.transform(Matrix.Translation((-AXIS_X,0,-AXIS_Z)))
    key = box("Roll_Anchor",(-.078,Y0,0),(-.073,Y1,.003),"steel",.0003)
    for o in (shaft, drum, key):
        o.location = AXIS_X, 0, AXIS_Z
        _curve(o,"rotation_euler",1,[p[1] for p in paths])
    drum["pitch_m"] = PITCH
    drum["total_m"] = LENGTH
    drum["open_radius_m"] = paths[0][2]
    drum["closed_radius_m"] = paths[96][2]
    drum["closed_turns"] = (paths[96][2]-CORE)/(RISE*tau)
    drum["motion"] = "中性线定长，片端按弦长收放。铰链、帘片挠度、密封变形与动力学未模拟。"


def _curtain(paths):
    """端部以窄折边示意铰接。弧段用弦代替，弧弦之差由铰扣的等效伸缩吸收。"""
    profile = [(-.00025,.0001),(.00025,.0001),(.0032,.0018),
               (.0032,PITCH-.0020),(.00025,PITCH-.0001),
               (-.00025,PITCH-.0001),(-.0032,PITCH-.0020),(-.0032,.0018)]
    first = section("Roll_Slat_001",profile,Y0,Y1,"steel",.0002)
    slats = [first]
    for j in range(1,COUNT):
        o = first.copy()
        o.name = f"Roll_Slat_{j+1:03d}"
        first.users_collection[0].objects.link(o)
        slats.append(o)
    for j,o in enumerate(slats):
        xs,zs,angles,scales = [],[],[],[]
        for points,*_ in paths:
            x,z,ref = points[j]
            u,v,_ = points[j+1]
            a = math.atan2(u-x,v-z)
            xs.append(x)
            zs.append(z)
            angles.append(a+tau*round((ref-a)/tau))
            scales.append(math.hypot(u-x,v-z)/PITCH)
        _curve(o,"location",0,xs)
        _curve(o,"location",2,zs)
        _curve(o,"rotation_euler",1,angles)
        _curve(o,"scale",2,scales)


def build():
    """帧 1 全开、49 半闭、97 闭合、193 回到开启。只用关键帧记录机构试运转。"""
    group("Shutter")
    _sides()
    _case()
    bottoms = [1.825+.825*cos(tau*i/(FRAME_COUNT-1)) for i in range(FRAME_COUNT)]
    paths = [_path(z) for z in bottoms]
    for o in _bar():
        o.location.x = GUIDE_X
        _curve(o,"location",2,bottoms)
    _drive(paths)
    _curtain(paths)
    S.frame_start = 1
    S.frame_end = FRAME_COUNT
    S.frame_set(1)
