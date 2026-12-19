"""只在独立后台求值。沿用试装开槽地面与已裁孔的连续母海，列车、电梯和蒙皮另取自 v007。"""
from pathlib import Path
import sys, collections
import bpy
sys.path.insert(0,str(Path(__file__).parent))
from buffer import *

def floats(items,attr,n,dtype='f'):
    out=np.empty(len(items)*n,dtype=dtype)
    items.foreach_get(attr,out)
    return out.reshape(-1,n)

def tangents(n):
    ref=np.where(np.abs(n[:,2:3])>.96,[0.,1.,0.],[0.,0.,1.])
    t=np.cross(ref,n)
    return np.column_stack((t/np.maximum(np.linalg.norm(t,axis=1,keepdims=True),1.e-8),np.ones(len(t))))

def corners(o,dg):
    piece=o.evaluated_get(dg)
    m=piece.data
    m.calc_loop_triangles()
    tri=floats(m.loop_triangles,'loops',3,np.int32)
    ind=floats(m.loops,'vertex_index',1,np.int32).ravel()
    local=floats(m.vertices,'co',3)
    w=np.array(piece.matrix_world)
    world=local@w[:3,:3].T+w[:3,3]
    n=floats(m.corner_normals,'vector',3)@np.linalg.inv(w[:3,:3])
    n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1.e-8)
    return m,world,n,ind,tri

def uv_plane(p,n):
    # 按投影轴统一纹理方向，窗和铺地共用米制基准。
    k=np.argmax(np.abs(n),axis=1)
    u=np.where(k==1,p[:,0],p[:,1])
    v=np.where(k==2,p[:,0],p[:,2])
    return np.column_stack([u,v])

def to_ue(v):
    return v[:,[1,0,2]]

def classify(o):
    name=o.name
    col=o.users_collection[0].name
    if name=='Street_Pocket':
        return 'Ground'
    if name=='Surround':
        return 'Ocean'
    if col in ('Turn','West','East','Ground','Rail','Hull','Porthole','Beyond','Lookout','Train'):
        return col
    if col=='Lift':
        if name.startswith('LiftDoor_'):
            return name
        return 'Car' if o.get('role') in ('car','cab') or name.startswith('Car_') else 'Lift'
    return None

pigments={'SC_urban':(.59,.52,.406,1.),'SC_dark':(.106,.144,.154,1.),'SC_DeckTile':(.4,.346,.27,1.),
    'SC_Opening':(.073,.091,.09,1.),'SC_Pressure':(.17,.202,.201,1.),'SC_Road_Insert':(.112,.078,.054,1.),
    'SC_RoomGroupX':(1.,.52,.184,1.),'SC_RoomGroupY':(.43,.232,.118,1.),
    'SC_Metro':(.79,.768,.71,1.),'SC_MetroCab':(.035,.063,.082,1.),
    'SC_Metro_Bronze':(.46,.201,.075,1.),'SC_Bogie':(.068,.091,.13,1.),
    'SC_SignLight':(.98,.62,.217,1.),'SC_MetroInside':(1.,.521,.118,1.),
    'SC_Headlamp':(1.,.95,.81,1.),'SC_Tail':(1.,.04,.02,1.),'SC_sea':(.073,.302,.326,1.),
    'SC_Hull_Gasket':(.029,.046,.058,1.),'SC_graphite':(.08,.12,.152,1.)}

def material(m,name,group):
    if group=='Ocean':return 'Ocean'
    if m=='SC_Hull_Pane':return 'GlassSide'
    if m.startswith('SC_RoomGroup'):return 'Apartments'
    if m=='SC_Planet':return 'Planet'
    if m.startswith('SC_Star'):return 'Stars'
    if m in ('SC_SignLight','SC_MetroInside','SC_Headlamp','SC_Tail'):return 'Warm'
    if m=='SC_DeckTile' or name=='Street_Pocket':return 'Paving'
    if m in ('SC_Road_Insert','SC_Metro_Bronze','SC_Hull_Gasket','SC_dark','SC_Bogie','SC_MetroCab'):return 'Metal'
    return 'Wall'

