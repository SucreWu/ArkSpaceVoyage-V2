"""用独立后台进程只读精细母版。保留源网格与全部对象，仅另存非破坏性降面样板。"""
import bpy
import bmesh
import hashlib
import json
from collections import Counter
from pathlib import Path


DIR = Path(__file__).resolve().parent
source = DIR / "SC_Kiosk.blend"
dest = DIR.parents[4] / "ArtSource" / "Derived" / "Interior" / "SuspendedCity" / DIR.name
target = dest / "SC_Kiosk_Mobile.blend"
report = dest / "mobile.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def visible(scene):
    """按渲染开关统计每个可见物件，不做镜头裁剪，不合并重复实例。"""
    for o in scene.objects:
        if o.type not in ("MESH", "CURVE") or o.hide_render:
            continue
        if o.users_collection and all(c.hide_render for c in o.users_collection):
            continue
        yield o


def controls(scene):
    """核对镜头、灯光、原始变换、父子关系、材质槽和动画曲线。"""
    transforms, cameras, lights, slots = {}, {}, {}, {}
    for o in scene.objects:
        transforms[o.name] = [o.type, o.parent.name if o.parent else "", o.hide_render,
                              [list(row) for row in o.matrix_world],
                              sorted(c.name for c in o.users_collection)]
        d = o.data
        if o.type == 'CAMERA':
            cameras[o.name] = [d.type, d.lens, d.sensor_width, d.ortho_scale, d.clip_start, d.clip_end]
        if o.type == 'LIGHT':
            lights[o.name] = [d.type, d.energy, list(d.color), d.size, d.size_y, d.shape]
        slots[o.name] = [s.material.name if s.material else "" for s in o.material_slots]
    curves = {}
    for action in bpy.data.actions:
        curves[action.name] = [[c.data_path, c.array_index, [[list(k.co), k.interpolation]
                                for k in c.keyframe_points]] for c in action.fcurves]
    return dict(对象数=len(transforms), 相机数=len(cameras), 灯数=len(lights), 动作数=len(curves),
                对象变换与层次=stable(transforms), 相机=stable(cameras), 灯光=stable(lights),
                材质槽=stable(slots), 动作关键帧=stable(curves))


def components(mesh):
    """只对经折叠处理的网格比对独立岛、开边和非流形边。"""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    try:
        unseen = set(bm.verts)
        count = 0
        while unseen:
            count += 1
            stack = [unseen.pop()]
            while stack:
                v = stack.pop()
                for e in v.link_edges:
                    a = e.other_vert(v)
                    if a in unseen:
                        unseen.remove(a)
                        stack.append(a)
        return [count, sum(e.is_boundary for e in bm.edges), sum(not e.is_manifold for e in bm.edges)]
    finally:
        bm.free()


def stats():
    """读取第 1 帧的实际求值三角面。额外保留世界坐标包围框便于复算。"""
    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    rows = {}
    for obj in visible(scene):
        o = obj.evaluated_get(dg)
        m = o.to_mesh()
        try:
            bounds = [o.matrix_world @ v.co for v in m.vertices]
            box = [f(p[i] for p in bounds) for f in (min, max) for i in range(3)]
            tags = obj.users_collection[0].name
            islands = components(m) if wants_collapse(obj.name) else []
            rows[obj.name] = (tags, len(m.loop_triangles), box, islands)
        finally:
            o.to_mesh_clear()
    return rows, controls(scene)


def wants_collapse(name):
    return bool(ratio_for(name)) or name.startswith(('Brew_Gauge_', 'Brew_Valve_', 'Brew_Tick_',
        'Brew_Key', 'Brew_Pad_', 'Arm_Bush', 'Arm_Axle', 'Arm_Hex', 'Arm_Bearing', 'Jar_Lid'))


def ratio_for(name):
    if name == 'Brew_SeedSurface':
        return .32
    if name.startswith('Case_Crescent_'):
        return .44
    if name.startswith(('Case_Roll_', 'Case_Bun_')):
        return .42
    if name.startswith(('Prep_Bowl','Jar.')) or name == 'Jar':
        return .54
    if name in ('Brew_Beans','Brew_MillCase','Brew_MillMotor','Brew_DosingSeat','Brew_DosingCup','Brew_Lid'):
        return .68


