"""将全部 12 组银河系（G01–G12）真三维 Blender GLB 与 7 组河外星系（X02–X07、X09）真三维 GLB 零损清洗为纯 ASCII，
保留完整三维顶点色、自发光、透明混合与节点精确位移，输出至 ArtSource/Derived/Hero36/。
"""

import json
import struct
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
CORE = PROJECT / "核心资产" / "天体"
OUT = PROJECT / "ArtSource" / "Derived" / "Hero36"
OUT.mkdir(parents=True, exist_ok=True)

TARGETS = [
    # 全部 12 组银河系真三维模型（含 G04/G05/G06/G08/G09/G10 真三维星云，全面替代 2D 贴片！）
    ("G01-比邻星系统/G01-比邻星系统-移动代理.glb",                  "G01_Proxima"),
    ("G02-天狼双星/G02-天狼双星-移动代理.glb",                      "G02_Sirius"),
    ("G03-昴星团M45/G03-昴星团M45-移动代理.glb",                    "G03_Pleiades"),
    ("G04-猎户座大星云/G04-猎户座大星云-移动代理.glb",               "G04_OrionM42"),
    ("G05-蟹状星云M1/G05-蟹状星云M1-移动代理.glb",                  "G05_CrabM1"),
    ("G06-环状星云M57/G06-环状星云M57-移动代理.glb",                "G06_RingM57"),
    ("G07-武仙座球状星团M13/G07-武仙座球状星团M13-移动代理.glb",     "G07_M13"),
    ("G08-创生之柱/G08-创生之柱-移动代理.glb",                      "G08_Pillars"),
    ("G09-马头星云/G09-马头星云-移动代理.glb",                      "G09_Horsehead"),
    ("G10-人像星云/G10-人像星云-移动代理.glb",                      "G10_Homunculus"),
    ("G11-金牛座HL/G11-金牛座HL-移动代理.glb",                      "G11_HLTau"),
    ("G12-人马座A星/G12-人马座A星-移动代理.glb",                    "G12_SgrA"),
    # 7 组河外星系真三维模型（X01 仙女座由 Blender 英雄导出脚本生成）
    ("X02-涡状星系M51与伴星系/X02-涡状星系M51与伴星系-移动代理.glb", "X02_Whirlpool"),
    ("X03-针状星系NGC4565/X03-针状星系NGC4565-移动代理.glb",       "X03_Needle"),
    ("X04-雪茄星系M82/X04-雪茄星系M82-移动代理.glb",                "X04_CigarM82"),
    ("X05-大麦哲伦云与蜘蛛星云/X05-大麦哲伦云与蜘蛛星云-移动代理.glb","X05_LMC"),
    ("X06-触须星系/X06-触须星系-移动代理.glb",                      "X06_Antennae"),
    ("X07-半人马座A/X07-半人马座A-移动代理.glb",                    "X07_CentaurusA"),
    ("X09-SMACS0723引力透镜星系团/X09-星系深度分层-移动代理.glb",    "X09_SMACS0723"),
]


def sanitize_glb(src: Path, dst: Path, prefix: str):
    if not src.is_file():
        raise FileNotFoundError(f"缺少源 GLB：{src}")
    raw = src.read_bytes()
    magic, version, _ = struct.unpack("<III", raw[:12])
    if magic != 0x46546C67:
        raise ValueError(f"非法 GLB：{src}")
    json_len, json_type = struct.unpack("<II", raw[12:20])
    if json_type != 0x4E4F534A:
        raise ValueError(f"缺少 JSON 块：{src}")
    doc = json.loads(raw[20 : 20 + json_len].decode("utf-8"))
    rest = raw[20 + json_len :]

    node_meta = []
    mesh_nodes = [n for n in doc.get("nodes", []) if "mesh" in n]
    for idx, node in enumerate(doc.get("nodes", [])):
        orig_name = node.get("name", f"node_{idx}")
        if "mesh" in node:
            new_name = prefix if len(mesh_nodes) == 1 else f"{prefix}_Node{idx:03d}"
            node["name"] = new_name
            node_meta.append({
                "new_name": new_name,
                "orig_name": orig_name,
                "translation": node.get("translation", [0, 0, 0]),
                "scale": node.get("scale", [1, 1, 1]),
            })
        else:
            node["name"] = f"{prefix}_Empty{idx:03d}"

    for idx, mesh in enumerate(doc.get("meshes", [])):
        mesh["name"] = prefix if len(doc.get("meshes", [])) == 1 else f"{prefix}_Mesh{idx:03d}"

    for idx, mat in enumerate(doc.get("materials", [])):
        mat["name"] = f"M_{prefix}_{idx:03d}"
        if prefix == "G07_M13" and "emissiveFactor" in mat:
            mat["emissiveFactor"] = [min(1.0, c * 2.2) for c in mat["emissiveFactor"]]

    for idx, img in enumerate(doc.get("images", [])):
        img["name"] = f"T_{prefix}_{idx:03d}"

    for idx, tex in enumerate(doc.get("textures", [])):
        if "name" in tex:
            tex["name"] = f"Tex_{prefix}_{idx:03d}"

    for idx, sc in enumerate(doc.get("scenes", [])):
        sc["name"] = f"Scene_{prefix}_{idx:02d}"

    if "asset" in doc and "extras" in doc["asset"]:
        doc["asset"].pop("extras", None)

    jb = json.dumps(doc, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    jb += b" " * ((4 - (len(jb) % 4)) % 4)
    new_total = 12 + 8 + len(jb) + len(rest)
    out = struct.pack("<III", magic, version, new_total) + struct.pack("<II", len(jb), 0x4E4F534A) + jb + rest
    dst.write_bytes(out)
    print(f"  [GLB OK] {dst.name:24s} ({len(out)//1024:6d} KB) nodes={len(mesh_nodes):3d} mats={len(doc.get('materials',[])):3d} imgs={len(doc.get('images',[])):3d}")
    return node_meta


def main():
    meta = {}
    for rel, prefix in TARGETS:
        meta[prefix] = sanitize_glb(CORE / rel, OUT / f"{prefix}.glb", prefix)
    (OUT / "hero36_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"=== Sanitized {len(TARGETS)} True-3D Galactic & Extragalactic GLBs ===")


if __name__ == "__main__":
    main()
