"""独立检查材质适配与可编辑动画。原始 GLB、空文件回读与第 4 段均保持不变。"""
from pathlib import Path
import bpy,sys
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seam import *
from roundtrip import array
def apply_leaf(mat):
    # 保持贴图与原裁切轮廓，叶背参与透光。透明处不参与半透明漫射。
    if mat.get('leafApplied'):return
    tree=mat.node_tree
    shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    output=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    rgb=shader.inputs['Base Color'].links[0].from_socket
    alpha=shader.inputs['Alpha'].links[0].from_socket
    def add(kind,x,y,label):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=shader.location+Vector((x,y))
        n.label=label
        return n
    back=add('BsdfTranslucent',310,450,'叶背受光')
    hole=add('BsdfTransparent',310,690,'遮罩外留空')
    cut=add('MixShader',570,590,'原始叶片裁切')
    mix=add('MixShader',800,230,'正背漫射比例')
    for source,target in [(rgb,back.inputs[0]),(alpha,cut.inputs[0]),(hole.outputs[0],cut.inputs[1]),(back.outputs[0],cut.inputs[2]),(shader.outputs[0],mix.inputs[1]),(cut.outputs[0],mix.inputs[2]),(mix.outputs[0],output.inputs[0])]:tree.links.new(source,target)
    mix.inputs[0].default_value=.31
    output.location=shader.location+Vector((1040,130))
    mat['leafApplied']=True
def lamps(o):
    # 按已校验分件表写入独立面属性。只恢复灯罩发光，不赋给整栋建筑或邻接金属。
    meta=read((BIN/o['source']).with_suffix('.json'))
    if not any(m=='lit'for n,m,t in meta['parts']):return 0
    data=o.data
    ids=[];heads={}
    for n,m,t in meta['parts']:
        k='Glass'if m in ('glass','laminate') else 'Body'
        heads.setdefault(k,[]).extend([1. if m=='lit' else 0.]*t)
    for k in heads:ids.extend(heads[k])
    assert len(ids)==len(data.polygons) and 'TaskLight' not in data.attributes
    value=data.attributes.new('TaskLight','FLOAT','FACE')
    value.data.foreach_set('value',np.array(ids,np.float32))
    mat=next(m for m in data.materials if '_Body' in m.name)
    tree=mat.node_tree
    shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    marker=tree.nodes.new('ShaderNodeAttribute')
    marker.attribute_name='TaskLight';marker.label='檐下灯与门灯'
    marker.location=shader.location+Vector((-570,-775))
    amp=tree.nodes.new('ShaderNodeMath');amp.operation='MULTIPLY';amp.inputs[1].default_value=3.1
    amp.location=shader.location+Vector((-286,-775));amp.label='灯罩表面发光'
    shader.inputs['Emission Color'].default_value=(1.,.78,.47,1.)
    tree.links.new(marker.outputs['Fac'],amp.inputs[0]);tree.links.new(amp.outputs[0],shader.inputs['Emission Strength'])
    return int(sum(ids))
def apply(mobile,flags):
    changed={}
    for o in mobile:
        if o.get('group')=='Wave' and 'Wave'in flags:
            o.data.materials[0]=bpy.data.materials['SC_Tide']
            o.visible_shadow=False
        if 'Glass' in flags:
            for j,m in enumerate(o.data.materials):
                if '_Glass' not in m.name:continue
                tag='SC_laminate' if o['group']=='Guard' else 'SC_glass'
                o.data.materials[j]=bpy.data.materials[tag]
                changed[o.name]=tag
        if o.get('group')=='Tree' and 'Leaf' in flags:
            for m in o.data.materials:
                if '_Foliage' in m.name:
                    apply_leaf(m)
                    changed[o.name]='0.31 叶背透射'
        if 'Lamp'in flags and o.get('piece')in ('Kiosk_Frame','Home_Bay'):
            t=lamps(o)
            if t:changed[o.name+'_lit']=t
    return changed
def move_wave(o,coeffs):
    data=o.data
    indices=array(data.loops,'vertex_index',1,np.int32).flatten()
    raw=array(data.attributes['Drift'].data,'value',1).flatten()
    weight=np.zeros(len(data.vertices))
    weight[indices]=raw
    assert np.allclose(weight[indices],raw)
    pts=array(data.vertices,'co',3).astype(np.float64)
    delta=basis(pts+np.array(o.location),weight)
    o.shape_key_add(name='Base',from_mix=False)
    for j,kind in enumerate(['LongA','LongB','ShortA','ShortB']):
        key=o.shape_key_add(name=kind,from_mix=False)
        key.data.foreach_set('co',(pts+delta[j]).astype(np.float32).ravel())
        key.slider_min=-2;key.slider_max=2
        for i in sorted({*range(1,289,3),52,288}):
            key.value=coeffs[i-1][j]
            key.keyframe_insert(data_path='value',frame=i,group='WorldPhase')
    for curve in data.shape_keys.animation_data.action.fcurves:
        for k in curve.keyframe_points:k.interpolation='LINEAR'
    o['phase']='世界行波，两片共用 52 帧零位，24 fps。'
