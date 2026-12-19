"""只读组合复拍。在同一时刻、镜头、灯具和色彩管理下对比精细母版与空文件回读件。"""
import bpy,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
import geometry
src=SRC/'SC_Exchange.blend'
groups=set(KIOSK)|{'Arbor','Foliage','Basin'}
walk={'Walk_Home','Walk_JambS','Walk_JambN','Walk_Inset'}
O=None
def rest_of_sea(s,original):
    # 仅切去两块覆盖的原始面，外圈、近浪、背板和其他区域都延用 52 帧母面。
    sys.path.insert(0,str(SRC.parent/'v007'))
    from water import ROWS,COLS,WIDTH
    assert s.frame_current==52
    mesh=original.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    i0=ROWS.index(-26);i1=ROWS.index(26)
    u0=COLS.index(-33);u1=COLS.index(25)
    assert WIDTH==len(COLS)
    count=(u1-u0)*(i1-i0)
    coords=np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get('co',coords.ravel())
    shade=np.empty_like(coords)
    mesh.vertices.foreach_get('normal',shade.ravel())
    faces=[];smooth=[]
    for f in mesh.polygons:
        a=list(f.vertices)
        lo=min(a)
        r,c=divmod(lo,WIDTH)
        if i0<=r<i1 and u0<=c<u1:
            assert len(a)==4 and set(a)=={lo,lo+1,lo+WIDTH,lo+WIDTH+1}
            continue
        faces.append(a)
        smooth.append(f.use_smooth)
    assert len(mesh.polygons)-len(faces)==count
    rim=bpy.data.meshes.new('Outer_Surface_52')
    rim.from_pydata(coords.tolist(),[],faces)
    rim.polygons.foreach_set('use_smooth',np.array(smooth,dtype=bool))
    rim.update()
    rim.normals_split_custom_set_from_vertices(shade.tolist())
    for channel in ('Drift','Edge','Foam','Preserve'):
        v=np.empty(len(mesh.vertices),np.float32)
        mesh.attributes[channel].data.foreach_get('value',v)
        rim.attributes.new(channel,'FLOAT','POINT').data.foreach_set('value',v)
    extra=bpy.data.objects.new('Surround',rim)
    s.collection.objects.link(extra)
    rim.materials.append(original.active_material)
    extra.visible_shadow=False
    original.hide_render=True
    return count,coords
def swap(s):
    note={'隐藏原件':[],'替换实例':[]}
    for o in s.objects:
        if o.hide_render or o.type not in ('MESH','CURVE','FONT'):continue
        c=o.users_collection[0].name
        if c in groups or c.startswith(('Home_','Guard_')) or o.name in walk:
            o.hide_render=True
            note['隐藏原件'].append(o.name)
    ocean=O['Ocean_W2']
    mat=ocean.active_material
    count,coords=rest_of_sea(s,ocean)
    note['移出水面四边形']=count
    selected=[]
    for p in sorted((BIN/'Meshes').glob('*.json')):
        m=read(p)
        if m['group']=='标尺':continue
        selected.extend(ins['id']+'_L0' for ins in m['instances'])
    assert len(set(selected))==24
    with bpy.data.libraries.load(str(src),link=False)as (srcdata,destdata):
        assert set(selected)<=set(srcdata.objects)
        destdata.objects=selected
    mobile=[]
    from water import COLS,ROWS,WIDTH
    u0=COLS.index(-33);u1=COLS.index(25)
    for o in destdata.objects:
        assert o is not None and o.type=='MESH'
        s.collection.objects.link(o)
        o.hide_render=False
        note['替换实例'].append(o.name)
        if o['group']=='Wave':
            data=o.data
            a=np.empty((len(data.vertices),3),np.float32)
            data.vertices.foreach_get('co',a.ravel())
            v=a+np.array(o.location)
            # 比对原面上每个截面采样点。新加的中行由两侧线性细分，仅核对原始点。
            indices=np.empty(len(data.loops),np.int32)
            data.loops.foreach_get('vertex_index',indices)
            uv=np.empty((len(data.loops),2),np.float32)
            data.uv_layers[1].data.foreach_get('uv',uv.ravel())
            byvertex=np.zeros((len(v),2))
            byvertex[indices]=uv
            order=np.lexsort((byvertex[:,0],byvertex[:,1]))
            grid=v[order].reshape(-1,u1-u0+1,3)
            start,end=(-26,0)if o['piece']=='Wave_Near' else (0,26)
            expected=coords[:len(ROWS)*WIDTH].reshape(len(ROWS),WIDTH,3)[ROWS.index(start):ROWS.index(end)+1,u0:u1+1]
            gap=float(np.max(np.abs(grid[::2]-expected)))
            assert gap<.00001
            note[o['piece']+'采样误差米']=gap
            for ch in ('Drift','Edge','Foam','Preserve'):assert ch in data.attributes
            data.materials[0]=mat
            o.visible_shadow=False
        mobile.append(o)
    return note,mobile
