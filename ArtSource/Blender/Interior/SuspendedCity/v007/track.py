"""沿指定实走轨迹渲染，与固定相机分开保存。支持只续缺号。母版与参数不一致时拒绝复用目录。"""
from pathlib import Path
import sys,hashlib,time,datetime,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import *
report,folder,px,samples,start,end=sys.argv[sys.argv.index('--')+1:]
shot='Route'
path=json.loads((OUT/(report+'.json')).read_text('utf8'))
dst=OUT/folder
meta=dst/'sequence.json'
src=Path(bpy.data.filepath)
ident={'来源':src.name,'母版摘要':hashlib.sha256(src.read_bytes()).hexdigest(),'机位':shot,'宽':int(px),'高':int(px)*9//16,'采样':int(samples),'渲染器':S.render.engine,'版本':bpy.app.version_string,'帧率':24,'预期区间':[int(start),int(end)],'曝光':round(S.view_settings.exposure,4),'色温':S.view_settings.white_balance_temperature,'白平衡':S.view_settings.use_white_balance,'采样种子':S.cycles.seed,'景深':O['Cam_'+shot].data.dof.use_dof,'粒子系统':sum(len(o.particle_systems) for o in O)}
assert ident['母版摘要']==path['摘要'] and float(S.render.fps/S.render.fps_base)==24 and len(path['实测'])==288
ident['路径摘要']=hashlib.sha256((OUT/(report+'.json')).read_bytes()).hexdigest()
zone='高台折点与两次俯看' if path['折点'][0][2]==18 else '近景折点'
ident['类型']='同一时间轴沿'+zone+'行走的补充检查，固定 A 和 H 单独交付。'
if meta.exists():
    if ident!=json.loads(meta.read_text('utf8')):raise RuntimeError('序列参数与现有文件不同')
else:
    dst.mkdir(exist_ok=False)
    meta.write_text(json.dumps(ident,ensure_ascii=False,indent=2),encoding='utf8')
S.render.resolution_x=ident['宽']
S.render.resolution_y=ident['高']
S.render.resolution_percentage=100
S.cycles.samples=int(samples)
S.render.use_persistent_data=True
S.render.image_settings.file_format='PNG'
S.render.image_settings.color_mode='RGB'
S.render.image_settings.compression=11
S.render.use_motion_blur=False
S.render.threads_mode='FIXED'
S.render.threads=19
target=O['Cam_'+shot]
S.camera=target
assert not target.data.dof.use_dof and abs(target.data.angle_x-radians(88))<1.e-5
with (dst/'timings.jsonl').open('a',encoding='utf8') as log:
    for i in range(int(start),int(end)+1):
        file=dst/('%04d.png'%i)
        if file.exists():
            if file.read_bytes()[-8:]!=bytes.fromhex('49454E44AE426082'):raise RuntimeError('帧内容不完整 '+str(i))
            continue
        S.frame_set(i)
        calc=path['实测'][i-1]['世界矩阵']
        if S.camera!=target or max(abs(calc[m][n]-target.matrix_world[m][n])for m in range(4)for n in range(4))>1.e-6:raise RuntimeError('路线光心或朝向发生偏移')
        S.render.filepath=str(file)
        t0=time.perf_counter()
        bpy.ops.render.render(write_still=True)
        row={'帧':i,'帧耗秒':round(time.perf_counter()-t0,4),'字节':file.stat().st_size,'SHA256':hashlib.sha256(file.read_bytes()).hexdigest(),'完成时刻':datetime.datetime.now().isoformat(timespec='seconds')}
        log.write(json.dumps(row,ensure_ascii=False)+'\n')
        log.flush()
        print('逐帧出图',row,flush=True)
print('完成实走序列',folder,zone,flush=True)