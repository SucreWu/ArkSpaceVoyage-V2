"""生成 M2/M3 银河系 12 奇观（G01–G12）纯 ASCII 高清派生资产（绝对不修改 核心资产/天体/ 下母源）：
1. 零损 ASCII 清洗 6 组真三维轻量化天体 GLB：G01 比邻星、G02 天狼双星、G03 昴星团 M45、G07 武仙座 M13、G11 金牛座 HL、G12 人马座 A*；
2. 从 docs/art/ 官方 NASA/ESA/JWST/Hubble 超清观测原图生成 5 张带平滑径向黑空渐隐的 2K/1K 弧面星云贴图（G05 蟹状、G06 环状、G08 创生之柱、G09 马头、G10 人像；G04 复用已验证 119 FPS 的 2K 哈勃猎户座），彻底杜绝 25 层透明片移动端过绘掉帧。
"""

import json
import math
import struct
from pathlib import Path
from PIL import Image

PROJECT = Path(__file__).resolve().parents[3]
BODIES_ROOT = PROJECT / "核心资产" / "天体"
OUT_DIR = PROJECT / "ArtSource" / "Derived" / "M2" / "Galactic"
OUT_DIR.mkdir(parents=True, exist_ok=True)

GALACTIC_GLBS = [
    ("G01-比邻星系统/G01-比邻星系统-移动代理.glb",       "G01_Proxima"),
    ("G02-天狼双星/G02-天狼双星-移动代理.glb",           "G02_Sirius"),
    ("G03-昴星团M45/G03-昴星团M45-移动代理.glb",         "G03_Pleiades"),
    ("G07-武仙座球状星团M13/G07-武仙座球状星团M13-移动代理.glb", "G07_M13"),
    ("G11-金牛座HL/G11-金牛座HL-移动代理.glb",           "G11_HLTau"),
    ("G12-人马座A星/G12-人马座A星-移动代理.glb",         "G12_SgrA"),
]

NEBULA_PLATES = [
    ("docs/art/第五批/G05/ESA-Webb-原图.jpg",            "T_G05_CrabNebula_2K.png",    2048),
    ("docs/art/第五批/G06/ESA-Webb-NIRCam-原图.jpg",     "T_G06_RingNebula_2K.png",    2048),
    ("docs/art/第五批/G08/Webb近红外-观测原图.jpg",       "T_G08_Pillars_2K.png",       2048),
    ("docs/art/第五批/G09/Hubble广角-观测原图.jpg",       "T_G09_Horsehead_2K.png",     2048),
    ("docs/art/第五批/G10/ESA-Hubble-原图.jpg",          "T_G10_Homunculus_1K.png",    1024),
]