def build_class(group,objects,dg):
    subs=collections.defaultdict(list)
    pivot=np.array([-24.,80.,44.4]) if group=='Ocean' else np.zeros(3)
    if group=='Train':pivot=np.array([56.5,84.,28.])
    for ob in objects:
        m,p,n,ind,tri=corners(ob,dg)
        if not len(tri):continue
        if group.startswith('LiftDoor') or group=='Car':
            p-=np.asarray(ob.matrix_world.translation)
        if ob.name=='Surround':
            field=np.column_stack([floats(m.attributes[k].data,'value',1) for k in ('Drift','Edge','Foam','Preserve')])
            ids=read(KIT/'anchors.json')['hostVertexIds']
            check=np.column_stack([to_ue(p[ids]-pivot)*100.,field[ids]])
            np.save(SRC/'water_edge.npy',check,allow_pickle=False)
        uvs=uv_plane(p[ind],n)
        mt=floats(m.loop_triangles,'material_index',1,np.int32).ravel()
        for slot in np.unique(mt):
            sel=tri[mt==slot]
            name=ob.material_slots[int(slot)].name if len(ob.material_slots) else 'SC_urban'
            cat=material(name,ob.name,group)
            used,idx=np.unique(sel.ravel(),return_inverse=True)
            pos=p[ind[used]]
            normal=to_ue(n[used])
            color=np.tile(pigments.get(name,(.5,.53,.53,1.)),(len(pos),1))
            uv0=uvs[used]
            uv1=np.zeros_like(uv0)
            if group=='Ocean':color=field[ind[used]]
            if cat=='Apartments':
                # 不同住户的深浅来自原来的窗组与中心点，近远视差由真实立面负责。
                center=p.mean(axis=0)
                color[:,3]=.5+.48*math.sin(center[0]*2.9+center[1]*.833+center[2]*.473)
                uv1[:]=[float(center[2]),float(np.ptp(p[:,2]))]
            if cat=='Planet':
                center=(p.max(0)+p.min(0))*.5
                color[:,:3]=.5+.5*(pos-center)/max(np.ptp(p,axis=0)) * 2.
            if cat=='Paving' and group=='Lookout':color[:,:3]*=.69
            v=section(to_ue(pos-pivot)*100.,normal,tangents(normal),[uv0,uv1],color)
            subs['M_CT_'+cat].append((v,idx.reshape(-1,3)))
    parts=[]
    for slot,pairs in sorted(subs.items()):
        offset=0
        indices=[]
        for v,idx in pairs:
            indices.append(idx+offset)
            offset+=len(v)
        parts.append((slot,np.concatenate([v for v,_ in pairs]),np.concatenate(indices)))
    return emit('SM_CT_'+group,parts,street(pivot))

def evaluate(source,animated):
    print('读取独立后台母版',source,flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    s.frame_set(52)
    dg=bpy.context.evaluated_depsgraph_get()
    selection=collections.defaultdict(list)
    for ob in s.objects:
        if ob.type!='MESH' or ob.hide_render or any(c.hide_render for c in ob.users_collection) or ob.get('group'):continue
        group=classify(ob)
        if not group:continue
        if animated!=(ob.users_collection[0].name in ('Train','Lift')):continue
        selection[group].append(ob)
    data={}
    for group,obs in selection.items():
        data[group]=build_class(group,obs,dg)
        print('提取',group,len(obs),sum(p['triangles']for p in data[group]['parts']),flush=True)
    return data

if __name__=='__main__':
    assert bpy.app.background
    root=Path(sys.argv[-1]).resolve()
    first=root/'v008/SC_Service.blend'
    second=root/'v007/SC_Light.blend'
    assert sha(second)==read(KIT/'anchors.json')['source']
    out=evaluate(first,False)
    out.update(evaluate(second,True))
    write(SRC/'context.json',out)
    assert 'Ocean' in out and 'Train' in out and 'Car' in out
    from mathutils import Vector
    views=[]
    for key in ['Lift','UpperLift','RailWide','Bogie']:
        cam=bpy.data.objects['Cam_'+key]
        d=cam.matrix_world.to_quaternion()@Vector((0,0,-1))
        views.append(dict(id=key,eye=street(cam.matrix_world.translation),yaw=math.degrees(math.atan2(d.x,d.y)),pitch=math.degrees(math.asin(d.z))))
    write(SRC/'extra_views.json',views)
    print('已输出配景和独立诊断机位',flush=True)
