"""在独立后台进程复算整亭出杯设备的取放净空，不写入母版。"""
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


DIR = Path(__file__).resolve().parent
source = Path(bpy.data.filepath).resolve()
if not bpy.app.background or source.parent != DIR or source.suffix != '.blend':
    raise RuntimeError("请从本版目录重开指定的整亭母版")
args = sys.argv[sys.argv.index('--')+1:]
if len(args) != 1 or Path(args[0]).name != args[0] or not args[0].endswith('.json'):
    raise ValueError("请只提供一个 JSON 文件名")
out = DIR.parents[4] / 'Saved' / 'Cabin' / 'SuspendedCity' / DIR.name / args[0]
if out.exists() and out.stat().st_size:
    raise FileExistsError(out)
scene = bpy.context.scene
scene.frame_set(52)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()


def read_mesh(original):
    """保留倒角及曲线管径。所有位置使用求值之后的世界坐标。"""
    obj = original.evaluated_get(dg)
    data = obj.to_mesh()
    try:
        v = np.empty(len(data.vertices) * 3, dtype=np.float32)
        data.vertices.foreach_get("co", v)
        m = np.array(obj.matrix_world, dtype=np.float64)
        verts = v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        tri = np.empty(len(data.loop_triangles) * 3, dtype=np.int32)
        data.loop_triangles.foreach_get("vertices", tri)
        faces = tri.reshape(-1, 3)
        return verts, faces, verts.min(0), verts.max(0)
    finally:
        obj.to_mesh_clear()


geometry = {o.name: read_mesh(o) for o in scene.objects if o.type in ('MESH', 'CURVE')}
names = list(geometry)
mins = np.array([geometry[n][2] for n in names])
maxs = np.array([geometry[n][3] for n in names])
trees = {}


def bvh(points, triangles):
    return BVHTree.FromPolygons(points.tolist(), triangles, all_triangles=True)


def mm(x):
    return round(float(x) * 1000, 5)


def xyz(p):
    return np.round(p, 7).tolist()


def combined(parts):
    """把同一刚体的分件合并为只读三角集，保留其他所有对象作障碍。"""
    pts, tris, offset = [], [], 0
    for name in parts:
        v, f = geometry[name][:2]
        pts.append(v)
        tris.append(f + offset)
        offset += len(v)
    return np.vstack(pts), np.vstack(tris).tolist()


def poses(points, centre, degrees, drop, pull, lift):
    """按角度和毫米采样，取出与放回沿相同几何路径逆序执行。"""
    if degrees:
        for deg in np.linspace(0, degrees, int(abs(degrees))+1):
            a = math.radians(deg)
            c, s = math.cos(a), math.sin(a)
            ready = (points - centre) @ np.array([[c, s, 0],[-s, c, 0],[0,0,1]]) + centre
            yield "旋转解锁", deg, ready
        for k in range(1, drop + 1):
            yield "下移脱开", k, ready - [0, 0, k/1000]
        ready = ready - [0, 0, drop/1000]
    else:
        for k in range(lift + 1):
            ready = points + [0, 0, k/1000]
            yield "提杯", k, ready
    for k in range(1, pull+1):
        yield "向后抽出", k, ready - [k/1000, 0, 0]


def inspect(parts, centre, degrees=0, drop=0, pull=450, lift=8):
    points, faces = combined(parts)
    fixed = np.array([n not in parts for n in names])
    count, fail, touch, examples = {}, {}, 0, []
    front = -math.inf
    for phase, step, active in poses(points, centre, degrees, drop, pull, lift):
        count[phase] = count.get(phase, 0)+1
        lo, hi = active.min(0), active.max(0)
        front = max(front, hi[0])
        candidates = np.flatnonzero(fixed & (mins <= hi).all(1) & (maxs >= lo).all(1))
        if not len(candidates):
            continue
        current = bvh(active, faces)
        hits = []
        for i in candidates:
            label = names[i]
            if label not in trees:
                v, f = geometry[label][:2]
                trees[label] = bvh(v, f.tolist())
            if not current.overlap(trees[label]):
                continue
            if phase == "提杯" and step == 0 and label == "Brew_Tray" and abs(lo[2]-maxs[i,2]) < 1e-5:
                touch += 1
                continue
            hits.append(label)
        if hits:
            fail[phase] = fail.get(phase, 0) + 1
            if len(examples) < 8:
                examples.append(dict(动作=phase, 角度或毫米=float(step), 接触件=hits))
    clear = geometry['Counter_Top'][2][0] - hi[0]
    return dict(刚体件名=parts, 轴心或杯底中心米=xyz(centre), 解锁度=degrees, 下移毫米=drop,
                提杯毫米=lift, 后抽毫米=pull, 分段采样=count, 独立位置数=sum(count.values()),
                分段干涉数=fail, 干涉位置数=sum(fail.values()), 干涉示例=examples,
                起点承托接触数=touch, 行程最前X米=round(float(front),7),
                终点包围框米=[xyz(lo),xyz(hi)], 完全越过柜后缘毫米=mm(clear),
                取放几何无干涉=bool(not fail and clear > 0))


