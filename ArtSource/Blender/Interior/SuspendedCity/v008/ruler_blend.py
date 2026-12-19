"""在独立空文件真导入标定样件。测实际导入结果，检查左转 90°后的装配。"""
import sys,bpy,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from decode import *
from mathutils import Vector as V,Matrix
folder,tag=sys.argv[sys.argv.index('--')+1:]
base=BIN if folder=='Final' else EV/folder
target=SRC/(tag+'.blend')
if not bpy.app.background or bpy.data.filepath or target.exists():raise RuntimeError('必须使用新文件名及独立空进程')
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
S.unit_settings.system='METRIC'
S.unit_settings.scale_length=1
path=base/'Meshes/SM_SC_Measure.glb'
doc,arrays,images=read_glb(path)
print('原始结构',errors(*arrays[0]),flush=True)
bpy.ops.import_scene.gltf(filepath=str(path),merge_vertices=False,import_shading='NORMALS',import_pack_images=True)
ob=next(o for o in S.objects if o.type=='MESH')
copy=ob.copy()
copy.name='Check_Turn90'
S.collection.objects.link(copy)
copy.matrix_world=Matrix.Translation((9,0,0))@Matrix.Rotation(radians(90),4,'Z')@ob.matrix_world
bpy.context.view_layer.update()
mesh=ob.data
p=np.array([list(ob.matrix_world@v.co)for v in mesh.vertices])
p2=np.array([list(copy.matrix_world@v.co)for v in mesh.vertices])
cal={}
for name,point in [('X',(2,0,0)),('Y',(0,4,0)),('Z',(0,0,1.7)),('Door',(1.37,2.284,.014)),('Sill',(2.82,3.39,1.02)),('BoxLo',(1,1,0)),('BoxHi',(2,2,1))]:
    rot=np.array([9-point[1],point[0],point[2]])
    cal[name]={'原位误差米':float(np.linalg.norm(p-point,axis=1).min()),'转90度误差米':float(np.linalg.norm(p2-rot,axis=1).min()),'约定局部厘米':[100*point[1],100*point[0],100*point[2]]}
assert max(max(t['原位误差米'],t['转90度误差米']) for t in cal.values())<.01
cube=p[(p[:,0]>=.99999)&(p[:,0]<=2.00001)&(p[:,1]>=.99999)&(p[:,1]<=2.00001)]
dims=(cube.max(axis=0)-cube.min(axis=0)).tolist()
assert np.allclose(dims,[1,1,1])
print('实物尺寸',dims,'两组顶点',len(p),'UV',list(mesh.uv_layers.keys()),'颜色',list(mesh.color_attributes.keys()),flush=True)
mesh.calc_tangents(uvmap=mesh.uv_layers[0].name)
print('装配旋转后误差',cal['Door'],flush=True)
rec(EV/(tag+'.json'),{'标尺':sha(path),'软件':bpy.app.version_string,'1米立方体':dims,'实际导入误差':cal,'同网格':copy.data==ob.data,'材质槽':list(mesh.materials.keys()),'UV':list(mesh.uv_layers.keys()),'顶点色':list(mesh.color_attributes.keys()),'校验':errors(*arrays[0]),'注意':'厘米坐标是候选换算，UE 尚未执行。'})
def aim(o,a,b):
    o.location=a
    o.rotation_euler=(V(b)-V(a)).to_track_quat('-Z','Y').to_euler()
def camera(name,eye,goal,lens):
    cam=bpy.data.cameras.new(name)
    cam.lens=lens
    o=bpy.data.objects.new('Cam_'+name,cam)
    S.collection.objects.link(o)
    aim(o,eye,goal)
    return o
def area(name,at,to,energy,size):
    d=bpy.data.lights.new(name,'AREA')
    d.energy=energy
    d.size=size
    obj=bpy.data.objects.new(name,d)
    S.collection.objects.link(obj)
    aim(obj,at,to)
area('Key',(3,-2,7),(2,2,1),538,4)
area('Bounce',(8,5,9),(4,1,0),837,5)
S.world=bpy.data.worlds.new('Studio')
S.world.color=(.097,.124,.145)
S.render.engine='CYCLES'
S.render.threads_mode='FIXED'
S.render.threads=3
S.cycles.samples=6
S.cycles.use_denoising=True
S.render.resolution_x=1280
S.render.resolution_y=720
S.render.resolution_percentage=100
a=camera('Scale',(6.1,-11.1,6.39),(4.25,1.72,.96),46)
b=camera('Normal',(2.75,-.91,.935),(2.94,1.07,.73),45)
c=camera('Turn',(12.95,-3.28,5.4),(7.26,1.25,.71),51)
S.camera=a
S.render.filepath='//SC_Ruler.png'
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
dst=EV/tag
dst.mkdir(exist_ok=False)
for cam in [a,b,c]:
    S.camera=cam
    S.render.filepath=str(dst/(cam.name[4:]+'.png'))
    bpy.ops.render.render(write_still=True)