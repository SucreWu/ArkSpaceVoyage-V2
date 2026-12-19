"""从独立 v007 姿态取参考网格、蒙皮权重和 24 Hz 骨骼局部变换。工程母版只读。"""
import sys
from pathlib import Path
import bpy
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).parent))
from derive import *

def keys(mat):
    mat=change@mat@change
    t,r,s=mat.decompose()
    assert max(abs(q-1)for q in s)<.0001
    return [*street_order(t),r.x,r.y,r.z,r.w]

def street_order(t):
    return (100.*t.x,100.*t.y,100.*t.z)

def pose(bones,live):
    def get(b):
        return b.matrix if live else b.matrix_local
    frames=[]
    for b in bones:
        m=get(b)
        if b.parent:
            m=get(b.parent).inverted_safe()@m
        else:
            m=Matrix.Translation(-root)@m
        frames.append(keys(m))
    return frames

def pigment(material):
    rgb=list(material.diffuse_color)[:3]
    rough=material.roughness
    if material.node_tree:
        node=next((n for n in material.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if node:
            rgb=list(node.inputs['Base Color'].default_value)[:3]
            rough=node.inputs['Roughness'].default_value
    tag=material.name.replace('SC_','').split('.')[0]
    kind=.1 if tag in ['skin','tan','lips','nail','lid'] else .35 if tag in ['hair','hairHi','umber','raven'] else .65 if tag in ['twill','ivory','suit','canvas','seam','strap','leather'] else .95
    return [*rgb,max(.28,min(.9,rough))],kind

def export(who):
    global root
    rig=scene.objects['Rig_'+who]
    bones=list(rig.data.bones)
    boneids={b.name:i for i,b in enumerate(bones)}
    root=bones[0].matrix_local.translation.copy()
    assert bones[0].name=='Root'
    data=dict(name=who,pivot=street(root),bones=list(boneids),materials={},source=source.name)
    sample=pose(bones,False)
    objects=[o for o in scene.objects if o.type=='MESH' and not o.hide_render and any(m.type=='ARMATURE' and m.object==rig for m in o.modifiers)]
    for o in objects:
        for modifier in o.modifiers:
            if modifier.type=='SUBSURF':
                modifier.levels=min(1,modifier.levels)
    rig.data.pose_position='REST'
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    vertices=[]
    indices=[]
    weights=[]
    start=0
    for ob in objects:
        m,p,n,ind,tri=corners(ob,dg)
        if not len(tri):continue
        # 保留圆角和衣袖的平滑权重。对每个角点复用原顶点的骨组。
        bone_map={vg.index:boneids[vg.name] for vg in ob.vertex_groups if vg.name in boneids}
        skin=np.zeros((len(p),8),np.float32)
        for vert in m.vertices:
            pairs=sorted([(g.weight,bone_map[g.group]) for g in vert.groups if g.group in bone_map and g.weight>1.e-6],reverse=True)[:4]
            if not pairs:raise ValueError(('顶点缺骨组',who,ob.name,vert.index))
            for k,(weight,bid) in enumerate(pairs):
                skin[vert.index,2*k:2*k+2]=[bid,weight/sum(t[0]for t in pairs)]
        mt=floats(m.loop_triangles,'material_index',1,np.int32).ravel()
        for sl in np.unique(mt):
            sel=tri[mt==sl]
            used,idx=np.unique(sel.ravel(),return_inverse=True)
            mat=ob.material_slots[int(sl)].material
            color,kind=pigment(mat)
            data['materials'][mat.name]=[color,kind]
            pos=p[ind[used]]-np.array(root)
            normal=to_ue(n[used])
            uv=uv_plane(pos,n[used])
            buf=section(to_ue(pos)*100.,normal,tangents(normal),[uv,np.tile([kind,0.],(len(used),1))],np.tile(color,(len(used),1)))
            vertices.append(buf)
            indices.append(start+idx.reshape(-1,3))
            start+=len(used)
            weights.append(skin[ind[used]])
    rig.data.pose_position='POSE'
    skin=np.concatenate(weights)
    assert np.allclose(skin[:,1::2].sum(axis=1),1.,atol=1.e-5)
    data.update(objects=len(objects),vertices=start,triangles=sum(len(x) for x in indices),blended=int(np.count_nonzero(skin[:,3]>.01)))
    # 骨骼网格与静态件分开封装，避免错用渲染路径。
    name='SK_'+who
    data['parts']=emit(name,[('M_CT_People',np.concatenate(vertices),np.concatenate(indices))])['parts']
    data['skin']=skin
    data['bind']=sample
    data['parents']=[boneids[b.parent.name] if b.parent else -1 for b in bones]
    data['keys']=[]
    return data

assert bpy.app.background
change=Matrix(((0,1,0,0),(1,0,0,0),(0,0,1,0),(0,0,0,1)))
source=Path(sys.argv[-1]).resolve()
assert sha(source)==read(KIT/'anchors.json')['source']
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
scene=bpy.context.scene
scene.frame_set(52)
people=[export(who) for who in ['Clerk','Guest']]
parcel=next(o for o in bpy.data.collections['Parcel'].objects if o.name.startswith('Bag_Body'))
bag_at_52=parcel.matrix_world.translation.copy()
motion=[]
for f in range(1,289):
    scene.frame_set(f)
    row=dict(bag=street(parcel.matrix_world.translation-bag_at_52),train=street(scene.objects['Train_Body'].location),lift=street(scene.objects['Car_Floor'].location))
    row.update({o.name:street(o.location) for o in scene.objects if o.name.startswith('LiftDoor_') and not o.hide_render})
    motion.append(row)
    for data in people:
        rig=scene.objects['Rig_'+data['name']]
        root=rig.data.bones['Root'].matrix_local.translation.copy()
        data['keys'].append(pose([rig.pose.bones[name] for name in data['bones']],True))
for data in people:
    bones=data['bones']
    name='SK_'+data['name']
    stream=SRC/(name+'.d7s')
    with stream.open('wb') as fp:
        fp.write(struct.pack('<4I',0x37533031,len(bones),len(data['keys']),data['vertices']))
        for b,parent,ref in zip(bones,data['parents'],data.pop('bind')):
            fp.write(struct.pack('<64si7f',b.encode('ascii'),parent,*ref))
        fp.write(data.pop('skin').astype('<f4').tobytes())
        frames=np.array(data.pop('keys'),dtype='<f4')
        for k in range(1,len(frames)):
            invert=np.sum(frames[k-1,:,3:]*frames[k,:,3:],axis=1)<0
            frames[k,invert,3:]*=-1
        fp.write(frames.tobytes())
    print('人物',name,'骨骼',len(bones),'三角面',data['triangles'],'多权重角点',data['blended'],flush=True)
write(SRC/'people.json',people)
write(SURVEY/'actions.json',dict(actions=motion))
print('同一时间轴',motion[51],motion[-1],flush=True)
