"""从同目录 V7 生成独立 V8 母版。加 -- --render 可同时重拍三张母版验收图。"""

import math
import sys
from functools import lru_cache
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


ROOT = Path(__file__).resolve().parent
UP = Vector((0, 0, 1))


def source_object(prefix):
    return next(o for o in bpy.context.scene.objects if o.name.startswith(prefix))


def material(suffix):
    return next(m for m in bpy.data.materials if m.name.endswith(suffix))


def new_collection(name):
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


class Part:
    """共享顶点的钣件与梁段，按实际表面给每个面分配材质。"""

    def __init__(self):
        self.points = []
        self.lookup = {}
        self.faces = []
        self.materials = []
        self.slots = []
        self.smooth = []

    def face(self, coords, mat, smooth=False):
        face = []
        for co in coords:
            key = tuple(round(float(v), 5) for v in co)
            if key not in self.lookup:
                self.lookup[key] = len(self.points)
                self.points.append(key)
            face.append(self.lookup[key])
        if len(set(face)) < 3:
            return
        if mat not in self.materials:
            self.materials.append(mat)
        self.faces.append(face)
        self.slots.append(self.materials.index(mat))
        self.smooth.append(smooth)

    def box(self, center, along, out, length, width, height, mat):
        if along.cross(out).z < 0:
            out = -out
        points = [center + along * (x * length / 2) + out * (y * width / 2) + UP * (z * height / 2)
                  for z in (-1, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for ids in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
                    (2, 3, 7, 6), (3, 0, 4, 7)):
            self.face([points[i] for i in ids], mat)

    def finish(self, name, collection):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.points, [], self.faces)
        for mat in self.materials:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", self.slots)
        mesh.polygons.foreach_set("use_smooth", self.smooth)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        return obj


def reshape_hull():
    """同一位移场同时作用于承力壳、分舱甲板和嵌入散热件，避免分件之间脱缝。"""
    for obj in list(bpy.context.scene.objects):
        if obj.type != "MESH":
            continue
        collection = obj.users_collection[0].name
        if not (collection.startswith("01 · 承力壳") or collection.startswith("热控·") or "曲面过渡与八边深腔机匣" in obj.name):
            continue
        coords = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
        obj.data.vertices.foreach_get("co", coords)
        local = coords.reshape(-1, 3).astype(float)
        transform = np.asarray(obj.matrix_world)
        world = local @ transform[:3, :3].T + transform[:3, 3]
        x, y, z = world.T
        # 变形从三台机匣的实体上唇起步，向前延伸到内弧脚下。只抬高机匣顶部，喷口周边和内腔活动空间保持原位。
        if "曲面过渡与八边深腔机匣" in obj.name:
            mask = np.clip((z-15)/9,0,1) * np.clip((-y-187)/11,0,1)
            center = (x.min()+x.max())/2
            crown = 2.5 * np.exp(-((x-center)/22)**2) * mask
            world[:, 2] += crown
        else:
            tail = np.clip((y + 204.0) / 27.0, 0.0, 1.0)
            tail = tail * tail * (3.0 - 2.0 * tail)
            t = np.clip((y+201)/116,0,1)
            offset = 61.5 + 8.0 * np.sin(t*math.pi)
            narrow = 28 - 9*t
            lobe = np.exp(-(x/narrow)**2) + .78*np.exp(-((abs(x)-offset)/narrow)**2)
            slope = np.exp(-((y+162)/57)**2)
            nose = np.clip((-77-y)/27,0,1)
            nose = nose*nose*(3-2*nose)
            crown = slope * tail * nose * (4.5*np.exp(-(x/137)**2) + 14.4*lobe)
            world[:, 2] += crown*np.clip((z-8)/18,0,1) - .30*crown*np.clip((-z-7)/17,0,1)
        local = (world - transform[:3, 3]) @ np.linalg.inv(transform[:3, :3]).T
        obj.data.vertices.foreach_set("co", np.asarray(local, dtype=np.float32).ravel())
        obj.data.update()
    bpy.context.view_layer.update()


def top_surface():
    """采样已变形的真实甲板，保证肩部护甲的内外沿连续贴合。"""
    trees = []
    for prefix in ("分舱装甲 ·", "连续分舱承力壳"):
        obj = source_object(prefix)
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = evaluated.to_mesh()
        trees.append(BVHTree.FromPolygons([evaluated.matrix_world @ v.co for v in mesh.vertices],
                                          [p.vertices[:] for p in mesh.polygons]))
        evaluated.to_mesh_clear()

    def top(x, y):
        hits = [tree.ray_cast(Vector((x, y, 150)), -UP, 260)[0] for tree in trees]
        heights = [hit.z for hit in hits if hit is not None]
        if not heights:
            raise ValueError(f"肩部外伸至装甲轮廓之外 ({x:.1f}, {y:.1f})")
        return max(heights)
    return top


