"""仅用原包层级对陈列盘与杯组做混用试验。记录装配与行程，不写回首级母版。"""
from pathlib import Path
import sys,bpy,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from articulation import assembly,check_slot
from elements import *
from decode import read_glb
from roundtrip import array
tray=('L1','L2','L3','R1','R2','R3')
cups=('Cup_L','Cup_R')
params={'All':(),'Trays':tray,'Mixed':tray+cups}
catalog=EV/'Kit'
def costs(ids):
    package=read(catalog/'instances.json')
    levels={m['id']:m['lod']for m in package['models']}
    items={}
    images={}
    unique={}
    expected=[]
    for row in package['instances']:
        if row['sourceCollection']!='Kiosk':continue
        i=row['id']
        k=int(i in ids)
        record=levels[row['model']][k]
        p=catalog/record['uri']
        meta=read(p.with_suffix('.json'))
        assert meta['triangles']==record['triangles'] and meta['sha256']==sha(p)==record['sha256']
        items[i]=dict(件名=row['model'],级别=k,三角面=meta['triangles'],摘要=meta['sha256'],枢轴=row['translation'],方位=row['angleZ'])
        unique[meta['sha256']]=meta['bytes']
        expected.append(len(meta['materials']))
        for q in meta['textures']:
            image=catalog/'Textures'/q['file']
            assert sha(image)==q['sha256']
            if q['sha256']in images:continue
            w,h=struct.unpack_from('>II',image.read_bytes(),16)
            size=0
            while True:
                size+=4*w*h
                if w==h==1:break
                w=max(w//2,1)
                h=max(h//2,1)
            images[q['sha256']]=size
    assert len(items)==16 and set(ids)<=items.keys()
    return dict(选用=items,合计三角面=sum(q['三角面']for q in items.values()),原型文件数=len(unique),实例数=len(items),实例材质槽合计=sum(expected),文件合计字节=sum(unique.values()),去重纹理数=len(images),展开估算含缩略字节=sum(images.values()))
def verify(tag):
    kit=read(EV/'kit_movement.json')
    assert kit['相交位置']==0 and kit['合计位置']==11153
    lower=assembly(['Kit'],1)
    choices={}
    for slot,ids in params.items():
        info=costs(ids)
        print(slot,'三角面',info['合计三角面'],'图像估算',info['展开估算含缩略字节'],flush=True)
        choices[slot]=info
        if not ids:continue
        model,parts,g,motion,hashes=assembly(['Kit'])
        for i in ids:
            assert np.array_equal(model[i],lower[0][i])and motion[i]==lower[3][i]
            for key in parts[i]:g.pop(key)
            parts[i]=lower[1][i]
            for key in parts[i]:g[key]=lower[2][key]
        rows=check_slot(model,parts,g,motion,list(kit['明细']))
        support={k:float(g[k+'/Cup_Foot'][0][:,2].min()-g['Kiosk_Frame/Brew_Tray'][0][:,2].max())for k in cups}
        total=sum(r['检查位置']for r in rows.values())
        count=sum(r['相交位置']for r in rows.values())
        assert total==kit['合计位置']
        info.update(同级原点和行程保持=True,明细=rows,行程采样数=total,非支撑相交位置=count,杯底高差米=support)
        print(slot,'共',total,'非支撑相交位置',count,'杯底',support,flush=True)
    assert [choices[k]['合计三角面']for k in params]==[21524,20260,19916]
    rec(EV/(tag+'.json'),dict(来源=sha(catalog/'instances.json'),原始行程=sha(EV/'kit_movement.json'),方案=choices,说明='仅统计整座亭面向玩家的 16 个实例。按组先只换六个托盘，再换两只杯。每一步均将该组从 L0 换至同包 L1。没有增加原型。纹理估算按 RGBA8 含各级缩略，对不同字节仅计一次。行程沿用试装包每毫米或每度的单件抽查，不含人体或全部同时移动。'))
def flip(s,ids,report):
    incoming=[i+'_L1'for i in ids]
    with bpy.data.libraries.load(str(SRC/'SC_Kit.blend'),link=False)as (available,current):
        assert set(incoming)<=set(available.objects)
        current.objects=incoming
    for i,ob in zip(ids,current.objects):
        original=s.objects[i+'_L0']
        assert original['instance']==ob['instance']==i and original['piece']==ob['piece']
        assert np.max(abs(np.array(ob.matrix_basis)-np.array(original.matrix_basis)))<1.e-6
        src=catalog/ob['source']
        decoded=read_glb(src)[1]
        indices=array(ob.data.loops,'vertex_index',1,np.int32).ravel()
        original_pos=np.concatenate([attrs['POSITION'][ix.ravel()]for attrs,ix in decoded])
        assert np.array_equal(original_pos,array(ob.data.vertices,'co',3)[indices])
        ob['modelHash']=sha(src)
        assert ob['modelHash']==report['选用'][i]['摘要']
        assert ob.data and len(ob.data.polygons)==report['选用'][i]['三角面']
        original.hide_render=True
        original.hide_set(True)
        s.collection.objects.link(ob)
        ob.hide_render=False
        ob.hide_set(False)
        assert ob.name==i+'_L1'
    bpy.context.view_layer.update()
    active=[o for o in s.objects if o.get('piece')and not o.hide_render]
    selected=[o for o in active if o.get('group')=='Kiosk']
    assert len(active)==24 and len(selected)==16
    assert {o['instance']:o['modelHash']for o in selected}=={r:q['摘要']for r,q in report['选用'].items()}
    assert sum(len(o.data.polygons)for o in selected)==report['合计三角面']
def shoot(mode,base,tag,choice,threads,*angles):
    master=Path(bpy.data.filepath)
    plan=read(EV/'MixCheck.json')
    assert master.parent==SRC and sha(master)==read(EV/(base+'.json'))['装配']
    assert sha(SRC/'SC_Kit.blend')==read(EV/'mcp_kit.json')['摘要']
    assert sha(catalog/'instances.json')==plan['来源']
    assert choice in ('Trays','Mixed')
    config=plan['方案'][choice]
    assert config['非支撑相交位置']==0
    s=bpy.context.scene
    assert s.frame_current==52 and s.cycles.samples==8 and s.render.resolution_x==1920 and s.render.resolution_y==1080 and not s.render.use_border
    lights={o.name:o.data.energy for o in s.objects if o.type=='LIGHT'}
    flip(s,params[choice],config)
    assert lights=={o.name:o.data.energy for o in s.objects if o.type=='LIGHT'}
    print('试装核对',choice,config['合计三角面'],flush=True)
    if mode=='test':return
    data=dict(方案=choice,输入=sha(master),校验=sha(EV/'MixCheck.json'),使用母版=sha(SRC/'SC_Kit.blend'),曝光=s.view_settings.exposure,种子=s.cycles.seed,帧=52,镜头={},图像={})
    s.render.threads_mode='FIXED'
    s.render.threads=int(threads)
    s.render.use_persistent_data=True
    out=EV/tag
    out.mkdir(exist_ok=False)
    for view in angles:
        s.camera=s.objects['Cam_'+view]
        assert np.max(abs(np.array(s.camera.matrix_world)-np.asarray(SURVEY['相机'][s.camera.name]['矩阵'])))<1.e-5
        path=out/(view+'.png')
        s.render.filepath=str(path)
        now=time.perf_counter()
        bpy.ops.render.render(write_still=True)
        data['镜头'][view]=dict(宽=1920,高=1080,采样=s.cycles.samples,光心矩阵=[list(v)for v in s.camera.matrix_world],耗时=round(time.perf_counter()-now,3))
        data['图像'][path.name]=sha(path)
        print('已完成',tag,view,data['镜头'][view]['耗时'],flush=True)
    rec(EV/(tag+'.json'),data)
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    assert bpy.app.background
    if args[0]=='verify':verify(*args[1:])
    elif args[0]in ('test','render'):shoot(*args)
    else:raise KeyError(args[0])
