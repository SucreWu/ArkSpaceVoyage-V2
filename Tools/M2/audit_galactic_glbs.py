"""Inspect G01-G12 GLB materials, node spans, and image dimensions."""
import io
import json
import struct
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parents[2] / "核心资产/天体"
for folder in sorted(root.iterdir()):
    if not folder.is_dir() or not folder.name.startswith("G"):
        continue
    glbs = sorted(folder.glob("*.glb"))
    if not glbs:
        continue
    g = glbs[0]
    with open(g, "rb") as f:
        f.seek(12)
        l, t = struct.unpack("<II", f.read(8))
        doc = json.loads(f.read(l))
        bl, bt = struct.unpack("<II", f.read(8))
        bd = f.read(bl)
    mats = []
    for m in doc.get("materials", []):
        pbr = m.get("pbrMetallicRoughness", {})
        mats.append((
            m.get("name", "?"),
            m.get("alphaMode", "OPAQUE"),
            "KHR_materials_unlit" in m.get("extensions", {}),
            "baseColorTexture" in pbr,
            "emissiveTexture" in m,
            pbr.get("baseColorFactor"),
        ))
    im_info = []
    for im in doc.get("images", [])[:3]:
        bv = doc["bufferViews"][im["bufferView"]]
        raw = bd[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
        try:
            img = Image.open(io.BytesIO(raw))
            im_info.append((im.get("name", "?"), img.size, img.mode))
        except Exception as e:
            im_info.append((im.get("name", "?"), str(e)))
    nodes = [n.get("name", "?") for n in doc.get("nodes", []) if "mesh" in n]
    print(f"=== {folder.name} | {len(nodes)} 个网格节点 | {len(doc.get('images',[]))} 张图像 | {len(mats)} 个材质 ===")
    print("  nodes[:6]:", nodes[:6])
    print("  imgs[:3]: ", im_info)
    for m in mats[:4]:
        print("  mat:      ", m)
