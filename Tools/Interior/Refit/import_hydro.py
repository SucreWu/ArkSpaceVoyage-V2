"""只生成 D08 单格派生资产，核对贴图、UV、LOD、尺寸、轴心和槽位。"""
import json
import os
from pathlib import Path
import sys

import unreal as ue

root=Path(os.environ["ARK_REFIT_ROOT"])
dest=Path(os.environ["ARK_REFIT_IMPORT"])
src=Path(os.environ["ARK_REFIT_ART"])
kit=root/"Tools/Interior/Refit"
sys.path.insert(0,str(root/"Tools/M1"))
from m1_common import REGISTRY, _connect, _connect_prop, _get_or_create_mat

folder="/Game/Voyage/Interior/Hydroponics"
lib=ue.MaterialEditingLibrary
mesh_type=ue.StaticMeshEditorSubsystem
# 命令行模式加载了类型但可能没有注册子系统。此处仅调用无状态的网格导入和查询函数。
sub=ue.get_editor_subsystem(mesh_type) or ue.get_default_object(mesh_type)
manifest=json.loads((src/"单格.json").read_text("utf-8"))
log={"贴图":{},"网格":{},"材质":{}}
REGISTRY.make_directory(folder)


def enum(cls,label):
    key=label.replace("_","").lower()
    [attr]=[name for name in dir(cls) if name.replace("_","").lower()==key]
    return getattr(cls,attr)


def set_values(obj,**fields):
    for k,v in fields.items():
        obj.set_editor_property(k,v)
    return obj


def require(test,hint):
    if not test:
        raise RuntimeError(hint)


def persist(asset):
    if not REGISTRY.save_loaded_asset(asset,False):
        raise RuntimeError("资产无法保存 "+asset.get_path_name())


def import_file(file,name,options=None):
    dest_path=folder+"/"+name
    require(file.exists(),"找不到 "+str(file))
    task=set_values(ue.AssetImportTask(),filename=file.as_posix(),destination_name=name,
                    destination_path=folder,automated=True,replace_existing=True,save=False)
    if options:
        task.set_editor_property("options",options)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    imported=list(task.get_editor_property("imported_object_paths"))
    require(len(imported)==1 and str(imported[0]).split(".")[0]==dest_path,"导入位置异常 "+str(imported))
    result=REGISTRY.load_asset(dest_path)
    require(result,"导入失败 "+name)
    return result


def textures():
    materials={}
    compression=ue.TextureCompressionSettings
    for suffix,profile in [("BaseColor",compression.TC_DEFAULT),("Normal",compression.TC_NORMALMAP),
                           ("ORM",compression.TC_MASKS),("Horizon",compression.TC_DEFAULT)]:
        name="T_D08Horizon" if suffix=="Horizon" else "T_Hydro"+suffix
        tex=import_file(src/"Unreal"/(name+".png"),name)
        set_values(tex,compression_settings=profile,srgb=suffix in ("BaseColor","Horizon"),compression_no_alpha=True,
                   compression_quality=ue.TextureCompressionQuality.TCQ_HIGH,flip_green_channel=False,
                   max_texture_size=1024,address_x=ue.TextureAddress.TA_CLAMP,address_y=ue.TextureAddress.TA_CLAMP,
                   mip_gen_settings=ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE,never_stream=False)
        persist(tex)
        dim=[tex.blueprint_get_size_x(),tex.blueprint_get_size_y()]
        require(dim==[1024,1024],"图集尺寸异常 "+str(dim))
        log["贴图"][suffix]={"尺寸":dim,"sRGB":tex.get_editor_property("srgb"),
                         "压缩":str(tex.get_editor_property("compression_settings")),
                         "质量":str(tex.get_editor_property("compression_quality")),
                         "反转绿通道":tex.get_editor_property("flip_green_channel")}
        materials[suffix]=tex
    return materials


