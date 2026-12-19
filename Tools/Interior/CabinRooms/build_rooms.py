"""在 Blender 后台构建六个独立场景。统一图集和网格数据只存一套，FBX 保留三个 UV 通道。"""
import os
import sys

sys.path.insert(0,os.environ["ROOM_KIT"])
import bpy
import bmesh
import annex
import bake
import cabin
import clinic
import command
import fitness
import mecha
import vista
from parts import *

HYDRO=Path(os.environ["ARK_REFIT_ART"])
ZERO=(0,0,0)
RACKS=[(2.50+3.25*i,2.38*s,0) for i in range(3) for s in (-1,1)]
NAMES=["Suit","Med","Gym","Command","Annex","Vista"]
LABELS=["机甲实验室","医疗室","健身房","作战指挥室","值班室与生态室","悬海观测室"]
ASSETS={}
GEOS={}
REPORT={}


def panorama(g,width,height,depth,center,angle):
    # 远景围成带翻边的弧面，近窗侧望仍有覆盖。近景框架完全由舱壳承载。
    with g.at(center,rot=(0,0,angle)):
        seq=[]
        for i in range(25):
            t=(i-12)/12
            x=depth*(1-.38*t*t)
            seq.append((x,width*t*.5,.045+.91*i/24))
        seq=[(0,-width*.5,.003)]+seq+[(0,width*.5,.997)]
        for (x,y,u),(x2,y2,u2) in zip(seq,seq[1:]):
            for j in (-1,0,1):
                if j==0:
                    a,b=-height*.5,height*.5
                    z,z2=.048,.952
                    quad=[(x,y,a),(x,y,b),(x2,y2,b),(x2,y2,a)]
                elif j>0:
                    b=height*.5
                    z,z2=.952,.996
                    quad=[(x,y,b),(0,y,b*1.05),(0,y2,b*1.05),(x2,y2,b)]
                else:
                    a=-height*.5
                    z,z2=.004,.048
                    quad=[(0,y,a*1.05),(x,y,a),(x2,y2,a),(0,y2,a*1.05)]
                if j and abs(y-y2)<.0001:
                    continue
                g.face(g.add(quad),"sky",[(u,z),(u,z2),(u2,z2),(u2,z)])


def shell_kit():
    def part(name,func,*args):
        g=Geo(name)
        func(g,*args)
        GEOS[name]=g
    part("Shell",cabin.interior)
    part("Rig",mecha.rig)
    part("Turntable",mecha.turntable)
    part("Halo",mecha.halo)
    part("Suit",mecha.cradle)
    part("Vista",vista.room)
    part("Bay",vista.bay)
    part("Tram",vista.tram)
    part("Med",clinic.bed)
    part("Scanner",clinic.scanner)
    for pt in GEOS["Scanner"].v:
        pt.y*=.951
    part("Gym",fitness.gym)
    part("Belt",fitness.belt)
    part("Command",command.command)
    part("Globe",command.globe)
    part("Rack",annex.rack)
    part("GateL",annex.leaf,-1)
    part("GateR",annex.leaf,1)
    part("Desk",annex.desk)
    part("Annex",annex.enclosure)
    part("Water",annex.glass_roof)
    part("Sea",panorama,11.2,5.46,3.62,(0,-3.305,1.61),-90)
    part("Orbit",panorama,11.2,5.46,3.62,(0,-3.305,1.61),-90)
    part("Planet",panorama,12.3,5.95,4.26,(12.212,0,2.143),0)