def shoulder_outlets(armour, top):
    """肩线由原壳直接成形。每处仅在侧翼留两道顺形窄百叶，使主弧面从尾唇到舱背完整连续。"""
    slot = material("散热暗槽底板")
    rib = material("深炭百叶散热鳍片")
    for side in (-1,0,1):
        part = Part()
        for flank in (-1,1):
            def point(t, cross, height):
                y = -179 + 45*t
                x = side*(61.5+5.7*t) + flank*(14.0+2.8*math.sin(math.pi*t)+cross)
                return Vector((x,y,top(x,y)+height))
            rows = []
            for i in range(13):
                t = .02+.96*i/12
                width = 1.45*(.15+.85*math.sin(t*math.pi)**.68)
                rows.append([point(t,-width,.22),point(t,width,.22)])
            for a,b in zip(rows,rows[1:]):
                q = [a[0],a[1],b[1],b[0]]
                if flank < 0: q.reverse()
                part.face(q,slot,True)
            for i in range(1,11):
                t = i/12
                width = 1.1*math.sin(math.pi*t)**.68
                quad = [point(t,-width,.28),point(t+.024,-width,.58),
                        point(t+.05,width,.58),point(t+.025,width,.28)]
                if (quad[1]-quad[0]).cross(quad[2]-quad[0]).z < 0:
                    quad.reverse()
                part.face(quad,rib)
        part.finish(f"V8 分舱装甲 · 肩线冷却百叶 {side+2}", armour)


def shoulder_normals(top):
    """缝两侧的独立板片共享母曲面的法线，保留封边、转角和真正的板间高差。"""
    obj = source_object("分舱装甲 ·")
    mesh = obj.data
    to_world = obj.matrix_world
    orient = to_world.to_quaternion()
    to_local = orient.inverted()
    @lru_cache(maxsize=None)
    def slope(x, y):
        try:
            dx = (top(x+3,y)-top(x-3,y))/6
            dy = (top(x,y+3)-top(x,y-3))/6
        except ValueError:
            return None
        return Vector((-dx,-dy,1)).normalized()

    normals = [(0,0,0)] * len(mesh.loops)
    for face in mesh.polygons:
        x,y,z = to_world @ face.center
        face_world = orient @ face.normal
        if face_world.z < .22 or abs(x)>126 or y>-99 or z<12:
            continue
        for loop in face.loop_indices:
            v = to_world @ mesh.vertices[mesh.loops[loop].vertex_index].co
            x0,y0 = math.floor(v.x/2)*2,math.floor(v.y/2)*2
            base = slope(x0,y0),slope(x0+2,y0),slope(x0,y0+2),slope(x0+2,y0+2)
            if any(n is None for n in base):
                continue
            u,t = (v.x-x0)/2,(v.y-y0)/2
            target = base[0].lerp(base[1],u).lerp(base[2].lerp(base[3],u),t).normalized()
            if face_world.dot(target) > .78:
                normals[loop] = to_local @ target
    mesh.normals_split_custom_set(normals)


def engine_lips(engines):
    """按原机匣真实的 48 点截面布置三层前缘，不侵入原来的八瓣和活塞行程。"""
    bevel = material("暗钛倒角外框")
    metal = material("切削金属接边")
    dark = material("机匣深腔暗底")
    bronze = material("暗铜磁约束加速环")
    for direction in ("左舷", "中央", "右舷"):
        obj = source_object(direction + "主机·曲面过渡")
        vs = [obj.matrix_world @ v.co for v in obj.data.vertices]
        part = Part()
        for i in range(48):
            nxt = (i+1) % 48
            start = 0.085 if i % 6 == 0 else 0.0
            end = 0.915 if i % 6 == 5 else 1.0
            edges = []
            for param in (start, end):
                def ring(loop):
                    return vs[loop*48+i].lerp(vs[loop*48+nxt], param)
                edge = [ring(1).lerp(ring(2), 0.2), ring(2), ring(2).lerp(ring(3), 0.5),
                        ring(3), ring(4).lerp(ring(5), 0.2)]
                for pt, forward in zip(edge, (0.18, 1.2, 1.45, 0.70, 0.12)):
                    pt.y -= forward
                edges.append(edge)
            for j, mat in enumerate((bevel, metal, bevel, dark)):
                p, q = edges
                quad = [p[j], q[j], q[j+1], p[j+1]]
                if (quad[1]-quad[0]).cross(quad[2]-quad[0]).y > 0:
                    quad.reverse()
                part.face(quad, mat)
            # 制造分缝的承力锁块分在八个扇区，仅在外唇落色。
            if i % 6 == 3:
                p, q = edges
                a, b = p[1].lerp(q[1], 0.24), p[1].lerp(q[1], 0.65)
                c, d = p[2].lerp(q[2], 0.65), p[2].lerp(q[2], 0.24)
                part.face([v+Vector((0,-0.09,0)) for v in (a,b,c,d)], bronze)
        part.finish(f"V8 推进 · {direction}分段热蚀前缘", engines)


