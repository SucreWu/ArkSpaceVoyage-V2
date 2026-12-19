"""从悬海城母版提取早餐亭双人蒙皮。只写临时目录，保留动作、角色原点、材质和手指骨组。"""
import hashlib
import json
import os
from pathlib import Path
import struct

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

MASTER = "34fa5e9557342ce67cd58b0fe2bee4dec8ccf549d32fde7a0e1465ca38759491"
SOURCE = Path(os.environ["SC_LIGHT"])
DEST = Path(os.environ["SC_CREW_DIR"])
DENSITY = float(os.environ.get("SC_CREW_DENSITY", "1"))
assert .6 <= DENSITY <= 1.5
assert bpy.app.background
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == MASTER
DEST.mkdir(parents=True, exist_ok=False)


def vector(items, field, dim, dtype=np.float32):
    values = np.empty(len(items) * dim, dtype=dtype)
    items.foreach_get(field, values)
    return values.reshape((-1, dim))


def tone(material):
    """沿用原角色顶点颜色、粗糙度与第二组 UV 的材质标识。"""
    rgb = list(material.diffuse_color)[:3]
    roughness = material.roughness
    if material.node_tree:
        shader = next((n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if shader:
            rgb = list(shader.inputs["Base Color"].default_value)[:3]
            roughness = shader.inputs["Roughness"].default_value
    group = material.name.replace("SC_", "").split(".")[0]
    kind = .95
    if group in ("skin", "tan", "lips", "nail", "lid"):
        kind = .1
    elif group in ("hair", "hairHi", "umber", "raven"):
        kind = .35
    elif group in ("twill", "ivory", "suit", "canvas", "seam", "strap", "leather"):
        kind = .65
    return np.array([*rgb, np.clip(roughness,.28,.9)]),kind


def budget(name, n):
    """先保留递袋手指、眼睑和侧脸，再削减重复的发束、衣褶和鞋带。"""
    if n < 38:
        return n
    if "_Profile" in name:
        fraction = .355
    elif any(k in name for k in ("_Lips", "_Lower", "_Helix", "_Brow", "_Eye", "_Iris", "_Pupil", "_Nail")):
        fraction = .392
    elif any(k in name for k in ("_Thumb", "_F0", "_F1", "_F2", "_F3", "_Palm", "_Forearm")):
        fraction = .327
    elif any(k in name for k in ("Comb", "Curl", "Sweep", "Crown", "Loop", "Twist", "_Lace")):
        fraction = .182
    else:
        fraction = .217
    return min(n,max(24,round(n*fraction*DENSITY)))


def vertices(ob, dg):
    ev = ob.evaluated_get(dg)
    m = ev.data
    m.calc_loop_triangles()
    tri = vector(m.loop_triangles, "loops", 3, np.int32)
    pointers = vector(m.loops, "vertex_index",1,np.int32).ravel()
    mat = np.asarray(ev.matrix_world)
    points = vector(m.vertices,"co",3) @ mat[:3,:3].T + mat[:3,3]
    norms = vector(m.corner_normals,"vector",3) @ np.linalg.inv(mat[:3,:3])
    norms /= np.maximum(np.linalg.norm(norms,axis=1,keepdims=True),1.e-8)
    return m,points,norms,pointers,tri


def distances(source,target):
    verts,faces=target
    tree=BVHTree.FromPolygons(verts.tolist(),faces.tolist(),all_triangles=True)
    return np.array([tree.find_nearest(co)[3]*1000 for co in source],dtype=float)


def export(who, scene):
    rig = scene.objects["Rig_"+who]
    rig.data.pose_position="REST"
    bones = list(rig.data.bones)
    ids = {b.name:i for i,b in enumerate(bones)}
    root = np.array(bones[0].matrix_local.translation)
    assert bones[0].name=="Root"
    objects = [o for o in scene.objects if o.type=="MESH" and not o.hide_render and any(
        m.type=="ARMATURE" and m.object==rig for m in o.modifiers)]
    for ob in objects:
        for mod in ob.modifiers:
            if mod.type=="SUBSURF":
                mod.levels=min(1,mod.levels)
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    original={}
    for ob in objects:
        m,p,n,ind,tri=vertices(ob,dg)
        if len(tri):
            original[ob.name]=(p.copy(),ind[tri].copy())
    for ob in objects:
        if ob.name not in original:
            continue
        original_count=len(original[ob.name][1])
        desired=budget(ob.name,original_count)
        if desired<original_count:
            mod=ob.modifiers.new("移动端细节","DECIMATE")
            mod.decimate_type="COLLAPSE"
            mod.ratio=desired/original_count
            mod.use_collapse_triangulate=True
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    indices=[]
    stream=[]
    tests=[]
    materials={}
    offset=0
    for ob in objects:
        if ob.name not in original:
            continue
        m,p,n,ind,tri=vertices(ob,dg)
        assert len(tri)>0,ob.name
        rows=original[ob.name]
        d=np.concatenate((distances(rows[0],(p,ind[tri])),distances(p,rows)))
        tests.append([ob.name,len(rows[1]),len(tri),round(float(np.percentile(d,95)),4),round(float(d.max()),4)])
        mapping={g.index:ids[g.name] for g in ob.vertex_groups if g.name in ids}
        weights=np.zeros((len(p),8),np.float32)
        for v in m.vertices:
            pairs=sorted([(g.weight,mapping[g.group]) for g in v.groups if g.group in mapping and g.weight>1.e-6],reverse=True)[:4]
            assert pairs,(ob.name,v.index)
            total=sum(a for a,b in pairs)
            for j,(w,b) in enumerate(pairs):
                weights[v.index,j*2:j*2+2]=[b,w/total]
        mt=vector(m.loop_triangles,"material_index",1,np.int32).ravel()
        for k in np.unique(mt):
            faces=tri[mt==k]
            loops,idx=np.unique(faces.ravel(),return_inverse=True)
            mat=ob.material_slots[int(k)].material
            color,kind=tone(mat)
            materials[mat.name]=[*map(float,color),kind]
            point=p[ind[loops]]-root
            normal=n[loops][:,[1,0,2]]
            ref=np.where(np.abs(normal[:,2:3])>.96,[0.,1.,0.],[0.,0.,1.])
            direction=np.cross(ref,normal)
            direction/=np.maximum(np.linalg.norm(direction,axis=1,keepdims=True),1.e-8)
            axis=np.argmax(np.abs(n[loops]),axis=1)
            u=np.where(axis==1,point[:,0],point[:,1])
            v=np.where(axis==2,point[:,0],point[:,2])
            data=np.column_stack((point[:,[1,0,2]]*100,normal,direction,np.ones(len(loops)),u,v,
                                  np.tile([kind,0.],(len(loops),1)),np.tile(color,(len(loops),1)),weights[ind[loops]]))
            assert np.isfinite(data).all() and data.shape[1]==26
            indices.append(idx.reshape((-1,3))+offset)
            offset+=len(data)
            stream.append(data.astype("<f4"))
    rig.data.pose_position="POSE"
    # 只有位置、法线、UV、颜色和蒙皮权重全部一致的角点才允许去重。
    verts,inv=np.unique(np.concatenate(stream),axis=0,return_inverse=True)
    faces=inv.ravel()[np.concatenate(indices)].astype("<u4")
    assert not np.any(np.diff(np.sort(faces,axis=1),axis=1)==0)
    assert np.allclose(verts[:,19::2].sum(axis=1),1.,atol=1.e-5)
    assert len(original)==len(tests)
    name=DEST/(who+".mesh")
    with name.open("wb") as f:
        f.write(struct.pack("<4I",0x32524353,len(bones),len(verts),len(faces)))
        for bone in bones:
            f.write(struct.pack("<64si",bone.name.encode("ascii"),ids[bone.parent.name] if bone.parent else -1))
        f.write(verts.tobytes())
        f.write(faces.tobytes())
    print("角色几何",who,len(original),len(bones),len(verts),len(faces),flush=True)
    return {"骨序":list(ids),"部件数":len(tests),"原三角形":sum(i[1] for i in tests),"三角形":len(faces),"顶点":len(verts),
            "蒙皮多权重点":int(np.count_nonzero(verts[:,21]>.01)),"材质":materials,
            "最大表面距离毫米":max(i[4] for i in tests),"测量列":["部件","原面数","新面数","双向顶点面距P95毫米","最大毫米"],
            "部件":tests,"输出SHA256":hashlib.sha256(name.read_bytes()).hexdigest()}


bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False,use_scripts=False)
scene=bpy.context.scene
scene.frame_set(52)
report={"源SHA256":MASTER,"密度":DENSITY,"人物":{key:export(key,scene) for key in ("Clerk","Guest")}}
(DEST/"测量.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
