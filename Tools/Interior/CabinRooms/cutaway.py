"""从实际装配场景生成正交剖视图。裁切、底板和布光只用于这次渲染，不写回源文件。"""
from pathlib import Path
import os,math
import bpy
import bmesh
from mathutils import Vector

out=Path(os.environ["ROOM_SAVE"])/os.getenv("ROOM_CUT","Cut01")
out.mkdir(exist_ok=False,parents=True)
src=Path(os.environ["ROOM_ART"])/"SuspendedRooms.blend"
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
names={"Suit":"机甲实验室","Med":"医疗室","Gym":"健身房","Command":"作战指挥室","Annex":"值班室与生态室"}


def section(obj,annex):
    # 从共享网格取副本，切开舱顶及近侧墙板，并去掉遮挡作物的架顶。
    obj.data=obj.data.copy()
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    planes=[((0,0,329),(0,0,1)),((0,-422,0),(0,-1,0))] if annex else [
        ((0,0,280),(0,0,1)),((-210,0,0),(-1,0,0)),((0,262,0),(0,1,0))]
    if obj.data.name.startswith("SM_CR_Rack"):
        planes=[((0,0,278),(0,0,1))]
    for origin,normal in planes:
        bmesh.ops.bisect_plane(mesh,geom=list(mesh.verts)+list(mesh.edges)+list(mesh.faces),
                               plane_co=origin,plane_no=normal,clear_outer=True,dist=.001)
    mesh.to_mesh(obj.data)
    obj.data.update()
    mesh.free()


def lamp(scene,name,xyz,energy,width,height,tint,target):
    src=bpy.data.lights.new(name,"AREA")
    src.shape="RECTANGLE"
    src.energy=energy*10000
    src.size=width
    src.size_y=height
    src.color=tint
    lamp=bpy.data.objects.new(name,src)
    scene.collection.objects.link(lamp)
    lamp.location=xyz
    lamp.rotation_euler=(Vector(target)-Vector(xyz)).to_track_quat("-Z","Y").to_euler()


def plate(scene,key,center,radius,z,color):
    x,y=center
    w,h=radius
    m=bpy.data.materials.new(key)
    m.use_nodes=True
    q=m.node_tree.nodes.get("Principled BSDF")
    q.inputs["Base Color"].default_value=(*color,1)
    q.inputs["Roughness"].default_value=.82
    d=bpy.data.meshes.new(key)
    d.from_pydata([(x+sx*w,y+sy*h,z+sz) for sz in (-14,0) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))],[],
                  [(4,5,6,7),(3,2,1,0)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)])
    d.materials.append(m)
    ob=bpy.data.objects.new(key,d)
    scene.collection.objects.link(ob)
    b=ob.modifiers.new("侧边倒角","BEVEL")
    b.segments=2
    b.width=1.6
    return ob


def render(key):
    annex=key=="Annex"
    scene=bpy.data.scenes[names[key]]
    bpy.context.window.scene=scene
    used=[]
    hull=0
    for ob in list(scene.objects):
        if ob.type=="LIGHT":
            ob.hide_render=True
        if ob.type!="MESH":
            continue
        label=ob.data.name
        if any(label.startswith("SM_CR_"+name) for name in ("Sea","Water","Orbit","Planet")):
            ob.hide_render=True
            continue
        if label.startswith("SM_CR_"+("Annex" if annex else "Shell")):
            section(ob,annex)
            hull+=1
        if annex and label.startswith("SM_CR_Rack"):
            section(ob,annex)
        used.append(ob)
    if hull!=1:
        raise ValueError("舱壳识别失败")
    print("剖视图",key,"保留部件",len(used),flush=True)
    scene.world.color=(.26,.32,.39)
    cx=200 if annex else 0
    cols=(-365,221,831) if annex else (0,)
    for x in cols:
        lamp(scene,"舱顶柔光",(x-72,70,614),1460 if annex else 2450,469,574,(1,.92,.83),(x,0,0))
        lamp(scene,"冷补光",(x-211,-472,321),540 if annex else 920,362,416,(.61,.824,1),(x,0,92))
    lamp(scene,"海光",(cx+325,452,523),900 if annex else 1140,824,355,(.48,1,.96),(cx,0,132))
    platform=plate(scene,"展示剖面",(cx,42 if annex else 0),(1012,468) if annex else (278,329),-6.66,(.048,.10,.12))
    used.append(platform)
    plate(scene,"背景",(cx,0),(6000,6000),-22,(.018,.046,.065))
    scene.render.engine="CYCLES"
    scene.cycles.samples=int(os.getenv("ROOM_CUT_SAMPLES","36"))
    scene.cycles.use_denoising=True
    scene.cycles.denoiser="OPENIMAGEDENOISE"
    scene.cycles.max_bounces=4
    scene.render.threads_mode="FIXED"
    scene.render.threads=6
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    scene.view_settings.exposure=-.51 if annex else -.31
    width=int(os.getenv("ROOM_CUT_PIXELS","1800"))
    scene.render.resolution_x=round(width*1.5) if annex else width
    scene.render.resolution_y=round(width*.87 if annex else width*.859)
    scene.render.resolution_percentage=100
    cam=scene.camera
    cam.data.type="ORTHO"
    cam.data.clip_start=1
    cam.data.clip_end=18000
    direction=Vector((.34,1,-1.36)) if annex else Vector((1,-.54,-.88))
    view=direction.normalized()
    rot=view.to_track_quat("-Z","Y")
    cam.rotation_euler=rot.to_euler()
    scene.view_layers[0].update()
    bounds=[]
    for ob in used:
        tm=rot.inverted().to_matrix().to_4x4()@ob.matrix_world
        bounds.extend(tm@v.co for v in ob.data.vertices)
    x0,x1=min(p.x for p in bounds),max(p.x for p in bounds)
    y0,y1=min(p.y for p in bounds),max(p.y for p in bounds)
    scale=scene.render.resolution_x/scene.render.resolution_y
    cam.location=rot@Vector(((x0+x1)/2,(y0+y1)/2,5000))
    cam.data.ortho_scale=1.09*max(x1-x0,scale*(y1-y0))
    scene.render.filepath=str(out/(key+".png"))
    scene.render.image_settings.file_format="PNG"
    bpy.ops.render.render(write_still=True,scene=scene.name)


for name in os.getenv("ROOM_CUT_VIEWS",",".join(names)).split(","):
    render(name)
