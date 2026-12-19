"""同一街景内逐项恢复玻璃、叶背透光和灯罩。比较光源不变，只有材质响应变化。"""
from pathlib import Path
import sys,bpy,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
import context,geometry
from adapt import apply
from elements import *
def run():
    nt,tag,*options=sys.argv[sys.argv.index('--')+1:]
    s=geometry.scene()
    context.O=bpy.data.objects
    data,meshes=context.swap(s)
    data.update(母版=sha(PREV),初始回读=sha(context.src),适配脚本=sha(SRC/'adapt.py'),批次=tag,阶段=[])
    s.render.threads_mode='FIXED';s.render.threads=int(nt)
    s.render.use_persistent_data=True
    s.render.resolution_percentage=100
    for req in options:
        step,shots=req.split('=')
        changes=apply(meshes,[step])
        frames=[]
        for name in shots.split(','):
            if not name:continue
            # 命名约定，首列为输出组，末项为镜头名，格式与精模原幅一致。
            label,key=name.split('/')
            out=EV/label
            out.mkdir(exist_ok=True)
            px,n,aspect=(2400,7,20) if 'Wide'in label else (1024,5,16) if 'Test'in label else (1600,7,16) if 'Detail'in label else (1920,8,16)
            s.render.resolution_x=px;s.render.resolution_y=round(px*9/aspect)
            s.cycles.samples=n
            s.camera=context.O['Cam_'+key]
            assert np.max(np.abs(np.array(s.camera.matrix_world)-np.array(SURVEY['相机']['Cam_'+key]['矩阵'])))<.00001
            path=out/(key+'.png')
            meta=path.with_suffix('.json')
            row=dict(变量=step,文件=path.relative_to(EV).as_posix(),帧=52,宽度=px,采样=n,脚本=sha(Path(__file__)),材质=sha(SRC/'adapt.py'))
            if path.exists():
                old=read(meta)
                assert all(old[k]==v for k,v in row.items()) and sha(path)==old['文件摘要']
                frames.append(old)
                continue
            s.render.filepath=str(path)
            start=time.perf_counter()
            bpy.ops.render.render(write_still=True)
            row.update(耗时秒=round(time.perf_counter()-start,3),文件摘要=sha(path))
            rec(meta,row)
            frames.append(row)
            print('已对拍',step,path.name,row['耗时秒'],'秒',flush=True)
        data['阶段'].append(dict(本步变化=step,受影响实例=changes,复拍=frames))
    rec(EV/(tag+'.json'),data)
if __name__=='__main__':run()
