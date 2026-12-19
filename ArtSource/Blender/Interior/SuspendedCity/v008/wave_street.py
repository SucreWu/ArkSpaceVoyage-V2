"""在开好柜台安装口的同一第 52 帧只换水片级别。输出受光全图与两片实际可见的物件编号遮罩。"""
from pathlib import Path
import sys,bpy,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from join import *
def masks(s,folder):
    layer=bpy.context.view_layer
    layer.use_pass_object_index=True
    s.use_nodes=True
    s.render.use_compositing=True
    nt=s.node_tree
    src=nt.nodes.new('CompositorNodeRLayers')
    assert src.outputs['IndexOB'].enabled
    node=nt.nodes.new('CompositorNodeOutputFile')
    node.base_path=str(folder)
    node.format.file_format='PNG'
    node.format.color_mode='BW'
    node.format.color_depth='8'
    for i,label in enumerate(DIRECTIONS):
        test=nt.nodes.new('CompositorNodeIDMask')
        test.index=151+i
        test.use_antialiasing=False
        nt.links.new(src.outputs['IndexOB'],test.inputs[0])
        slot=node.inputs[0]if not i else node.file_slots.new(label)
        nt.links.new(test.outputs[0],slot)
    return node
def sample(tag,threads,width,spp,views,*steps):
    s=bpy.context.scene
    assert bpy.app.background and Path(bpy.data.filepath)==SRC/'SC_Mount.blend'and s.frame_current==52
    host=read(EV/'mount.json')['装配']
    src=SRC/'SC_Joined.blend'
    assert host==sha(Path(bpy.data.filepath)) and sha(src)==read(EV/'join_check.json')['装配']
    patch=read(BIN/'join.json')['tiles']
    out=EV/tag
    out.mkdir(exist_ok=True)
    originals=[ob for ob in s.objects if ob.get('group')=='Wave'and not ob.hide_render]
    assert len(originals)==2 and originals[0].active_material==originals[1].active_material
    mat=originals[0].active_material
    for ob in originals:ob.hide_render=True
    assert not any(ob.pass_index in (151,152)for ob in s.objects)
    with bpy.data.libraries.load(str(src),link=False)as (a,b):
        b.objects=list(patch.keys())
    active={}
    for ob in b.objects:
        key=source_id('Near'if ob['piece']=='Wave_Near'else 'Far',ob['lod'])
        assert patch[key]['triangles']==len(ob.data.polygons)
        assert ob.data.shape_keys and ob['assembly']=='join.json'
        s.collection.objects.link(ob)
        ob.data.materials[0]=mat
        ob.pass_index=151 if 'Near'in key else 152
        ob.hide_set(False)
        ob.hide_render=True
        ob.visible_shadow=False
        active[key]=ob
    assert len(active)==6
    s.frame_set(52)
    node=masks(s,out)
    s.render.threads_mode='FIXED'
    s.render.threads=int(threads)
    s.render.use_persistent_data=True
    s.render.resolution_x=int(width)
    s.render.resolution_y=int(width)*9//16
    s.render.resolution_percentage=100
    s.cycles.samples=int(spp)
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_mode='RGB'
    evidence=dict(装配=host,拼接=sha(src),接边=sha(BIN/'join.json'),母版=sha(PREV),脚本=sha(Path(__file__)),说明='固定第 52 帧、同机位、同曝光、同水材质、同一道具和街景，按顺序每次只改变近片或远片之一。开好安装口的静态宿主不做动画。亮暗图为 Cycles 渲染，灰度图为物件 ID 通道。',画面=[])
    last=None
    for step in steps:
        assert len(step)==2
        if last is not None:assert sum(x!=y for x,y in zip(last,step))==1
        last=step
        keys=[source_id(d,int(n)) for d,n in zip(DIRECTIONS,step)]
        for key,o in active.items():o.hide_render=key not in keys
        assert len([ob for ob in s.objects if ob.get('piece')and ob.get('source')and not ob.hide_render])==24
        for name in views.split(','):
            s.camera=bpy.data.objects['Cam_'+name]
            camera=SURVEY['相机'][s.camera.name]
            assert np.max(np.abs(np.array(s.camera.matrix_world)-np.array(camera['矩阵'])))<.00001
            k=name+'_'+step
            filename=out/(k+'.png')
            side=filename.with_suffix('.json')
            files=[filename]
            for i,d in enumerate(DIRECTIONS):
                node.file_slots[i].path=k+'_'+d+'_'
                files.append(out/(k+'_'+d+'_0052.png'))
            row=dict(镜头=name,近远=step,帧=52,切换=keys,三角面=[len(active[key].data.polygons)for key in keys],像素宽高=[s.render.resolution_x,s.render.resolution_y],采样=s.cycles.samples,种子=s.cycles.seed,曝光=s.view_settings.exposure,视场=camera['水平视场度'],脚本=evidence['脚本'])
            if side.exists():
                saved=read(side)
                assert all(saved[k]==v for k,v in row.items())
                assert all(saved['图像'][p.name]==sha(p) for p in files)
                row=saved
            else:
                assert not any(x.exists()for x in files)
                s.render.filepath=str(filename)
                start=time.perf_counter()
                bpy.ops.render.render(write_still=True)
                row.update(图像={p.name:sha(p)for p in files},秒=round(time.perf_counter()-start,3))
                rec(side,row)
            print('水体同街',k,row['秒'],'秒',flush=True)
            evidence['画面'].append(row)
    rec(EV/(tag+'.json'),evidence)
if __name__=='__main__':sample(*sys.argv[sys.argv.index('--')+1:])
