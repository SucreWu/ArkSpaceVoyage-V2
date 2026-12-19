"""只读核查存盘海体。用 Blender 后台打开 SC_D07.blend 后执行。"""
import ast
import hashlib
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


DIR = Path(__file__).resolve().parent
source = Path(bpy.data.filepath)
if not bpy.app.background or source.resolve() != DIR / "SC_D07.blend":
    raise RuntimeError("仅在独立后台进程读取本版正式母版")
out = DIR.parents[4] / "Saved" / "Cabin" / "SuspendedCity" / DIR.name / "wave_final.json"
config = json.loads((DIR / "input.json").read_text("utf-8"))["浪形起稿"]
tree = ast.parse((DIR / "sea.py").read_text("utf-8"))
w2 = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
          and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "W2")
theta = math.radians(config["切向角"])
axis = np.array([math.sin(theta), math.cos(theta), 0.0])
normal = np.array([-math.cos(theta), math.sin(theta), 0.0])
obj = bpy.data.objects["Ocean_W2"]
data = obj.data
pts = np.array([tuple(obj.matrix_world @ v.co) for v in data.vertices], dtype=np.float64)
faces = [tuple(f.vertices) for f in data.polygons]
surf = BVHTree.FromPolygons(pts.tolist(), faces)
crossings = [(i, j) for i, j in surf.overlap(surf) if i < j and set(faces[i]).isdisjoint(faces[j])]
bm = bmesh.new()
bm.from_mesh(data)
unseen = set(bm.verts)
parts = 0
while unseen:
    stack = [unseen.pop()]
    parts += 1
    while stack:
        v = stack.pop()
        for edge in v.link_edges:
            adj = edge.other_vert(v)
            if adj in unseen:
                unseen.remove(adj)
                stack.append(adj)
stats = dict(对象=obj.name, 顶点=len(pts), 面=len(faces), 连通分量=parts,
             非流形边=sum(not e.is_manifold for e in bm.edges),
             非流形点=sum(not v.is_manifold for v in bm.verts),
             开边=sum(e.is_boundary for e in bm.edges),
             方向不连续边=sum(not e.is_contiguous for e in bm.edges),
             非共顶点面自交对数=len(crossings), 自交示例=crossings[:8],
             最低标高米=float(pts[:, 2].min()), 最高标高米=float(pts[:, 2].max()))
bm.free()
stats["单体闭合"] = parts == 1 and not any(stats[k] for k in ("开边", "方向不连续边", "非流形边", "非流形点"))
triangles = np.array([tuple(t.vertices) for t in data.loop_triangles])
a, b, c = pts[triangles].transpose((1, 0, 2))
e1, e2 = b - a, c - a


def rounded(p):
    return np.asarray(p).round(8).tolist()


def section(knots):
    return np.array([config["中心"] + t * normal + [0, 0, h] for _, t, h in knots])


def ray(eye, target):
    """双精度逐三角形求交，允许公共边重命中，取最近正交距。"""
    r = target - eye
    length = np.linalg.norm(r)
    r /= length
    p = np.cross(r, e2)
    dot = lambda x, y: (x * y).sum(axis=-1)
    det = dot(e1, p)
    det[np.abs(det) < 1e-11] = np.nan
    s = eye - a
    q = np.cross(s, e1)
    u, v, dist = dot(s, p) / det, dot(q, r) / det, dot(e2, q) / det
    valid = (dist > 0) & (u > -1e-8) & (v > -1e-8) & (u + v < 1.00000001)
    if not valid.any():
        return dict(结论="未相交")
    d = float(np.min(dist[valid]))
    first = eye + d * r
    return dict(首交点=rounded(first), 同距面数=int(np.count_nonzero(valid & (np.abs(dist-d) < 1e-6))),
                早于目标毫米=round(float(length-d)*1000, 7), 目标前有遮挡=bool(d < length-.0001))


