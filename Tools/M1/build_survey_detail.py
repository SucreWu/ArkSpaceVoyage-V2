"""先用系统 Python 烘焙可平铺细节场，再用 UE Python 将材质写入五张独立勘察地图。"""

from pathlib import Path
import shutil
import sys


ROOT = Path(__file__).resolve().parents[2]
FIELD = ROOT / "ArtSource/Derived/M1/SurveyDetail/T_SurveyStructure.png"
FOLDER = "/Game/Voyage/SurveyDetail"
MAPS = ("E06_Ridge", "K09_IceField", "S15_TitanRadar", "G04_OrionRelay", "X09_Lensing")


def bake_field():
    """红通道为云层密度，绿通道为冰裂缝，蓝通道为岩石碎屑。"""
    import numpy as np
    from PIL import Image

    rng = np.random.default_rng(220706)
    v, u = np.mgrid[:1024, :1024].astype(np.float32) / 1024

    def noise(count):
        table = rng.standard_normal((count, count), dtype=np.float32)
        x, y = u * count, v * count
        i, j = x.astype(int), y.astype(int)
        p, q = x - i, y - j
        p, q = p * p * (3 - 2 * p), q * q * (3 - 2 * q)
        ni, nj = (i + 1) % count, (j + 1) % count
        return ((table[j, i] * (1 - p) + table[j, ni] * p) * (1 - q)
                + (table[nj, i] * (1 - p) + table[nj, ni] * p) * q)

    layers = [noise(2 ** i) for i in range(2, 11)]
    cloud = sum(layer * 0.67 ** i for i, layer in enumerate(layers))
    grit = sum(layer * 0.84 ** i for i, layer in enumerate(layers[3:]))
    # 用周期性 Voronoi 的两最近距离差生成弯折的冰脉。
    x = u * 7 + layers[1] * 0.14 + layers[4] * 0.022 + layers[7] * 0.006
    y = v * 7 + layers[2] * 0.09 + layers[5] * 0.012 + layers[8] * 0.004
    cell = rng.random((7, 7, 2)) * 0.8 + 0.1
    first, second = np.full_like(x, 10.0), np.full_like(y, 10.0)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            i, j = np.floor(x).astype(int) + dx, np.floor(y).astype(int) + dy
            offsets = cell[j % 7, i % 7]
            d = np.hypot(i + offsets[:, :, 0] - x, j + offsets[:, :, 1] - y)
            second = np.minimum(second, np.maximum(first, d))
            first = np.minimum(first, d)
    seam = np.exp((first - second) * 64.0) * np.clip(0.75 + cloud * 0.35, 0, 1)
    packed = np.stack([0.5 + 0.18 * cloud, seam, 0.5 + 0.13 * grit], axis=-1)
    FIELD.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(packed, 0, 1) * 255).astype(np.uint8)).save(FIELD)


if "--bake" in sys.argv:
    bake_field()
    sys.exit(0)


import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_common import REGISTRY, _connect, _connect_prop, _get_or_create_mat


