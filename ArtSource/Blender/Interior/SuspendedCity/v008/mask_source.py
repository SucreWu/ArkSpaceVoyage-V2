"""从受光母版与真实回读装配提取第 52 帧求值三角面，用于遮挡复盘。不改变母版。"""
import bpy,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
import geometry,context
def kind(o,g,m):
    n=o.name
    if n.startswith('Hull_Glass'):return 25
    if m=='SC_glass' and g in KIOSK:return 24
    if n.startswith('Guard_Pane_'):return 23
    if n in ('Ocean_W2','Surround') or o.get('group')=='Wave':return 11
    if n.startswith('Pinch_')and g=='Hands_Clerk':return 14
    if n.startswith('Base_')and g=='Hands_Guest':return 15
    if n.startswith('Side_')and g=='Hands_Guest':return 16
    if g.endswith('_Guest'):return 17
    if g.endswith('_Clerk'):return 18
    if g=='Train':
        if n.startswith(('Metro_Skirt','Train_Base')):return 8
        if n.startswith('Bogie'):return 9
        return 7
    if g=='Rail':return 10
    if g=='Parcel' or o.get('piece')=='Bag':return 13
    if o.get('group')=='Kiosk':
        if m.endswith('_Glass'):return 24
        return 2
    if o.get('group')=='Home':
        if m.endswith('_Glass'):return 26
        return 19
    if o.get('group')=='Guard':
        if m.endswith('_Glass'):return 23
        return 6
    if o.get('piece')=='Arbor':return 4 if m.endswith('_Foliage') else 3
    if o.get('piece')=='Pool':return 5
    if g.startswith('Home_'):
        if m=='SC_glass':return 26
        return 19
    if g.startswith('Guard_'):return 6
    if g=='Arbor':return 3
    if g=='Foliage':return 4
    if g=='Basin':return 5
    if g in KIOSK:return 2
    return 1
def vec(items,attr,n,dtype):
    a=np.empty(n*len(items),dtype=dtype)
    if len(items):items.foreach_get(attr,a)
    return a.reshape(-1,n)
def bake(s,tag):
    dg=bpy.context.evaluated_depsgraph_get()
    dg.update()
    blocks=[]
    groups=Counter()
    skipped=[]
    for obj in s.objects:
        if obj.type not in ('MESH','FONT','CURVE','SURFACE'):continue
        coll=obj.users_collection[0].name
        if obj.hide_render or not obj.visible_camera or all(c.hide_render for c in obj.users_collection)or coll in ('Glow','LightStudy'):continue
        ob=obj.evaluated_get(dg)
        tmp=ob.type!='MESH'
        me=ob.to_mesh()if tmp else ob.data
        if not me or not len(me.polygons):
            skipped.append(obj.name)
            if tmp:ob.to_mesh_clear()
            continue
        me.calc_loop_triangles()
        tris=me.loop_triangles
        v=vec(me.vertices,'co',3,np.float32)
        mat=np.asarray(ob.matrix_world,dtype=np.float32)
        xyz=v@mat[:3,:3].T+mat[:3,3]
        vi=vec(tris,'vertices',3,np.int32)
        mi=vec(tris,'material_index',1,np.int32).ravel()
        for k in np.unique(mi):
            sel=mi==k
            m=me.materials[k].name.split('.')[0] if len(me.materials)and me.materials[k]else ''
            cate=kind(obj,coll,m)
            tri=vi[sel]
            mode=0
            if tag=='Deck'and obj.name=='Counter_Top':
                assert cate==2
                mode=3
                uv=xyz[tri,1:2]
            elif tag=='Deck'and obj.name=='Train_Glow.001':
                assert cate==7
                cate=22
            elif m.endswith('_Foliage'):
                mode=1
                layer=me.uv_layers[0].data
                uv=vec(layer,'uv',2,np.float32)[vec(tris,'loops',3,np.int32)[sel]]
            elif cate==11:
                mode=2
                attr=me.attributes['Edge']
                assert attr.domain in ('CORNER','POINT')
                values=vec(attr.data,'value',1,np.float32)
                if attr.domain=='CORNER':
                    assert np.max(np.abs(values[:,0]-vec(me.attributes['RawRGBA'].data,'color',4,np.float32)[:,1]))<1.e-6
                    uv=values[vec(tris,'loops',3,np.int32)[sel]]
                    by_vertex=np.zeros(len(xyz),np.float32)
                    by_vertex[tri]=uv[:,:,0]
                    assert np.array_equal(by_vertex[tri],uv[:,:,0])
                else:uv=values[tri]
            extra=np.empty((len(tri),3,5),np.float32)
            extra[:,:,:3]=xyz[tri]
            extra[:,:,3:]=0
            if mode:extra[:,:,3:]=uv
            blocks.append((cate,mode,extra))
            groups[cate]+=len(tri)
        if tmp:ob.to_mesh_clear()
    assert groups[14]==groups[15]==groups[16]
    for i in (3,4,13,23,24,26):
        if not groups[i]:raise RuntimeError('对象分组不全 '+str(groups))
    points=np.concatenate([b[2]for b in blocks],axis=0)
    idx=np.repeat(np.array([b[0]*4+b[1] for b in blocks],np.uint8),[len(b[2])for b in blocks])
    if tag=='Deck':
        assert groups[22] and np.any(idx==11)
        return points,idx
    with (dst/(tag+'.npz')).open('xb')as f:np.savez(f,xyzuv=points,codes=idx)
    print('投影输入',tag,len(idx),'分组',groups,flush=True)
    return dict(分组=groups,无面对象=skipped,合计=len(idx),缓存摘要=sha(dst/(tag+'.npz')))
if __name__=='__main__':
    folder=sys.argv[sys.argv.index('--')+1]
    dst=EV/folder
    dst.mkdir(exist_ok=False)
    s=geometry.scene()
    context.O=bpy.data.objects
    data=dict(采样帧=s.frame_current,母版=sha(PREV),回读=sha(context.src),叶片遮罩=sha(BIN/'Textures/T_SC_Leaf_RGBA.png'),相机={})
    assert s.frame_current==52
    for k in ('A','B','G','D','H','A1','F1','F','J','C'):
        cam=context.O['Cam_'+k]
        assert cam.data.type=='PERSP'and cam.data.sensor_fit!='VERTICAL'and cam.data.shift_x==cam.data.shift_y==0
        assert abs(cam.data.angle_x*180/pi-88)<1.e-3
        data['相机'][k]=dict(world=[list(r) for r in cam.matrix_world],focalRatio=cam.data.lens/cam.data.sensor_width,near=cam.data.clip_start,far=cam.data.clip_end)
    data['Source']=bake(s,'Source')
    swap,_=context.swap(s)
    data['组装']=swap['替换实例']
    data['Exchange']=bake(s,'Exchange')
    rec(dst/'source.json',data)