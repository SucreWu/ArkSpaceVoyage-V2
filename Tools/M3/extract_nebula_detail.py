"""Blender 后台读取猎户座三层谱线、蟹状的测线及连续体，导出中间数据与母版星表。"""
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = ROOT / "Saved/OrionCrab"
CACHE.mkdir(parents=True, exist_ok=True)
STARS = ROOT / "Content/Voyage/StellarCatalog"
STARS.mkdir(parents=True, exist_ok=True)


def open_model(key):
    path = next((ROOT / "核心资产/天体").glob(key + "*/*.blend"))
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    return bpy.context.scene.objects


def read_pixels(image):
    width, height = image.size
    data = np.empty((height, width, 4), np.float32)
    image.pixels.foreach_get(data.ravel())
    return data


def save_stars(key, coords, rgb, magnitude):
    data = np.empty(len(coords), dtype=[("pos", "<3f4"), ("tint", "3u1"), ("light", "u1")])
    if not np.isfinite(coords).all() or np.unique(coords, axis=0).shape[0] != len(coords):
        raise ValueError("存在重复或无效星点")
    data["pos"] = coords
    data["tint"] = np.clip(rgb * 255, 1, 255)
    data["light"] = np.clip(magnitude * 255, 1, 255)
    data.tofile(STARS / f"{key}.stars")
    print(key, "母版星点数", len(coords), "光色范围", np.percentile(rgb, [1, 50, 99]))


def orion():
    objects = open_model("G04")
    corners = np.asarray([o.matrix_world @ Vector(c) for o in objects if o.type == "VOLUME" for c in o.bound_box])
    center = (corners.max(0) + corners.min(0)) * 0.5
    size = np.ptp(corners, axis=0)
    print("猎户座范围", center, size)
    layers = {"center": center, "size": size}
    for i, surface in enumerate(o for o in objects if "可编辑表面" in o.name):
        nodes = surface.data.materials[0].node_tree.nodes
        im = next(n.image for n in nodes if n.type == "TEX_IMAGE")
        layers[f"rgb{i}"] = read_pixels(im)[::-1, :, :3]
        vertices = np.asarray([v.co for v in surface.data.vertices], np.float32).reshape(135, 135, 3)
        layers[f"depth{i}"] = vertices[..., 1]
        print(surface.name, "深度范围", vertices[..., 1].min(), vertices[..., 1].max())
    np.savez(CACHE / "orion.npz", **layers)

    mesh = next(o.data for o in objects if "观测星场" in o.name)
    points = np.asarray([a.vector for a in mesh.attributes["点源中心"].data][::6])
    colors = np.asarray([a.color[:3] for a in mesh.attributes["测光色"].data][::6])
    radii = np.asarray([a.value for a in mesh.attributes["点源核半径"].data][::6])
    if len(points) != 1770:
        raise ValueError("猎户座星点数量与母版不符")
    print("猎户座测光色和半径分位数",np.percentile(colors,[5,50,95]),np.percentile(radii,[5,50,95]))
    pos = (points - center) * [-1, 1, 1] * (1.98 / size.max())
    brightness = np.clip(radii / np.percentile(radii, 99.8), 0.15, 1)
    tint = colors / np.maximum(1e-5, colors.max(axis=1, keepdims=True))
    save_stars("G04", pos, tint * (0.09 + 0.45 * brightness[:,None]**2), brightness**1.5)


def crab():
    objects = open_model("G05")
    for name, token in (("line", "测线"), ("sync", "同步辐射")):
        img = next(i for i in bpy.data.images if token in i.name)
        # 原母版沿 Z 轴由内向外排布。转为 UE 顺序后首片靠近前方，图集坐标由左至右为正 X。
        atlas = read_pixels(img).reshape(13, 226, 13, 258, 4).transpose(0, 2, 1, 3, 4)
        field = atlas.reshape(169, 226, 258, 4)[:160, 1:-1, 1:-1, :]
        np.save(CACHE / f"{name}.npy", np.rint(field[::-1, ::-1, ::-1] * 255).astype(np.uint8))
    heart = next(scene for scene in bpy.data.scenes if scene.name.startswith("03"))
    splines = {}
    for obj in heart.objects:
        if obj.type == "CURVE":
            for i, spl in enumerate(obj.data.splines):
                pos = np.asarray([(obj.matrix_basis @ p.co)[:3] for p in spl.points], dtype=np.float32)
                splines[("jet" if "喷流" in obj.name else "disk")+str(i)] = pos
    np.savez(CACHE / "pulsar.npz", **splines)

    mesh = next(o.data for o in objects if "多方向背景恒星" in o.name)
    vertices = np.asarray([v.co for v in mesh.vertices]).reshape(-1, 9, 3)
    centers = (vertices.min(1) + vertices.max(1)) * 0.5
    colors = []
    for material in mesh.materials:
        light = next(n for n in material.node_tree.nodes if n.type == "EMISSION")
        colors.append(np.asarray(light.inputs["Color"].default_value[:3]) * light.inputs["Strength"].default_value)
    tint = np.asarray(colors)[[face.material_index for face in mesh.polygons][::3]]
    if len(centers) != 325:
        raise ValueError("蟹状星云背景星点数量与母版不符")
    coords = centers[:, [0, 2, 1]] * [-1, -1, 1] * (1.98 / 13.08)
    radii = np.ptp(vertices, axis=1).max(1)
    save_stars("G05", coords, tint * 0.46, np.clip(radii / np.percentile(radii, 99.5), 0.15, 1))


if __name__ == "__main__":
    orion()
    crab()

