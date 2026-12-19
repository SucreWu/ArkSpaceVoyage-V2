"""烘焙近距离遮蔽、灯板可见度和侧窗入射范围。每个可装配零件只写一个材质槽。"""
import time
import sys
import os
sys.path.insert(0,os.environ["ROOM_KIT"])

import bpy
from mathutils.bvhtree import BVHTree

from parts import *

QUICK = os.environ.get("ROOM_QUICK") == "1"


def uv0(g,ids,normal,mat):
    cell = FINISH.index(mat)
    axis=max(range(3),key=lambda i:abs(normal[i]))
    u,v=((1,2),(0,2),(1,0))[axis]
    seq = [(g.v[i][u],g.v[i][v]) for i in ids]
    a,b = [min(k[i] for k in seq) for i in (0,1)]
    w,h = [max(k[i] for k in seq) for i in (0,1)]
    # 大面使用单格内完整的金属拉丝，小面固定物理尺度，隔离相邻格的降采样。
    def coord(x,y):
        return ((cell%8+.122+.75*(x-a)/max(w-a,.135))/8,
                1-(cell//8+.101+.8*(h-y)/max(h-b,.202))/4)
    return [coord(x,y) for x,y in seq]


def lighting(g,extra):
    env = list(g.v)
    faces = list(g.f)
    for m,locations in extra:
        for pos in locations:
            i = len(env)
            env.extend(v+Vector(pos) for v in m.v)
            faces.extend([k+i for k in f] for f in m.f)
    trace = BVHTree.FromPolygons(env,faces)
    env_annex = g.name=="Annex"
    local = g.name in ("Tram","Turntable","Rack","GateL","GateR","Rig","Globe","Halo","Scanner","Belt")
    quality = 6 if QUICK else 20
    rays = [(sqrt((i+.5)/quality)*cos(i*2.39996),sqrt((i+.5)/quality)*sin(i*2.39996),
              sqrt(1-(i+.5)/quality)) for i in range(quality)]
    cache = {}
    basis = {}
    sun = Vector((.64,-.77,.85)).normalized()
    def bake(idx,n,m):
        tag=tuple(round(c,2) for c in n)
        key=(idx,tag)
        if key in cache:
            return cache[key]
        if tag not in basis:
            u=n.orthogonal().normalized()
            v=n.cross(u)
            basis[tag]=[u*i+v*j+n*k for i,j,k in rays]
        start=g.v[idx]+n*.0016
        z0 = start.z<.05 and n.z>.85
        d=1.08 if z0 else .426
        hits=[trace.ray_cast(start,r,d)[3] for r in basis[tag]]
        amb=1-sum((1-h/d)**1.33 for h in hits if h is not None)/quality
        amb=max(.25,amb)
        if m in ("slab","floor") and z0:
            # 窄嵌条紧贴地面，不让自身的边缘把两侧整块地板压黑。
            cover=sum(h is not None and h<.027 for h in hits)/quality
            amb=min(1,amb+.68*cover)
        if local:
            lux=.45+.43*max(0,n.z)
        else:
            ceiling=3.94 if env_annex else 2.791
            dx=round((start.x-1.55)/3.2)*3.2+1.55 if env_annex else (1.11 if start.x>-.02 else -1.17)
            lampx = (dx-.45,dx+.45)
            lampy = (-1.82,0,1.82) if env_annex else (-1.34,0,1.34)
            lux=0
            for x in lampx:
                for y in lampy:
                    r=Vector((x,y,ceiling))-start
                    le=r.length
                    r.normalize()
                    val=max(0,n.dot(r))
                    if val>0 and trace.ray_cast(start,r,max(.001,le-.012))[3] is None:
                        lux+=val/(1+.09*le*le)
            lux=min(1,lux*.282)
        # 关节、侧壁和压边保留阴影，地面另加柔化投影。
        if z0:
            amb*=.74+.26*lux
        if m in ("brass","titan","steel"):
            amb=max(.51,amb)
        # 光滑大舱板与压条相接，窄角上的遮蔽只应影响压缝附近。
        if m in ("bone","shell","marine") and abs(n.z)<.12:
            amb=max(.664,amb)
            lux=.08+.89*lux
        cache[key]=(amb,1-lux)
        return cache[key]
    return bake


def prepare(g,mat,extra=()):
    name="SM_CR_"+g.name
    begin=time.time()
    data=bpy.data.meshes.new(name)
    data.from_pydata([(x*100,-y*100,z*100) for x,y,z in g.v],[],[p[::-1] for p in g.f])
    data.materials.append(mat)
    if data.validate(verbose=True):
        raise ValueError("网格存在无效数据 "+name)
    data.update()
    tex=data.uv_layers.new(name="UVMap")
    light=data.uv_layers.new(name="Bake")
    mode=data.uv_layers.new(name="Signal")
    sky=g.name in ("Sea","Planet","Water","Orbit","Bay")
    bake=lighting(g,extra) if not sky else None
    for poly,ids,prop in zip(data.polygons,g.f,g.props):
        field,coords,smooth=prop
        poly.use_smooth=smooth
        n=Vector((poly.normal.x,-poly.normal.y,poly.normal.z))
        if n.length<.88:
            raise ValueError((name,ids,field,"退化面"))
        colors=coords or uv0(g,ids,n,field)
        glow=LAMPS.get(field,0)
        if g.name=="Globe" and field=="ice":
            glow=.83
        if g.name=="Command" and field=="ice":
            glow=1.07
        typ=1 if field=="display" else 0
        if g.name=="Rig":
            # 机甲单独一个材质槽。标记烤漆和面罩，继续复用室内现有的三张 PBR 贴图。
            typ=1 if field=="shield" else 2 if field=="black" else 0
            if glow:
                glow=3.8
        if g.name.startswith("Gate") and field=="sun":
            typ=3
        if field in ("floor","slab") and n.z>.93:
            typ=2
        for at,idx,t in zip(poly.loop_indices,ids[::-1],colors[::-1]):
            tex.data[at].uv=t
            light.data[at].uv=(1,0) if sky or glow or typ==1 else bake(idx,n,field)
            mode.data[at].uv=(glow,1-typ)
    if g.name=="Rig":
        # 压制甲片保留分件边缘。只让一部分顶点法线参与板面反射，形成轻微的拱度。
        averaged=[v.normal.copy() for v in data.vertices]
        normals=[None]*len(data.loops)
        for poly,(surface,_,smooth) in zip(data.polygons,g.props):
            weight=.85 if smooth else .19 if surface=="shield" else .114 if surface in ("steel","titan") else .08
            for li in poly.loop_indices:
                direction=averaged[data.loops[li].vertex_index]
                normals[li]=poly.normal.lerp(direction,weight).normalized()
            poly.use_smooth=True
        data.normals_split_custom_set(normals)
        data.update()
    data.uv_layers["UVMap"].active_render=True
    data.uv_layers.active_index=0
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    obj.select_set(False)
    print("烘焙完成",name,round(time.time()-begin,2),"秒",flush=True)
    return obj


def record(obj,file):
    mesh=obj.data
    mesh.calc_loop_triangles()
    bad=[(t.index,t.polygon_index,t.area) for t in mesh.loop_triangles if t.area<.0000002]
    if bad:
        raise ValueError((obj.name,"零面积三角形",len(bad),bad[:6]))
    extent=[(p.co.x/100,-p.co.y/100,p.co.z/100) for p in mesh.vertices]
    return {"文件":file.name,"三角形":len(mesh.loop_triangles),"点":len(extent),
            "最小米":[round(min(v[i] for v in extent),6) for i in range(3)],
            "最大米":[round(max(v[i] for v in extent),6) for i in range(3)],
            "UV通道":len(mesh.uv_layers),"材质槽":len(mesh.materials)}


def export(obj,as_obj=False):
    f=MESH/(obj.name+".fbx")
    report=record(obj,f)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(f),use_selection=True,object_types={"MESH"},apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",use_space_transform=True,axis_forward="-Y",axis_up="Z",mesh_smooth_type="FACE",
        use_mesh_modifiers=False,use_triangles=True,use_tspace=False,add_leaf_bones=False,bake_anim=False,
        path_mode="STRIP",use_custom_props=False)
    if as_obj:
        bpy.ops.wm.obj_export(filepath=str(ART/"Paint"/"model.obj"),export_selected_objects=True,
            export_materials=False,export_triangulated_mesh=True,export_normals=True,export_uv=True,
            forward_axis='NEGATIVE_Z',up_axis='Y',global_scale=.01)
    obj.select_set(False)
    print("导出检查",obj.name,report,flush=True)
    return report


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.unit_settings.scale_length=.01
    scene.unit_settings.length_unit="METERS"
    bpy.context.preferences.filepaths.save_version=0
    return scene


if __name__=="__main__":
    import cabin
    setup()
    g=Geo("Shell")
    cabin.interior(g)
    mat=bpy.data.materials.new("M_CR_Finish")
    export(prepare(g,mat))
    # 绘制副本带一块独立的 32 格试色板。工具只烘焙被 UV 覆盖处，重复使用的色格必须全部写满。
    for i in range(32):
        x,y=i%8,i//8
        corners=((0,0),(1,0),(1,1),(0,1))
        g.face(g.add([(3.15,1.3-(x+a)*.28,2.87-(y+b)*.56) for a,b in corners]),
               FINISH[i],[((x+a)/8,1-(y+b)/4) for a,b in corners])
    g.name="Coating"
    export(prepare(g,mat),True)
