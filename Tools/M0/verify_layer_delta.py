"""用已保存的 UE 资产和最终 APK 数据块核验同路径主舰更新，识别沿用的旧缓存。"""

import argparse
import hashlib
import io
import json
from pathlib import Path

from PIL import Image

from layer_fingerprints import compare, image_bytes, load_glb


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pixels(image):
    return hashlib.sha256(image.convert("RGBA").tobytes()).hexdigest()


def verify(args):
    source = args.stage / "ArtSource/Derived/M0/E04/LayerSurveyHull.glb"
    delta = compare(args.baseline_glb, source) if args.baseline_glb else read(args.stage / "source-delta.json")
    previous, current = (read(path / "surface.json")["meshes"] for path in (args.before, args.after))
    meshes = {}
    for key in ("geometry", "uv_mapping"):
        meshes[key] = sorted(name for name in current if current[name][key] != previous[name][key])
        if meshes[key] != delta["meshes"][key]:
            raise ValueError(f"UE 实物与 GLB 的 {key} 变更清单不一致：{meshes[key]} / {delta['meshes'][key]}")
    doc, data = load_glb(source)
    textures = {}
    changed = []
    for name, blob in image_bytes(doc, data).items():
        with Image.open(io.BytesIO(blob)) as src, Image.open(args.after / (name + ".png")) as actual, Image.open(args.before / (name + ".png")) as original:
            actual_hash = pixels(actual)
            if src.size != actual.size or pixels(src) != actual_hash:
                raise ValueError("UE 源纹理与新 GLB 内嵌图存在逐像素差异：" + name)
            if pixels(original) != actual_hash:
                changed.append(name)
            textures[name] = {"size": list(src.size), "rgba_sha256": actual_hash}
    if sorted(changed) != delta["textures"]:
        raise ValueError("UE 内实际变化的纹理与导出源不一致：" + str(changed))
    result = {"ue_changed": meshes, "ue_pixels_match_glb": textures, "changed_images": sorted(changed)}
    if args.old_apk_report and args.apk_report:
        old, new = read(args.old_apk_report), read(args.apk_report)
        if old.keys() != new.keys():
            raise ValueError("新旧 APK 的舰体资产集合不同")
        needed = {f"StaticMeshes/{name}.uasset" for name in delta["meshes"]["render"]}
        needed.update(f"Materials/{name}.uasset" for name in delta["materials"])
        # 流送贴图的高分辨率像素保存在 ubulk，必须查明该负载已随源图变更。
        for name in changed:
            payload = f"Textures/{name}.ubulk"
            if payload not in new:
                raise ValueError("成品纹理缺少流送负载：" + payload)
            needed.add(payload)
        altered = {name for name in new if [v["hash"] for v in new[name]] != [v["hash"] for v in old[name]]}
        if needed - altered:
            raise ValueError("安卓资源仍沿用旧内容：" + str(sorted(needed - altered)))
        result["changed_cooked_chunks"] = sorted(altered)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("已核实实际三角、逐角 UV0 与四张纹理逐像素一致性。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--before", required=True, type=Path)
    parser.add_argument("--after", required=True, type=Path)
    parser.add_argument("--baseline-glb", type=Path, help="多次分阶段导入时用于成品核验的原始舰体")
    parser.add_argument("--old-apk-report", type=Path)
    parser.add_argument("--apk-report", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    verify(parser.parse_args())
