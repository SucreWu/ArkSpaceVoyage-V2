"""导入短舱零件。沿用项目的静态网格通道约定，逐件验证 UE 尺度、完整三角面和 UV。"""
import os
import json
import sys
import traceback
from pathlib import Path
import unreal as ue

root=Path(os.environ["ROOM_SRC"])
src=Path(os.environ["ROOM_ART"])
kit=Path(os.environ["ROOM_KIT"])
dest=Path(os.environ["ARK_REFIT_OUT"])
sys.path.insert(0,str(root/"Tools/M1"))
from m1_common import REGISTRY, _connect, _connect_prop, _get_or_create_mat

folder="/Game/Voyage/Interior/CabinRooms"
lib=ue.MaterialEditingLibrary
sub=ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.get_default_object(ue.StaticMeshEditorSubsystem)
spec=json.loads((src/"装配.json").read_text(encoding="utf8"))
log={"通过":False,"贴图":{},"材质":{},"网格":{}}
REGISTRY.make_directory(folder)
only=set(os.getenv("ROOM_FILTER","").split(","))-{""}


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
    tc=ue.TextureCompressionSettings
    data={}
    def one(key,file,mode,limit,clamp=True,backdrop=False):
        path="T_CR_"+key
        if only and key not in only:
            tex=REGISTRY.load_asset(folder+"/"+path)
        else:
            tex=import_file(file,path)
            addr=ue.TextureAddress.TA_CLAMP if clamp else ue.TextureAddress.TA_WRAP
            if backdrop:
                set_values(tex,power_of_two_mode=enum(ue.TexturePowerOfTwoSetting,"StretchToPowerOfTwo"))
            set_values(tex,compression_settings=mode,srgb=mode==tc.TC_DEFAULT,compression_no_alpha=True,
                       compression_quality=ue.TextureCompressionQuality.TCQ_HIGH,flip_green_channel=False,
                       max_texture_size=limit,address_x=addr,address_y=addr,
                       mip_gen_settings=ue.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE,never_stream=key in ("Signal","Sea","Planet"))
            persist(tex)
        require(tex,key+" 贴图缺失")
        log["贴图"][key]={"尺寸":[tex.blueprint_get_size_x(),tex.blueprint_get_size_y()],
                         "压缩":str(tex.get_editor_property("compression_settings")),
                         "常驻":tex.get_editor_property("never_stream"),"sRGB":tex.get_editor_property("srgb"),"上限":tex.get_editor_property("max_texture_size")}
        data[key]=tex
    for prefix,place,size in [("","Coating",1024),("Pot","PlanterPaint",512)]:
        for channel,filename,kind in [("Base","base",tc.TC_DEFAULT),("Normal","nor",tc.TC_NORMALMAP),("ORM","orm",tc.TC_MASKS)]:
            one(prefix+channel,src/place/"export"/("model_"+filename+".png"),kind,size)
    one("Signal",src/"T_RoomSignals.png",tc.TC_DEFAULT,1024)
    one("Sea",src/"T_SuspendedSea.png",tc.TC_DEFAULT,1024,True,True)
    one("Planet",src/"T_OrbitalDawn.png",tc.TC_DEFAULT,1024,True,True)
    return data


