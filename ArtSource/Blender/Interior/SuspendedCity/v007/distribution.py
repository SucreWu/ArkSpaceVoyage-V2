"""只调整指定发光网格的直接采样。保留自发光、材质节点、主光、投影和整棵灯光树。"""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import *
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))
def save(p,d):
    with p.open('x',encoding='utf8')as f:json.dump(d,f,ensure_ascii=False,indent=2)
def setup(mode):
    assert bpy.app.background and Path(bpy.data.filepath)==HERE/'SC_Light.blend'and S.cycles.use_light_tree
    groups={'Rail':['SC_MetroInside','SC_Headlamp','SC_Tail'],'Sea':['SC_Tide']}
    changed={}
    for part in mode.split('+'):
        for name in groups[part]:
            mat=M[name]
            assert mat.cycles.emission_sampling!='NONE'
            before=mat.cycles.emission_sampling
            mat.cycles.emission_sampling='NONE'
            changed[name]=[before,mat.cycles.emission_sampling]
    return changed
def trial(mode,name,*series):
    changes=setup(mode)
    print('直接采样',changes,flush=True)
    folder=OUT/name
    folder.mkdir(exist_ok=True)
    data=dict(来源=digest(Path(bpy.data.filepath)),脚本=digest(Path(__file__)),灯光树=S.cycles.use_light_tree,改动=changes,说明='只取消所列发光材质的直接抽样。保留材质的可见颜色、运动、透射和所有其他灯光。对照原影片的同帧 PNG。',帧=[])
    S.render.resolution_percentage=100
    S.render.use_persistent_data=True
    S.render.use_motion_blur=False
    S.render.threads_mode='FIXED'
    S.render.threads=7
    S.render.image_settings.file_format='PNG'
    S.render.image_settings.color_mode='RGB'
    S.render.image_settings.compression=11
    for line in series:
        key,nums=line.split('=')
        clip={'A':'Ascent','H':'HandOver'}[key]
        cfg=read(OUT/clip/'sequence.json')
        assert cfg['母版摘要']==data['来源'] and S.cycles.seed==cfg['采样种子']
        S.render.resolution_x=cfg['宽']
        S.render.resolution_y=cfg['高']
        S.cycles.samples=cfg['采样']
        S.camera=O['Cam_'+key]
        for frame in map(int,nums.split(',')):
            S.frame_set(frame)
            dst=folder/(key+'_%04d.png'%frame)
            side=dst.with_suffix('.json')
            raw=OUT/clip/('%04d.png'%frame)
            row=dict(镜头=key,帧=frame,改动=changes,原始图=digest(raw),采样=S.cycles.samples,脚本=data['脚本'])
            if side.exists():
                saved=read(side)
                assert saved['摘要']==digest(dst)and all(saved[k]==v for k,v in row.items())
                row=saved
            else:
                if dst.exists():raise FileExistsError(dst)
                S.render.filepath=str(dst)
                bpy.ops.render.render(write_still=True)
                row.update(摘要=digest(dst),文件=dst.relative_to(OUT).as_posix())
                save(side,row)
            data['帧'].append(row)
            print('已复拍',key,frame,flush=True)
    save(OUT/(name+'.json'),data)
if __name__=='__main__':trial(*sys.argv[sys.argv.index('--')+1:])
