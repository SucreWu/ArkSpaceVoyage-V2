"""在原创 Blender 工程中接好三张工作贴图，回读成品并检查灯罩净空和相邻叶冠。"""
from pathlib import Path
import json
import os
import bpy
from mathutils.bvhtree import BVHTree

folder=Path(os.environ["ARK_REFIT_ART"])
work=Path(os.environ["ARK_REFIT_STAGE"])
project=folder/"D08_Hydro.blend"
bpy.ops.wm.open_mainfile(filepath=str(project),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
mat=bpy.data.materials['HydroAtlas']
mat.use_nodes=True
nodes=mat.node_tree.nodes
links=mat.node_tree.links
nodes.clear()


def node(kind,x,y,label):
    n=nodes.new("ShaderNode"+kind)
    n.location=(x,y)
    n.label=label
    return n


def link(a,pin,b,key):
    links.new(a.outputs[pin],b.inputs[key])


uv=node("UVMap",-1170,330,"共用图集")
uv.uv_map="UVMap"
def texture(key,y,caption):
    t=node("TexImage",-940,y,caption)
    t.image=bpy.data.images.load(str(folder/"Unreal"/("T_Hydro"+key+".png")),check_existing=True)
    t.image.colorspace_settings.name="sRGB" if key=="BaseColor" else "Non-Color"
    t.image.pack()
    t.image.filepath="//Unreal/T_Hydro"+key+".png"
    t.extension="EXTEND"
    link(uv,0,t,0)
    return t


base=texture("BaseColor",665,"表面颜色")
norm=texture("Normal",280,"切线法线，UE 使用负 Y")
orm=texture("ORM",-146,"遮蔽、粗糙度与金属度")
parts=node("SeparateColor",-590,147,"拆分法线")
parts.mode="RGB"
flip=node("Math",-403,28,"预览翻转绿通道")
flip.operation="SUBTRACT"
flip.inputs[0].default_value=1
join=node("CombineColor",-207,178,"合成正 Y 法线")
join.mode="RGB"
link(norm,0,parts,0)
link(parts,1,flip,1)
link(parts,0,join,0)
link(flip,0,join,1)
link(parts,2,join,2)
n=node("NormalMap",15,205,"预览切线空间")
n.uv_map="UVMap"
link(join,0,n,"Color")
channels=node("SeparateColor",-549,-278,"材质参数")
channels.mode="RGB"
link(orm,0,channels,0)
ao=node("MixRGB",-195,597,"仅为作者预览叠加遮蔽")
ao.blend_type='MULTIPLY'
ao.inputs[0].default_value=.54
link(base,0,ao,1)
link(channels,0,ao,2)
bsdf=node("BsdfPrincipled",284,508,"制作视图，最终照明在 UE 中计算")
out=node("OutputMaterial",665,518,"预览输出")
link(ao,0,bsdf,'Base Color')
link(channels,1,bsdf,"Roughness")
link(channels,2,bsdf,"Metallic")
link(n,0,bsdf,"Normal")
link(bsdf,0,out,0)
bpy.context.view_layer.update()
for space in (a.spaces.active for screen in bpy.data.screens for a in screen.areas if a.type=='VIEW_3D'):
    space.region_3d.view_distance=361
    space.region_3d.view_location=(0,0,-12)
    space.region_3d.view_rotation=(.804,.573,.090,.122)
    space.clip_end=33000
    space.shading.color_type='TEXTURE'
bpy.ops.wm.save_as_mainfile(filepath=str(project),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(project),load_ui=False)
bpy.context.view_layer.update()
plants=sorted([o for o in bpy.data.objects if o.name.startswith("定植_")],key=lambda o:o.name)
assert len(plants)==9
assert all(i.packed_file for i in bpy.data.images if i.name.startswith('T_Hydro'))
assert len([i for i in bpy.data.images if i.name.startswith('T_Hydro')])==3
assert len([m for m in bpy.data.meshes if m.name.startswith("SM_Hydro")])==12


def points(ob):
    return [ob.matrix_world@v.co for v in ob.data.vertices]


def build(ob):
    ob.data.calc_loop_triangles()
    return BVHTree.FromPolygons(points(ob),[tuple(t.vertices) for t in ob.data.loop_triangles],all_triangles=True)


top=min(v.z for v in points(bpy.data.objects['SM_HydroTray_L0']) if v.z>63)
trees=[build(o) for o in plants]
hits=[]
for i,a in enumerate(trees):
    for j in range(i+1,len(trees)):
        count=len(a.overlap(trees[j]))
        if count:
            hits.append((plants[i].name,plants[j].name,count))
rows=[]
for ob in plants:
    pos=points(ob)
    high=max(v.z for v in pos)
    rows.append({"植株":ob.name,"网格":ob.data.name,"最高点厘米":round(high,3),
                 "距灯罩最小高度差厘米":round(top-high,3),"叶缘离架中心最大横距厘米":round(max(abs(v.y) for v in pos),3)})
info={"叶冠":rows,"相邻植株相交对":hits,"最近灯罩厘米":min(e["距灯罩最小高度差厘米"] for e in rows),
      "内嵌图集":3,"工艺源":"Blender 4.5.16，UE 贴图使用 DirectX 法线，工程内预览单独翻转绿色通道。"}
(work/"几何净空.json").write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf-8")
print("灯罩最小净空",info['最近灯罩厘米'],"厘米，相交对",hits)
assert not hits and info["最近灯罩厘米"]>0