def sanitize_glb(src_path: Path, dst_path: Path, prefix: str):
    if not src_path.is_file():
        raise FileNotFoundError(f"缺少源 GLB：{src_path}")
    raw = src_path.read_bytes()
    magic, version, total_len = struct.unpack("<III", raw[:12])
    if magic != 0x46546C67:
        raise ValueError(f"非法 GLB 头：{src_path}")
    json_len, json_type = struct.unpack("<II", raw[12:20])
    if json_type != 0x4E4F534A:
        raise ValueError(f"缺少 JSON 块：{src_path}")
    doc = json.loads(raw[20 : 20 + json_len].decode("utf-8"))
    rest = raw[20 + json_len :]

    node_meta = []
    mesh_nodes = [n for n in doc.get("nodes", []) if "mesh" in n]
    for idx, node in enumerate(doc.get("nodes", [])):
        orig_name = node.get("name", f"node_{idx}")
        if "mesh" in node:
            new_name = prefix if len(mesh_nodes) == 1 else f"{prefix}_Node{idx:02d}"
            node["name"] = new_name
            node_meta.append({
                "new_name": new_name,
                "orig_name": orig_name,
                "translation": node.get("translation", [0, 0, 0]),
                "scale": node.get("scale", [1, 1, 1]),
            })
        else:
            node["name"] = f"{prefix}_Empty{idx:02d}"

    for idx, mesh in enumerate(doc.get("meshes", [])):
        mesh["name"] = prefix if len(doc.get("meshes", [])) == 1 else f"{prefix}_Mesh{idx:02d}"

    for idx, mat in enumerate(doc.get("materials", [])):
        mat["name"] = f"M_{prefix}_{idx:02d}"
        # 确保 G07 等恒星点云材质在移动端有足够自发光亮度
        if prefix == "G07_M13" and "emissiveFactor" in mat:
            ef = mat["emissiveFactor"]
            mat["emissiveFactor"] = [min(1.0, c * 2.2) for c in ef]

    for idx, img in enumerate(doc.get("images", [])):
        img["name"] = f"T_{prefix}_{idx:02d}"

    for idx, tex in enumerate(doc.get("textures", [])):
        if "name" in tex:
            tex["name"] = f"Tex_{prefix}_{idx:02d}"

    for idx, scene in enumerate(doc.get("scenes", [])):
        scene["name"] = f"Scene_{prefix}_{idx:02d}"

    if "asset" in doc and "extras" in doc["asset"]:
        doc["asset"].pop("extras", None)

    json_bytes = json.dumps(doc, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    pad = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b" " * pad
    new_total = 12 + 8 + len(json_bytes) + len(rest)
    out = struct.pack("<III", magic, version, new_total) + struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes + rest
    dst_path.write_bytes(out)
    print(f"  [GLB OK] {dst_path.name:20s} ({len(out)//1024:5d} KB) nodes={len(mesh_nodes)} mats={len(doc.get('materials',[]))} imgs={len(doc.get('images',[]))}")
    return node_meta


def make_vignetted_square_plate(src_path: Path, dst_path: Path, size: int):
    if not src_path.is_file():
        raise FileNotFoundError(f"缺少星云原图：{src_path}")
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(src_path).convert("RGB")
    w, h = im.size
    # 等比居中放置到纯黑正方形画布，保留完整星云构图不裁剪
    scale = size / max(w, h)
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    im_resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (size, size), (0, 0, 0))
    ox = (size - nw) // 2
    oy = (size - nh) // 2
    canvas.paste(im_resized, (ox, oy))

    # 在四周边缘施加丝滑径向 Alpha 渐隐（r ∈ [0.68, 0.96] -> 255..0），导出 RGBA：
    # 核心暗尘柱（创生之柱/马头）保持 100% 不透明以保高对比度，黑边留白与外缘 Alpha=0 彻底融入 3D 银河星海
    mask = Image.new("L", (size, size), 0)
    m_px = mask.load()
    half = (size - 1) * 0.5
    inv_rx = 1.0 / max(1.0, (nw * 0.5))
    inv_ry = 1.0 / max(1.0, (nh * 0.5))
    for y in range(oy, oy + nh):
        dy = (y - half) * inv_ry
        dy2 = dy * dy
        for x in range(ox, ox + nw):
            dx = (x - half) * inv_rx
            r = math.sqrt(dx * dx + dy2)
            if r <= 0.68:
                m_px[x, y] = 255
            elif r >= 0.96:
                m_px[x, y] = 0
            else:
                t = (r - 0.68) / (0.96 - 0.68)
                a = 1.0 - (t * t * (3.0 - 2.0 * t))
                m_px[x, y] = int(round(a * 255.0))
    out_im = canvas.convert("RGBA")
    out_im.putalpha(mask)
    out_im.save(dst_path, format="PNG", compress_level=6)
    print(f"  [PNG RGBA OK] {dst_path.name:28s} ({size}x{size}, {dst_path.stat().st_size//1024:5d} KB)")


def main():
    meta = {}
    print("=== 1. Sanitizing 3D Galactic GLBs (G01, G02, G03, G07, G11, G12) ===")
    for rel, prefix in GALACTIC_GLBS:
        meta[prefix] = sanitize_glb(BODIES_ROOT / rel, OUT_DIR / f"{prefix}.glb", prefix)
    (OUT_DIR / "galactic_glb_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== 2. Generating Seamless Radial-Faded 2K/1K JWST & Hubble Nebula Plates ===")
    for rel, out_name, sz in NEBULA_PLATES:
        make_vignetted_square_plate(PROJECT / rel, OUT_DIR / out_name, sz)


if __name__ == "__main__":
    main()
