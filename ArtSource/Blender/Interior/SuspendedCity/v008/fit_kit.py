"""把试装包重新读出的柜罩和水片分别接回第 52 帧，装配外形与着色分开核对。"""
from pathlib import Path
import bpy,sys,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from roundtrip import array
from decode import *
inputs=SRC/'SC_Kit.blend'
def replace(names):
    s=bpy.context.scene
    original={k:bpy.data.objects[k]for k in names}
    with bpy.data.libraries.load(str(inputs),link=False)as (a,b):
        assert set(names)<=set(a.objects)
        b.objects=list(names)
    report={}
    for tag,ob in zip(names,b.objects):
        base=original[tag]
        assert base['source']==ob['source']and not base.hide_render and base['instance']==ob['instance']
        assert np.max(abs(np.array(base.matrix_basis)-np.array(ob.matrix_basis)))<.000001
        a=base.data
        m=ob.data
        assert len(a.materials)==len(m.materials)
        entry=dict(初始面数=len(a.polygons),替换面数=len(m.polygons),材料=[t.name for t in a.materials])
        if tag.startswith('Kiosk_'):
            ia=array(a.loops,'vertex_index',1,np.int32).ravel()
            im=array(m.loops,'vertex_index',1,np.int32).ravel()
            assert np.array_equal(array(a.vertices,'co',3)[ia],array(m.vertices,'co',3)[im])
            assert all(np.array_equal(array(a.uv_layers[i].data,'uv',2),array(m.uv_layers[i].data,'uv',2))for i in range(2))
            assert np.array_equal(array(a.attributes['RawRGBA'].data,'color',4),array(m.attributes['RawRGBA'].data,'color',4))
            assert np.array_equal(array(a.polygons,'material_index',1,np.int32),array(m.polygons,'material_index',1,np.int32))
            changed=np.linalg.norm(array(a.corner_normals,'vector',3)-array(m.corner_normals,'vector',3),axis=1)>.0002
            entry.update(位置与UV保持=True,颜色与槽位保持=True,变化法线角点=int(changed.sum()))
            assert 0<changed.sum()<800
        for j,mat in enumerate(a.materials):m.materials[j]=mat
        base.data=m
        base['assembly']='Kit'
        report[tag]=entry
    bpy.context.view_layer.update()
    return report
def install(target,tag):
    out=SRC/(target+'.blend')
    assert bpy.app.background and Path(bpy.data.filepath)==SRC/'SC_Mount.blend'and not out.exists()
    assert sha(Path(bpy.data.filepath))==read(EV/'mount.json')['装配']
    s=bpy.context.scene
    assert s.frame_start==s.frame_current==s.frame_end==52
    parts=replace(['Kiosk_Frame_L0','Wave_Near_L0','Wave_Far_L0'])
    s.camera=bpy.data.objects['Cam_G']
    s.name='D07_KitFit'
    s['note']='本地 GLB 试装包。第 52 帧装配，三块柜罩与两片海面已更新。仅替换 24 个首级实例，人物、其他街道、轨道和照明延用 v007。'
    s.render.filepath='//SC_Fit_Frame.png'
    for o in s.objects:
        if not o.get('source')or not o.get('piece')or o.hide_render:continue
        o['assembly']='Kit'
        o['modelHash']=sha(EV/'Kit'/o['source'])
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(out),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    assert s.frame_current==52 and s.camera.name=='Cam_G'
    assert s.objects['Walk_Street'].hide_render and not s.objects['Street_Pocket'].hide_render
    values={}
    for o in s.objects:
        if not o.get('source')or not o.get('piece')or o.hide_render:continue
        f=EV/'Kit'/o['source']
        meta=read(f.with_suffix('.json'))
        a=read_glb(f)[1]
        m=o.data
        ix=array(m.loops,'vertex_index',1,np.int32).ravel()
        pos=array(m.vertices,'co',3)[ix]
        flat=lambda k:np.concatenate([v[k][t.ravel()]for v,t in a])
        assert np.array_equal(flat('POSITION'),pos)
        assert np.array_equal(flat('COLOR_0'),array(m.attributes['RawRGBA'].data,'color',4))
        assert np.array_equal(flat('TANGENT')[:,:3],array(m.attributes['RawTangent'].data,'vector',3))
        assert np.array_equal(flat('TANGENT')[:,3:],array(m.attributes['RawSign'].data,'value',1))
        assert all(np.array_equal(flat('TEXCOORD_'+str(i)),array(m.uv_layers[i].data,'uv',2))for i in range(2))
        assert sha(f)==o['modelHash']==meta['sha256']
        values[o.name]=dict(摘要=sha(f),三角面=len(m.polygons))
    assert len(values)==24 and sum(k['三角面']for k in values.values())==89206
    data=dict(装配=sha(out),重组=sha(inputs),原试装=sha(SRC/'SC_Mount.blend'),脚本=sha(Path(__file__)),实例表=sha(EV/'Kit/instances.json'),变更=parts,校验=values,说明='只看 G、H 时，另用 Ward 目录的单变量试拍，仅替换柜罩法线和相应切线。完整试装同时含两片海的侧沿调整。')
    rec(EV/(tag+'.json'),data)
    print('已重开并核对 24 个实例',parts,flush=True)
def check_glass(folder,threads,*views):
    s=bpy.context.scene
    assert bpy.app.background and Path(bpy.data.filepath)==SRC/'SC_Mount.blend'
    changes=replace(['Kiosk_Frame_L0'])
    assert s.frame_current==52 and s.cycles.samples==8
    s.render.threads_mode='FIXED'
    s.render.threads=int(threads)
    s.render.use_persistent_data=True
    out=EV/folder
    out.mkdir(exist_ok=True)
    rows=[]
    for shot in views:
        s.camera=bpy.data.objects['Cam_'+shot]
        assert np.max(abs(np.array(s.camera.matrix_world)-np.array(SURVEY['相机'][s.camera.name]['矩阵'])))<1.e-5
        file=out/(shot+'.png')
        if file.exists():raise FileExistsError(file)
        s.render.filepath=str(file)
        bpy.ops.render.render(write_still=True)
        rows.append(dict(镜头=shot,原图=sha(EV/'Mounted'/file.name),复拍=sha(file)))
    rec(EV/(folder+'.json'),dict(原装配=sha(Path(bpy.data.filepath)),回读=sha(inputs),变更=changes,说明='同画幅 1920 × 1080，同一机位、灯光、材质、槽位、原始位置、UV、颜色，仅缓解柜罩法线被端盖拉偏，并重正交化切线。',画面=rows))
if __name__=='__main__':
    mode,*args=sys.argv[sys.argv.index('--')+1:]
    if mode=='build':install(*args)
    elif mode=='glass':check_glass(*args)
    else:raise KeyError(mode)
