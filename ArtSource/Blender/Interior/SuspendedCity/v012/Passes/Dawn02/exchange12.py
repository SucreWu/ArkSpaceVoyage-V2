"""将同一份 Blender 求值后的体块写入已有网格交换格式。附加显示用原件不参与交换。"""
import sys,json,os,hashlib
from pathlib import Path
import bpy
from mathutils import Vector
import numpy as np
from collections import Counter
from blockmesh import pieces,table,join,compact
from buffer import SRC,GEO,emit,write,read,section,sha
from derive import corners,tangents,to_ue,floats
from terrace_kit import use
from split12 import cut
from span12 import paint
from rise12 import create_city
from math import sin,cos,radians,tan,atan2

def colored(groups):
    pairs=[];records=[]
    dg=bpy.context.evaluated_depsgraph_get()
    for cell in groups:
        for o in cell.col.objects:
            data,world,n,idx,tri=corners(o,dg)
            color=np.zeros((len(n),4))
            mr=np.zeros((len(n),2))
            mat=floats(data.polygons,'material_index',1,np.int32).ravel()
            corners_to_face=np.repeat(np.arange(len(mat)),floats(data.polygons,'loop_total',1,np.int32).ravel())
            for k,slot in enumerate(data.materials):
                mask=mat[corners_to_face]==k
                color[mask]=[*slot.diffuse_color[:3],float(slot['bounce'])]
                mr[mask]=slot.metallic,slot.roughness
            pos=to_ue(world[idx])*100.
            nn=to_ue(n)
            uv=np.full((len(n),2),5.)
            v=section(pos,nn,tangents(nn),[uv,mr],color)
            p=v[tri,:3]
            signal=(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])*v[tri[:,0],3:6]).sum(1)
            if np.any(signal>=-.0001):
                raise ValueError((o.name,'检查放样方向与重合角点',int((signal>=-.0001).sum()),signal.max(),world[idx[tri[signal>=-.0001]]][:2]))
            pairs.append((v,tri))
            lo=world.min(0);hi=world.max(0)
            assert lo[1]>36. and hi[1]<144. and lo[2]>-.03 and hi[2]<36.56,(o.name,lo,hi)
            records.append(dict(object=o.name,group=cell.key,low=lo.round(5).tolist(),high=hi.round(5).tolist(),triangles=len(tri)))
    raw,faces=join(pairs)
    v,ind=np.unique(raw,axis=0,return_inverse=True)
    t=ind.ravel()[faces]
    return ('M_BL_Finish',np.ascontiguousarray(v,dtype='<f4'),t),records

