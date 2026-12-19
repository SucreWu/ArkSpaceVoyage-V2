"""在已打开的第 3 段样板中，以首帧求值网格复核路线。只写评审记录。"""
import json
import math
import time
from collections import Counter, defaultdict
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree

START = time.perf_counter()
SRC = Path(__file__).resolve().parent
OUT = SRC.parents[4]/'Saved'/'Cabin'/'SuspendedCity'/SRC.name
DATA = json.loads((SRC / "input.json").read_text(encoding="utf-8-sig"))
CHECK = DATA["路线复核"]
RAD, HEIGHT = CHECK["代理半径"], CHECK["代理净高"]
STEP, TOL, EPS = 0.10, 0.003, 0.0002
UP = DATA["待验证尺度"]["高台标高"]
POS = dict(DATA["候选锚点"])
POS.update({c["id"]: c["foot"] for c in DATA["对照机位"] + DATA["补看机位"]})
ROUTES = {k: DATA["候选路线"][k] for k in ["主线闭环", "D06往返", "D08往返", "观景线", "住宅线", "生态线", "近景复核"]}
ROUTES["街侧绕行"] = CHECK["街侧绕行"]
ACTIONS = {"floor", "car", "cab", "liftDoor", "train", "solid"}
scene = bpy.context.scene
if (OUT/'clearance.json').exists() or (OUT/'clearance.md').exists():raise FileExistsError('已存在路线证据')
# 独立读取副本，静态观察营业中交接及住宅门开状态。仅标定和检验升降机构时改变帧号。
scene.frame_set(52)
assert len([o for o in scene.objects if o.name.startswith(('Home_Threshold','Home_Guide')) and o.get('role')=='floor' and abs(max(v.co.z for v in o.data.vertices))<.00001])==5
for obj in scene.objects:
    if obj.animation_data and obj.animation_data.action and obj.get('role') not in {'cab','car','liftDoor'}:
        for curve in obj.animation_data.action.fcurves:curve.mute=True
scene.frame_start=2
scene.frame_end=818
scene.frame_set(1)
graph = bpy.context.evaluated_depsgraph_get()
stats, skipped, meshes = Counter(), [], []
errors, risks, sweeps = [], [], []
rim = [(0, 0)] + [(RAD * math.cos(i * math.pi / 4), RAD * math.sin(i * math.pi / 4)) for i in range(8)]


def rnd(p):
    return [round(float(t), 5) for t in p]


def bounds(vertices):
    return tuple((min(axis), max(axis)) for axis in zip(*vertices))


def clip(poly, axis, level, side):
    """逐面裁切，保留平面内侧。"""
    if not poly:
        return []
    res, a = [], poly[-1]
    u = (a[axis] - level) * side
    for b in poly:
        v = (b[axis] - level) * side
        if (u < 0) != (v < 0):
            f = u / (u - v)
            res.append(tuple(x + (y - x) * f for x, y in zip(a, b)))
        if v >= 0:
            res.append(b)
        a, u = b, v
    return res


def trim(poly, axis, lo, hi):
    return clip(clip(poly, axis, lo, 1), axis, hi, -1)


def intersect(a, b):
    return all(hi > start and lo < end for (lo, hi), (start, end) in zip(a, b))


def mesh_data(obj, role):
    ev = obj.evaluated_get(graph)
    mesh = ev.to_mesh()
    try:
        mesh.calc_loop_triangles()
        pts = [tuple(ev.matrix_world @ v.co) for v in mesh.vertices]
        tris = [tuple(pts[i] for i in tri.vertices) for tri in mesh.loop_triangles]
        if not tris:
            skipped.append(obj.name)
            return
        meshes.append((obj.name, role, bounds(pts), tris))
    finally:
        ev.to_mesh_clear()