def horizon(image):
    mat,_=_get_or_create_mat(folder,"M_D08Horizon")
    lib.delete_all_material_expressions(mat)
    set_values(mat,blend_mode=ue.BlendMode.BLEND_OPAQUE,shading_model=ue.MaterialShadingModel.MSM_UNLIT,
               two_sided=False)
    sample=set_values(lib.create_material_expression(mat,ue.MaterialExpressionTextureSample,-330,0),
                      texture=image,sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    uv=set_values(lib.create_material_expression(mat,ue.MaterialExpressionTextureCoordinate,-716,-284),coordinate_index=0)
    _connect(lib,uv,"",sample,"UVs")
    rim=set_values(lib.create_material_expression(mat,ue.MaterialExpressionCustom,-118,70),
                   description="大气外缘与舱外星空无缝过渡",output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3,
                   inputs=[set_values(ue.CustomInput(),input_name=s) for s in ("Ocean","DiscUV")],
                   code="""float2 p = DiscUV*2.0-1.0;
float3 spaceColor = float3(6.0,13.0,30.0)/255.0;
return lerp(Ocean,spaceColor*spaceColor,smoothstep(0.9025,0.985,dot(p,p)));""")
    _connect(lib,sample,"RGB",rim,"Ocean")
    _connect(lib,uv,"",rim,"DiscUV")
    _connect_prop(lib,rim,"",ue.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(mat)
    persist(mat)
    log["舷窗"]={"材质":mat.get_path_name(),"贴图":image.get_path_name(),"双面":mat.get_editor_property("two_sided")}


def surface(textures):
    mat,_=_get_or_create_mat(folder,"M_Hydro")
    lib.delete_all_material_expressions(mat)
    set_values(mat,blend_mode=ue.BlendMode.BLEND_OPAQUE,shading_model=ue.MaterialShadingModel.MSM_UNLIT,
               two_sided=False,dithered_lod_transition=False,used_with_instanced_static_meshes=True)
    def node(kind,x,y,**kw):
        return set_values(lib.create_material_expression(mat,kind,x,y),**kw)
    coord=ue.MaterialExpressionTextureCoordinate
    space=ue.MaterialExpressionTransform
    uv=node(coord,-1480,-520,coordinate_index=0)
    channels=[]
    for suffix,kind,y in (("BaseColor","COLOR",-560),("Normal","NORMAL",-240),("ORM","MASKS",100)):
        n=node(ue.MaterialExpressionTextureSample,-1130,y,texture=textures[suffix],
               sampler_type=getattr(ue.MaterialSamplerType,"SAMPLERTYPE_"+kind))
        _connect(lib,uv,"",n,"UVs")
        channels.append(n)
    norm=node(space,-840,-220,
              transform_source_type=enum(ue.MaterialVectorCoordTransformSource,"TRANSFORMSOURCE_TANGENT"),
              transform_type=enum(ue.MaterialVectorCoordTransform,"TRANSFORM_WORLD"))
    _connect(lib,channels[1],"RGB",norm,"")
    inputs={"Pigment":(channels[0],"RGB"),"SurfaceWS":(norm,""),"Packed":(channels[2],"RGB"),
            "AtlasUV":(uv,""),"Baked":(node(coord,-808,280,coordinate_index=1),""),
            "EyeDir":(node(ue.MaterialExpressionCameraVectorWS,-808,431),""),
            "Cycle":(node(ue.MaterialExpressionScalarParameter,-808,581,parameter_name="Cycle",default_value=1.0),"")}
    for i,(name,rgb) in enumerate((("KeyWS",(-.42,.40,.825)),("DownColor",(.47,.60,.78)),("UpColor",(1.08,1.03,.89)))):
        inputs[name]=(node(ue.MaterialExpressionVectorParameter,-803,760+i*245,
                           parameter_name=name,default_value=ue.LinearColor(*rgb,1.0)),"")
    lit=node(ue.MaterialExpressionCustom,-375,-15,description="D08 立体叶脉与槽体局部光照",
             output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3,
             inputs=[set_values(ue.CustomInput(),input_name=k) for k in inputs],
             code=(kit/"hydro_light.hlsl").read_text(encoding="utf-8"))
    for name,(n,key) in inputs.items():
        _connect(lib,n,key,lit,name)
    _connect_prop(lib,lit,"",ue.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(mat)
    persist(mat)
    log["材质"]={k:str(mat.get_editor_property(k)) for k in ("blend_mode","shading_model","two_sided",
                 "dithered_lod_transition","used_with_instanced_static_meshes")}
    return mat


def mesh(name,entries,mat):
    opts=set_values(ue.FbxImportUI(),automated_import_should_detect_type=False,import_as_skeletal=False,
                    import_mesh=True,import_materials=False,import_textures=False,import_animations=False,
                    mesh_type_to_import=enum(ue.FBXImportType,"FBXIT_STATIC_MESH"))
    cfg=opts.get_editor_property("static_mesh_import_data")
    set_values(cfg,auto_generate_collision=False,combine_meshes=True,build_nanite=False,
               import_mesh_lods=False,convert_scene=True,convert_scene_unit=True,force_front_x_axis=False,
               generate_lightmap_u_vs=False,remove_degenerates=False,
               normal_import_method=enum(ue.FBXNormalImportMethod,"FBXNIM_IMPORT_NORMALS"))
    body=import_file(src/"Meshes"/entries[0]["文件"],"SM_Hydro"+name,opts)
    for i in (1,2):
        slot=sub.import_lod(body,i,(src/"Meshes"/entries[i]["文件"]).as_posix())
        require(slot==i,f"{name} 阶段 {i} 重导失败，返回 {slot}")
    require(body.get_num_lods()==3,name+" 缺失细节级别")
    for i in range(3):
        settings=sub.get_lod_build_settings(body,i)
        set_values(settings,generate_lightmap_u_vs=False,recompute_normals=False,recompute_tangents=True,
                   remove_degenerates=False,use_full_precision_u_vs=True)
        sub.set_lod_build_settings(body,i,settings)
    require(len(body.get_editor_property("static_materials"))==1,name+" 出现多余材质槽")
    body.set_material(0,mat)
    sizes=[1.,.68,.31] if name=="Tray" else [1.,.172,.072]
    require(sub.set_lod_screen_sizes(body,sizes),name+" 屏占比写入失败")
    persist(body)
    box=body.get_bounding_box()
    tri=[body.get_num_triangles(i) for i in range(3)]
    record={"三角面":tri,"顶点":[body.get_num_vertices(i) for i in range(3)],
            "UV":[sub.get_num_uv_channels(body,i) for i in range(3)],
            "屏占比":[round(t,5) for t in sub.get_lod_screen_sizes(body)],
            "小端厘米":list(box.min.to_tuple()),"大端厘米":list(box.max.to_tuple()),
            "材质":body.get_material(0).get_path_name()}
    log["网格"][name]=record
    ue.log("水培核对 "+name+" "+str(record))
    require(tri==[e["三角形"] for e in entries],name+" 存在丢面")
    require(record["UV"]==[2,2,2],name+" 两套纹理坐标不完整")
    require(record["屏占比"]==sizes,name+" 自动分级阈值不符")
    require(record["材质"]==mat.get_path_name(),name+" 材质槽位异常")


def write(name):
    (dest/name).write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding="utf-8")


try:
    maps=textures()
    horizon(maps['Horizon'])
    material=surface(maps)
    for name,entries in manifest["网格"].items():
        mesh(name,entries,material)
    for name,r in log["网格"].items():
        expected=manifest["网格"][name][0]
        for field,ref in (("小端厘米","最小米"),("大端厘米","最大米")):
            require(max(abs(x-y*100) for x,y in zip(r[field],expected[ref]))<.06,name+" 原点或朝向有偏差")
    write("完成.json")
finally:
    write("导入进度.json")