def hit(eye, target, offset=(0, 0, 0)):
    """复核 Blender 单精度公共顶点漏交，和整景投射使用同样的截断距离。"""
    delta = Vector(target + offset) - Vector(eye)
    pos, _, idx, _ = surf.ray_cast(Vector(eye), delta.normalized(), delta.length + .012)
    return dict(偏移毫米=rounded(np.array(offset)*1000), 面号=idx,
                交点=rounded(pos) if pos is not None else None,
                距原点毫米=round(float(np.linalg.norm(np.array(pos) - target))*1000, 5) if pos is not None else None)


def project(camera, point):
    local = np.asarray(camera.matrix_world.inverted(), dtype=np.float64) @ np.r_[point, 1]
    f = 960 / math.tan(camera.data.angle_x / 2)
    return np.array([960., 540.]) + f * np.array([local[0], -local[1]]) / -local[2]


def gap(camera, subset):
    p, l = subset[[7, 9]]
    x, y = project(camera, p), project(camera, l)
    dx, dy = project(camera, p + axis) - x
    separation = abs(dx * (y[1] - x[1]) - dy * (y[0] - x[0])) / math.hypot(dx, dy)
    return dict(P=rounded(x), L=rounded(y), 过P的沿脊一米点=rounded(x+[dx,dy]),
                法向间距1920=round(float(separation), 5), 法向间距384=round(float(separation)/5, 5))


nominal = section(w2)
indices = [int(np.linalg.norm(pts - point, axis=1).argmin()) for point in nominal]
actual = pts[indices]
deviation = float(np.linalg.norm(actual - nominal, axis=1).max())
if deviation > .0001:
    raise RuntimeError("母版中央截面与 W2 不一致")
result = dict(版本=DIR.name, 母版=source.name, 母版摘要=hashlib.sha256(source.read_bytes()).hexdigest(),
              环境=bpy.app.version_string, 几何=stats,
              比较="W1 取 input.json 与 base_sea.py 的控制剖面重投影。W2 取 sea.py 的中央剖面，逐点匹配存盘网格，主浪收束曲率也已改变。中心、切向、水位与近浪不变。",
              参数字段="顺序参数、局部深度 t、相对水位高差 h，单位米。P、L 分别是第 8、10 点。",
              中心=config["中心"], 切向角=config["切向角"], W1=config["W1"], W2=w2,
              实测剖面=rounded(actual), 对应顶点号=indices, 最大偏差毫米=round(deviation*1000, 6),
              投影="从存盘相机的世界逆矩阵和水平视场投至 1920×1080 像素，左上为原点。取经过 P 和沿 18° 脊线一米点的像面直线，L 到直线的垂距除以 5 得 384×216 对应间距。该值不能代替缩图目视判断。",
              求交="仅测海体。双精度计算存盘三角面的首个正向交点，重心坐标容差 1e−8，提前超过 0.1 毫米视为遮挡。另用 Blender 单精度多边形 BVH 测至目标后 12 毫米，空值表示该段未命中。B 到 L 增测 X、Z 各正负 0.5 毫米。自交统计仅含不共顶点的面。",
              机位={})
for name in ("A", "B"):
    cam = bpy.data.objects["Cam_" + name]
    eye = np.asarray(cam.matrix_world.translation, dtype=np.float64)
    detail = dict(光心=rounded(eye), 水平视场=round(math.degrees(cam.data.angle_x), 5),
                  W1=gap(cam, section(config["W1"])), W2=gap(cam, actual))
    for label, point in zip(("P", "L"), actual[[7, 9]]):
        detail[label] = dict(世界坐标=rounded(point), 双精度=ray(eye, point), 单精度=hit(eye, point))
    if name == "B":
        detail["L"]["邻域"] = [hit(eye, actual[9], offset) for offset in
                            ((.0005,0,0),(-.0005,0,0),(0,0,.0005),(0,0,-.0005))]
    result["机位"][name] = detail
with out.open("x", encoding="utf-8") as file:
    json.dump(result, file, indent=2, ensure_ascii=False, allow_nan=False)
print("存盘海体核查", stats, result["机位"])