for obj in scene.objects:
    if obj.type not in {"MESH", "CURVE", "SURFACE", "FONT"}:
        continue
    role = obj.get("role", "solid")
    # 树冠不接管行走边界。保留实体树池、主干、门牌与所有守栏代理。
    if any(c.hide_render or c.name=='Foliage' for c in obj.users_collection) or obj.name in ('Tree_Twigs','Basin_Ferns') or obj.name.startswith('Home_Herbs'):
        role='ignore'
    # 可编辑字稿是同位号码网格的源，须核实源已关闭且实体网格参与碰撞。
    if obj.type=="FONT" and obj.hide_render and obj.hide_viewport:
        face=scene.objects.get(obj.name+"_Mesh")
        if (face and face.type=="MESH" and face.get("role")=="solid" and not face.hide_render
                and not face.hide_viewport and face.parent==obj.parent and face.matrix_basis==obj.matrix_basis and len(face.data.polygons)>0):
            stats["已核对的隐藏字稿"]+=1
            continue
    stats[role] += 1
    if role in ACTIONS:
        mesh_data(obj, role)
    elif role != "ignore":
        skipped.append(obj.name)


def band(z):
    """将随行的轿厢整体平移至被检楼层，固定结构仍取首帧。"""
    verts, faces, names, walls, pads = [], [], [], [], []
    for name, role, box, tris in meshes:
        dz = z if role in {"car", "cab"} else 0
        if box[2][1] + dz < z - TOL or box[2][0] + dz > z + HEIGHT:
            continue
        if box[0][0] > 26 or box[1][0] > 38 or box[1][1] < -1:
            continue
        for tri in tris:
            if dz:
                tri = [(x, y, h + dz) for x, y, h in tri]
            if role in {"floor", "car"}:
                base = len(verts)
                verts.extend(tri)
                faces.append((base, base + 1, base + 2))
                names.append(name)
                slab = trim(tri, 2, z - TOL, z + TOL)
                if slab:
                    pads.append(slab)
            p = trim(tri, 2, z + EPS, z + HEIGHT - EPS)
            if p:
                walls.append((name, bounds(p), p))
    return (BVHTree.FromPolygons(verts, faces, all_triangles=True) if faces else None, names, walls, pads)


bands = {z: band(z) for z in (0, UP)}
zones = defaultdict(Counter)
support_ids = Counter()


def footing(x, y, z, zone, offsets=rim):
    bvh, names, _, _ = bands[z]
    report = zones[zone]
    report["脚位"] += 1
    bad = []
    for i, (dx, dy) in enumerate(offsets):
        report["落脚射线"] += 1
        hit = bvh.ray_cast((x + dx, y + dy, z + 0.08), (0, 0, -1), 0.20) if bvh else None
        if not hit or hit[0] is None or abs(hit[0].z - z) > TOL:
            bad.append([i, *rnd([x + dx, y + dy]), None if not hit or hit[0] is None else round(hit[0].z, 5)])
            report["失撑射线"] += 1
        else:
            support_ids[names[hit[2]]] += 1
    if bad:
        report["失撑脚位"] += 1
    return bad


