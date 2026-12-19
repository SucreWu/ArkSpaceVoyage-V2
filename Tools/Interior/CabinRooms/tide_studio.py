"""将舱内的甲体和托台按原点装配为可独立打开的检修转台。只写新目录。"""
from math import radians
import os

import bpy
from mathutils import Vector


def surface(name, color, metallic, roughness, glow=0.):
    data = bpy.data.materials.new(name)
    data.use_nodes = True
    face = data.node_tree.nodes.get("Principled BSDF")
    face.inputs["Base Color"].default_value = (*color, 1.)
    face.inputs["Metallic"].default_value = metallic
    face.inputs["Roughness"].default_value = roughness
    if glow:
        face.inputs["Emission Color"].default_value = (*color, 1.)
        face.inputs["Emission Strength"].default_value = glow
    return data


def support(size, z, height, finish, bevel=.5):
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=size, depth=height, location=(0, 0, z))
    part = bpy.context.object
    part.name = finish.name
    part.data.name = finish.name
    part.data.materials.append(finish)
    if bevel:
        edge = part.modifiers.new("车削圆边", "BEVEL")
        edge.width = bevel
        edge.segments = 4
        edge.harden_normals = True
    return part


def setup(scene, suit, eye, dest):
    # 两件游戏网格保留在同一个局部原点。展示用底座单独命名，不随网格导出到舱室。
    scene.name = "潮卫 · 重型检修甲"
    suit.name = "潮卫 · 主装甲"
    stand = bpy.data.objects.new("检修托台", bpy.data.meshes["SM_CR_Turntable"])
    scene.collection.objects.link(stand)
    pivot = bpy.data.objects.new("整机回转轴", None)
    scene.collection.objects.link(pivot)
    pivot.empty_display_type = "CIRCLE"
    pivot.empty_display_size = 57
    for part in (suit, stand):
        part.rotation_euler = (0., 0., 0.)
        part.parent = pivot
        part["来源"] = "悬海城 · 机甲实验室"
    pivot.rotation_mode = "XYZ"
    for frame, angle in [(1, -22.5), (193, -382.5)]:
        pivot.rotation_euler[2] = radians(angle)
        pivot.keyframe_insert(data_path="rotation_euler", index=2, frame=frame)
    action = pivot.animation_data.action
    action.name = "同轴回转 · 一周"
    for curve in action.fcurves:
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR"
    scene.frame_start = 1
    scene.frame_end = 192
    scene.render.fps = 24
    for frame, name in [(1, "斜前"), (37, "右侧"), (85, "背面"), (133, "左侧"), (181, "正面")]:
        scene.timeline_markers.new(name, frame=frame)
    scene.frame_set(1)
    support(57., -4.61, 2.82, surface("转台 · 枪灰合金", (.063,.094,.117), .78,.27), .67)
    support(55.2, -6.32, .6, surface("转台 · 青色指示灯", (.12,.76,.87), .37,.21, 4.), .09)
    support(56.6, -7.84, 2.44, surface("转台 · 轴套", (.03,.052,.061), .71,.38), .39)
    support(59.7, -9.91, 1.7, surface("转台 · 底托", (.081,.134,.145), .72,.28), .72)
    # 连续弧面背景使足底有接触阴影，避免水平分界线穿过躯干。
    from math import sin, cos, pi
    section = [(-560., -10.76), (123., -10.76)]
    for i in range(1, 33):
        a = pi * .5 * i / 32.
        section.append((123.+198.*sin(a), -10.76+198.*(1.-cos(a))))
    section.append((321.,586.))
    verts = [(x, y, z) for x,z in section for y in (-650.,650.)]
    faces = [(i, i+2, i+3, i+1) for i in range(0,len(verts)-2,2)]
    backdrop = bpy.data.meshes.new("弧面摄影棚")
    backdrop.from_pydata(verts, [], faces)
    for face in backdrop.polygons:
        face.use_smooth = True
    backdrop.materials.append(surface("深青磨砂", (.0115,.024,.032), .35,.46))
    scene.collection.objects.link(bpy.data.objects.new("弧面摄影棚", backdrop))
    eye.data.name = "整机检视"
    eye.data.sensor_fit = "VERTICAL"
    eye.data.sensor_height = 24.
    eye.data.lens = 88.
    eye.location = (-929.,0.,142.)
    eye.rotation_euler = (Vector((0.,0.,96.)) - eye.location).to_track_quat("-Z","Y").to_euler()
    scene.render.resolution_y = round(scene.render.resolution_x * 1.25)
    scene.render.film_transparent = False
    scene.render.use_persistent_data = True
    scene.render.filepath = "//转台序列/潮卫_"
    scene.cycles.samples = 48
    scene.cycles.max_bounces = 3
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .04
    scene.render.threads_mode = "AUTO"
    scene["使用方法"] = "空格播放一周。时间轴标出了五个角度。选中主装甲进入编辑模式可查看三组 UV。"
    scene["高度厘米"] = 209.3
    scene["甲体三角形"] = len(suit.data.loop_triangles)
    for obj in scene.objects:
        obj.select_set(False)
    bpy.context.view_layer.objects.active = suit
    suit.select_set(True)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            view = area.spaces.active
            view.clip_start = .25
            view.clip_end = 5000
            view.region_3d.view_location = (0.,0.,101.)
            view.region_3d.view_distance = 354.
            view.region_3d.view_rotation = eye.rotation_euler.to_quaternion()
            view.region_3d.view_perspective = "CAMERA"
            view.region_3d.view_camera_zoom = 0.
            view.overlay.show_overlays = False
            view.shading.type = "SOLID"
            view.shading.color_type = "TEXTURE"
            view.shading.show_cavity = True
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE" and "model_base" in node.image.name:
                mat.node_tree.nodes.active = node
    for image in bpy.data.images:
        if image.source == "FILE":
            if not image.packed_file:
                image.pack()
            image.filepath_raw = "//贴图/" + image.name
    bpy.ops.wm.save_as_mainfile(filepath=str(dest / "潮卫-检修转台.blend"), compress=True)
    scene.render.threads_mode = "FIXED"
    scene.render.threads = int(os.getenv("ROOM_CORES", "8"))
    scene.cycles.samples = int(os.environ.get("ROOM_SHEET_SAMPLES", "12"))
    for index in os.environ.get("ROOM_STUDIO_FRAMES", "1").split(","):
        scene.frame_set(int(index))
        scene.render.filepath = str(dest / f"整机{int(index):03d}.png")
        bpy.ops.render.render(write_still=True)
