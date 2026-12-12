"""在现有体积盒中按各自的空间坐标采样广域与局部场，不额外增加绘制组件。"""
import json
import sys
from pathlib import Path

import unreal as ue

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "M1")]
from build_stellar_light import build as build_light
from m1_common import (DERIVED_HERO36, REGISTRY, _connect, _connect_prop, _get_or_create_mat,
                       import_volume_atlas_png)

SOURCE = DERIVED_HERO36 / "Vol3D"
FOLDER = "/Game/Voyage/Extragalactic/Materials"
ATLAS = "/Game/Voyage/Extragalactic/Vol3D"
MASTER = "M_IrregularVolume"

# 两份母版均使用纯自发光体积，脊线和暗带在各自的发光分布中。
# 将光线换算到以观测半径为单位的空间。每个视场仅积分其有效体积盒。
RAY = """
float3 eye = Cam * 0.01 * WideSize;
float3 dir = normalize((Hit - Cam) * WideSize);
eye *= 2.1 / max(WideSize.x,max(WideSize.y,WideSize.z));
float3 total = 0.0;
"""
FIELD = """
[branch] if (WEIGHT > 0.0001)
{
    float3 box = DIM;
    float boxMax = max(box.x,max(box.y,box.z));
    float span = 2.1 * SCALE;
    float3 origin = (eye - OFFSET) * boxMax / (span * box);
    float3 ray = dir * boxMax / (span * box);
    float3 invRay = sign(ray + 1e-8) / max(abs(ray), 1e-7);
    float3 ta = (-0.5 - origin) * invRay;
    float3 tb = ( 0.5 - origin) * invRay;
    float3 low = min(ta,tb);
    float3 high = max(ta,tb);
    float start = max(0.0,max(low.x,max(low.y,low.z)));
    float finish = min(high.x,min(high.y,high.z));
    [branch] if (finish > start)
    {
        // 各轴按实际走过的长度采样。步长连续变化，避免整数步数跳变时整列采样点同时漂移。
        float rate = max(abs(ray.y) * STEPS, length(ray.xz) * 88.0);
        int steps = (int)floor((finish - start) * rate + 0.5);
        float dt = 1.0 / rate;
        float3 delta = ray * dt;
        float3 p0 = origin + ray * (start + 0.5 * dt) + 0.5;
        float3 light = 0;
        [loop] for (int i=0; i<steps; ++i)
        {
            float3 p = saturate(p0 + delta * i);
            float w = p.y * 63.0;
            float2 z = min(floor(w) + float2(0,1),63.0);
            float2 row = floor(z * 0.125);
            float2 col = z - row * 8.0;
            float2 uv = (1.5 + float2(p.x,1.0-p.z) * (TILE - 3.0)) / (8.0 * TILE);
            float3 a = Texture2DSampleLevel(TEX, TEXSampler, uv + float2(col.x,row.x)*0.125,0).rgb;
            float3 b = Texture2DSampleLevel(TEX, TEXSampler, uv + float2(col.y,row.y)*0.125,0).rgb;
            float3 e = lerp(a,b,frac(w));
            light += e * e;
        }
        light *= GAIN * dt * boxMax / span;
        // 弱光保留原有色相，在亮区增加星协与尘带对比，柔和压低最亮的核。
        float y = dot(light,float3(0.2126,0.7152,0.0722));
        float3 color = max(0.0, lerp(y.xxx,light,1.18));
        color *= (0.66 + 0.55 * smoothstep(0.012,0.40,y)) / (1.0 + 0.33*y);
        total += color * WEIGHT;
    }
}
"""


def field(texture, size, offset, scale, mix, tile, gain, steps):
    return (FIELD.replace("TEX", texture).replace("DIM", size).replace("OFFSET", offset)
            .replace("SCALE", scale).replace("WEIGHT", mix).replace("TILE", str(float(tile)))
            .replace("GAIN", gain).replace("STEPS", str(float(steps))))


