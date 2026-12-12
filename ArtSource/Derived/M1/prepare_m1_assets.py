"""零损清洗全部太阳系 S02–S16 与 G04/X09 移动 GLB 为纯 ASCII 标识，另存至 ArtSource/Derived/M1/。

绝对不修改 核心资产/天体/ 下任何源 .blend 或 .glb 文件；二进制网格、顶点色与 2K/4K 贴图字节流 100% 保持原样。
"""

import json
import struct
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[3]
BODIES_ROOT = PROJECT / "核心资产" / "天体"
OUT_SOLAR = PROJECT / "ArtSource" / "Derived" / "M1" / "Solar"
OUT_G04 = PROJECT / "ArtSource" / "Derived" / "M1" / "G04"
OUT_X09 = PROJECT / "ArtSource" / "Derived" / "M1" / "X09"
for d in (OUT_SOLAR, OUT_G04, OUT_X09):
    d.mkdir(parents=True, exist_ok=True)


SOLAR_MAP = [
    ("S02-水星/S02-水星-移动档.glb", "S02_Mercury"),
    ("S03-金星/S03-金星-移动.glb", "S03_Venus"),
    ("S05-月球/S05-月球-移动档.glb", "S05_Moon"),
    ("S06-火星/S06-火星-移动档.glb", "S06_Mars"),
    ("S07-木星/S07-木星-移动.glb", "S07_Jupiter"),
    ("S08-木卫一/S08-木卫一-移动档.glb", "S08_Io"),
    ("S09-木卫二/S09-木卫二-移动档.glb", "S09_Europa"),
    ("S11-天王星/S11-天王星-移动.glb", "S11_Uranus"),
    ("S12-海王星/S12-海王星-移动.glb", "S12_Neptune"),
    ("S13-海卫一/S13-海卫一-移动档.glb", "S13_Triton"),
    ("S14-土卫二/S14-土卫二-移动档.glb", "S14_Enceladus"),
    ("S15-土卫六/S15-土卫六-移动档.glb", "S15_Titan"),
    ("S16-冥王星/S16-冥王星-移动档.glb", "S16_Pluto"),
]


def sanitize_glb(src_path: Path, dst_path: Path, prefix: str, single_mesh_exact=True):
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

    mesh_nodes = [n for n in doc.get("nodes", []) if "mesh" in n]
    for idx, node in enumerate(doc.get("nodes", [])):
        if "mesh" in node:
            node["name"] = prefix if (single_mesh_exact and len(mesh_nodes) == 1) else f"{prefix}_Node{idx:02d}"
        else:
            node["name"] = f"{prefix}_Empty{idx:02d}"

    for idx, mesh in enumerate(doc.get("meshes", [])):
        mesh["name"] = prefix if (single_mesh_exact and len(doc.get("meshes", [])) == 1) else f"{prefix}_Mesh{idx:02d}"

    for idx, mat in enumerate(doc.get("materials", [])):
        mat["name"] = f"M_{prefix}_{idx:02d}"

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
    print(f"  [ASCII OK] {dst_path.name:24s} ({len(out)//1024:5d} KB) nodes={len(mesh_nodes)} mats={len(doc.get('materials',[]))} imgs={len(doc.get('images',[]))}")


def main():
    print("=== 1. Sanitizing S02-S16 Solar System GLBs ===")
    for rel, prefix in SOLAR_MAP:
        sanitize_glb(BODIES_ROOT / rel, OUT_SOLAR / f"{prefix}.glb", prefix, single_mesh_exact=True)

    print("=== 2. Sanitizing G04 Orion Nebula & X09 SMACS 0723 Deep Field GLBs ===")
    sanitize_glb(
        BODIES_ROOT / "G04-猎户座大星云" / "G04-猎户座大星云-移动代理.glb",
        OUT_G04 / "G04_OrionNebula.glb",
        "G04_Nebula",
        single_mesh_exact=False,
    )
    sanitize_glb(
        BODIES_ROOT / "X09-SMACS0723引力透镜星系团" / "X09-观测视场-移动代理.glb",
        OUT_X09 / "X09_Field.glb",
        "X09_Field",
        single_mesh_exact=False,
    )


if __name__ == "__main__":
    main()
