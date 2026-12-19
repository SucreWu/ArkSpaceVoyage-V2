"""在原街景中逐组换级。每次仅换同一组 GLB，保留其他组、镜头、照明和色彩管理。"""
from pathlib import Path
import sys,bpy,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
import context,geometry
from adapt import apply
from elements import *
def view(s,cam,group,level,folder,names):
    w,n=(1600,7)if cam=='F1' else (1920,8)
    s.render.resolution_x=w
    s.render.resolution_y=w*9//16
    s.cycles.samples=n
    s.camera=bpy.data.objects['Cam_'+cam]
    assert np.max(np.abs(np.array(s.camera.matrix_world)-np.array(SURVEY['相机'][s.camera.name]['矩阵'])))<.00001
    assert s.frame_current==52 and len(names)==24
    fn=folder/(cam+'_'+group+'_'+str(level)+'.png')
    side=fn.with_suffix('.json')
    row=dict(组别=group,级别=level,镜头=cam,光心矩阵=SURVEY['相机'][s.camera.name]['矩阵'],宽=w,采样=n,种子=s.cycles.seed,曝光=s.view_settings.exposure,帧=52,实例=names,文件=fn.relative_to(EV).as_posix(),脚本=sha(Path(__file__)))
    if fn.exists():
        prev=read(side)
        assert all(prev[k]==v for k,v in row.items()) and sha(fn)==prev['摘要']
        return prev
    start=time.perf_counter()
    s.render.filepath=str(fn)
    bpy.ops.render.render(write_still=True)
    row.update(秒=round(time.perf_counter()-start,2),摘要=sha(fn))
    rec(side,row)
    print('已完成',fn.name,row['秒'],'秒',flush=True)
    return row
def sample():
    threads,tag,*plans=sys.argv[sys.argv.index('--')+1:]
    s=geometry.scene()
    context.O=bpy.data.objects
    record,base=context.swap(s)
    flags=['Glass','Leaf','Lamp']
    record.update(母版=sha(PREV),回读=sha(context.src),适配=sha(SRC/'adapt.py'),组装=sha(SRC/'context.py'),原适配=apply(base,flags),画面=[],说明='只变更指定组的几何与相应图集级别，W2、人物和灯光不变。同场的二次反射、投影与降噪也可能受影响。')
    s.render.threads_mode='FIXED'
    s.render.threads=int(threads)
    s.render.use_persistent_data=True
    s.render.resolution_percentage=100
    groups={k:v.split(',')for k,v in (plan.split('=')for plan in plans)}
    folder=EV/tag
    folder.mkdir(exist_ok=True)
    for group,cams in groups.items():
        orig=[o for o in base if o['group']==group]
        assert orig and group in ('Kiosk','Guard','Tree','Home')
        ids={o.name[:-1]for o in orig}
        for level in (1,2):
            parts=[k+str(level)for k in sorted(ids)]
            with bpy.data.libraries.load(str(context.src),link=False)as (src,dest):
                assert set(parts)<=set(src.objects)
                dest.objects=parts.copy()
            for o in orig:o.hide_render=True
            for o in dest.objects:
                assert o['group']==group and o.name in parts,(o.name,parts,o['group'],group)
                s.collection.objects.link(o)
                other=next(b for b in orig if b.name[:-1]==o.name[:-1])
                assert np.max(abs(np.array(o.matrix_basis)-np.array(other.matrix_basis)))<.00001
                assert o.parent is None and other.parent is None
                o.hide_render=False
            bpy.context.view_layer.update()
            for o in dest.objects:
                other=next(b for b in orig if b.name[:-1]==o.name[:-1])
                assert np.max(abs(np.array(o.matrix_world)-np.array(other.matrix_world)))<.00001
            mod=apply(dest.objects,flags)
            record[group+str(level)]=mod
            visible=[o for o in base if not o.hide_render]+list(dest.objects)
            listing={o.name:dict(三角面=len(o.data.polygons),来源=o['source']) for o in visible}
            expected={o.name[:-1]+(str(level) if o['group']==group else '0')for o in base}
            assert set(listing)==expected
            assert {o.name for o in s.objects if o.get('piece')and o.get('source') and not o.hide_render}==expected
            if tag=='LevelDry':
                print('预检',group,level,len(listing),'件')
            else:
                for cam in cams:record['画面'].append(view(s,cam,group,level,folder,listing))
            for o in dest.objects:o.hide_render=True
            for o in orig:o.hide_render=False
    rec(EV/(tag+'.json'),record)
if __name__=='__main__':sample()