def simplify(obj):
    name = obj.name
    group = obj.users_collection[0].name
    if group in ('Shutter','Door','Parcel','Pose','01_Studio','Counter','Carcass','Piers'):
        return
    # 这些斜向转角在单段倒角下轴向包围框偏移超过 1 毫米，保留母版。
    if name.startswith(('Crown_Drip','Prep_Gusset','Brew_Cheek_')):
        return
    if obj.animation_data or any(m and m.name == "SC_glass" for m in obj.data.materials):
        return
    if name.startswith(('Brew_Left_', 'Brew_Right_', 'Brew_Tray', 'Brew_DrainLip')):
        return
    ratio = ratio_for(name)
    if group == 'Display' and not ratio:
        return
    for mod in obj.modifiers:
        if mod.type == 'BEVEL' and mod.segments > 1:
            mod.segments = 1 if mod.width <= .009 else 2
    if obj.type == 'CURVE' and obj.data.bevel_resolution > 1:
        obj.data.bevel_resolution = 1
    if not ratio and obj.type == 'MESH' and wants_collapse(name):
        ratio = .62
    if ratio:
        mod = obj.modifiers.new("Mobile_Collapse", 'DECIMATE')
        mod.decimate_type = 'COLLAPSE'
        mod.ratio = ratio


def summary(rows):
    groups = Counter()
    for key, count, _, _ in rows.values():
        groups[key] += count
    total = sum(groups.values())
    return dict(可见几何件数=len(rows), 含棚拍背景三角面=total,
                早餐亭三角面=total-groups['01_Studio'], 按集合三角面=dict(sorted(groups.items())))


def check(base, reduced):
    if base.keys() != reduced.keys():
        raise RuntimeError("派生前后可见物件不一致")
    delta = {}
    for n, (group, tri, bounds, topology) in base.items():
        _, count, box, islands = reduced[n]
        drift = max(abs(v-u) for v, u in zip(box, bounds))*1000
        if topology != islands or count <= 0:
            raise RuntimeError((n, "网格岛或边界发生异常", topology, islands))
        if drift > 1.01:
            raise RuntimeError((n, "包围框偏移超出本轮试件范围", drift))
        if count != tri:
            delta[n] = dict(原三角面=tri, 派生三角面=count, 包围框最大偏差毫米=round(drift, 6))
    return delta


def run():
    if not bpy.app.background or Path(bpy.data.filepath).resolve() != source:
        raise RuntimeError("仅允许独立后台进程读取本版精细母版")
    if target.exists() or report.exists():
        raise FileExistsError("派生目录中已有同名文件，保留旧件")
    before_hash = digest(source)
    before, original_controls = stats()
    for obj in visible(bpy.context.scene):
        simplify(obj)
    reduced, sample_controls = stats()
    if original_controls != sample_controls:
        raise RuntimeError("相机、光位、材质槽、变换或动作不一致")
    changes = check(before, reduced)
    dest.mkdir(exist_ok=True, parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(target), copy=True, compress=True, relative_remap=False)
    # 独立进程重新打开派生件，再对一次真实三角面和动画数据。
    bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False, use_scripts=False)
    reopened, saved_controls = stats()
    if reopened != reduced or saved_controls != original_controls or digest(source) != before_hash:
        raise RuntimeError("存盘回读结果或母版摘要异常")
    base, mobile = summary(before), summary(reopened)
    key = "早餐亭三角面"
    result = dict(
        版本=DIR.name, 环境=bpy.app.version_string,
        用途="早餐亭三角面和同镜头轮廓比较，未作移动端运行验收。",
        精细母版=source.name, 母版SHA256=before_hash, 派生件=target.name, 派生SHA256=digest(target),
        脚本SHA256=digest(Path(__file__)), 回读一致=True, 母版未改写=True,
        计数方法="第 1 帧，按对象及所属集合的渲染可见开关，网格和曲线逐件统计求值后 loop_triangles，含倒角和管线。不按镜头剔除。主指标扣除棚拍地面，隐藏的姿态组不计。",
        精细=base, 派生=mobile, 减少三角面=base[key]-mobile[key],
        减少百分比=round(100*(1-mobile[key]/base[key]), 4),
        做法=["保留原始网格。在非关键部位把不超过 9 毫米的倒角改为一段，较大倒角改为两段。部分管线降低截面采样。",
              "用折叠修改器降低豆粒、糕点、后厨器皿、设备旋钮和轴端细分。比对折叠组网格岛数量、开边和非流形边数量。",
              "保留卷帘、门、台体、玻璃、陈列柜装配及抽拉机构、双卡口与杯底承托、纸袋、主柱。保留相机、光位、材料槽、层级和动画关键帧。"],
        核查边界="包围框不是轮廓误差。未做像素差、全行程碰撞、着色器转换、设备帧时间或显存验证。未导出交换件，未接入 UE。修改器保留在派生副本中，文件字节数和运行耗时不能由求值面数推断。",
        回读控件摘要=saved_controls, 豆粒岛数=before["Brew_SeedSurface"][3][0],
        改变三角面件数=len(changes), 包围框最大偏差毫米=max(x["包围框最大偏差毫米"] for x in changes.values()),
        变化明细=changes)
    payload = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
    with report.open('x', encoding='utf-8') as stream:
        stream.write(payload)
    print("派生回读完成", base, mobile, result["减少百分比"])


if __name__ == "__main__":
    run()
