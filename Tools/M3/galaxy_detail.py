"""把母版中的观测细节按原来的空间位置写入河外星系体素场。"""
import numpy as np


def _read_array(items, field, width, dtype=np.float32):
    result = np.empty((len(items), width), dtype=dtype)
    items.foreach_get(field, result.ravel())
    return result


def _grid_points(obj, lower, extent, shape, disk):
    """与主烘焙器共用坐标方向，返回图集列、行、切片三个浮点索引。"""
    transform = np.array(obj.matrix_world, dtype=np.float32)
    xyz = _read_array(obj.data.vertices, "co", 3) @ transform[:3, :3].T + transform[:3, 3]
    xyz = (xyz - lower) / extent
    uvw = xyz if disk else xyz[:, [0, 2, 1]]
    uvw[:, :2] = 1.0 - uvw[:, :2]
    return uvw * (np.array(shape[::-1], dtype=np.float32) - 1.0)


def _project(mesh, coords, shape):
    """逐三角形求投影内的重心坐标。只采样实际表面，保留曲率和开口。"""
    mesh.calc_loop_triangles()
    tri = mesh.loop_triangles
    xyz = coords[_read_array(tri, "vertices", 3, np.int32)]
    uv = _read_array(mesh.uv_layers.active.data, "uv", 2)[_read_array(tri, "loops", 3, np.int32)]
    lo = np.maximum(np.ceil(xyz[:, :, :2].min(axis=1)).astype(np.int32), 0)
    hi = np.minimum(np.floor(xyz[:, :, :2].max(axis=1)).astype(np.int32), np.array(shape[:0:-1]) - 1)
    span = np.maximum(hi - lo + 1, 0)
    counts = span[:, 0] * span[:, 1]
    ids = np.repeat(np.arange(len(tri)), counts)
    idx = np.arange(len(ids)) - (np.cumsum(counts) - counts)[ids]
    x = lo[ids, 0] + idx % span[ids, 0]
    y = lo[ids, 1] + idx // span[ids, 0]
    a, b, c = xyz[ids].transpose(1, 2, 0)
    p, q = b - a, c - a
    area = p[0] * q[1] - p[1] * q[0]
    valid = np.abs(area) > 1e-7
    area[~valid] = 1
    u = ((x - a[0]) * q[1] - (y - a[1]) * q[0]) / area
    v = ((y - a[1]) * p[0] - (x - a[0]) * p[1]) / area
    z = a[2] + p[2] * u + q[2] * v
    valid &= (u >= 0) & (v >= 0) & (u + v <= 1) & (z >= 0) & (z < shape[0] - 1)
    weights = np.stack((1 - u, u, v), axis=1)[valid].astype(np.float32)
    st = np.sum(uv[ids[valid]] * weights[:, :, None], axis=1)
    return x[valid], y[valid], z[valid], st


