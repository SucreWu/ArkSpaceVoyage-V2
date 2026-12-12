"""在 UE 后台导入猎户座、蟹状的三维体积与观测纹理，保留原关卡实例引用。"""
import json
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "M1"))
from m1_common import (DERIVED_HERO36, REGISTRY, _get_or_create_mat, _connect, _connect_prop,
                       ensure_astro_volume_instance, import_volume_atlas_png)
from volume_structure import add_structure, strands

SOURCE = DERIVED_HERO36 / "Vol3D"
FOLDER = "/Game/Voyage/Galactic/Materials"
ATLAS = "/Game/Voyage/Galactic/Vol3D"
MASTER = "M_NebulaDetail"

# 每条射线累积前后两段的发光重心，再各查一次观测细纹。近侧和远侧的取样位置随模型空间移动。
SHADER = r"""
float3 eye = Cam * 0.01;
float3 ray = normalize(Hit - Cam);
float3 inv = sign(ray + 1e-8) / max(abs(ray), 1e-7);
float3 t0 = (-0.5 - eye) * inv;
float3 t1 = ( 0.5 - eye) * inv;
float3 lo = min(t0,t1);
float3 hi = max(t0,t1);
float first = max(0.0, max(lo.x,max(lo.y,lo.z)));
float last = min(hi.x,min(hi.y,hi.z));
if (last <= first) return float4(0,0,0,0);
float cols = AtlasGrid.x;
float tile = AtlasGrid.y;
float depth = AtlasGrid.z - 1.0;
float stepLen = min(last-first, 1.0 / VolumeParamsA.z);
int count = (int)floor((last-first) / stepLen + 0.5);
float3 delta = ray * stepLen;
float3 startP = eye + ray * (first + 0.5 * stepLen) + 0.5;
float metres = length(delta * BoxSizeMeters);
float3 fade = float3(1,1,1);
float3 nearColor = 0;
float3 farColor = 0;
float2 moments = 0;
float2 weights = 0;
[loop] for (int i = 0; i < count; ++i)
{
    float3 p = saturate(startP + delta * i);
    float w = p.y * depth;
    float2 pairZ = min(floor(w) + float2(0,1), depth);
    float2 row = floor((pairZ + 0.0001) / cols);
    float2 col = pairZ - row * cols;
    float2 uv = 1.5 + float2(p.x,1.0-p.z) * (tile-3.0);
    float4 a = Texture2DSampleLevel(VolumeAtlas,VolumeAtlasSampler,(uv+float2(col.x,row.x)*tile)/4096.0,0);
    float4 b = Texture2DSampleLevel(VolumeAtlas,VolumeAtlasSampler,(uv+float2(col.y,row.y)*tile)/4096.0,0);
    float4 s = lerp(a,b,frac(w));
    float3 tau = AbsorptionTint * (s.a*s.a*VolumeParamsA.y*metres);
    float3 halfTrans = exp(-0.5*tau);
    float3 c = fade * halfTrans * (s.rgb*s.rgb) * (VolumeParamsA.x*metres);
    fade *= halfTrans * halfTrans;
    float split = smoothstep(0.39,0.61,p.y);
    nearColor += c*(1.0-split);
    farColor += c*split;
    float2 wt = float2(1.0-split,split) * dot(c,float3(0.2126,0.7152,0.0722));
    moments += wt * i;
    weights += wt;
}
// 细丝用两个体积内的参考深度，限制发光重心偏移，避免快速侧掠时纹理扭成涟漪。
float2 meanStep = moments / max(weights,1e-6);
float2 planeDepth = (float2(0.36,0.64)-startP.y)/(abs(delta.y)<1e-6 ? 1e-6 : delta.y);
float2 z = lerp(clamp(planeDepth,0.0,float(count-1)),meanStep,0.18);
float2 firstUV = (startP.xz + delta.xz * z.x) * float2(1,-1) + float2(0,1);
float2 lastUV = (startP.xz + delta.xz * z.y) * float2(1,-1) + float2(0,1);
float2 n = Texture2DSampleLevel(Ridges,RidgesSampler,firstUV,0).rg;
float2 f = Texture2DSampleLevel(Ridges,RidgesSampler,lastUV,0).rg;
float face = abs(normalize(ray * BoxSizeMeters).y);
float k = 0.92 * smoothstep(0.25,0.92,face);
float3 light = nearColor*lerp(1.0, dot(n,float2(1.8,1.2)),k)
             + farColor*lerp(1.0,dot(f,float2(1.8,1.2)),k);
float lum = dot(light,float3(0.2126,0.7152,0.0722));
float3 color = max(0.0, lerp(lum.xxx,light,1.10));
color *= (0.84+0.30*smoothstep(0.01,0.32,lum))/(1.0+0.33*lum);
return float4(color,saturate(1.0-dot(fade,float3(0.3333,0.3333,0.3334))));
"""