def run():
    global O
    tag,variant,nt,*requests=sys.argv[sys.argv.index('--')+1:]
    s=geometry.scene()
    O=bpy.data.objects
    assert s.frame_current==52 and sha(PREV)==SURVEY['SHA256']
    data={'来源':sha(PREV),'重组':sha(src),'画面':[],'方案':variant,'固定帧':52,'范围':'仅替换首级。角色、车、窗、灯、反射环境与其余街景来自第 4 段。水块按回读浮点属性套用第 4 段材质。其他试件用 GLB 原样导入的材质。'}
    if variant=='Source':mobile=[]
    else:
        record,mobile=swap(s)
        data.update(record)
    if variant=='NoGlass':
        # 同一份 GLB 单独关闭陈列玻璃混合，保留背后结构和整个柜架。
        for o in mobile:
            if o['piece'] not in ['Hatch_L','Hatch_R','Kiosk_Frame']:continue
            for m in o.data.materials:
                if '_Glass'not in m.name:continue
                for n in m.node_tree.nodes:
                    if n.type=='MATH':
                        for x in n.inputs:
                            if not x.is_linked and abs(x.default_value-.071)<.0001:x.default_value=0
    if variant=='NoCrown':
        for o in mobile:
            if o['piece']=='Arbor':o.hide_render=True
    s.render.threads_mode='FIXED'
    s.render.threads=int(nt)
    s.render.use_persistent_data=True
    s.render.resolution_percentage=100
    for code in requests:
        # 每个镜头独立声明分辨率，允许长任务中断后核对输入和摘要再续渲。
        directory,cam,size,ns=code.split('/')
        w=int(size);h=round(w*9/(20 if 'Wide' in directory else 16))
        s.render.resolution_x=w
        s.render.resolution_y=h
        s.cycles.samples=int(ns)
        s.camera=O['Cam_'+cam]
        matrix=np.asarray(s.camera.matrix_world)
        assert abs(matrix-np.asarray(SURVEY['相机']['Cam_'+cam]['矩阵'])).max()<.00001
        folder=EV/directory
        folder.mkdir(exist_ok=True)
        dest=folder/(cam+'.png')
        desc=folder/(cam+'.json')
        item=dict(文件=dest.relative_to(EV).as_posix(),光心=matrix[:3,3].tolist(),方案=variant,时刻=52,分辨率=[w,h],采样=int(ns),母版=data['来源'],重组=data['重组'],脚本=sha(Path(__file__)))
        if dest.exists():
            previous=read(desc)
            assert all(previous[k]==v for k,v in item.items()) and sha(dest)==previous['摘要']
            data['画面'].append(previous)
            continue
        s.render.filepath=str(dest)
        t=time.perf_counter()
        bpy.ops.render.render(write_still=True)
        item.update(耗时秒=round(time.perf_counter()-t,3),摘要=sha(dest))
        data['画面'].append(item)
        rec(desc,item)
        print('复拍',directory,cam,item['耗时秒'],'秒',flush=True)
    rec(EV/(tag+'.json'),data)
if __name__=='__main__':run()
