"""用 Blender 后台运行，分别导出大麦哲伦云和触须星系的广域与近景星表。"""
import json
from pathlib import Path

import bpy
from mathutils import Vector
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Content/Voyage/StellarCatalog"
FORMAT = np.dtype([("position", "<3f4"), ("color", "3u1"), ("magnitude", "u1")])
MAX_STARS = 20000
# 母版中的星光是线性 HDR 值，统一缩放，保持 RGB 比例及四个场景的相对亮度。
LIGHT_SCALE = 0.20
# 母版最亮星的半径约为 0.029，投影尺寸和光晕由运行时星点材质控制。
RADIUS_SCALE = 0.030


def scene_matrix(obj):
    """后台加载未激活的近景时世界矩阵可能未更新，直接采用无父级物体的原始变换。"""
    if obj.parent or obj.constraints:
        raise ValueError(f"{obj.name} 含有父级或约束，需要重新核对空间变换")
    return obj.matrix_basis


def extract_stars(obj):
    """检查六顶点八面体的三对对径点与颜色，用中心和半径保留每颗星。"""
    mesh = obj.data
    count, rest = divmod(len(mesh.vertices), 6)
    if rest or len(mesh.polygons) != count * 8 or mesh.attributes["星光"].domain != "POINT":
        raise ValueError(f"{obj.name} 的星点拓扑已变化")
    xyz = np.empty((count, 6, 3), dtype=np.float32)
    color = np.empty((count, 6, 4), dtype=np.float32)
    mesh.vertices.foreach_get("co", xyz.ravel())
    mesh.attributes["星光"].data.foreach_get("color", color.ravel())
    pairs = xyz.reshape(count, 3, 2, 3).astype(np.float64)
    relative = pairs.mean(axis=2)
    if np.ptp(relative, axis=1).max() > 1e-5 or np.ptp(color, axis=1).max() > 1e-5:
        raise ValueError(f"{obj.name} 对径点或星光属性不一致")
    transform = np.array(scene_matrix(obj))
    world = relative.mean(axis=1) @ transform[:3, :3].T + transform[:3, 3]
    diameter = (pairs[:, :, 0] - pairs[:, :, 1]) @ transform[:3, :3].T
    radius = np.linalg.norm(diameter, axis=2).mean(axis=1) * 0.5
    return world, color[:, 0, :3], radius


def export_scene(code, scene, meta):
    """按本场景体积盒居中，每个坐标的单位为当前目标观测半径。"""
    bpy.context.window.scene = scene
    bpy.context.view_layer.update()
    objects = [obj for obj in bpy.context.view_layer.objects if not obj.hide_render]
    corners = np.array([scene_matrix(obj) @ Vector(corner)
                        for obj in objects if obj.type == "VOLUME" for corner in obj.bound_box])
    center = (corners.max(axis=0) + corners.min(axis=0)) * 0.5
    extent = np.ptp(corners, axis=0)
    if code in meta and not np.allclose(extent, meta[code]["box_size_m"], atol=0.0001, rtol=0):
        raise ValueError(f"{code} 与现有体积盒尺寸不匹配，实测 {extent}")
    # 正面视场的图集 u 反向采样 Blender X，Y 是景深，Z 为高度。
    scale = 2.10 / extent.max() * np.array([-1, 1, 1])
    groups = [extract_stars(obj) for obj in objects
              if obj.type == "MESH" and "星光" in obj.data.attributes]
    if not groups:
        raise ValueError(f"{code} 未找到独立星点")
    world, rgb, radius = (np.concatenate(items) for items in zip(*groups))
    if not 0 < len(world) <= MAX_STARS or FORMAT.itemsize != 16:
        raise ValueError(f"{code} 星数超出预算或记录格式错误")
    if not all(np.isfinite(values).all() for values in (world, rgb, radius)):
        raise ValueError(f"{code} 星点数据异常")
    packed = np.empty(len(world), dtype=FORMAT)
    packed["position"] = (world - center) * scale
    packed["color"] = np.rint(np.clip(rgb * LIGHT_SCALE, 0, 1) * 255)
    packed["magnitude"] = np.clip(np.rint(radius / RADIUS_SCALE * 255), 1, 255)
    target = OUT / (code + ".stars")
    packed.tofile(target)
    result = np.fromfile(target, FORMAT)
    if not np.array_equal(result, packed) or not np.allclose(result["position"] / scale + center, world,
                                                             atol=1e-6, rtol=0):
        raise ValueError(f"{code} 星表回读坐标不一致")
    print(f"已导出 {code}，共 {len(world)} 颗，体积中心 {center.round(6)}，尺寸 {extent.round(6)}")
    for obj in objects:
        if obj.type == "EMPTY":
            location = (np.array(scene_matrix(obj).translation) - center) * scale
            print(f"{code} 空间标记 {obj.name}，归一化坐标 {location.round(6)}")


def main():
    metadata = ROOT / "ArtSource/Derived/Hero36/Vol3D/vol3d_meta.json"
    meta = json.loads(metadata.read_text(encoding="utf-8"))
    extra = metadata.with_name("irregular_meta.json")
    if extra.is_file():
        meta.update({k+"Detail": v for k,v in json.loads(extra.read_text(encoding="utf-8")).items()})
    OUT.mkdir(parents=True, exist_ok=True)
    for code in ("X05", "X06"):
        source, = (ROOT / "核心资产/天体").glob(code + "*/*.blend")
        bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
        for prefix, suffix in (("01", ""), ("02", "Detail")):
            scene, = (s for s in bpy.data.scenes if s.name.startswith(prefix))
            export_scene(code + suffix, scene, meta)


if __name__ == "__main__":
    main()