def movement(s,o):
    m=read((BIN/o['source']).with_suffix('.json'))
    if m.get('motion')is None:return
    motion=m['motion']
    # 一段时间只动一件。展示开合与取放关系，不模拟手部握持。
    x=Vector(o['origin_m']);a=o.rotation_euler.z
    def put(i,v=(0,0,0),rot=0):
        o.location=x+Vector(v)
        o.keyframe_insert('location',frame=i,group='Hardware')
        if rot or motion.get('degrees'):
            o.rotation_euler.z=a+radians(rot)
            o.keyframe_insert('rotation_euler',index=2,frame=i,group='Hardware')
    if motion['type']=='slide':
        if 'openToClosed'in motion:
            low=8 if o['group']=='Home' else 67
            for t,k in [(0,0),(15,1),(22,1),(40,0)]:put(low+t,Vector(motion['openToClosed'])*k)
        elif o['piece']=='Hatch_L':
            for t,k in [(110,0),(129,1),(171,1),(189,0)]:put(t,Vector(motion['closedToOpen'])*k)
        else:return
    elif o['instance']=='L2' or o['instance']=='Cup_L':
        t0=130 if o['instance']=='L2' else 242
        for t,j,k in [(0,0,0),(4,1,0),(18,1,1),(22,1,1),(35,1,0),(39,0,0)]:
            put(t0+t,Vector(motion['delta'])*j+Vector(motion['extract'])*k)
    elif o['piece']=='Filter_Left':
        for t,r,j,k in [(191,0,0,0),(197,1,0,0),(200,1,1,0),(213,1,1,1),(218,1,1,1),(232,1,1,0),(235,1,0,0),(241,0,0,0)]:
            put(t,Vector(motion['delta'])*j+Vector(motion['extract'])*k,motion['degrees']*r)
    else:return
    for curve in o.animation_data.action.fcurves:
        for k in curve.keyframe_points:k.interpolation='SINE';k.easing='EASE_IN_OUT'
def stage():
    if not bpy.app.background or Path(bpy.data.filepath)!=SRC/'SC_Exchange.blend':raise RuntimeError('请从空文件重组版的后台副本打开')
    s=bpy.context.scene
    target=SRC/'SC_Surface.blend'
    if target.exists() or sha(PREV)!=SURVEY['SHA256']:raise RuntimeError('输出已占用或输入变化')
    with bpy.data.libraries.load(str(PREV),link=False)as (a,b):
        b.materials=['SC_Tide','SC_glass','SC_laminate']
    s.name='D07_Surfaces'
    s.frame_start=1;s.frame_end=288;s.render.fps=24
    flags=['Wave','Glass','Leaf','Lamp']
    meshes=[o for o in s.objects if o.type=='MESH' and o.get('piece')!='Measure']
    changed=apply(meshes,flags)
    coeffs=read(EV/'seam.json')['插值系数']
    for o in meshes:
        if o.get('group')=='Wave':move_wave(o,coeffs)
        else:movement(s,o)
    for t,label in [(8,'Home_Open'),(23,'Home_Locked'),(52,'Rest'),(82,'Door_Closed'),(129,'Hatch_Open'),(148,'Tray_Out'),(213,'Basket_Out'),(260,'Cup_Out')]:
        s.timeline_markers.new(label,frame=t)
    s.frame_set(52)
    s.camera=bpy.data.objects['Cam_Kiosk']
    s.render.filepath='//SC_Surface.png'
    s['note']='独立二次着色样板。原始导入件见 SC_Exchange。入户、侧门、托盘、滤杯、陶瓷杯依次开合。水面 288 帧共相位。'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    rec(EV/'adapt.json',dict(源=sha(SRC/'SC_Exchange.blend'),输出=sha(target),引用水材质=sha(PREV),调整=changed,时间标记={m.name:m.frame for m in s.timeline_markers},边界='只为复核适配与运动。杯子与滤杯左侧各示范一件，托盘只动 L2。人物、门联锁、力度和轨道控制未导出。'))
if __name__=='__main__':stage()
