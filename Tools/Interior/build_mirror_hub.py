"""用 Blender 生成双面镜轴总成，毫米坐标随 C++ 编译，游戏中不再读模型文件。"""
import math
from pathlib import Path

import bmesh
import bpy

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "ArtSource/Blender/Interior/D06"
INCLUDE = ROOT / "Source/ArkSpaceVoyage/Private/ArkMirrorHub.inl"

# 第三列为舰内材质标记，第四列为自发光强度。
PALETTE = (
    ("石墨轴套", 0x272A38, -1, 0),
    ("钛灰倒角", 0x858795, -1, 0),
    ("香槟金锁环", 0xD1A26E, -1, 0),
    ("白瓷绝缘套", 0xEDE8DF, -2, 0),
    ("暖白嵌灯", 0xFFD497, 0, 2),
)


def materials():
    output = []
    for name, rgb, _, glow in PALETTE:
        material = bpy.data.materials.new(name)
        material.diffuse_color = tuple((((rgb >> bit) & 255) / 255) ** 2 for bit in (16, 8, 0)) + (1.0,)
        material.metallic = 0.8 if not glow and "瓷" not in name else 0
        material.roughness = 0.24 if material.metallic else 0.55
        output.append(material)
    return output


def spindle(name, profile, count, slots, sideways=False):
    """绕局部轴封闭旋转截面。端盖共用轴心，灯槽与锁环共边。"""
    vertices, rings, faces, labels = [], [], [], []
    for radius, depth, slot in profile:
        ring = []
        for index in range(count if radius else 1):
            angle = math.tau * index / count
            x, y = radius*math.cos(angle), radius*math.sin(angle)
            xyz = (x, depth, -y) if sideways else (x, y, depth)
            ring.append(len(vertices))
            vertices.append(tuple(round(value) / 1000 for value in xyz))
        rings.append(ring)
    for row, (a, b) in enumerate(zip(rings, rings[1:])):
        for j in range(count):
            indices = (a[j % len(a)], a[(j+1) % len(a)], b[(j+1) % len(b)], b[j % len(b)])
            faces.append(tuple(dict.fromkeys(indices)))
            slot = profile[row][2]
            # 两块止动片打断铜圈，四个方位的灯条之间保留暗缝。
            if not sideways and slot == 2 and j % 6 == 0:
                slot = 1
            if not sideways and slot == 4 and j % 3 == 0:
                slot = 0
            labels.append(slot)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    assert not mesh.validate(), f"{name} 存在非法顶点或面"
    for item in slots:
        mesh.materials.append(item)
    for face, slot in zip(mesh.polygons, labels):
        face.material_index = slot
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    assert all(edge.is_manifold and edge.is_contiguous for edge in bm.edges), f"{name} 边界未封闭"
    assert all(face.calc_area() > 1e-6 for face in bm.faces), f"{name} 含退化面"
    assert bm.calc_volume(signed=True) > 0, f"{name} 法线朝内"
    bm.free()
    return mesh


def export(parts):
    points, faces = [], []
    for mesh in parts:
        base = len(points)
        points.extend(tuple(round(v * 1000) for v in vert.co) for vert in mesh.vertices)
        for face in mesh.polygons:
            ids = [base + index for index in face.vertices]
            if len(ids) == 3:
                ids.append(ids[-1])
            faces.append((*ids, face.material_index))
    assert len(points) < 65536 and max(abs(v) for xyz in points for v in xyz) <= 32767
    triangles = sum(1 if c == d else 2 for _, _, c, d, _ in faces)
    assert triangles <= 500, "单端轴座超出移动端面数预算"
    lines = ["// 由 Tools/Interior/build_mirror_hub.py 生成。坐标单位为毫米，原点为轴座中心。",
             "constexpr FHubPaint HubPaints[] = {"]
    for name, rgb, tag, glow in PALETTE:
        lines.append(f"    {{0x{rgb:06x}, {tag}, {glow}}}, // {name}")
    for decl, data in (("int16 HubPoints[][3]", points), ("uint16 HubFaces[][5]", faces)):
        lines += ["};", f"constexpr {decl} = {{"]
        for index in range(0, len(data), 4):
            lines.append("    " + " ".join("{" + ",".join(map(str, item)) + "}," for item in data[index:index+4]))
    INCLUDE.write_text("\n".join(lines + ["};", ""]), encoding="utf-8")
    print(f"单端镜轴已导出，{len(points)} 顶点，{triangles} 三角面")


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    slots = materials()
    # 由背面轴心到外侧轴套再收回正面轴心，双面共用同一条环向截面。
    half = [(0, -223, 0), (58, -223, 1), (83, -203, 0), (100, -203, 4),
            (138, -203, 0), (150, -220, 2), (198, -220, 2), (220, -195, 3), (248, -155, 0)]
    profile = half + [(r, -z, half[i-1][2]) for i, (r, z, _) in reversed(list(enumerate(half)))]
    bearing = spindle("双面锁环与嵌灯", profile, 12, slots)
    axle = spindle("横向转轴", [(0, 174, 0), (111, 174, 1), (111, 252, 0), (96, 270, 3),
                              (96, 300, 1), (77, 318, 0), (0, 318, 0)], 8, slots, True)
    export((bearing, axle))
    ART.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(ART / "ArkMirrorHub.blend"))


if __name__ == "__main__":
    build()