def _read_texture(image):
    """提取 Blender 的打包纹理，保留线性透过率，发光颜色转换为线性空间。"""
    w, h = image.size
    pixels = np.empty((h, w, 4), dtype=np.float32)
    image.pixels.foreach_get(pixels.ravel())
    rgb = pixels[:, :, :3]
    if image.colorspace_settings.name == "sRGB":
        return np.where(rgb < 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return rgb


def _sample(tex, uv):
    """按原网格 UV 取样。中心附近四点抗锯齿，避免小亮结变成孤立的饱和像素。"""
    scale = np.array(tex.shape[1::-1]) - 1
    result = np.zeros((len(uv), 3), np.float32)
    for offset in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        px = np.rint(np.clip(uv * scale + offset, 0, scale)).astype(np.int32)
        result += tex[px[:, 1], px[:, 0]]
    return result * 0.25


def _deposit(field, x, y, z, value):
    """按表面深度分配至相邻体素，保持正面线积分，不制造沿深度方向的硬切片。"""
    plane = z.astype(np.int32)
    frac = z - plane
    if field.ndim == 4:
        frac = frac[:, None]
    np.add.at(field, (plane, y, x), value * (1 - frac))
    np.add.at(field, (plane + 1, y, x), value * frac)


def _ridges(obj, coords, light, bound):
    """将雪茄星系的空间细丝与星暴亮结按顶点色写入发光体素，避免同一小团块重复叠亮。"""
    mesh = obj.data
    attr = mesh.color_attributes["观测亮度"]
    rgb = _read_array(attr.data, "color", 4)[:, :3]
    if attr.domain == "CORNER":
        coords = coords[_read_array(mesh.loops, "vertex_index", 1, np.int32).ravel()]
    x, y = np.rint(coords[:, :2]).astype(np.int32).T
    z = coords[:, 2]
    ok = (x >= 0) & (x < light.shape[2]) & (y >= 0) & (y < light.shape[1]) & (z >= 0) & (z < len(light) - 1)
    target = np.zeros_like(light)
    layer = np.floor(z[ok]).astype(np.int32)
    frac = (z[ok] - layer)[:, None]
    gain = 3.2 if "细丝" in obj.name else 1.6
    value = np.minimum(rgb[ok] * gain, 0.70 * bound)
    np.maximum.at(target, (layer, y[ok], x[ok]), value * (1 - frac))
    np.maximum.at(target, (layer + 1, y[ok], x[ok]), value * frac)
    light += target


def _filter_disk(field):
    """侧看薄盘时，每步跨过约四个盘面采样点。仅预滤新增细节，避免横向步进条纹。"""
    result = field * 0.25
    for offset, weight in ((1, 0.1875), (2, 0.125), (3, 0.0625)):
        result[:, offset:] += field[:, :-offset] * weight
        result[:, :-offset] += field[:, offset:] * weight
    return result


def add_galaxy_layers(code, scene, lower, extent, light, dust, light_cap, dust_cap):
    """按母版材质处理细节。保留已有体积动态范围，避免少数亮源压暗整座星系。"""
    disk = code != "X04"
    dz = extent[2 if disk else 1] / (len(dust) - 1)
    extra_light = np.zeros_like(light)
    extra_dust = np.zeros_like(dust)
    textures = {}
    processed = 0
    for obj in scene.objects:
        if obj.type != "MESH" or obj.hide_render or not obj.data.polygons:
            continue
        coords = _grid_points(obj, lower, extent, dust.shape, disk)
        if not obj.data.uv_layers.active:
            if code == "X04" and obj.data.color_attributes.get("观测亮度"):
                _ridges(obj, coords, extra_light, light_cap)
                processed += 1
            continue
        x, y, z, uv = _project(obj.data, coords, dust.shape)
        images = [n.image for n in obj.active_material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
        for image in images:
            if image.name not in textures:
                textures[image.name] = _read_texture(image)
            rgb = _sample(textures[image.name], uv)
            if code == "X03" and "尘道" in obj.name:
                # 近远壁相对视线的法向分量为 0.0926。沿法线的光学厚度按投影校正。
                trans = np.clip(rgb.mean(axis=1), 0.05, 1)
                # 倾斜盘面在 64 层图集中只有约两层厚。限制高纬尘云，保留核前暗道。
                height = lower[2] + z * dz
                band = np.exp(-((height + 0.17) / 0.195) ** 2)
                depth = -np.log(trans) * 0.0926 * (0.14 + 1.30 * band)
                _deposit(extra_dust, x, y, z, depth / dz)
            elif code == "X04" and "暗尘" in obj.name:
                depth = -np.log(1 - np.minimum(rgb[:, 0], 0.85))
                _deposit(extra_dust, x, y, z, depth * 3.6 / dz)
            elif code == "X01" and "Dust" in image.name:
                depth = -np.log(np.clip(rgb[:, 0] / 0.991, 0.05, 1))
                _deposit(extra_dust, x, y, z, depth * 0.50 / dz)
            else:
                if code == "X03":
                    gain = 0.09 if "旋臂" in obj.name else 0.05
                elif code == "X04":
                    gain = obj.color[3] * (0.78 if "外流" in obj.name else 0.31)
                else:
                    gain = 0.52
                _deposit(extra_light, x, y, z, rgb * (gain / dz))
            processed += 1
    expected = {"X01": 2, "X03": 4, "X04": 19}
    if processed != expected[code]:
        raise RuntimeError(f"{code} 细节层数量异常，预期 {expected[code]}，实际 {processed}")
    if disk:
        extra_dust = _filter_disk(extra_dust)
        extra_light = _filter_disk(extra_light)
    if code == "X03":
        # 侧视尘壁在横向相邻体素间的透射率差异很大，抑制近远壁交叠产生的摩尔纹。
        for _ in range(2):
            extra_dust[:, :, 1:-1] = (extra_dust[:, :, :-2] + 2 * extra_dust[:, :, 1:-1]
                                        + extra_dust[:, :, 2:]) * 0.25
    dust += extra_dust
    light += extra_light
    np.minimum(dust, dust_cap, out=dust)
    np.minimum(light, light_cap, out=light)
    print(f"{code} 已融合 {processed} 层母版细节，消光体素 {np.count_nonzero(dust)}")