def near(poly, a, b):
    """将三角面投影到沿段坐标。圆柱扫掠等于中段矩形和两端圆盘。"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    u, v = (dx / length, dy / length) if length else (1, 0)
    q = [((x - a[0]) * u + (y - a[1]) * v, (y - a[1]) * u - (x - a[0]) * v) for x, y, _ in poly]
    r = RAD - EPS
    inside = trim(trim(q, 0, 0, length), 1, -r, r)
    if inside:
        t = min(p[0] for p in inside)
        return rnd((a[0] + u*t, a[1] + v*t, a[2]))
    for t, pt in ((0, a), (length, b)):
        for i, (x, y) in enumerate(q):
            ex, ey = q[i-1][0] - x, q[i-1][1] - y
            frac = max(0, min(1, ((t-x)*ex-y*ey)/(ex*ex+ey*ey or 1)))
            if (x + frac*ex - t)**2 + (y + frac*ey)**2 < r*r:
                return rnd(pt)
    return None


def place(x, y, z):
    if z == UP:
        return "上层梯内" if x < -32 else "高台"
    if x < -32:
        return "首层梯内"
    if x <= -22 and y < 10:
        return "首层梯厅"
    if x <= -22:
        return "住宅门后"
    if x < -19 and 12 <= y <= 21:
        return "门槛与亭后"
    if -19 <= x < -8 and 12 <= y <= 21:
        return "亭侧"
    if x > 8:
        return "右侧接口"
    return "街面"


def sweep(kind, name, shape, fixed):
    """以运动件全行程外包络裁切静态实物三角面，剔除仅接触边界的共面面片。"""
    issues = {}
    for other, role, bx, tris in meshes:
        if role not in fixed or not intersect(shape, bx):
            continue
        for p in tris:
            for j, (lo, hi) in enumerate(shape):
                p = trim(p, j, lo + EPS, hi - EPS)
                if not p:
                    break
            if p:
                issues[other] = rnd(p[0])
                break
    sweeps.append({"项": kind, "对象": name, "范围XYZ": [rnd(r) for r in shape], "相交": issues})
    return issues


def shifted(bx, axis, back, ahead):
    out = list(bx)
    out[axis] = (bx[axis][0] + back, bx[axis][1] + ahead)
    return out


static = {"floor", "solid"}
stationary = static | {"liftDoor", "train"}
for name, role, bx, _ in meshes:
    if role == "train":
        sweep("列车前后各15米", name, shifted(bx, 1, -15, 15), static)
    elif role in {"cab", "car"}:
        sweep("轿厢竖向", name, shifted(bx, 2, 0, UP), stationary)
    elif role == "liftDoor":
        low = sum(bx[1]) < 12
        span = shifted(bx, 1, 0 if low else -1.45, 1.45 if low else 0)
        sweep("梯门收合", name, span, static | {"cab", "car"})
        if bx[1][0] < 6+RAD and bx[1][1] > 6-RAD:
            risks.append(name+" 在首帧侵入开门中心通行范围")
        if span[1][0] < 6+RAD and span[1][1] > 6-RAD:
            risks.append(name+" 合闸扫过通行线。人员须离开门区再关门。")

def uncovered(a, b, length):
    """对每条落脚轨迹合并支撑多边形的沿程覆盖区间，补查采样点之间的细缝。"""
    u, v = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    spans = [[] for _ in rim]
    for p in bands[a[2]][3]:
        flat = [((x-a[0])*u+(y-a[1])*v, (y-a[1])*u-(x-a[0])*v) for x, y, _ in p]
        for j, (x, y) in enumerate(rim):
            d, h = x*u+y*v, y*u-x*v
            hits = []
            for i, (tx, ty) in enumerate(flat):
                sx, sy = flat[i-1]
                if abs(ty-h) <= 1e-7:
                    hits.append(tx-d)
                if (ty-h)*(sy-h) < 0:
                    hits.append(tx-d+(sx-tx)*(ty-h)/(ty-sy))
            if hits:
                spans[j].append((min(hits), max(hits)))
    for j, pairs in enumerate(spans):
        end = 0
        for lo, hi in sorted(pairs + [(length, length)]):
            if lo > end + EPS:
                yield j, end, min(lo, length)
            end = max(end, hi)
            if end >= length - EPS:
                break


def check(a, b, ident):
    length = math.dist(a, b)
    n = max(1, math.ceil(length / STEP))
    z = a[2]
    lift = z != b[2]
    start = len(errors)
    local = Counter()
    if lift:
        if sorted([a,b]) != sorted([POS["EL_Upper"], POS["EL_Ground"]]):
            errors.append([ident,"错误换层",a,b])
        for name, role, bx, tris in meshes:
            if role in {"cab","car"} or not intersect(bx, ((a[0]-RAD,a[0]+RAD),(a[1]-RAD,a[1]+RAD),(0,UP+HEIGHT))):
                continue
            for tri in tris:
                p = trim(tri, 2, EPS, UP+HEIGHT-EPS)
                if p and near(p, a, a):
                    errors.append([ident, "井中侵入", name, rnd(p[0])])
                    break
    else:
        nearby = ((min(a[0],b[0])-RAD,max(a[0],b[0])+RAD),(min(a[1],b[1])-RAD,max(a[1],b[1])+RAD))
        found = set()
        for name, box, poly in bands[z][2]:
            if name in found or not intersect(nearby, box):
                continue
            hit = near(poly,a,b)
            if hit:
                errors.append([ident,"净空侵入",name,hit])
                found.add(name)
                zones[place(*hit)]["碰撞段次"] += 1
        if length:
            for j, lo, hi in uncovered(a,b,length):
                dx,dy = rim[j]
                center = [x+(y-x)*(lo+hi)/(2*length) for x,y in zip(a,b)]
                missing = [center[0]+dx,center[1]+dy,z]
                errors.append([ident,"连续失撑",j,rnd(missing),round(hi-lo,6)])
                zones[place(*center)]["失撑区间"] += 1
    for i in range(n+1):
        x,y,h = (p+(q-p)*i/n for p,q in zip(a,b))
        if lift:
            zone = "轿厢随行"
            # 同一块地板与脚底等量平移，用局部坐标查整程支撑，固定井壁另做连续检测。
            h0 = 0
        else:
            zone, h0 = place(x,y,h), h
        local[zone] += 1
        bad = footing(x,y,h0,zone)
        if bad:
            errors.append([ident,"失撑采样",rnd((x,y,h)),bad])
    return {"段":ident,"起":a,"止":b,"水平米":0 if lift else round(length,5),"升降米":b[2]-z,
            "脚位":n+1,"分区":dict(local),"异常":len(errors)-start}


def run_route(key, raw):
    points = [POS[p] if isinstance(p,str) else p for p in raw]
    distances = [math.dist(p[:2], q[:2]) for p,q in zip(points,points[1:])]
    result = {"折点":len(points),"单次水平米":round(sum(distances),5),
              "估算秒":round(sum(distances)/DATA["当前项目观测"]["满杆速度"],5),
              "换层米":[q[2]-p[2] for p,q in zip(points,points[1:]) if p[2]!=q[2]]}
    for lab, pts in (("正",points),("逆",points[::-1])):
        rows = [check(a,b,key+lab+str(i)) for i,(a,b) in enumerate(zip(pts,pts[1:]),1)]
        result[lab] = {"脚位":sum(t["脚位"] for t in rows),"异常":sum(t["异常"] for t in rows),"分段":rows}
    return result


reports = {key:run_route(key,raw) for key,raw in ROUTES.items()}
xz = DATA["待验证尺度"]["中央净带X"]
yz = DATA["待验证尺度"]["近景可玩Y"]
sweep("中央净带","首层", [xz,yz,[0,HEIGHT]], static|{"train","liftDoor","cab","car"})
for xi in range(round((xz[1]-xz[0]-2*RAD)/RAD)+1):
    for yi in range(round((yz[1]-yz[0]-2*RAD)/RAD)+1):
        x,y = xz[0]+RAD+xi*RAD, yz[0]+RAD+yi*RAD
        bad = footing(x,y,0,"中央净带")
        if bad:
            errors.append(["中央净带","失撑采样",[x,y,0],bad])

# 查高台临边与空井。风险探针从中心向外找第一个没有同高地面的点。
def radial(gaze):
    x,y,z = POS[gaze]
    bvh = bands[z][0]
    for i in range(1,201):
        for j in range(32):
            dx,dy = math.cos(j*math.pi/16),math.sin(j*math.pi/16)
            pt = (x+i*.01*dx, y+i*.01*dy, z+.05)
            if not bvh or not bvh.ray_cast(pt,(0,0,-1),.05+TOL)[0]:
                return {"首次无同高支撑米":round(i*.01,3),"方向":rnd((dx,dy)),"扣除半径后约余米":round(i*.01-RAD,3)}
    return {"两米内":"未探到边界"}


edges = {g:radial(g) for g in ("A","F","EL_Ground","EL_Upper")}
for k in ("A","F"):
    if edges[k].get("扣除半径后约余米",1)<.25:
        risks.append(k+" 靠近台边，余量约 "+str(edges[k]["扣除半径后约余米"])+" 米。须结合栏座复核转身和防跌。")
def inspect_lift():
    """从场景逐帧读取轿底和四扇门的世界边界，不依赖建模脚本的时刻表。"""
    from mathutils import Vector
    parts = {name: (role, bx) for name, role, bx, _ in meshes if role in {"car", "cab", "liftDoor"}}
    floor = [k for k,(r,_) in parts.items() if r == "car"]
    gates = {}
    for k,(r,bx) in parts.items():
        if r == "liftDoor":
            gates[(int(bx[2][0] > UP/2), int(sum(bx[1]) > 12))] = k
    start, end = scene.frame_start, scene.frame_end
    fps = scene.render.fps / scene.render.fps_base
    faults, frames, windows = [], [], []
    info = {"时间线":[start,end], "帧率":fps, "检查帧数":0, "异常":faults, "状态窗口":windows,
            "逐帧字段":["帧","轿底标高米","首层门缝米","上层门缝米"],"逐帧实测":frames}
    if len(floor)!=1 or len(gates)!=4:
        faults.append([1,"未识别到独立轿底及两层的四扇门"])
        return info
    if start != 2:
        faults.append([start,"时间线未从第 2 帧开始"])
    for name in gates.values():
        if abs(min(abs(v-6) for v in parts[name][1][1])-1.45) > TOL:
            faults.append([1,name+" 标定帧没有全开"])
    previous, peak, moves = None, 0, Counter()
    events = []
    for f in range(start, end+1):
        scene.frame_set(f)
        actual = {}
        for name in parts:
            obj = scene.objects[name].evaluated_get(graph)
            mat = obj.matrix_world
            actual[name] = bounds([tuple(mat @ Vector(v)) for v in obj.bound_box])
        h = actual[floor[0]][2][1]
        delta = h-previous[0] if previous else 0
        peak = max(peak, abs(delta)*fps)
        motion = abs(delta)>EPS
        if h < -TOL or h > UP+TOL:
            faults.append([f,"轿底越程",h])
        if motion:
            direction = "上行" if delta>0 else "下行"
            moves[direction] += 1
            if not events or direction != events[-1]:
                events.append(direction)
        for name,(role,orig) in parts.items():
            for axis in range(3):
                if role == "liftDoor" and axis == 1:
                    continue
                offset = h if role != "liftDoor" and axis == 2 else 0
                if any(abs(a-b-offset)>EPS for a,b in zip(actual[name][axis],orig[axis])):
                    faults.append([f,name+" 随行或轴向偏移异常",axis])
        widths = []
        for level in range(2):
            low = actual[gates[level,0]][1][1]
            high = actual[gates[level,1]][1][0]
            width = high-low
            widths.append(width)
            if abs(low+high-12)>EPS or not -EPS <= width <= 2.9+EPS:
                faults.append([f,"门扇不对称、越程或交叠",level,low,high])
            if width>EPS and (abs(h-level*UP)>TOL or motion):
                faults.append([f,"非到站层开门或带开口运行",level,width,h])
        if motion and previous and max(previous[1:])>EPS:
            faults.append([f,"起步前门未闭合"])
        if min(widths)>EPS:
            faults.append([f,"上下层同时开门"])
        stage = "双门闭合"
        if motion:
            stage = direction
        elif max(widths)>EPS:
            level = int(widths[1]>widths[0])
            stage = ("首层" if level==0 else "上层")
            if widths[level]>=2.9-EPS:
                stage += "全开"
            elif previous and widths[level] < previous[1+level]:
                stage += "关门"
            else:
                stage += "开门"
        if not windows or windows[-1][0]!=stage:
            windows.append([stage,f,f])
        else:
            windows[-1][2] = f
        previous = [h,*widths]
        frames.append([f,*rnd(previous)])
    if events != ["上行","下行"] or not windows or windows[0][0]!="首层全开" or windows[-1][0]!="首层全开" or not any(w[0]=="上层全开" for w in windows):
        faults.append([end,"未观察到一次由底层到上层再回底层的完整开闭与停靠"])
    info.update({"检查帧数":len(frames),"运行帧数":dict(moves),"峰值米每秒":round(peak,4),"异常帧数":len(set(x[0] for x in faults))})
    return info


try:
    cycle = inspect_lift()
finally:
    scene.frame_set(1)

risks += ["梯井 X=−32 处有真实开口。第 1 帧同时开门仅校准用，禁止把空层当作可通行状态。",
          "亭后 3 米通道共用、推车交叉和排队行为待验，等候站位另见 fit_02.json。另列街侧绕行复核，不能替换原路线成绩。"]
if len(ROUTES["主线闭环"]) != CHECK["主线折点数"]:
    errors.append(["主线闭环","折点数不符"])
missing = sorted(ACTIONS-set(stats))
unsafe = sum(len(s["相交"]) for s in sweeps)
ns = sum(t["脚位"] for t in zones.values())
nr = sum(t["落脚射线"] for t in zones.values())
total = {"升降联动异常":len(cycle["异常"]),"段次":sum(len(r[d]["分段"]) for r in reports.values() for d in ("正","逆")),
         "脚位含端点重复":ns,"落脚射线":nr,"路线与净带落脚等异常":len(errors),"包络交叠对象次":unsafe,
         "缺失角色":missing,"无标记或空网格":skipped,"用时秒":round(time.perf_counter()-START,3)}
notes = [
    f"已核对 {stats['已核对的隐藏字稿']} 个隐藏号码字稿。同名可见网格在原位置并参与碰撞检查。",
    "将非升降物件定在第 52 帧，使用独立副本回读全段左梯关键帧。薄叶、草丛、树梢细枝和不出图的控制网不计碰撞。只用 floor、car 作支撑，ignore 不参与。轿厢与轿壁按到站层整体平移，首帧门扇按实位检查。",
    f"半径 {RAD} 米、高 {HEIGHT} 米的直立圆柱沿段连续扫掠。将障碍三角面按净高裁切后与平面胶囊求交。相切按 {EPS*1000:g} 毫米容差处理。",
    f"中心与八个周缘点每隔不超过 {STEP} 米向下投射，支撑高差容差 {TOL*1000:g} 毫米。水平段另合并九条支撑轨迹的覆盖区间。首尾重复计数，不代表独立点数量。",
    "中央 X −8 至 8、Y 0 至 36 整带查净空，脚位内缩半径后用 0.25 米间距网格抽验支撑。临边探针每 1 厘米查 32 个方向，首次失撑距离按 1 厘米精度估算，未模拟越栏或侧滑。",
    "门扇沿 Y 向中线各移 1.45 米，车体沿 Y 前后各 15 米，轿厢沿 Z 上下 18 米。逐件取全行程外包盒裁切静止三角面，候选相交需复核实际形状，与逐帧门禁检查分别判断。",
    "水平用时按满杆 3.65 米/秒估算，不含启停、转头、等候或上下梯。静态几何复核不替代 UE 实际移动、碰撞与设备测试。"
]

status = "需复核" if errors or unsafe or missing or skipped or cycle["异常"] else "规定路径到站扫查未见几何异常"
result = {"版本":DATA["版本"],"场景":bpy.data.filepath,"Blender":bpy.app.version_string,"帧":scene.frame_current,
          "结论":status,"口径":notes,"标记":dict(stats),"统计":total,"路径":reports,"分区":zones,
          "升降联动":cycle,"支撑命中":support_ids,"临边":edges,"扫掠":sweeps,"异常记录":errors,"风险":risks}
lines = ["# 悬海城 v006 · 路线与净空复核","",f"**{status}。**  档案 {Path(bpy.data.filepath).name}，Blender {bpy.app.version_string} 后台校准帧。",
         "",f"双向 {total['段次']} 段次，共 {ns} 次脚位检查，{nr} 条落脚射线。路线及支撑异常 {len(errors)} 条，包络交叠 {unsafe} 对。各折点与逐段统计见 [clearance.json](clearance.json)。",
         "","## 失败与风险",""]
if missing or skipped:
    lines.append(f"- 角色缺失 {missing}，无标记或空网格 {skipped}。")
if not errors:
    lines.append("- 主线、支线、原始线、绕行和中央带支撑采样未报告失败点。")
else:
    lines += ["- 异常按方向和段号定位。净空侵入列物体与代理轴坐标，连续失撑列探针序号、缺口中点及长度，采样异常列脚位和失撑探针。"]
    lines.extend("- "+json.dumps(e,ensure_ascii=False) for e in errors)
for item in sweeps:
    for obj,pt in item["相交"].items():
        lines.append(f"- {item['项']}　{item['对象']} 与 {obj} 的包络候选交点 {pt}。")
lines.extend("- "+v for v in risks)
lines += ["","## 逐线双向记录","","水平长度为所列折点走一遍。已含回程的路线依旧反向复核，不能重复累计为游玩距离。","",
          "| 路线 | 折点 | 水平米 | 估算秒 | 升降米 | 正向脚位 | 逆向脚位 | 正向异常 | 逆向异常 |",
          "|---|---:|---:|---:|---|---:|---:|---:|---:|"]
for k,v in reports.items():
    f,b = v["正"],v["逆"]
    lines.append(f"| {k} | {v['折点']} | {v['单次水平米']:.2f} | {v['估算秒']:.2f} | {v['换层米'] or '无'} | {f['脚位']} | {b['脚位']} | {f['异常']} | {b['异常']} |")
orig = reports["主线闭环"]["单次水平米"]
alt = orig - 17.0 + reports["街侧绕行"]["单次水平米"]
lines += ["",f"若改走街侧，以绕行段替换家门至梯口的 17 米共用段，闭环约 {alt:.2f} 米，水平约 {alt/DATA['当前项目观测']['满杆速度']:.2f} 秒。","",
          "## 分区实测","","| 区域 | 脚位 | 落脚射线 | 失撑脚位 | 失撑射线 | 失撑区间 | 碰撞段次 |","|---|---:|---:|---:|---:|---:|---:|"]
for k,v in zones.items():
    lines.append("| "+k+" | "+" | ".join(str(v[t]) for t in ("脚位","落脚射线","失撑脚位","失撑射线","失撑区间","碰撞段次"))+" |")
lines += ["","## 临边与扫掠","","表内梯井均按轿厢已到站。",""]
for k,v in edges.items():
    lines.append(f"- {k}　"+str(v))
lines += ["","| 扫查项 | 对象 | 世界坐标下的 X、Y、Z 区间（米） | 相交对象数 |","|---|---|---|---:|"]
for item in sweeps:
    lines.append(f"| {item['项']} | {item['对象']} | {item['范围XYZ']} | {len(item['相交'])} |")
lines += ["","## 左梯逐帧联动","",
          f"播放第 {cycle['时间线'][0]} 至 {cycle['时间线'][1]} 帧，每秒 {cycle['帧率']:g} 帧，共查 {cycle['检查帧数']} 帧。异常 {len(cycle['异常'])} 条，逐帧轿底标高及上下门缝见 clearance.json。",
          "", "第 1 帧为双层开门的静态标定帧，排除在联动验收外。逐帧读取轿底、壁板和四扇门的求值边界，核对关严后起步、随行、停稳后开门及非到站层闭合。此项只查动画帧，未验证乘客检测、夹阻、游戏内联锁或实时运行。",
          "", "| 状态 | 首帧 | 末帧 |", "|---|---:|---:|"]
for label,first,last in cycle["状态窗口"]:
    lines.append(f"| {label} | {first} | {last} |")
lines.append("")
for issue in cycle["异常"]:
    lines.append("- "+json.dumps(issue,ensure_ascii=False))
for label,first,last in cycle["状态窗口"]:
    if label == "上层全开":
        full = (last-first)/cycle["帧率"]
        walk = 2*(math.dist(POS["EL_Upper"],POS["A"])+math.dist(POS["A"],POS["F"]))/DATA["当前项目观测"]["满杆速度"]
        lines.append(f"上层全开保持 {full:.2f} 秒，上层往返 A、F 仅水平步行就约 {walk:.2f} 秒。此循环只演示机械联动，不代替角色往返。")
lines += ["","## 计算边界",""]+["- "+v for v in notes]
OUT.mkdir(parents=True,exist_ok=True)
(OUT/"clearance.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
(OUT/"clearance.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
print("路线复核结束",status,total)