def deep_glaze():
    mat = bpy.data.materials.new("V8 · 深青釉面舷窗")
    mat.diffuse_color = (0.069, 0.083, 0.083, 1.0)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = mat.diffuse_color
    bsdf.inputs["Metallic"].default_value = 0.24
    bsdf.inputs["Coat Weight"].default_value = 0.26
    bsdf.inputs["Roughness"].default_value = 0.22
    return mat


def habitats(collection):
    """从十八段原生全景窗直接取拱面，新增隔舱帽梁和贴合地板的人用观察平台。"""
    bronze = material("重型钛青铜拱肋")
    metal = material("切削金属接边")
    deck = material("烟钛底座")
    warm = material("琥珀生活灯")
    glaze = deep_glaze()
    for index in range(1, 19):
        glass = source_object(f"生态舱 {index:02} · 分区")
        rows = [p.vertices[:] for p in glass.data.polygons]
        assert len(rows) == 112
        points = [glass.matrix_world @ v.co for v in glass.data.vertices]
        part = Part()
        def corners(row, arch):
            return [points[i] for i in rows[row*14+arch]]
        a,b,_,_ = corners(4, 0)
        _,_,c,d = corners(4, 13)
        foot = (a+b)/2
        back = (c+d)/2
        along = Vector((b.x-a.x, b.y-a.y, 0)).normalized()
        out = Vector((-along.y,along.x,0))
        if out.dot(foot-back) < 0:
            out = -out
        mid = (foot+back)/2
        for arch in range(14):
            p,q,r,s = corners(4, arch)
            p,q,r,s = p.lerp(q,0.16), p.lerp(q,0.73), s.lerp(r,0.73), s.lerp(r,0.16)
            lower = [p,q,r,s]
            outer = [v + (v-mid).normalized()*.68 for v in lower]
            if (outer[1]-outer[0]).cross(outer[2]-outer[0]).dot(outer[0]-mid) < 0:
                outer.reverse()
                lower.reverse()
            part.face(outer, metal if arch in (2,11) else bronze)
            for j in range(4):
                k=(j+1)%4
                part.face([outer[k],outer[j],lower[j],lower[k]], deck)
        # 交错的单幅弧形天窗：纵向收尖并顺原耐压拱曲面贴合。透明舱保留较多暖色天光。
        bay = min(index, 19-index)
        if bay not in (1,4,7):
            def on_window(u,v,height):
                row = min(7,int(u))
                seg = min(13,int(v))
                p,q,r,s = corners(row,seg)
                pt = p.lerp(q,u-row).lerp(s.lerp(r,u-row),v-seg)
                return pt + (pt-mid).normalized()*height
            roof = []
            for j in range(13):
                t = j/12
                u = 0.55 + (5.25 if bay % 2 else 3.65)*t
                half = (.32+.68*math.sin(math.pi*t)**.72) * (1.12 if bay%2 else .82)
                center = 7.10 + .33*math.sin(t*math.pi)
                roof.append([on_window(u,center + half * f,.43) for f in (-1.14,-1,-.5,0,.5,1,1.14)])
            for a,b in zip(roof,roof[1:]):
                for k in range(len(a)-1):
                    q = [a[k],b[k],b[k+1],a[k+1]]
                    if (q[1]-q[0]).cross(q[2]-q[0]).dot(q[0]-mid) < 0:
                        q.reverse()
                    part.face(q, bronze if k in (0,5) else glaze, True)
        if 3 <= index <= 16:
            # 观察台嵌入舷侧。2.1 米门、1.05 米栏杆和半层高窗楣共同提供近景尺度。
            base = foot + out*.65
            def box(x,y,z,l,w,h,mat):
                part.box(base + along*x + out*y + UP*z, along, out, l,w,h,mat)
            box(0, .35, -.2, 9.8, 2.8, .42, deck)
            box(0, -.25, 1.32, 8.8, 1.35, 2.65, deck)
            box(0, -.02, 2.67, 9.4, 2.1, .24, bronze)
            for i in (-3.36,-2.03,1.78,3.13):
                box(i,.45,1.45, 1.15,.14,1.35,glaze)
                box(i,.55,2.13, 1.15,.12,.14,warm)
            box(-.13,.48,1.12,1.28,.18,2.23,bronze)
            box(-.13,.60,1.06,1.03,.10,2.10,deck)
            box(-.13,.66,1.43,.78,.07,.46,glaze)
            for x in (-4.65,-3.1,-1.55,0,1.55,3.1,4.65):
                box(x,1.65,.51,.09,.09,1.02,metal)
            for z in (.54,1.05):
                box(0,1.65,z,9.4,.10,.09,metal)
        part.finish(f"V8 生态 · 第{index:02}耐压分舱", collection)


