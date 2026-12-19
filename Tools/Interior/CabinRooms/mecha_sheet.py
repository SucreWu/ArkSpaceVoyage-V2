"""从打包前使用的机甲网格生成同尺度四视图，不更改建模源文件。"""
from math import radians
import os
from pathlib import Path
import bpy
from mathutils import Vector

source=Path(os.environ["ROOM_ART"])/"SuspendedRooms.blend"
root=Path(os.environ["ROOM_SAVE"])
dest=root/os.environ.get("ROOM_SHEET","MechaSheet01")
dest.mkdir(exist_ok=False)
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
mesh=bpy.data.meshes["SM_CR_Rig"]
mesh.calc_loop_triangles()
height=max(v.co.z for v in mesh.vertices)-min(v.co.z for v in mesh.vertices)
assert abs(height-209.3)<.02
scene=bpy.data.scenes.new("人形机甲四视图")
bpy.context.window.scene=scene
scene.unit_settings.system="METRIC"
scene.unit_settings.scale_length=.01
scene.unit_settings.length_unit="METERS"
scene.render.engine="CYCLES"
scene.render.resolution_x=int(os.getenv("ROOM_SHEET_WIDTH","3520"))
scene.render.resolution_y=round(scene.render.resolution_x*.498)
scene.render.resolution_percentage=100
scene.render.threads_mode="FIXED"
scene.render.threads=6
scene.cycles.samples=int(os.getenv("ROOM_SHEET_SAMPLES","96"))
scene.cycles.use_denoising=True
scene.cycles.denoiser="OPENIMAGEDENOISE"
scene.render.filter_size=1.05
scene.view_settings.look="AgX - Medium High Contrast"
scene.cycles.max_bounces=3
scene.view_settings.exposure=-.8
scene.world=bpy.data.worlds.new("检视环境")
scene.world.color=(.064,.069,.083)
camera=bpy.data.cameras.new("正交投影")
camera.type="ORTHO"
camera.ortho_scale=569
camera.clip_start=1.
camera.clip_end=2500
eye=bpy.data.objects.new("检修位",camera)
scene.collection.objects.link(eye)
scene.camera=eye
eye.location=(-670,0,105.5)
eye.rotation_euler=Vector((1,0,0)).to_track_quat("-Z","Y").to_euler()

def make_material(name,col):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    nodes.clear()
    emit=nodes.new("ShaderNodeEmission")
    output=nodes.new("ShaderNodeOutputMaterial")
    emit.inputs["Color"].default_value=(*col,1)
    mat.node_tree.links.new(emit.outputs[0],output.inputs[0])
    return mat

bg=make_material("背景",(.018,.035,.055))
grid=make_material("背板刻度",(.029,.056,.083))
axis=make_material("基准",(.088,.178,.236))
caption=make_material("标字",(.94,1.21,1.33))
muted=make_material("刻度字",(.44,.69,.81))
accent=make_material("海青",(.119,1.29,1.09))
amber=make_material("点位", (1.56,.74,.21))
fontpath=Path(os.environ["UE_ROOT"])/"Engine/Content/Slate/Fonts/DroidSansFallback.ttf"
font=bpy.data.fonts.load(str(fontpath))
fnum=bpy.data.fonts.load(str(fontpath.with_name("Roboto-Bold.ttf")))
def attach(label,data,material):
    obj=bpy.data.objects.new(label,data)
    scene.collection.objects.link(obj)
    data.materials.append(material)
    obj.visible_shadow=False
    obj.visible_glossy=False
    obj.visible_diffuse=False
    return obj

def bar(y,z,w,h,mat,x=85):
    data=bpy.data.meshes.new("刻度")
    data.from_pydata([(x,y+w*.5,z-h*.5),(x,y-w*.5,z-h*.5),(x,y-w*.5,z+h*.5),(x,y+w*.5,z+h*.5)],[],[(0,1,2,3)])
    attach("刻线",data,mat)

def label(text,y,z,size,mat=caption,align="CENTER",letter=False):
    data=bpy.data.curves.new("图注","FONT")
    data.font=fnum if letter else font
    data.body=text
    data.align_x=align
    data.align_y="CENTER"
    data.size=size
    obj=attach(text,data,mat)
    obj.location=(-58,y,z)
    obj.rotation_euler=Vector((-1,0,0)).to_track_quat("Z","Y").to_euler()

bar(0,105,600,320,bg,93)
for i in range(22):
    z=i*10
    major=i%5==0
    if major:
        bar(-4,z,537,.135 if i else .28,grid if i else axis)
        label(str(z),267,z,5.35,muted,"RIGHT",True)
    bar(261,z,4 if major else 2,.2,axis,79)
bar(261,height,6,.4,amber,78)
bar(-6,height,528,.16,axis,84)
bar(272,229.6,2.2,9.8,accent,78)
label("悬海城    /    潮卫    ·    重型检修甲",265,229.8,9.3,caption,"LEFT")
label(f"高度  {height:.1f}  厘米     /     {len(mesh.loop_triangles):,}  个三角形",-266,230,6.5,muted,"RIGHT")
label("厘米",267,215.6,4.9,muted)
for i,(yaw,y,txt) in enumerate([(0,190,"正面"),(38,46,"斜前方"),(90,-64,"侧面"),(180,-188,"背面")]):
    obj=bpy.data.objects.new("检修位"+txt,mesh)
    scene.collection.objects.link(obj)
    obj.rotation_euler.z=radians(yaw)
    scene.view_layers[0].update()
    ys=[(obj.matrix_world @ v.co).y for v in mesh.vertices]
    obj.location.y=y-(max(ys)+min(ys))*.5
    obj.visible_shadow=True
    bar(y,0,19,.48,accent,76)
    label(txt,y,-14,7.2)
    label(str(yaw)+"°",y,-23.4,5.3,muted,"CENTER",True)

def lamp(name,xyz,energy,w,h,rgb,target=(0,0,117)):
    data=bpy.data.lights.new(name,"AREA")
    data.shape="RECTANGLE"
    data.energy=energy*3850
    data.size=w
    data.size_y=h
    data.color=rgb
    light=bpy.data.objects.new(name,data)
    scene.collection.objects.link(light)
    light.location=xyz
    light.rotation_euler=(Vector(target)-Vector(xyz)).to_track_quat("-Z","Y").to_euler()

lamp("上方柔光",(-198,96,312),1280,476,78,(1,.875,.739))
lamp("面部补光",(-173,-267,148),179,54,249,(.681,.836,1))
lamp("冷色侧光",(67,-56,244),1290,591,56,(.518,.955,1))
lamp("左侧勾边",(-25,383,161),633,52,262,(.62,.804,1))
lamp("地面反光",(-60,0,-45),172,460,107,(.59,.758,.879))
lamp("下缘补光",(-147,8,28),82,388,42,(.92,.75,.65))
lamp("右侧勾边",(64,-354,156),650,46,302,(1,.84,.64))
lamp("主光带",(-176,324,142),285,43,231,(1,.813,.68))
scene.render.image_settings.file_format="PNG"
scene.render.filepath=str(dest/"机甲四视图.png")
print("同一网格的四个实例，三角形",len(mesh.loop_triangles),"总高厘米",round(height,2),flush=True)
bpy.ops.render.render(write_still=True)