def surface(title,tex):
    mat,_=_get_or_create_mat(folder,"M_CR_"+title)
    lib.delete_all_material_expressions(mat)
    pot=title=="Pot"
    sky=title in ("Sea","Planet","Bay")
    set_values(mat,blend_mode=ue.BlendMode.BLEND_OPAQUE,shading_model=ue.MaterialShadingModel.MSM_UNLIT,
               two_sided=pot,dithered_lod_transition=False,used_with_instanced_static_meshes=not sky)
    def node(kind,x,y,**kw):
        return set_values(lib.create_material_expression(mat,kind,x,y),**kw)
    coord=ue.MaterialExpressionTextureCoordinate
    uv=node(coord,-1570,-575,coordinate_index=0)
    def image(key,kind,y):
        n=node(ue.MaterialExpressionTextureSample,-1242,y,texture=tex[key],
               sampler_type=getattr(ue.MaterialSamplerType,"SAMPLERTYPE_"+kind))
        _connect(lib,uv,"",n,"UVs")
        return n
    def lit_output(inputs,shader,description):
        lit=node(ue.MaterialExpressionCustom,-402,-152,description=description,
                 output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3,
                 inputs=[set_values(ue.CustomInput(),input_name=key) for key in inputs],code=shader)
        for name,(n,key) in inputs.items():
            _connect(lib,n,key,lit,name)
        _connect_prop(lib,lit,"",ue.MaterialProperty.MP_EMISSIVE_COLOR)
    def daylight():
        return (node(ue.MaterialExpressionScalarParameter,-818,535,parameter_name="Cycle",default_value=1.),"")
    if title=="Planet":
        _connect_prop(lib,image(title,"COLOR",-517),"RGB",ue.MaterialProperty.MP_EMISSIVE_COLOR)
    elif title=="Bay":
        shader=(kit/"bay_light.hlsl").read_text(encoding="utf8")
        lit_output({"ViewColor":(image("Sea","COLOR",-517),"RGB"),
                    "StarLayer":(image("Planet","COLOR",-161),"RGB"),
                    "Coords":(uv,""),"Cycle":daylight()},shader,"悬海观测窗星夜")
    elif title=="Sea":
        shader="""float3 c=saturate(ViewColor.rgb);
float warm=smoothstep(.06,.38,c.r-c.b)*smoothstep(.44,.89,c.r);
float3 dusk=c*float3(.069,.157,.35)+float3(.001,.004,.013);
dusk+=warm*float3(.38,.16,.033);
return lerp(dusk,c,saturate(Cycle));"""
        lit_output({"ViewColor":(image(title,"COLOR",-517),"RGB"),"Cycle":daylight()},shader,"悬海城舷窗昼夜")
    else:
        prefix="Pot" if pot else ""
        base=image(prefix+"Base","COLOR",-563)
        normal=image(prefix+"Normal","NORMAL",-214)
        orm=image(prefix+"ORM","MASKS",92)
        norm=node(ue.MaterialExpressionTransform,-844,-206,
                  transform_source_type=enum(ue.MaterialVectorCoordTransformSource,"TRANSFORMSOURCE_TANGENT"),
                  transform_type=enum(ue.MaterialVectorCoordTransform,"TRANSFORM_WORLD"))
        _connect(lib,normal,"RGB",norm,"")
        inputs={"Pigment":(base,"RGB"),"SurfaceWS":(norm,""),"Packed":(orm,"RGB"),
                "EyeDir":(node(ue.MaterialExpressionCameraVectorWS,-818,61),""),"Cycle":daylight()}
        if title=="Armor":
            inputs["Baked"]=(node(coord,-843,726,coordinate_index=1),"")
            inputs["Roles"]=(node(coord,-843,913,coordinate_index=2),"")
            shader=(kit/"armor_light.hlsl").read_text(encoding="utf8")
        elif not pot:
            inputs.update({"Signal":(image("Signal","COLOR",401),"RGB"),
                           "Place":(node(ue.MaterialExpressionWorldPosition,-841,331),""),
                           "Baked":(node(coord,-843,961,coordinate_index=1),""),
                           "Roles":(node(coord,-843,1131,coordinate_index=2),"")})
            for i,name in enumerate(("Night","Greenhouse","Opened")):
                inputs[name]=(node(ue.MaterialExpressionScalarParameter,-818,1333+i*182,parameter_name=name,
                                   default_value=0.),"")
            shader=(kit/"room_light.hlsl").read_text(encoding="utf8")
        else:
            shader="""float3 n=normalize(SurfaceWS);
float key=saturate(dot(n,normalize(float3(-.32,-.52,.88))));
float glint=1.0-saturate(dot(n,normalize(EyeDir)));
float3 light=float3(.54,.61,.58)+key*float3(.61,.48,.39);
float3 pot=Pigment*light*(.48+.52*Packed.r)+glint*glint*(1.0-Packed.g)*float3(.09,.11,.07);
return pot*lerp(float3(.39,.54,.74),float3(1.,1.,1.),saturate(Cycle));"""
        lit_output(inputs,shader,{"Pot":"盆栽补光","Armor":"重甲烤漆与检修灯反射"}.get(title,"舱室灯板与环境色"))
    lib.recompile_material(mat)
    persist(mat)
    log["材质"][title]=mat.get_path_name()
    return mat


