"""原生 GLB 导入器逐件回读并在真正的空文件按实例装配。测导入误差，并保留精确的水体浮点通道。"""
from pathlib import Path
import bpy,sys,math
from mathutils import Matrix,Vector as V
sys.path.insert(0,str(Path(__file__).resolve().parent))
from decode import *
def array(items,key,n,dtype=np.float32):
    values=np.empty(len(items)*n,dtype=dtype)
    items.foreach_get(key,values)
    return values.reshape(-1,n)
def peak(v):return float(np.max(np.abs(v)))
def import_one(p,meta,add_channels=True):
    doc,raw,im=read_glb(p)
    assert sha(p)==meta['sha256'] and [h for k,h in im]==[t['sha256']for t in meta['textures']]
    known={o.as_pointer()for o in bpy.data.objects}
    result=bpy.ops.import_scene.gltf(filepath=str(p),merge_vertices=False,import_shading='NORMALS',import_pack_images=True)
    assert result=={'FINISHED'}
    created=[o for o in bpy.data.objects if o.as_pointer() not in known and o.type=='MESH']
    assert len(created)==1,created
    obj=created[0]
    m=obj.data
    assert len(m.uv_layers)==2 and len(m.color_attributes)==1
    count=sum(len(i)for a,i in raw)
    assert len(m.polygons)==count==meta['triangles']
    assert len(m.materials)==len(doc['materials'])
    idx=array(m.loops,'vertex_index',1,np.int32).flatten()
    pos=array(m.vertices,'co',3)[idx]
    target={k:np.concatenate([a[k][i.reshape(-1)] for a,i in raw],axis=0) for k in raw[0][0]}
    delta=peak(pos-target['POSITION'])
    fields={}
    for j,u in enumerate(m.uv_layers):
        fields['UV'+str(j)]=peak(array(u.data,'uv',2)-target['TEXCOORD_'+str(j)])
    col=m.color_attributes[0]
    channels=array(col.data,'color',4)
    if col.domain=='POINT':channels=channels[idx]
    color=peak(channels-target['COLOR_0'])
    normal=array(m.corner_normals,'vector',3)
    normal_err=peak(normal-target['NORMAL'])
    # Blender 原生导入器会重算切线，也可能把浮点色变成八位。先记录，再在数学核对后另存原始浮点语义。
    m.calc_tangents(uvmap=m.uv_layers[0].name)
    t=array(m.loops,'tangent',3)
    s=array(m.loops,'bitangent_sign',1)[:,0]
    dot=(t*target['TANGENT'][:,:3]).sum(axis=1)
    tangent_error=float(np.max(np.degrees(np.arccos(np.clip(dot,-1,1)))))
    sign_mismatch=int(np.sum(s*target['TANGENT'][:,3]<0))
    if add_channels and delta<1.e-4 and max(fields.values())<.0001:
        for tag,kind,dim,values in [('RawTangent','FLOAT_VECTOR','vector',target['TANGENT'][:,:3]),('RawSign','FLOAT','value',target['TANGENT'][:,3]),('RawRGBA','FLOAT_COLOR','color',target['COLOR_0'])]:
            attr=m.attributes.new(tag,kind,'CORNER')
            attr.data.foreach_set(dim,np.ascontiguousarray(values,dtype=np.float32).reshape(-1))
        if meta['group']=='Wave':
            for j,n in enumerate(['Drift','Edge','Foam','Preserve']):
                attr=m.attributes.new(n,'FLOAT','CORNER')
                attr.data.foreach_set('value',np.ascontiguousarray(target['COLOR_0'][:,j],dtype=np.float32))
    direct=[errors(*x) for x in raw]
    state=dict(文件=meta['uri'],摘要=meta['sha256'],三角面=len(m.polygons),网格顶点=len(m.vertices),材质槽=list(m.materials.keys()),位置误差米=delta,导入UV误差=fields,导入法线分量最大误差=normal_err,原生顶点色格式=col.data_type,原生颜色最大误差=color,重算零切线数=int(np.sum(np.linalg.norm(t,axis=1)<.995)),重算切线最大角差=tangent_error,重算切线P99角差=float(np.percentile(np.degrees(np.arccos(np.clip(dot,-1,1))),99)),重算手性相反角点数=sign_mismatch,通道复原='RawRGBA' in m.attributes,直接检查=direct)
    return obj,state
def at(o,ins,meta,lod):
    o.matrix_world=Matrix.Translation(ins['translation'])@Matrix.Rotation(radians(ins['angleZ']),4,'Z')
    o.name=ins['id']+'_L'+str(lod)
    o['piece']=meta['key']
    o['source']=meta['uri']
    o['group']=meta['group']
    o['lod']=lod
    o['instance']=ins['id']
    o['origin_m']=list(ins['translation'])
    o['responsibility']=meta['collision']
    o.hide_render=lod!=0 or meta['group']=='标尺'
    o.hide_set(o.hide_render)