def context(scene,base,retained):
    # 冻结区只读参照。以 v011 导入流回读，单独分组，不参与本轮远街导出。
    fixed=bpy.data.collections.new('Reference_v011')
    scene.collection.children.link(fixed)
    for key in ('Ground','West','East','Turn','Rail','Train','Lookout','Home_Bay','Kiosk_Frame','Arbor','Lift','Car','L1','R1','L2','R2','L3','R3'):
        row=base[key]
        frames=[]
        cols=[]
        for slot,v,t in (retained[key] if key in retained else pieces(row['mesh'])):
            xyz=v[:,:3][:,[1,0,2]]*.01
            frames.append((xyz,t))
            tone={'M_CT_Metal':'Dark','M_CT_Wall':'Shell','M_CT_Apartments':'Tea','M_CT_Paving':'Roof','M_SC_Arbor_Foliage':'Pine'}.get(slot,'Flank')
            cols.extend([tone]*len(t))
        pts,fs=join(frames)
        mesh=bpy.data.meshes.new('Ref_'+key)
        mesh.from_pydata(pts.tolist(),[],fs.tolist())
        o=bpy.data.objects.new('Ref_'+key,mesh)
        o.location=tuple(np.array(row['pos'])[[1,0,2]]*.01)
        o.rotation_euler.z=-radians(row['yaw'])
        o.hide_select=True
        fixed.objects.link(o)
        names=list(dict.fromkeys(cols))
        for m in names:mesh.materials.append(use(paint(m)))
        mesh.polygons.foreach_set('material_index',np.asarray([names.index(s) for s in cols],dtype=np.int32))
        mesh.update()
    cams=bpy.data.collections.new('Review_Eyes')
    scene.collection.children.link(cams)
    for k in read(SRC/'Frozen/Survey/views.json')['views']+read(SRC/'extra_v012.json'):
        name='View_'+k['id']
        data=bpy.data.cameras.new(name)
        o=bpy.data.objects.new(name,data)
        data.sensor_fit='HORIZONTAL'
        data.lens=data.sensor_width/(2*tan(radians(44)))
        data.clip_end=400.;data.display_size=.48
        cams.objects.link(o)
        o.location=tuple(np.array(k['eye'])[[1,0,2]]*.01)
        yaw,pitch=map(radians,(k['yaw'],k['pitch']))
        o.rotation_euler=Vector((sin(yaw)*cos(pitch),cos(yaw)*cos(pitch),sin(pitch))).to_track_quat('-Z','Y').to_euler()
        if k['id']=='F':scene.camera=o
    scene.render.resolution_x=1920;scene.render.resolution_y=1080
    scene.render.resolution_percentage=100
    for a in bpy.context.screen.areas:
        if a.type=='VIEW_3D':
            sp=a.spaces.active
            sp.region_3d.view_location=Vector((3.,78.,12.4))
            sp.region_3d.view_distance=81.
            sp.region_3d.view_rotation=Vector((.445,.78,-.48)).to_track_quat('-Z','Y')
            sp.shading.color_type='MATERIAL'
            sp.overlay.show_floor=False
            sp.overlay.show_extras=False
            sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False
            sp.clip_end=500

def stamp(objs):
    h=hashlib.sha256()
    for o in sorted(objs,key=lambda a:a.name):
        h.update(o.name.encode('utf-8'))
        h.update(np.array(o.matrix_world).astype('<f4').tobytes())
        if o.type=='MESH':
            h.update(floats(o.data.vertices,'co',3).tobytes())
            h.update(floats(o.data.loops,'vertex_index',1,np.int32).tobytes())
            h.update(floats(o.data.polygons,'material_index',1,np.int32).tobytes())
    return h.hexdigest()

def build(label,folder):
    original=Path(bpy.data.filepath)
    assert bpy.app.background and original.parent.name=='v011' and original.name=='SC_D07_Street.blend'
    assert folder.name=='v012' and SRC.parents[1].name=='v012'
    path=folder/('SC_D07_Bend_'+label+'.blend')
    assert not path.exists()
    base=table(SRC/'Frozen/Survey/layout.json')
    frozen=list(bpy.context.scene.objects)
    before=stamp(frozen)
    scene=bpy.context.scene
    assert scene.unit_settings.system=='METRIC' and scene.unit_settings.scale_length==1.
    scene.name='SC_D07_Bend_'+label
    scene['version']='v012'
    scene['domain']='Y_GT36_Background'
    scene['baseSHA']=sha(original)
    retained,audit=cut(base)
    cells=create_city()
    for c in cells:c.build()
    bpy.context.view_layer.update()
    pack,parts=colored(cells)
    context(scene,base,retained)
    bpy.context.view_layer.update()
    assert stamp(frozen)==before
    items={}
    for key in retained:
        raw=retained[key]+([pack] if key=='Turn' else [])
        name='SM_B12_'+label+'_'+key
        assert not (GEO/(name+'.d7m')).exists(),name
        items[key]=emit(name,raw,base[key]['pos'])
        items[key]['original']=base[key]['mesh']
    manifest=dict(version='v012',stage='体块初稿',passID=label,baseSHA=sha(original),baseObjects=len(frozen),frozenSHA=before,
                  meshes=items,cut=audit,parts=parts)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=False)
    manifest['masterSHA']=sha(path)
    write(SRC/('bend_'+label+'.json'),manifest)
    print('远街体块',label,'原母版物体',len(frozen),'分组',len(cells),'新增网格',len(parts),'三角面',len(pack[2]))
    for c in cells:print(c.key,sum(o['triangles'] for o in parts if o['group']==c.key))
    print('母版已保存',path,flush=True)