def camera(collection, name, eye, target, width):
    data = bpy.data.cameras.new(name)
    data.type = "ORTHO"
    data.ortho_scale = width
    data.clip_end = 4000
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.location = eye
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
    return obj


def build():
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/"月舰_V7.blend"))
    scene = bpy.context.scene
    scene.name = "月舰 V8 · 三联主机与内岸泊港"
    hull = new_collection("V8 · 分舱装甲与主机肩丘")
    propulsion = new_collection("V8 · 推进热蚀前缘")
    hab = new_collection("V8 · 生态分舱与观察平台")
    cameras = new_collection("V8 · 舰体检验镜头")
    drivers = {o.name for o in scene.objects if o.animation_data and o.animation_data.drivers}
    assert len(drivers) == 52
    dock_origin = Vector((0,200,7.8))
    def docking():
        hit, p, n, _, obj, _ = scene.ray_cast(bpy.context.evaluated_depsgraph_get(), dock_origin, Vector((0,-1,0)), distance=350)
        assert hit and "06 号气闸联桥" in obj.name
        return p,n
    before = docking()
    reshape_hull()
    top = top_surface()
    shoulder_normals(top)
    shoulder_outlets(hull,top)
    engine_lips(propulsion)
    habitats(hab)
    hero = camera(cameras,"V8 · 巡航全舰",(270,-860,505),(0,-3,0),665)
    close = camera(cameras,"V8 · 肩丘与内岸近景",(164,-345,201),(32,-130,12),271)
    quay = camera(cameras,"V8 · 内岸观景栈台",(74,54,51),(26,-83,11),113)
    scene.camera = hero
    # 只改变摄影背景，保留原场景照明和反射强度。
    world = scene.world
    nodes = world.node_tree.nodes
    output = next(n for n in nodes if n.type == "OUTPUT_WORLD" and n.is_active_output)
    original = output.inputs["Surface"].links[0].from_socket
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.007, 0.014, 0.026, 1)
    mix = nodes.new("ShaderNodeMixShader")
    path = nodes.new("ShaderNodeLightPath")
    world.node_tree.links.new(path.outputs["Is Camera Ray"],mix.inputs[0])
    world.node_tree.links.new(original,mix.inputs[1])
    world.node_tree.links.new(bg.outputs[0],mix.inputs[2])
    world.node_tree.links.new(mix.outputs[0],output.inputs["Surface"])
    scene.render.resolution_x,scene.render.resolution_y = 1280,800
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    # 打开工程时，建模工作区直接看到定稿机位。
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.overlay.show_overlays = False
    bpy.context.view_layer.update()
    after = docking()
    assert (before[0]-after[0]).length < .001 and before[1].dot(after[1]) > .9999
    assert drivers == {o.name for o in scene.objects if o.animation_data and o.animation_data.drivers}
    scene["V8泊位06基准_米"] = list(after[0])
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/"月舰_V8.blend"), compress=True)
    if "--render" in sys.argv:
        folder = ROOT / "月舰_V8验收"
        folder.mkdir(exist_ok=True)
        for name, shot in (("01-巡航全舰",hero),("02-三联主机与肩丘",close),("03-内岸分舱与人行栈台",quay)):
            scene.camera = shot
            scene.render.filepath = str(folder / (name+".png"))
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    build()