def mesh(name,entry,mat):
    opts=set_values(ue.FbxImportUI(),automated_import_should_detect_type=False,import_as_skeletal=False,
                    import_mesh=True,import_materials=False,import_textures=False,import_animations=False,
                    mesh_type_to_import=enum(ue.FBXImportType,"FBXIT_STATIC_MESH"))
    cfg=opts.get_editor_property("static_mesh_import_data")
    set_values(cfg,auto_generate_collision=False,combine_meshes=True,build_nanite=False,
               import_mesh_lods=False,convert_scene=True,convert_scene_unit=True,force_front_x_axis=False,
               generate_lightmap_u_vs=False,remove_degenerates=False,
               normal_import_method=enum(ue.FBXNormalImportMethod,"FBXNIM_IMPORT_NORMALS"))
    asset="SM_CR_"+name
    if only and name not in only:
        body=REGISTRY.load_asset(folder+"/"+asset)
    else:
        body=import_file(src/"Mesh"/entry["文件"],asset,opts)
        settings=sub.get_lod_build_settings(body,0)
        set_values(settings,generate_lightmap_u_vs=False,recompute_normals=False,recompute_tangents=True,
                   remove_degenerates=False,use_full_precision_u_vs=True)
        sub.set_lod_build_settings(body,0,settings)
        body.set_material(0,mat)
        persist(body)
    require(body and body.get_num_lods()==1,"网格加载异常 "+name)
    require(len(body.get_editor_property("static_materials"))==1,"材质槽数异常 "+name)
    box=body.get_bounding_box()
    report={"三角形":body.get_num_triangles(0),"顶点":body.get_num_vertices(0),
            "UV":sub.get_num_uv_channels(body,0),"小端厘米":list(box.min.to_tuple()),"大端厘米":list(box.max.to_tuple()),
            "材质":body.get_material(0).get_path_name()}
    log["网格"][name]=report
    ue.log("装配网格 "+name+" "+str(report))
    require(report["三角形"]==entry["三角形"],"三角形数变化 "+name)
    require(report["UV"]==entry["UV通道"],"UV 丢失 "+name)
    require(report["材质"]==mat.get_path_name(),"材质不符 "+name)
    for end,point in [("小端厘米","最小米"),("大端厘米","最大米")]:
        diff=max(abs(x-100*y) for x,y in zip(report[end],entry[point]))
        require(diff<.12,f"导入坐标差异 {name} {end} {diff:.3f} 厘米")


def run():
    tex=textures()
    mats={}
    for title in ("Sea","Planet","Pot","Finish","Armor","Bay"):
        key="M_CR_"+title
        if only and key not in only:
            mat=REGISTRY.load_asset(folder+"/"+key)
            require(mat,"装配材质缺失 "+key)
            log["材质"][title]=mat.get_path_name()
        else:
            mat=surface(title,tex)
        mats[title]=mat
    for k,entry in spec["网格"].items():
        mesh(k,entry,mats[entry["材质"]])
    log["通过"]=True


try:
    run()
except Exception:
    log["错误"]=traceback.format_exc()
    ue.log_error(log["错误"])
    raise
finally:
    (dest/"完成.json").write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding="utf8")
