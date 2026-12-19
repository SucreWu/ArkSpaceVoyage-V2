"""独立复拍，区分先拍 A 对 H 的影响和持久数据开关。保留旧程序和原图。"""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from distribution import setup,digest,read,save
from loom import S,O,OUT,HERE
def run(mode,name):
    assert bpy.app.background and Path(bpy.data.filepath)==HERE/'SC_Light.blend'
    assert mode in ('Raw','Rail')
    study=mode=='Rail'
    schedule=[('A',62),('A',63),('H',62),('H',63)]if study else [('H',62),('H',63)]
    folder=OUT/name
    assert not (OUT/(name+'.json')).exists()
    folder.mkdir(exist_ok=False)
    movements=setup('Rail')if study else {}
    first=read(OUT/'RailLight.json')
    src=digest(Path(bpy.data.filepath))
    assert first['来源']==src and digest(HERE/'distribution.py')==first['脚本']
    if study:
        assert first['改动']==movements
        assert [(v['镜头'],v['帧']) for v in first['帧']]==schedule
    S.render.resolution_percentage=100
    S.render.use_persistent_data=not study
    S.render.use_motion_blur=False
    S.render.threads_mode='FIXED'
    S.render.threads=7
    S.render.image_settings.file_format='PNG'
    S.render.image_settings.color_mode='RGB'
    S.render.image_settings.compression=11
    report=dict(母版=src,改动=movements,持久数据=S.render.use_persistent_data,线程=S.render.threads,脚本=digest(Path(__file__)),种子=S.cycles.seed,灯光树=S.cycles.use_light_tree,帧=[])
    for key,f in schedule:
        clip={'A':'Ascent','H':'HandOver'}[key]
        spec=read(OUT/clip/'sequence.json')
        assert spec['母版摘要']==src and spec['采样种子']==S.cycles.seed
        assert spec['曝光']==round(S.view_settings.exposure,4)
        S.camera=O['Cam_'+key]
        S.render.resolution_x=spec['宽']
        S.render.resolution_y=spec['高']
        S.cycles.samples=spec['采样']
        S.frame_set(f)
        p=folder/(key+'_%04d.png'%f)
        S.render.filepath=str(p)
        bpy.ops.render.render(write_still=True)
        report['帧'].append(dict(镜头=key,帧=f,文件=p.relative_to(OUT).as_posix(),摘要=digest(p),采样=S.cycles.samples,宽=S.render.resolution_x,高=S.render.resolution_y))
        print('独立次序复拍',mode,key,f,flush=True)
    save(OUT/(name+'.json'),report)
if __name__=='__main__':run(*sys.argv[sys.argv.index('--')+1:])