def new_mat(name,base,screen=False,sky=False,armor=False):
    material=bpy.data.materials.new(name)
    material.use_nodes=True
    nodes=material.node_tree.nodes
    connect=material.node_tree.links.new
    nodes.clear()
    def node(kind,x,y):
        n=nodes.new("ShaderNode"+kind)
        n.location=(x,y)
        return n
    def img(p,x,y):
        n=node("TexImage",x,y)
        n.image=bpy.data.images.load(str(p),check_existing=True)
        return n
    out=node("OutputMaterial",690,0)
    paint=img(base,-1010,235)
    if sky:
        emit=node("Emission",323,0)
        connect(paint.outputs[0],emit.inputs[0])
        connect(emit.outputs[0],out.inputs[0])
    else:
        surface=node("BsdfPrincipled",270,40)
        surface.inputs["Roughness"].default_value=.418
        if screen:

            uv=node("UVMap",-1302,-580)
            uv.uv_map="Signal"
            sep=node("SeparateXYZ",-1014,-580)
            connect(uv.outputs[0],sep.inputs[0])
            comp=node("Math",-735,-486)
            comp.operation="COMPARE"
            comp.inputs[1].default_value=0
            comp.inputs[2].default_value=.1
            connect(sep.outputs[1],comp.inputs[0])
            mix=node("MixRGB",-435,-62)
            connect(comp.outputs[0],mix.inputs[0])
            if armor:
                # 青黑底漆共用舱板图集，清漆的光泽单独指定。金属拉丝使用原始线性数据。
                for index,color in ((1,(.87,.78,.71)),(2,(.48,1.55,1.19))):
                    tint=node("VectorMath",-706,420-index*180)
                    tint.operation="MULTIPLY"
                    connect(paint.outputs[0],tint.inputs[0])
                    tint.inputs[1].default_value=color
                    connect(tint.outputs[0],mix.inputs[index])
                shell=node("Math",0,276)
                shell.operation="MULTIPLY"
                shell.inputs[1].default_value=.315
                connect(comp.outputs[0],shell.inputs[0])
                connect(shell.outputs[0],surface.inputs["Coat Weight"])
                surface.inputs["Coat Roughness"].default_value=.18
                grain=img(ART/"Coating"/"export"/"model_nor.png",-1010,-931)
                grain.image.colorspace_settings.name="Non-Color"
                normal=node("NormalMap",-227,-901)
                normal.inputs["Strength"].default_value=.18
                connect(grain.outputs[0],normal.inputs["Color"])
                connect(normal.outputs[0],surface.inputs["Normal"])
            else:
                display=img(ART/"T_RoomSignals.png",-1010,-122)
                connect(paint.outputs[0],mix.inputs[1])
                connect(display.outputs[0],mix.inputs[2])
            strength=node("Math",-402,-488)
            strength.operation="ADD"
            connect(sep.outputs[0],strength.inputs[0])
            if not armor:
                connect(comp.outputs[0],strength.inputs[1])
            else:
                strength.inputs[1].default_value=0.
            connect(mix.outputs[0],surface.inputs["Base Color"])
            connect(mix.outputs[0],surface.inputs["Emission Color"])
            connect(strength.outputs[0],surface.inputs["Emission Strength"])
            orm=img(ART/"Coating"/"export"/"model_orm.png",-994,592)
            orm.image.colorspace_settings.name="Non-Color"
            channels=node("SeparateColor",-621,591)
            connect(orm.outputs[0],channels.inputs[0])
            connect(channels.outputs[1],surface.inputs["Roughness"])
            connect(channels.outputs[2],surface.inputs["Metallic"])
        else:
            connect(paint.outputs[0],surface.inputs["Base Color"])
        connect(surface.outputs[0],out.inputs[0])
    return material


def potted(mat):
    # 保持原植物的 UV 和切线方向，简化的只是手机端副本。
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.obj_import(filepath=str(ART/"PlanterPaint"/"model.obj"),forward_axis="NEGATIVE_Z",up_axis="Y")
    obj=bpy.context.selected_objects[0]
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    obj.name="SM_CR_Pot"
    obj.data.name=obj.name
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for poly in obj.data.polygons:
        poly.material_index=0
    # 合并绘制副本 UV 分缝处的重复顶点，降面后再核对叶片连通性。
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000005)
    bm.to_mesh(obj.data)
    bm.free()
    mod=obj.modifiers.new("移动端减面","DECIMATE")
    mod.ratio=.078
    mod.use_collapse_triangulate=True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    mesh=obj.data
    z=min(v.co.z for v in mesh.vertices)
    scale=35.06/(max(v.co.z for v in mesh.vertices)-z)
    for v in mesh.vertices:
        v.co=(v.co-Vector((0,0,z)))*scale
    mesh.update()
    if not mesh.uv_layers:
        raise ValueError("盆栽 UV 丢失")
    return obj


