"""按第 196 帧的求值几何做正交放大。橙色只来自背后的世界，单独诊断轮廓覆盖，不替代玩家实渲。"""
from pathlib import Path
import sys,bpy
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from neighbor import *
sys.path.append(str(SRC.parent/'v007'))
from water import ROWS,COLS,WIDTH
def glow(name,rgb):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    nt=m.node_tree
    out=nt.nodes.get('Material Output')
    n=nt.nodes.new('ShaderNodeEmission')
    n.inputs[0].default_value=(*rgb,1)
    nt.links.new(n.outputs[0],out.inputs[0])
    return m
def probe(folder):
    s=bpy.context.scene
    assert bpy.app.background and Path(bpy.data.filepath)==SRC/'SC_Joined.blend'
    d=read(EV/'join_check.json')
    assert d['装配']==sha(Path(bpy.data.filepath))
    fail=max(read(EV/'join.json')['初始对应偏差'],key=lambda q:q['点到邻线段最远米'])
    fr=fail['点到邻线段峰值帧']
    assert fr==196 and fail['点到邻线段细行']==1
    dest=EV/folder
    dest.mkdir(exist_ok=False)
    for obj in s.objects:obj.hide_render=True
    ref=bpy.data.objects['Wave_Near_L2']
    ref.hide_set(False)
    raw=SRC/'SC_Surface.blend'
    assert sha(raw)==d['原回读']
    with bpy.data.libraries.load(str(raw),link=False)as (a,b):
        b.objects=['Wave_Near_L2']
    old=b.objects[0]
    s.collection.objects.link(old)
    old.hide_set(False)
    assert (len(old.data.polygons),len(ref.data.polygons))==(5252,5304)
    with bpy.data.libraries.load(str(PREV),link=False)as (a,b):
        b.objects=['Ocean_W2']
    base=b.objects[0]
    s.collection.objects.link(base)
    base.hide_render=True
    grid=np.arange(len(ROWS)*WIDTH).reshape(len(ROWS),WIDTH)
    seg=grid[ROWS.index(-26):ROWS.index(26)+1,COLS.index(-33):COLS.index(25)+1]
    other,bind,idx,rule=neighbor(s,base,seg,WIDTH)
    assert read(BIN/'anchors.json')==rule
    s.frame_set(fr)
    dg=bpy.context.evaluated_depsgraph_get()
    v=array(other.evaluated_get(dg).data.vertices,'co',3).astype(float)+np.asarray(other.location)
    p=v[idx[np.searchsorted(bind,seg[:3,-1])]]
    center=p[1]
    axis=norm(p[2]-p[0])
    wide=p[1]-v[idx[np.searchsorted(bind,seg[0,-2])]]
    front=norm(np.cross(wide,axis))
    up=norm(np.cross(front,axis))
    mx=np.eye(4)
    mx[:3,:3]=np.stack([axis,up,front],axis=1)
    mx[:3,3]=center+front*2
    c=bpy.data.cameras.new('Join_Diagnostic')
    c.type='ORTHO'
    c.ortho_scale=1.28
    c.clip_start=.01
    c.clip_end=3.75
    s.camera=bpy.data.objects.new(c.name,c)
    s.collection.objects.link(s.camera)
    s.camera.matrix_world=Matrix(mx)
    s.world=bpy.data.worlds.new('Gap_Background')
    s.world.use_nodes=True
    s.world.node_tree.nodes.get('Background').inputs['Color'].default_value=(1.0,.131,.014,1)
    fill=glow('Tile_Ink',(.013,.156,.177))
    edge=glow('Other_Ink',(.33,.606,.565))
    other.data.materials.append(edge)
    old.data.materials[0]=fill
    ref.data.materials[0]=fill
    s.render.engine='CYCLES'
    s.cycles.samples=6
    s.cycles.use_denoising=False
    s.cycles.use_adaptive_sampling=False
    s.render.film_transparent=False
    s.render.threads_mode='FIXED'
    s.render.threads=3
    s.render.resolution_percentage=100
    s.render.resolution_x=1536
    s.render.resolution_y=864
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_mode='RGB'
    s.render.image_settings.color_depth='8'
    s.view_settings.view_transform='Standard'
    s.view_settings.look='None'
    s.view_settings.exposure=0
    s.view_settings.gamma=1
    record=[]
    for title,old_run in [('Before',True),('After',False)]:
        ref.hide_render=old_run
        old.hide_render=not old_run
        s.render.filepath=str(dest/(title+'.png'))
        bpy.ops.render.render(write_still=True)
        file=Path(s.render.filepath)
        record.append(dict(路径=file.relative_to(EV).as_posix(),摘要=sha(file),三角面=len((old if old_run else ref).data.polygons)))
    q=dict(相机=mx.tolist(),说明='同一帧、同一正交相机、同一组无光照颜色，真实形态键求值。深色为近片低级，浅色为相邻母面的一列检具。两版检具都采用相同的局部原点。橙色只有背景，能透过几何空隙看见。视野宽度只有 1.28 米，不代表玩家眼中的破口大小。',角点=p.tolist(),帧=fr,水平米=c.ortho_scale,输出=record,来源=sha(EV/'join_check.json'),脚本=sha(Path(__file__)))
    rec(EV/(folder+'.json'),q)
if __name__=='__main__':probe(sys.argv[sys.argv.index('--')+1])
