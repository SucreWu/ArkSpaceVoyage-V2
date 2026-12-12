"""比较具体三角、逐角 UV、渲染属性、材质定义及 GLB 内嵌图，忽略导出器重排的索引。"""

import hashlib
import io
import json
import struct


def load_glb(path):
    data = path.read_bytes()
    length, kind = struct.unpack_from("<II", data, 12)
    if data[:4] != b"glTF" or kind != 0x4E4F534A:
        raise ValueError("无效的二进制 glTF：" + str(path))
    document = json.loads(data[20:20 + length])
    return document, memoryview(data)[28 + length:]


def image_bytes(doc, data):
    images = {}
    for image in doc["images"]:
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        images[image["name"]] = data[start:start + view["byteLength"]]
    return images


def fingerprint(path):
    from PIL import Image

    doc, data = load_glb(path)
    h = hashlib.sha256
    table = {}

    def accessor(index):
        if index in table:
            return table[index]
        item = doc["accessors"][index]
        view = doc["bufferViews"][item["bufferView"]]
        unit = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}[item["componentType"]]
        size = unit * {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[item["type"]]
        start = view.get("byteOffset", 0) + item.get("byteOffset", 0)
        stride = view.get("byteStride", size)
        table[index] = [bytes(data[start + n * stride:start + n * stride + size]) for n in range(item["count"])]
        return table[index]

    def normalized(value):
        if isinstance(value, dict):
            out = {k: normalized(v) for k, v in value.items()}
            if "index" in value:
                tex = doc["textures"][value["index"]]
                sampler = doc["samplers"][tex["sampler"]] if "sampler" in tex else {}
                out["index"] = [doc["images"][tex["source"]]["name"], {k: v for k, v in sampler.items() if k != "name"}]
            return out
        return value

    result = {"meshes": {}, "materials": {m["name"]: normalized(m) for m in doc["materials"]}, "textures": {}}
    for name, payload in image_bytes(doc, data).items():
        with Image.open(io.BytesIO(payload)) as image:
            result["textures"][name] = {"size": image.size, "rgba": h(image.convert("RGBA").tobytes()).hexdigest(),
                                        "file": h(payload).hexdigest()}
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        groups = [[], [], []]
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            attrs = {name: accessor(idx) for name, idx in sorted(prim["attributes"].items())}
            material = doc["materials"][prim["material"]]["name"].encode() + b"\0"
            indices = [int.from_bytes(i, "little") for i in accessor(prim["indices"])]
            points = attrs["POSITION"]
            uv = attrs["TEXCOORD_0"]
            for i in range(0, len(indices), 3):
                tri = indices[i:i + 3]
                corners = [[points[k] for k in tri], [points[k] + uv[k] for k in tri],
                           [b"".join(v[k] for v in attrs.values()) for k in tri]]
                for group, values in enumerate(corners):
                    # 循环换起点不改变三角；颠倒顺序改变绕向，仍应识别为渲染/结构改动。
                    face = min(b"".join(values[n:] + values[:n]) for n in range(3))
                    groups[group].append(material + face if group == 2 else face)
        transform = json.dumps({k: v for k, v in node.items() if k not in ("mesh", "name")}, sort_keys=True).encode()
        values = [h(transform + b"".join(sorted(group))).hexdigest() for group in groups]
        result["meshes"][node["name"]] = dict(zip(("geometry", "uv_mapping", "render"), values))
    return result


def compare(previous, source):
    old, new = fingerprint(previous), fingerprint(source)
    for group in old:
        if old[group].keys() != new[group].keys():
            raise ValueError("同路径舰体更新前后的项目名称不匹配：" + group)
    groups = ("geometry", "uv_mapping", "render")
    return {"meshes": {key: sorted(n for n in old["meshes"] if old["meshes"][n][key] != new["meshes"][n][key]) for key in groups},
            "materials": sorted(k for k in old["materials"] if old["materials"][k] != new["materials"][k]),
            "textures": sorted(k for k in old["textures"] if any(old["textures"][k][field] != new["textures"][k][field]
                                                                  for field in ("rgba", "size"))),
            "source_images": new["textures"]}
