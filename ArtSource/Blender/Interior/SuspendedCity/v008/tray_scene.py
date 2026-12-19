"""在同一街道文件重放陈列试验。只改变中级面包的截面和表面法线，在独立后台保存备选。"""
from pathlib import Path
import sys,bpy,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
from counter_lod import params,flip
from tray_read import ids
from roundtrip import array
from decode import read_glb
regions={'D':(486,448,480,240),'H':(390,358,432,252),'G':(32,676,240,184),'B':(290,680,144,128)}
def prepare():
    src=SRC/'SC_Service.blend'
    assert bpy.app.background and Path(bpy.data.filepath)==src and sha(src)==read(EV/'service.json')['装配']
    assert sha(SRC/'SC_Kit.blend')==read(EV/'mcp_kit.json')['摘要']
    plan=read(EV/'MixCheck.json')
    assert plan['来源']==sha(EV/'Kit/instances.json') and plan['方案']['Mixed']['非支撑相交位置']==0
    s=bpy.context.scene
    assert s.frame_current==52 and s.cycles.samples==8 and not s.render.use_border
    assert s.render.resolution_x==1920 and s.render.resolution_y==1080
    flip(s,params['Mixed'],plan['方案']['Mixed'])
    return s
def replace(s,tag):
    assert tag in ('Matte','Crust')
    src=SRC/('SC_'+tag+'.blend')
    log=read(EV/('Read'+tag+'.json'))
    assert sha(src)==log['文件'] and log['动作']['相交位置']==0 and log['动作']['检查位置']==11153
    with bpy.data.libraries.load(str(src),link=False)as (m,d):
        d.objects=[log['实例'][i]for i in ids]
    for i,copy in zip(ids,d.objects):
        live=s.objects[i+'_L1']
        assert live['piece']==copy['piece']and live['instance']==copy['instance']==i and copy['lod']==1
        assert not live.hide_render and live.visible_get()
        assert np.max(abs(np.array(copy.matrix_basis)-np.array(live.matrix_basis)))<1.e-6
        p=EV/tag/copy['source']
        assert sha(p)==copy['modelHash']
        material=read(p.with_suffix('.json'))
        assert material['sha256']==copy['modelHash']
        assert len(copy.data.polygons)==material['triangles']
        idx=array(copy.data.loops,'vertex_index',1,np.int32).ravel()
        v=array(copy.data.vertices,'co',3)[idx]
        assert np.array_equal(v,np.concatenate([a['POSITION'][f.ravel()]for a,f in read_glb(p)[1]]))
        live.data=copy.data
        live['study']=tag
        live['modelHash']=copy['modelHash']
        live['source']=tag+'/'+copy['source']
    bpy.context.view_layer.update()
def audit(s,tag):
    group=[o for o in s.objects if o.get('piece')and not o.hide_render]
    assert len(group)==24 and all(o.visible_get()for o in group)
    kiosk=[o for o in group if o['group']=='Kiosk']
    assert len(kiosk)==16
    cost=sum(len(o.data.polygons)for o in kiosk)
    all_cost=sum(len(o.data.polygons)for o in group)
    assert cost==(19916 if tag=='Mixed'else 19988)and all_cost==89206-21524+cost
    row={o['instance']:dict(简称=o.name,层级=o['lod'],摘要=o['modelHash'],三角面=len(o.data.polygons),材质槽=len(o.material_slots))for o in kiosk}
    return dict(亭体合计=cost,可见交换件合计=all_cost,原始包=sha(EV/'Kit/instances.json'),实例=row,材质槽合计=sum(i['材质槽']for i in row.values()))
def probe(threads,folder):
    s=prepare()
    q=s.render
    q.threads_mode='FIXED'
    q.threads=int(threads)
    q.use_persistent_data=True
    out=EV/folder
    out.mkdir(exist_ok=False)
    data=dict(来源=sha(Path(bpy.data.filepath)),光照=s.view_settings.exposure,种子=s.cycles.seed,采样=s.cycles.samples,帧=s.frame_current,原幅窗口=regions,组别={},图像={},说明='在原幅画面左上角计像素。各机位同裁切，原有中级折角与两项新候选对照。候选共用同一几何和色彩，最后一项只改法线。')
    q.use_border=q.use_crop_to_border=True
    lamps={o.name:o.data.energy for o in s.objects if o.type=='LIGHT'}
    for tag in ('Mixed','Crust','Matte'):
        if tag!='Mixed':replace(s,tag)
        data['组别'][tag]=audit(s,tag)
        assert lamps=={o.name:o.data.energy for o in s.objects if o.type=='LIGHT'}
        for key,(x,y,w,h)in regions.items():
            s.camera=s.objects['Cam_'+key]
            assert np.max(abs(np.array(s.camera.matrix_world)-np.asarray(SURVEY['相机'][s.camera.name]['矩阵'])))<1.e-5
            q.border_min_x=(x+.05)/1920
            q.border_max_x=(x+w+.05)/1920
            q.border_min_y=(1080-y-h+.05)/1080
            q.border_max_y=(1080-y+.05)/1080
            p=out/(tag+'_'+key+'.png')
            q.filepath=str(p)
            t=time.perf_counter()
            bpy.ops.render.render(write_still=True)
            assert struct.unpack_from('>II',p.read_bytes(),16)==(w,h)
            data['图像'][p.name]=dict(摘要=sha(p),耗时=round(time.perf_counter()-t,2))
            print('局部试拍',tag,key,data['图像'][p.name]['耗时'],flush=True)
    rec(EV/(folder+'.json'),data)
def save(tag,folder,stem):
    dest=SRC/('SC_'+stem+'.blend')
    note=EV/(stem.lower()+'.json')
    assert not(dest.exists()or note.exists())
    ref=read(EV/(folder+'.json'))
    s=prepare()
    replace(s,tag)
    trial=audit(s,tag)
    assert trial==ref['组别'][tag]
    s.name='D07_'+stem
    s.camera=s.objects['Cam_D']
    s.render.filepath='//SC_'+stem+'.png'
    s['description']='餐亭近景备选，第 52 帧，一共 24 个交换件。六盘和两杯中级，其余首级。四盘按独立试件取用。服装和街道沿用原场景。'
    s['study']=tag
    if bpy.context.screen:
        for a in bpy.context.screen.areas:
            if a.type=='VIEW_3D':
                view=a.spaces.active
                view.region_3d.view_perspective='CAMERA'
                view.overlay.show_overlays=False
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(dest),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    assert audit(s,tag)==trial and s.frame_current==52 and s.camera.name=='Cam_D'
    assert not bpy.data.libraries and all(a.packed_files for a in bpy.data.images if a.source=='FILE'and a.users)
    report=dict(装配=sha(dest),来源=ref['来源'],选用=tag,试验=sha(EV/(folder+'.json')),回读=sha(EV/('Read'+tag+'.json')),明细=trial,范围='第 52 帧替代方案。原有首级试装和归档保留，未覆盖。')
    rec(note,report)
    print('独立备选',tag,trial['亭体合计'],trial['可见交换件合计'],flush=True)
if __name__=='__main__':
    cmd,*args=sys.argv[sys.argv.index('--')+1:]
    {'probe':probe,'save':save}[cmd](*args)