def check_side(tag):
    prefix = 'Brew_' + tag + '_'
    cup, ear = prefix+'Cup', prefix+'Cup_Ear'
    handle = [prefix+s for s in ('Filter','Tab0','Tab2','Stop','Grip','Collar','Neck','Outlet')]
    basket = bpy.data.objects[prefix+'Filter']
    axis = np.array(basket['旋转轴心'])
    angle = float(basket['绕竖轴解锁角度'])
    drop = round(float(basket['解锁后下移米'])*1000)
    lo, hi = geometry[cup][2:]
    foot = np.array([(lo[0]+hi[0])/2, (lo[1]+hi[1])/2, lo[2]])
    head = geometry[prefix+'Outlet']
    outlet = (head[2]+head[3])/2
    # 栅条沿 X 延伸，在杯足正下方取五厘米宽的横向范围。
    grid = geometry['Brew_Tray']
    top = grid[0]
    within = top[(abs(top[:,1]-foot[1]) < .025)]
    if grid[2][0] > lo[0] or grid[3][0] < hi[0] or not len(within):
        raise ValueError("杯底不在接水栅覆盖区")
    gap = mm(foot[2]-within[:,2].max())
    return dict(杯底至栅顶毫米=gap, 落座状态="相接" if abs(gap) <= .01 else ("留缝" if gap > 0 else "穿入"),
                出杯口对杯心水平偏差毫米=mm(np.linalg.norm(outlet[:2]-foot[:2])),
                出杯口至杯沿毫米=mm(head[2][2]-hi[2]),
                手柄=inspect(handle,axis,angle,drop,pull=620,lift=0),
                陶瓷杯=inspect([cup,ear],foot))


report = dict(母版=source.name, 母版SHA256=hashlib.sha256(source.read_bytes()).hexdigest(),
              检查脚本SHA256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              环境="Blender "+bpy.app.version_string, 帧=scene.frame_current, 几何对象数=len(names),
              后场方向="−X，抽出终点以整个物件越过柜台后缘为准，杯子仍由手持。",
              柜台后缘X米=round(float(geometry['Counter_Top'][2][0]),6),
              方法=["从存盘模型读取世界坐标、倒角、曲线截面及滤杯上的解锁参数。其余设备、柜台和整亭几何作为固定障碍。",
                    "手柄连同粉碗和出液嘴一起转出卡槽、下移并后抽。杯子带杯耳先直提再后抽。两路分别测，另一组保持在位。",
                    "每度或每毫米取一处，先筛包围框，再测三角面相交。返回按同一路径反向放入，复用相同位置，不重复累计。",
                    "取杯起点只允许杯底与栅条顶面在 0.01 毫米数值容差内相接。落座间隙按杯足对应的横向栅条截面实测。"],
              盲区=["仅检查帧 52 开帘状态，未同时操作卷帘和其他器具。没有给人物模拟手指、握持姿势、伸臂和身体转动。",
                    "离散三角面相交无法排除采样之间的接触、完全包容或共面误差。未模拟装配公差、热胀、磨损、液体和动力学。",
                    "仅验证手持退出至柜后净空与沿原路放回，未验证落在另一张工作台上的动作或游戏交互。"],
              左=check_side('Left'),右=check_side('Right'))
report["四条取放路径无干涉"] = all(report[tag][item]["取放几何无干涉"] for tag in ("左","右") for item in ("手柄","陶瓷杯"))
report["两杯落座相接"] = all(report[tag]["落座状态"] == "相接" for tag in ("左","右"))
payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
with out.open('a',encoding='utf-8') as f:
    if f.tell():
        raise FileExistsError(out)
    f.write(payload)
print("出杯复核", out, "取放几何无干涉", report["四条取放路径无干涉"], "两杯落座相接", report["两杯落座相接"])