def placement():
    common=[("Shell",ZERO)]
    result={
        "Suit":common+[("Sea",ZERO),("Suit",ZERO),("Rig",mecha.AXLE),("Turntable",mecha.AXLE),("Halo",(2.004,-.868,1.256))],
        "Vista":[("Vista",ZERO),("Bay",ZERO),("Tram",(6.64,0,.485))],
        "Med":common+[("Sea",ZERO),("Med",ZERO),("Scanner",(1.132,-.869,0))],
        "Gym":common+[("Sea",ZERO),("Gym",ZERO),("Belt",ZERO)],
        "Command":common+[("Orbit",ZERO),("Command",ZERO),("Globe",(.788,-.766,1.394))],
        "Annex":[("Annex",ZERO),("Water",ZERO),("Planet",ZERO),("Sea",(-4,-1.999,0)),
                 ("GateL",(0,-.676,0)),("GateR",(0,.676,0)),("Pot",(-3.182,3.941,1.166))]+
                [("Desk",(-3.9,s*3.04,0)) for s in (-1,1)]+[("Rack",p) for p in RACKS]
    }
    return result


def plants():
    # 将布置同步写到 UE 装配清单。每架三层、每层两排五列。
    points=[]
    for rack,(rx,ry,h) in enumerate(RACKS):
        for tier in range(3):
            for side in (-1,1):
                for i in range(5):
                    k=len(points)
                    stage=(2 if (i+rack)%3 else 1) if tier==0 else ((1 if (i+rack+side)%3 else 2) if tier==1 else 0)
                    scale=.9+.045*((k*7+3)%6)
                    if stage==0:
                        scale+=.09
                    points.append([("Sprout","Leaf","Heart")[stage],
                                   [round(rx+(i-2)*.48,3),round(ry+side*.22,3),round(.733+.84*tier,3)],
                                   (k*137+rack*23)%360,round(scale,4)])
    return points


def hydro_assets():
    plant_names=["SM_Hydro"+key+"_L0" for key in ("Sprout","Leaf","Heart")]
    with bpy.data.libraries.load(str(HYDRO/"D08_Hydro.blend"),link=False) as (source,dest):
        dest.objects=plant_names
    mat=new_mat("M_Hydro",HYDRO/"Unreal"/"T_HydroBaseColor.png")
    for name,obj in zip(("Sprout","Leaf","Heart"),dest.objects):
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        ASSETS[name]=obj


