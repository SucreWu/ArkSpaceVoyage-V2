"""在体积内部按模型坐标采样细丝，纹理与视线分离，供不同深度的观测材质复用。"""
import unreal as ue


def add_structure(lib, mat):
    field = ue.load_asset("/Game/Voyage/SurveyDetail/T_SurveyStructure")
    if not field:
        raise RuntimeError("请先生成勘察用密度场")
    obj = lib.create_material_expression(mat, ue.MaterialExpressionTextureObject, -940, 1020)
    obj.set_editor_property("texture", field)
    obj.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_MASKS)
    return obj


def strands(origin, direction, size, near, far, light):
    """按相对视距调节层次，远景只保留母版。补充层严格限制在原有发光区域。"""
    return f"""
{{
    float3 bounds = {size};
    float extent = max(bounds.x,max(bounds.y,bounds.z));
    float3 viewer = {origin} * bounds / extent;
    float closeUp = 1.0 - smoothstep(0.35, 1.32, length(viewer));
    [branch] if (closeUp > 0.001)
    {{
        float3 slope = {direction} * bounds / extent;
        float3 unitSlope = normalize(slope);
        float3 sumLight = {light};
        float shade = 0;
        float rims = 0;
        // 从不同方向切入内部密度场。夹角过小时渐隐，避免横向出现硬线。
        [unroll] for (int layer=0; layer<8; ++layer)
        {{
            float angle = 2.4 * layer;
            float3 n = normalize(float3(cos(angle),sin(angle),0.72*sin(layer*1.7+0.3)));
            float3 along = normalize(float3(-n.y,n.x,0));
            float3 across = cross(n,along);
            float dotRay = dot(n,slope);
            float at = ((frac(0.37*layer+0.29)-0.5)*0.34-dot(n,viewer)) / (abs(dotRay)<1e-5 ? 1e-5 : dotRay);
            float3 pos = viewer + slope*at;
            float3 edge = abs(pos * extent / bounds);
            float mask = 1.0-smoothstep(0.32,0.495,max(edge.x,max(edge.y,edge.z)));
            mask *= smoothstep(0.12,0.55,abs(dot(unitSlope,n)));
            mask *= smoothstep(0.012,0.095,(at-{near})*length(slope)) * step(at,{far});
            [branch] if (mask>0.001)
            {{
                float2 uv = float2(dot(pos,along)*1.38, dot(pos,across)*3.45);
                uv.y += 0.075*sin(uv.x*13.0+layer);
                float lod = max(0.0, log2(length(pos-viewer)*3.25));
                float3 cloud = Texture2DSampleLevel(Dust, DustSampler, uv + layer*0.173, lod).rgb;
                float ridge = cloud.r + 0.59*(cloud.b-0.5);
                shade += mask * smoothstep(0.47,0.88,ridge);
                rims += mask * (1.0-smoothstep(0.015,0.09,abs(ridge-0.54)));
            }}
        }}
        float lum = dot(sumLight,float3(0.2126,0.7152,0.0722));
        float3 contrast = max(0.0,lerp(lum.xxx,sumLight,1.25));
        float3 tint = exp(-shade*float3(0.57,0.66,0.82));
        {light} = lerp(sumLight, contrast * tint * (1.13 + 0.21*rims) / (1+0.24*lum), closeUp);
    }}
}}
"""