def light(s,name,a,b,w,sz,color):
    d=bpy.data.lights.new(name,'AREA')
    d.energy=w;d.shape='DISK';d.size=sz;d.color=color
    o=bpy.data.objects.new(name,d);s.collection.objects.link(o)
    o.location=a
    o.rotation_euler=(V(b)-V(a)).to_track_quat('-Z','Y').to_euler()
    return o
def camera(s,n,eye,aim,lens):
    d=bpy.data.cameras.new(n)
    d.lens=lens;d.sensor_fit='HORIZONTAL';d.sensor_width=36;d.clip_start=.007;d.clip_end=600
    c=bpy.data.objects.new('Cam_'+n,d)
    s.collection.objects.link(c)
    c.location=eye
    c.rotation_euler=(V(aim)-V(eye)).to_track_quat('-Z','Y').to_euler()
    return c
def setup(s):
    s.unit_settings.system='METRIC'
    s.unit_settings.scale_length=1
    s.render.engine='CYCLES'
    s.render.threads_mode='FIXED'
    s.render.threads=4
    s.cycles.samples=6
    s.cycles.use_denoising=True
    s.render.resolution_x=1440
    s.render.resolution_y=810
    s.render.resolution_percentage=100
    s.render.use_persistent_data=True
    s.world=bpy.data.worlds.new('Studio')
    s.world.color=(.245,.293,.317)
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    light(s,'Main',(-.5,8,15),(-18,17,1.4),13900,10,(1,.816,.628))
    light(s,'Rim',(-16,29,12),(-21,18,2.9),8150,8,(.76,.92,1))
    light(s,'Front',(-10.73,15,3),(-14.02,16,1.64),175,4,(1,.84,.64))
    light(s,'Tree',(.1,12,18),(12,25,6),12840,8,(.94,.95,.88))
    light(s,'Top',(-17.16,9,25),(-23,7,18),2440,6,(1,.912,.815))
    for k,ca in SURVEY['相机'].items():
        if ca['类型']!='PERSP':continue
        d=bpy.data.cameras.new(k[4:]);d.lens=ca['焦距毫米'];d.sensor_fit='HORIZONTAL';d.sensor_width=ca['传感器宽']
        d.clip_start,d.clip_end=ca['近远']
        c=bpy.data.objects.new(k,d);s.collection.objects.link(c)
        c.matrix_world=Matrix(ca['矩阵'])
    views=[('Kiosk',(-6,11,3.7),(-15.61,16.09,1.88),39),('Home',(-3,33.9,8.32),(-25.5,17.89,4.2),41),('Guard',(-19.8,-2.6,19.22),(-21.65,5.64,18.68),36),('Tree',(0.9,8.2,5.8),(12,25,6.13),28),('Bench',(6.16,22.48,1.42),(11.1,24.59,.645),32),('Joint',(-24.1,56.2,31.7),(-24,80,40.77),43),('BrewCheck',(-13.02,17.13,1.61),(-14.357,17.554,1.368),37),('CounterCheck',(-12.27,15.48,1.527),(-14.41,14.88,1.364),41),('Kit',(17.3,-25.4,13.66),(-6.4,16.3,8.68),29)]
    for n,eye,aim,lens in views:camera(s,n,eye,aim,lens)
    s.camera=bpy.data.objects['Cam_Kit']
    s.render.filepath='//SC_Exchange.png'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D':continue
            sp=area.spaces.active
            sp.overlay.show_overlays=False
            sp.clip_end=650
            sp.shading.color_type='MATERIAL'
            sp.shading.show_cavity=True
            sp.region_3d.view_perspective='CAMERA'
            sp.region_3d.view_camera_zoom=9
def assemble():
    target,name,*match=sys.argv[sys.argv.index('--')+1:]
    base=BIN if target=='Final' else EV/target
    target_file=SRC/(name+'.blend')
    if not bpy.app.background or bpy.data.filepath or target_file.exists():raise RuntimeError('仅限全新后台进程和文件名')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S=bpy.context.scene
    S.name='D07_Exchange'
    S.unit_settings.system='METRIC'
    S.unit_settings.scale_length=1
    assert not S.objects
    results=[]
    for p in sorted((base/'Meshes').rglob('*.glb')):
        meta=read(p.with_suffix('.json'))
        k=meta['key']
        lod=meta['lod']
        if match and k not in match:continue
        ob,report=import_one(p,meta)
        results.append(report)
        for j,ins in enumerate(meta['instances']):
            obj=ob.copy()if j else ob
            if j:S.collection.objects.link(obj)
            at(obj,ins,meta,lod)
        print('回读',p.name,'位置',report['位置误差米'],'颜色',report['原生颜色最大误差'],'重算切线角差',report['重算切线最大角差'],flush=True)
    S['note']='从空文件逐件真实导入，默认只显示首级。没有预先插入精模、灯光或地板。'
    setup(S)
    rec(EV/(name+'.json'),{'输入目录':base.relative_to(ROOT).as_posix(),'读取器':bpy.app.version_string,'开始网格数':0,'导入件数':len(results),'实例数':sum(o.type=='MESH'for o in S.objects),'结果':results})
    bpy.ops.wm.save_as_mainfile(filepath=str(target_file),compress=True)
if __name__=='__main__':assemble()