def create_master(wide, close):
    mat, _ = _get_or_create_mat(FOLDER, MASTER)
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)

    def node(kind, x, y):
        return lib.create_material_expression(mat, getattr(ue, "MaterialExpression" + kind), x, y)

    def local(kind, y):
        transform = node("TransformPosition", -960, y)
        transform.set_editor_property("transform_source_type", ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
        transform.set_editor_property("transform_type", ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
        _connect(lib, node(kind, -1220, y), "", transform, "")
        return transform

    pins = {"Cam": local("CameraPositionWS", -500), "Hit": local("WorldPosition", -330)}
    for j, (name, tex) in enumerate((("VolumeAtlas", wide), ("LocalAtlas", close))):
        obj = node("TextureObjectParameter", -960, j * 190 - 180)
        obj.set_editor_property("parameter_name", name)
        obj.set_editor_property("texture", tex)
        obj.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        pins[name] = obj
    for j, name in enumerate(("WideSize", "LocalSize", "RegionPlacement", "LightGain", "RegionMix")):
        kind = "ScalarParameter" if name == "RegionMix" else "VectorParameter"
        param = node(kind, -960, 215 + 175 * j)
        param.set_editor_property("parameter_name", name)
        if kind == "VectorParameter":
            param.set_editor_property("default_value", ue.LinearColor(1,1,1,1))
        if name == "RegionPlacement":
            rgba = node("AppendVector", -690, 540)
            _connect(lib, param, "", rgba, "A")
            _connect(lib, param, "A", rgba, "B")
            param = rgba
        pins[name] = param
    code = RAY + field("VolumeAtlas", "WideSize", "0.0", "1.0", "(1.0-RegionMix)", 256, "LightGain.x", 48)
    # 侧向光线贯穿多层气泡或双核，按方向平滑补偿亮度，保留正面的明暗关系。
    close_gain = "(LightGain.y * lerp(LightGain.z, 1.0, smoothstep(0.12, 0.93, abs(dir.y))))"
    code += field("LocalAtlas", "LocalSize", "RegionPlacement.xyz", "RegionPlacement.w", "RegionMix", 512, close_gain, 56)
    custom = node("Custom", -430, 100)
    custom.set_editor_property("code", code + "return total;")
    custom.set_editor_property("description", "广域及局部三维发光积分")
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    for name in pins:
        pin = ue.CustomInput()
        pin.set_editor_property("input_name", name)
        inputs.append(pin)
    custom.set_editor_property("inputs", inputs)
    for name, value in pins.items():
        _connect(lib, value, "", custom, name)
    _connect_prop(lib, custom, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(mat)
    if not REGISTRY.save_loaded_asset(mat, False):
        raise RuntimeError("局部体积材质保存失败")
    return mat


def bind_region(key, wide, spec, rebuild=False):
    detail = json.loads((SOURCE / "irregular_meta.json").read_text("utf-8"))[key]
    path = SOURCE / detail["atlas"]
    tex = REGISTRY.load_asset(f"{ATLAS}/{path.stem}") if not rebuild else None
    if not tex:
        tex = import_volume_atlas_png(path, ATLAS, path.stem, resolution=4096)
    if tex.blueprint_get_size_x()!=4096 or tex.blueprint_get_size_y()!=4096 or tex.get_editor_property("srgb"):
        raise RuntimeError("局部图集尺寸或颜色空间异常")
    parent = REGISTRY.load_asset(f"{FOLDER}/{MASTER}") if not (key == "X05" and rebuild) else None
    if not parent:
        parent = create_master(wide, tex)
    mi_name = f"MI_Vol3D_{key}_{spec['name']}"
    dest = f"{FOLDER}/{mi_name}"
    mi = REGISTRY.load_asset(dest) if REGISTRY.does_asset_exist(dest) else None
    if not mi:
        mi = ue.AssetToolsHelpers.get_asset_tools().create_asset(
            mi_name, FOLDER, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
    lib = ue.MaterialEditingLibrary
    lib.set_material_instance_parent(mi, parent)
    lib.set_material_instance_texture_parameter_value(mi, "VolumeAtlas", wide)
    lib.set_material_instance_texture_parameter_value(mi, "LocalAtlas", tex)
    for name, values in (("WideSize", spec["box_size_m"]), ("LocalSize", detail["box_size_m"]),
                         ("LightGain", [spec["e_max"]*spec["emission_gain"],
                                        detail["e_max"]*detail["emission_gain"], 0.55 if key == "X05" else 0.31])):
        lib.set_material_instance_vector_parameter_value(mi, name, ue.LinearColor(*values,1))
    lib.update_material_instance(mi)
    if not REGISTRY.save_loaded_asset(mi, False):
        raise RuntimeError("局部体积材质实例保存失败")
    ue.log(f"{key} 已绑定广域与局部体积 {tex.get_name()}")
    return mi


if __name__ == "__main__":
    build_light(regional=True)
    meta = json.loads((SOURCE / "vol3d_meta.json").read_text("utf-8"))
    for key in ("X05", "X06"):
        wide = REGISTRY.load_asset(f"{ATLAS}/{Path(meta[key]['atlas']).stem}")
        bind_region(key, wide, meta[key], rebuild=True)