def make_master(volume, ridges):
    mat, _ = _get_or_create_mat(FOLDER, MASTER)
    lib = ue.MaterialEditingLibrary
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_ALPHA_COMPOSITE)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)

    def node(kind, x, y):
        return lib.create_material_expression(mat, getattr(ue, "MaterialExpression" + kind), x, y)

    def local(kind, y):
        transform = node("TransformPosition", -910, y)
        transform.set_editor_property("transform_source_type", ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
        transform.set_editor_property("transform_type", ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
        _connect(lib, node(kind, -1190, y), "", transform, "")
        return transform

    pins = {"Cam": local("CameraPositionWS", -470), "Hit": local("WorldPosition", -300),
            "Dust": add_structure(lib, mat)}
    for j, (name, tex) in enumerate((("VolumeAtlas", volume), ("Ridges", ridges))):
        param = node("TextureObjectParameter", -910, j * 170 - 120)
        param.set_editor_property("parameter_name", name)
        param.set_editor_property("texture", tex)
        param.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        pins[name] = param

    defaults = {"BoxSizeMeters": (24, 12, 24), "VolumeParamsA": (1, 1, 64),
                "AbsorptionTint": (1, 1, 1), "AtlasGrid": (8, 512, 64)}
    for j, (name, values) in enumerate(defaults.items()):
        param = node("VectorParameter", -910, 220 + 165*j)
        param.set_editor_property("parameter_name", name)
        param.set_editor_property("default_value", ue.LinearColor(*values, 1))
        pins[name] = param
    custom = node("Custom", -510, 35)
    detail = strands("eye", "ray", "BoxSizeMeters", "first", "last", "light")
    custom.set_editor_property("code", SHADER.replace("float lum =", detail + "\nfloat lum ="))
    custom.set_editor_property("description", "体积发光与分层谱线积分")
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    inputs = []
    for name in pins:
        pin = ue.CustomInput()
        pin.set_editor_property("input_name", name)
        inputs.append(pin)
    custom.set_editor_property("inputs", inputs)
    for name, value in pins.items():
        _connect(lib, value, "", custom, name)
    for j, channel in enumerate(("MP_EMISSIVE_COLOR", "MP_OPACITY")):
        mask = node("ComponentMask", -190, 10 + 180*j)
        for c in "rgba":
            mask.set_editor_property(c, (c == "a") == (j == 1))
        _connect(lib, custom, "", mask, "")
        _connect_prop(lib, mask, "", getattr(ue.MaterialProperty, channel))
    lib.recompile_material(mat)
    if not REGISTRY.save_loaded_asset(mat, False):
        raise RuntimeError("星云母材质保存失败")
    return mat


def load_texture(path, size):
    tex = import_volume_atlas_png(path, ATLAS, path.stem, resolution=size)
    if (tex.blueprint_get_size_x(), tex.blueprint_get_size_y()) != (size, size) or tex.get_editor_property("srgb"):
        raise RuntimeError(f"星云图集尺寸或线性标记异常 {path.name}")
    return tex


def main():
    meta = json.loads((SOURCE / "nebula_meta.json").read_text("utf-8"))
    lib = ue.MaterialEditingLibrary
    parent = None
    for code in ("G04", "G05"):
        spec = meta[code]
        volume = load_texture(SOURCE / spec["atlas"], 4096)
        ridges = load_texture(SOURCE / f"T_NebulaRidges_{code}.png", 2048)
        if parent is None:
            parent = make_master(volume, ridges)
        mi = ensure_astro_volume_instance(parent, FOLDER, f"MI_Vol3D_{code}_{spec['name']}", volume, spec)
        lib.set_material_instance_texture_parameter_value(mi, "Ridges", ridges)
        cols = spec["columns"]
        grid = ue.LinearColor(cols, 4096 // cols, spec["depth"], 1)
        lib.set_material_instance_vector_parameter_value(mi, "AtlasGrid", grid)
        lib.update_material_instance(mi)
        if not REGISTRY.save_loaded_asset(mi, False):
            raise RuntimeError(f"{code} 星云实例保存失败")
        ue.log(f"{code} 绑定体积和谱线成功，深度 {spec['depth']} 层")


if __name__ == "__main__":
    main()

