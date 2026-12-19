"""独立后台读取正式白模，复核转弯铺装上的净空和端部遮挡。"""
import bpy
import hashlib
import json
import math
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

SRC = Path(__file__).resolve().parent
FILE = Path(bpy.data.filepath).resolve()
OUT = SRC.parents[4] / "Saved" / "Cabin" / "SuspendedCity" / SRC.name / "turn_final.json"
if not bpy.app.background or FILE != SRC / "SC_D07.blend":
    raise RuntimeError("请在后台打开同目录的正式白模后运行")
if OUT.exists():
    raise FileExistsError("已存在转角检查记录，请先核对版本")
scene = bpy.context.scene
scene.frame_set(2)
# 只在本次只读进程中排除已隐藏的防跌代理。保留可见扶手与所有实体构件。
for ob in scene.objects:
    if ob.hide_render:
        ob.hide_set(True)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()


def f3(v):
    return [round(n, 5) for n in v]


def point(r,t):
    a = math.acos(12/r)*t
    return (50-r*math.cos(a), 40+r*math.sin(a)-(r-42)*.31*max(0,2*t-1)**2)


def seam(r):
    """从白模顶点取饰缝边界，理论值仅用于给点排序。"""
    target = [(50-r,36)] + [point(r,i/24) for i in range(25)]
    edge = [min(top, key=lambda p:math.dist(p,q)) for q in target]
    if max(math.dist(p,q) for p,q in zip(edge,target)) > .0001:
        raise ValueError("正式版分缝与路线定义不匹配")
    return edge


def cut(poly, normal, d):
    """保留半空间内的面片，处理某一狭长构件完全落在采样线间的情况。"""
    a = poly[-1]
    prev = normal.dot(a)-d
    out = []
    for b in poly:
        val = normal.dot(b)-d
        if (val < 0) != (prev < 0):
            out.append(a.lerp(b,prev/(prev-val)))
        if val >= 0:
            out.append(b)
        prev,a = val,b
    return out


top = [(p.x,p.y) for obj in scene.objects if obj.name.startswith("Turn_Joint")
       for p in (obj.matrix_world @ v.co for v in obj.data.vertices) if abs(p.z-.009)<.0001]
left, right = seam(58), seam(41.66)
tips = {"外缝":left[-1],"中线":point(50,1),"内缝":seam(42)[-1]}
views = []
for tag in ("A","B"):
    cam = scene.objects["Cam_"+tag]
    src = cam.matrix_world.translation
    for name,xy in tips.items():
        end = Vector((*xy,.01))
        vec = end-src
        hit,loc,_,_,ob,_ = scene.ray_cast(dg,src,vec.normalized(),distance=vec.length-.01)
        p = world_to_camera_view(scene,cam,end)
        views.append({"机位":tag,"位置":name,"光心":f3(src),"目标":f3(end),"画面左上归一坐标":f3((p.x,1-p.y)),
                      "入框":bool(0<=p.x<=1 and 0<=p.y<=1 and p.z>0),
                      "首个遮挡":ob.name if hit else None,"交点":f3(loc) if hit else None,
                      "距离米":round((loc-src).length,4) if hit else None})

tracks = []
for r in (41.66,42,42.2,45,50,55,57.8,58):
    issues = []
    for k in range(101):
        x,y = point(r,k/100)
        hit,loc,_,_,ob,_ = scene.ray_cast(dg,(x,y,2),(0,0,-1),distance=1.98)
        if hit:
            issues.append([k,ob.name,f3(loc)])
    tracks.append({"半径参数":r,"探针数":101,"侵入":issues})

# 把两条实测饰缝之间的带状区域划成 25 个凸四边形。垂向检查覆盖 Z 0.02 至 2.00。
cells = []
for i in range(25):
    quad = [Vector((*p,0)) for p in (left[i],right[i],right[i+1],left[i+1])]
    planes = [(Vector((0,0,1)),.02),(Vector((0,0,-1)),-2)]
    for j,q in enumerate(quad):
        v = q-quad[j-1]
        n = Vector((-v.y,v.x,0)).normalized()
        planes.append((n,n.dot(q)))
    cells.append((planes, min(v.x for v in quad),max(v.x for v in quad),min(v.y for v in quad),max(v.y for v in quad)))
contacts = []
tested = 0
for ob in scene.objects:
    if ob.type != "MESH" or ob.get("role")=="ignore" or ob.hide_render:
        continue
    o = ob.evaluated_get(dg)
    mat = o.matrix_world
    xs,ys,zs = zip(*(tuple(mat @ Vector(q)) for q in o.bound_box))
    if min(zs)>2 or max(zs)<.02:
        continue
    possible = [(i+1,planes) for i,(planes,x0,x1,y0,y1) in enumerate(cells)
                if not (max(xs)<x0 or min(xs)>x1 or max(ys)<y0 or min(ys)>y1)]
    if not possible:
        continue
    mesh = o.to_mesh()
    try:
        mesh.calc_loop_triangles()
        pts = [mat @ v.co for v in mesh.vertices]
        tested += len(mesh.loop_triangles)
        for i,planes in possible:
            for row in mesh.loop_triangles:
                poly = [pts[j] for j in row.vertices]
                for n,d in planes:
                    poly = cut(poly,n,d)
                    if not poly:
                        break
                if poly:
                    contacts.append({"单元":i,"对象":ob.name,"侵入交点":f3(poly[0])})
                    break
    finally:
        o.to_mesh_clear()

summary = {"端点检查":len(views),"交通厅遮挡":sum((v["首个遮挡"] or "").startswith("Hub_") for v in views),
           "竖向探针":sum(t["探针数"] for t in tracks),"采样侵入":sum(len(t["侵入"]) for t in tracks),
           "连续单元":len(cells),"候选三角面":tested,"实体侵入单元对":len(contacts)}
record = {"版本":SRC.name,"文件":FILE.name,"文件SHA256":hashlib.sha256(FILE.read_bytes()).hexdigest(),
          "Blender":bpy.app.version_string,"帧":scene.frame_current,"画幅":[scene.render.resolution_x,scene.render.resolution_y],
          "方法":"固定 A/B 光心分别向 X=38 的内缝、中线、外缝尽端投射，保留可见栏杆，排除隐藏的防跌代理。沿八条参数弧各投 101 条向下探针。再以两条饰缝最外侧的真实网格顶点构成 25 个连续棱柱，对可见非装饰实体的求值三角面逐平面裁切。",
          "边界":"坐标与长度均为米。连续铺装查 Y=36 至尽端、Z=0.02 至 2.00。只验证构图遮挡与弯道净空，没有开放远端通行，不代替 UE 和真机走查。",
          "统计":summary,"视线":views,"分轨":tracks,"连续检查侵入":contacts}
print("弯道结果",summary,views,contacts[:10])
with OUT.open("x",encoding="utf-8") as fp:
    json.dump(record,fp,ensure_ascii=False,indent=2)
    fp.write("\n")