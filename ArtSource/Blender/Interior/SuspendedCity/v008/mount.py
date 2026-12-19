"""独立第 52 帧装配。给亭内地板开槽，保留全部源物件、通行面和原始交换模型。"""
import sys,bpy,time,bmesh
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bed import *
import context,geometry
from adapt import apply
from mathutils import Vector
def create(target,tag):
    file=SRC/(target+'.blend')
    shared=BIN/(tag+'.json')
    checks=EV/(tag+'.json')
    assert not any(x.exists()for x in [file,shared,checks])
    xy,faces,table=make()
    s=geometry.scene()
    context.O=bpy.data.objects
    record,items=context.swap(s)
    edited=apply(items,['Glass','Leaf','Lamp'])
    assert len(items)==24 and s.frame_current==52
    src=bpy.data.objects['Walk_Street']
    assert src.type=='MESH' and not src.hide_render and src.active_material.name=='SC_DeckTile'
    before=[list(src.matrix_world@v.co)for v in src.data.vertices]
    assert set(map(tuple,before))==set(map(tuple,xy[:8]))
    mesh=bpy.data.meshes.new('Street_Pocket_Surface')
    mesh.from_pydata(xy.tolist(),[],faces.tolist())
    mesh.materials.append(src.active_material)
    mesh.update()
    item=bpy.data.objects.new('Street_Pocket',mesh)
    s.collection.objects.link(item)
    for name in record['隐藏原件']+['Ocean_W2']:
        o=bpy.data.objects[name]
        assert o.hide_render
        o.hide_set(True)
    src.hide_render=True
    src.hide_set(True)
    item['role']='displayOnly'
    item['note']='地板视觉安装口。通行高度只由 Walk_Street 和分层表决定。'
    for meshobj in items:meshobj.hide_set(False)
    s.camera=bpy.data.objects['Cam_H']
    s.frame_start=s.frame_end=52
    s.name='D07_Mount'
    s['note']='静态第 52 帧对拍，柜台和人物来自不同来源。角色未导入 GLB。转到 Cam_B、Cam_G、Cam_H 看底板。动画另见 v007 母版与 SC_Surface。'
    s.render.resolution_x=1920
    s.render.resolution_y=1080
    s.render.resolution_percentage=100
    s.cycles.samples=8
    s.render.filepath='//SC_Mount_Frame.png'
    for area in bpy.context.screen.areas if bpy.context.screen else []:
        if area.type=='VIEW_3D':
            region=area.spaces.active
            region.region_3d.view_perspective='CAMERA'
            region.overlay.show_overlays=False
            region.shading.type='SOLID'
            region.shading.color_type='MATERIAL'
    bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False,use_scripts=False)
    d=bpy.context.scene
    q=bpy.data.objects
    assert d.frame_start==d.frame_end==d.frame_current==52 and d.camera==q['Cam_H']
    assert q['Walk_Street'].hide_render and not q['Street_Pocket'].hide_render
    assert [list(q['Walk_Street'].matrix_world@v.co)for v in q['Walk_Street'].data.vertices]==before
    assert all(not q[obj].hide_render and q[obj].visible_get() for obj in record['替换实例'])
    assert all(q[obj].hide_render and not q[obj].visible_get() for obj in record['隐藏原件'])
    new=q['Street_Pocket'].data
    test=np.array([list(v.co)for v in new.vertices],np.float32)
    idx=np.array([list(f.vertices)for f in new.polygons],np.int32)
    assert np.array_equal(xy,test)and np.array_equal(faces,idx)
    bm=bmesh.new()
    bm.from_mesh(new)
    assert bm.calc_volume(signed=True)>0 and all(e.is_manifold and e.is_contiguous for e in bm.edges)
    bm.free()
    street=q['Kiosk_Frame_L0']
    pts=np.array([list(street.matrix_world@v.co)for v in street.data.vertices],np.float32)
    assert all(np.any((pts==v).all(axis=1))for v in test[8:12])
    assert sha(BIN/'walk.json')==table['通行表摘要']
    rec(shared,table)
    use=[o for o in d.objects if o.type=='MESH'and o.get('source') and not o.hide_render]
    assert len(use)==24
    evidence=dict(母版=sha(PREV),重组=sha(context.src),装配=sha(file),开槽数据=sha(shared),脚本=sha(Path(__file__)),适配=sha(SRC/'adapt.py'),适配件=edited,口沿匹配角点=4,街道顶点保持=True,初始帧=d.frame_current,实例=sorted(o.name for o in use),原始件隐藏数=len(record['隐藏原件']),几何与装配='视觉底板、通行表和 GLB 隔离。新槽与三档亭底标高、口沿一致。新槽闭合。',边界='静态第 52 帧展示。其余街道与人物均来自 v007。该文件不用于连拍，未进入 UE。')
    rec(checks,evidence)
    print('已单独复核 24 个实例及安装口',table['技术复验'],flush=True)
def pictures(folder,tag,threads,*angles):
    q=read(EV/(tag+'.json'))
    assert q['装配']==sha(Path(bpy.data.filepath))and bpy.app.background
    s=bpy.context.scene
    assert s.frame_current==52 and s.cycles.samples==8
    s.render.threads_mode='FIXED'
    s.render.threads=int(threads)
    s.render.use_persistent_data=True
    out=EV/folder
    out.mkdir(exist_ok=True)
    records=[]
    for key in angles:
        s.camera=bpy.data.objects['Cam_'+key]
        assert np.max(abs(np.array(s.camera.matrix_world)-np.array(SURVEY['相机'][s.camera.name]['矩阵'])))<1.e-5
        path=out/(key+'.png')
        note=path.with_suffix('.json')
        if path.exists():
            row=read(note)
            assert row['摘要']==sha(path)and row['输入']==q['装配']
        else:
            s.render.filepath=str(path)
            before=time.perf_counter()
            bpy.ops.render.render(write_still=True)
            row=dict(摘要=sha(path),输入=q['装配'],镜头=key,横向像素=s.render.resolution_x,采样=s.cycles.samples,耗时秒=round(time.perf_counter()-before,2))
            rec(note,row)
            print('嵌平复拍',key,row['耗时秒'],'秒',flush=True)
        records.append(row)
    # Windows 文件名忽略大小写。灯光设置与同名视图组分开保存，已有逐张记录只做复核。
    name=folder+'Views' if folder.casefold()==tag.casefold() else folder
    target=EV/(name+'.json')
    if target.is_file():
        assert read(target)==records
    else:rec(target,records)
if __name__=='__main__':
    command,*args=sys.argv[sys.argv.index('--')+1:]
    if command=='build':create(*args)
    elif command=='render':pictures(*args)
    else:raise KeyError(command)