def import_field():
    REGISTRY.make_directory(FOLDER)
    task = ue.AssetImportTask()
    task.filename = str(FIELD)
    task.destination_path = FOLDER
    task.automated = True
    task.replace_existing = True
    task.save = True
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = REGISTRY.load_asset(f"{FOLDER}/{FIELD.stem}")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("address_x", ue.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", ue.TextureAddress.TA_WRAP)
    REGISTRY.save_loaded_asset(tex, False)
    return tex


# 世界空间三向投射不依赖模型 UV，镜头横移时颗粒与冰脉固定在实体表面。
SURFACE = """
float3 w = abs(NormalWS);
w = w*w*w*w;
w /= max(0.001, w.x + w.y + w.z);
float3 p = PositionCm * 0.0046;
float3 f = Texture2DSample(Field, FieldSampler, p.yz).rgb * w.x
         + Texture2DSample(Field, FieldSampler, p.zx).rgb * w.y
         + Texture2DSample(Field, FieldSampler, p.xy).rgb * w.z;
float3 grain = Texture2DSample(Field, FieldSampler, (p.xy + p.z * float2(0.54, -0.82)) * 3.5).rgb;
float grazing = 1.0 - saturate(abs(dot(NormalWS, ViewDir)));
"""

ROCK = SURFACE + """
float3 original = Texture2DSample(Photo, PhotoSampler, UV).rgb;
float grit = (f.b - 0.5) * 1.18 + (grain.b - 0.5) * 0.72;
float cracks = smoothstep(0.12, 0.32, f.r + grit * 0.15);
float3 moon = lerp(float3(0.065, 0.068, 0.074), original, 0.58);
return float4(moon * (0.54 + 0.51 * cracks) * clamp(0.88 + grit, 0.24, 1.7), 1);
"""

ICE = SURFACE + """
float crystal = saturate(f.r * 1.42 + 0.31 * (f.b - 0.5) + 0.21 * (grain.b - 0.5) - 0.23);
float3 ice = lerp(float3(0.026, 0.062, 0.105), float3(0.47, 0.64, 0.74), crystal);
float3 edge = float3(0.20, 0.34, 0.42) * (grazing * grazing + grain.g * 0.38);
return float4(ice * (1.0 - saturate(f.g * 1.45) * 0.87) + edge, 1);
"""

HAZE = """
float2 p = PositionCm.xy / 360000.0;
float2 flow = float2(p.x - p.y * 0.32, p.y + 0.22 * p.x);
float3 a = Texture2DSample(Field, FieldSampler, flow).rgb;
float3 b = Texture2DSample(Field, FieldSampler, flow * 1.93 + a.r * 0.23).rgb;
float density = saturate(1.12 * a.r + 0.52 * b.r + a.b * 0.25 - 0.38);
float3 tint = lerp(float3(0.125, 0.051, 0.027), float3(0.84, 0.435, 0.117), density);
float rim = pow(1.0 - saturate(abs(ViewDir.z)), 2.0);
tint = lerp(tint, float3(0.64, 0.365, 0.16), rim);
float alpha = HazeOpacity * (0.82 + 0.18 * density) * (1.0 - smoothstep(0.32, 0.49, length(UV - 0.5)));
return float4(tint, alpha);
"""

DUST = """
float2 p = float2(PositionCm.y - 0.59 * PositionCm.x, PositionCm.z + 0.12 * PositionCm.x) / 3100.0;
float3 a = Texture2DSample(Field, FieldSampler, p).rgb;
float3 b = Texture2DSample(Field, FieldSampler, p * 3.0 + 0.09 * a.r).rgb;
float turbulence = saturate(a.r * 0.72 + b.r * 0.44 + a.b * 0.24 - 0.20);
float edge = pow(1 - saturate(abs(dot(ViewDir, NormalWS))), 2.0);
float3 dust = lerp(float3(0.005, 0.004, 0.009), float3(0.079, 0.035, 0.031), turbulence);
dust += float3(0.18, 0.063, 0.027) * edge * turbulence;
return float4(dust, saturate(0.94 - edge * 0.43 - turbulence * 0.26));
"""

SKY = """
float3 sky = Texture2DSample(Photo, PhotoSampler, UV).rgb;
float2 d = abs(UV - 0.5) * 2.0;
float rim = length(d * d);
return float4(sky * 1.03, 1.0 - smoothstep(0.40, 0.98, rim));
"""


def material(name, shader, field, photo=None, lit=False):
    lib = ue.MaterialEditingLibrary
    mat, _ = _get_or_create_mat(FOLDER, name)
    lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_OPAQUE if lit else ue.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT if lit else ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", not lit)
    inputs = {}

    def node(kind, key):
        inputs[key] = lib.create_material_expression(mat, kind, -850, 155 * len(inputs))
        return inputs[key]

    for key, kind in (("UV", ue.MaterialExpressionTextureCoordinate),
                      ("PositionCm", ue.MaterialExpressionWorldPosition),
                      ("NormalWS", ue.MaterialExpressionPixelNormalWS),
                      ("ViewDir", ue.MaterialExpressionCameraVectorWS)):
        if key in shader:
            node(kind, key)
    if "FieldSampler" in shader:
        tex = node(ue.MaterialExpressionTextureObject, "Field")
        tex.set_editor_property("texture", field)
        tex.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
    if photo:
        tex = node(ue.MaterialExpressionTextureObject, "Photo")
        tex.set_editor_property("texture", REGISTRY.load_asset("/Game/Voyage/" + photo))
        tex.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    if "HazeOpacity" in shader:
        scalar = node(ue.MaterialExpressionScalarParameter, "HazeOpacity")
        scalar.set_editor_property("parameter_name", "HazeOpacity")
        scalar.set_editor_property("default_value", 0.94)

    custom = lib.create_material_expression(mat, ue.MaterialExpressionCustom, -440, 80)
    custom.set_editor_property("code", shader)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    pins = []
    for key in inputs:
        pin = ue.CustomInput()
        pin.set_editor_property("input_name", key)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    for key, expr in inputs.items():
        _connect(lib, expr, "", custom, key)

    def split(channels, output, y):
        mask = lib.create_material_expression(mat, ue.MaterialExpressionComponentMask, -170, y)
        for key in "rgba":
            mask.set_editor_property(key, key in channels)
        _connect(lib, custom, "", mask, "")
        _connect_prop(lib, mask, "", output)

    split("rgb", ue.MaterialProperty.MP_BASE_COLOR if lit else ue.MaterialProperty.MP_EMISSIVE_COLOR, 0)
    if not lit:
        split("a", ue.MaterialProperty.MP_OPACITY, 160)
    else:
        rough = lib.create_material_expression(mat, ue.MaterialExpressionConstant, -170, 160)
        rough.set_editor_property("r", 0.91 if shader == ROCK else 0.43)
        _connect_prop(lib, rough, "", ue.MaterialProperty.MP_ROUGHNESS)
    lib.recompile_material(mat)
    if not REGISTRY.save_loaded_asset(mat, False):
        raise RuntimeError(f"无法保存勘察材质 {name}")
    return mat


def build():
    backup = ROOT / "Saved/SceneUpgrade/Backup/Surveys"
    backup.mkdir(parents=True, exist_ok=True)
    for name in MAPS:
        path = ROOT / "Content/Voyage/Maps" / (name + ".umap")
        if not (backup / path.name).exists():
            shutil.copy2(path, backup / path.name)
    field = import_field()
    rock = material("M_LunarBasalt", ROCK, field, "E06/E06_Ridge/Textures/basalt", True)
    ice = material("M_IceGrain", ICE, field, lit=True)
    haze = material("M_MethaneStrata", HAZE, field)
    dust = material("M_OrionDust", DUST, field)
    orion = material("M_OrionSky", SKY, field, "G04/Materials/T_G04_HubbleOrion_2K")
    webb = material("M_WebbField", SKY, field, "X09/Materials/T_X09_WebbDeepField_4K")
    assignments = [
        {"E06_Ridge": rock},
        {name: ice for name in ("IceGateLeft", "IceGateRight", "IceNear", "IceMid")},
        {"K25_MethaneHaze": haze},
        {"G04_DustWall": dust, "G04_NebulaVisual": orion},
        {"X09_DeepField": webb},
    ]
    levels = ue.EditorLoadingAndSavingUtils
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    for name, targets in zip(MAPS, assignments):
        path = "/Game/Voyage/Maps/" + name
        world = levels.load_map(path)
        found = set()
        count = 0
        for actor in actors.get_all_level_actors():
            tags = {str(tag) for tag in actor.get_editor_property("tags")}
            matches = tags.intersection(targets)
            if not matches:
                continue
            tag = next(iter(matches))
            found.add(tag)
            comp = actor.get_component_by_class(ue.StaticMeshComponent)
            comp.set_material(0, targets[tag])
            if tag == "K25_MethaneHaze":
                # 两片水平云层在不同高度视差移动，保持雷达渐隐标量和原地面坐标。
                yaw = 27.0 if actor.get_actor_location().z > 45000 else 0.0
                actor.set_actor_rotation(ue.Rotator(pitch=0.0, yaw=yaw, roll=0.0), False)
                actor.set_actor_scale3d(ue.Vector(24500, 24500, 1))
                comp.set_editor_property("translucency_sort_priority", 2 if yaw else 1)
            elif tag == "G04_NebulaVisual":
                # 将原弧幕朝向中继入口并向背景渐隐，尘墙判题碰撞体不移动。
                actor.set_actor_rotation(ue.Rotator(pitch=0.0, yaw=45.0, roll=0.0), False)
                actor.set_actor_scale3d(ue.Vector(7.8, 7.8, 7.8))
                comp.set_editor_property("translucency_sort_priority", -20)
            elif tag == "X09_DeepField":
                comp.set_editor_property("translucency_sort_priority", -20)
            count += 1
        if found != set(targets):
            raise RuntimeError(f"关卡缺少目标 {name} {set(targets) - found}")
        if not levels.save_map(world, path):
            raise RuntimeError(f"关卡保存失败 {name}")
        ue.log(f"勘察视觉更新 {name} 共 {count} 处")


build()
