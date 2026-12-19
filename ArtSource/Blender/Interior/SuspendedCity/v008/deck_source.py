"""高台逐帧读取求值几何。三角面走本机匿名管道，不保存临时网格，不写回原场景。"""
import bpy,sys,time,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mask_source import bake
from elements import *
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
def shot(s,cam,motion,row,proof):
    i=row['帧']
    s.frame_set(i)
    assert s.camera==cam and np.max(abs(np.array(cam.matrix_world)-np.asarray(row['世界矩阵'])))<1.e-6
    assert cam.data.sensor_fit!='VERTICAL'and cam.data.shift_x==cam.data.shift_y==0 and abs(cam.data.angle_x-radians(88))<1.e-5
    pts={'出餐点':(-14.18,16.24,1.23),'树冠内点':(12.,25.,10.2),'第二车窗':(55.165,84.77+motion['列车位移米'],29.41)}
    moved=bpy.data.objects['Train_Glow.001']
    front=np.array([list(moved.matrix_world@Vector(p))for p in moved.bound_box])
    assert np.all(front.min(0)-1.e-3<=pts['第二车窗'])and np.all(front.max(0)+1.e-3>=pts['第二车窗'])
    match=0.
    ratios={}
    for key,h in [('标准',900),('宽屏',720)]:
        s.render.resolution_y=h
        ratios[key]={}
        for name,loc in pts.items():
            p=world_to_camera_view(s,cam,Vector(loc))
            u,v=float(p.x),1.-float(p.y)
            inside=p.z>0 and 0<=u<=1 and 0<=v<=1
            check=proof['地标'][name]
            assert inside==(check['在前']and all(0<=q<=1 for q in check[key]))
            if inside:
                gap=np.max(np.abs(np.asarray([u,v])-np.asarray(check[key])))
                match=max(float(gap),match)
            ratios[key][name]=[u,v]if inside else None
        assert all(x is not None for x in ratios[key].values())==proof[key+'同框']
    assert match<.00001
    s.render.resolution_y=900
    geom,idx=bake(s,'Deck')
    assert geom.dtype==np.float32 and geom.flags.c_contiguous and idx.dtype==np.uint8 and len(idx)==len(geom)
    stamp=hashlib.sha256(memoryview(geom))
    stamp.update(memoryview(idx))
    meta=dict(帧=i,同帧三角面=len(idx),求值摘要=stamp.hexdigest(),画幅投影=ratios,画内坐标最大差=match,焦面比=cam.data.lens/cam.data.sensor_width,近面=cam.data.clip_start,远面=cam.data.clip_end)
    return geom,idx,meta
def send(stream,out,frames):
    s=bpy.context.scene
    cam=s.objects['Cam_Route']
    assert bpy.app.background and Path(bpy.data.filepath).resolve()==SRC.parent/'v007/SC_Recall.blend'
    prev=EV.parent/'v007'
    info=read(prev/'recall.json')
    audit=read(prev/'audit.json')
    pitch=read(prev/'pitch.json')
    assert sha(Path(bpy.data.filepath))==info['摘要'] and info['输入']==audit['摘要']==sha(PREV)
    assert pitch['原始摘要']==sha(prev/'recall.json')
    s.render.resolution_x=1600
    s.render.resolution_percentage=100
    assert s.render.pixel_aspect_x==s.render.pixel_aspect_y
    tic=time.perf_counter()
    for i in frames:
        data,idx,q=shot(s,cam,audit['逐帧'][i-1],info['实测'][i-1],pitch['逐帧'][i-1])
        line=json.dumps(q,ensure_ascii=False).encode('utf8')
        stream.write(struct.pack('<I',len(line)))
        stream.write(line)
        stream.write(memoryview(data))
        stream.write(memoryview(idx))
        stream.flush()
        if i%12==0 or i in [1,35,36,52,75,76,166,225]:print('高台求值',i,len(idx),round(time.perf_counter()-tic,2),flush=True)
        del data,idx
    stream.write(struct.pack('<I',0))
    stream.flush()
def main(runtime,out,*picks):
    py=Path(runtime).resolve(strict=True)
    assert py.name.lower()=='python.exe'and out.isascii()and out.isalnum()
    assert not(EV/out).exists()and not(EV/(out+'.json')).exists()
    frames=list(map(int,picks))if picks else list(range(1,289))
    assert all(1<=i<=288 for i in frames)and len(frames)==len(set(frames))
    env={k:v for k,v in os.environ.items()if not k.startswith('PYTHON')}
    env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONUTF8='1')
    cmd=[str(py),'-u',str(SRC/'deck_project.py'),out,','.join(map(str,frames))]
    with subprocess.Popen(cmd,cwd=SRC,env=env,stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)as worker:
        try:send(worker.stdin,out,frames)
        finally:worker.stdin.close()
        assert worker.wait()==0
    result=read(EV/(out+'.json'))
    assert [q['帧']for q in result['逐帧']]==frames
    print('完成高台投影',out,len(frames),flush=True)
if __name__=='__main__':main(*sys.argv[sys.argv.index('--')+1:])