def scene_output(name,title,items,points):
    scene=bpy.data.scenes.new(title)
    scene.unit_settings.system="METRIC"
    scene.unit_settings.scale_length=.01
    scene.unit_settings.length_unit="METERS"
    scene.render.resolution_x=1600
    scene.render.resolution_y=900
    scene.render.resolution_percentage=100
    scene.render.engine="CYCLES"
    scene.view_settings.exposure=-1
    scene.cycles.samples=20
    scene.render.image_settings.file_format="PNG"
    scene.world=bpy.data.worlds.new(title+"天光")
    scene.world.color=(.25,.31,.36)
    scene["说明"]="材质预览采用同一张图集，游戏以 UE 5.8 移动前向实际画面为准。长度以米显示。"
    def link(key,pos,yaw=0,scale=1):
        obj=bpy.data.objects.new(key,ASSETS[key].data)
        scene.collection.objects.link(obj)
        obj.location=(pos[0]*100,-pos[1]*100,pos[2]*100)
        obj.rotation_euler[2]=-radians(yaw)
        obj.scale=(scale,)*3
        return obj
    for key,pos in items:
        link(key,pos)
    if name=="Annex":
        for key,pos,yaw,size in points:
            link(key,pos,yaw,size)
    camera=bpy.data.cameras.new(title+"入口")
    eye=bpy.data.objects.new("入口视角",camera)
    scene.collection.objects.link(eye)
    scene.camera=eye
    eye.location=(-728,0,162) if name=="Annex" else (-224,0,162)
    eye.rotation_euler=Vector((1,0,-.045 if name=="Annex" else -.092)).to_track_quat("-Z","Y").to_euler()
    camera.angle=radians(92 if name=="Annex" else 88)
    camera.clip_start=2
    camera.clip_end=8000
    for x in ([-575,-197,204,581,904] if name=="Annex" else [-64,128]):
        light=bpy.data.lights.new("舱内漫射","AREA")
        light.energy=(220 if name=="Command" else 470)*10000
        light.shape="RECTANGLE"
        light.size=206
        light.size_y=319
        ob=bpy.data.objects.new("舱灯",light)
        ob.location=(x,0,382 if name=="Annex" else 279)
        scene.collection.objects.link(ob)
    return scene


def main():
    scene=bake.setup()
    scene.name="装配零件库"
    shell_kit()
    import subdivide
    for g in GEOS.values():
        # 观测室斜窗与长桥不沿坐标轴做平面内缩，避免拐角生成近共线三角面。
        if g.name!="Vista":
            subdivide.inset(g)
    p=placement()
    points=plants()
    if len(points)!=180:
        raise ValueError("杯位数有误")
    mats={"Finish":new_mat("M_CR_Finish",ART/"Coating"/"export"/"model_base.png",True),
          "Armor":new_mat("M_CR_Armor",ART/"Coating"/"export"/"model_base.png",True,armor=True),
          "Pot":new_mat("M_CR_Pot",ART/"PlanterPaint"/"export"/"model_base.png"),
          "Sea":new_mat("M_CR_Sea",ART/"T_SuspendedSea.png",sky=True),
          "Planet":new_mat("M_CR_Planet",ART/"T_OrbitalDawn.png",sky=True)}
    for name,g in GEOS.items():
        extra=[]
        if name in NAMES:
            for key,pos in p[name]:
                if key not in (name,"Orbit","Bay","Tram","Sea","Planet","Water","Pot","Halo","Belt"):
                    extra.append((GEOS[key],[pos]))
        key={"Rig":"Armor","Bay":"Bay","Sea":"Sea","Water":"Sea","Planet":"Planet","Orbit":"Planet"}.get(name,"Finish")
        obj=bake.prepare(g,mats["Sea" if key=="Bay" else key],extra)
        ASSETS[name]=obj
        REPORT[name]={**bake.export(obj),"材质":key}
    obj=potted(mats["Pot"])
    ASSETS["Pot"]=obj
    REPORT["Pot"]={**bake.export(obj),"材质":"Pot"}
    print("独立零件核对完成",len(ASSETS),flush=True)
    (ART/"装配.json").write_text(json.dumps({"网格":REPORT,"舱室":p,"作物":points},ensure_ascii=False,indent=2),encoding="utf8")
    hydro_assets()
    scenes=[scene_output(n,t,p[n],points) for n,t in zip(NAMES,LABELS)]
    # 源网格隐藏在独立的零件库中。场景实例共享数据，不会在空间中叠成一团。
    for key,obj in ASSETS.items():
        obj.hide_viewport=True
        obj.hide_render=True
    bpy.context.window.scene=scenes[0]
    for s in bpy.context.screen.areas:
        if s.type=="VIEW_3D":
            s.spaces.active.region_3d.view_perspective="CAMERA"
            s.spaces.active.clip_end=10000
            s.spaces.active.shading.color_type="TEXTURE"
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(ART/"SuspendedRooms.blend"),compress=True)
    print("装配原件与六个分场景已保存",flush=True)


if __name__=="__main__":
    main()
