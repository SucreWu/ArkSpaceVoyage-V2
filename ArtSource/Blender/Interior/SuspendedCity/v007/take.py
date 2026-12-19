"""同一母版的原始视图与逐项开关。帧路径或文件已存在就拒绝覆盖。"""
import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import *
folder,px,ns,*names=sys.argv[sys.argv.index('--')+1:]
dst=OUT/folder
dst.mkdir(exist_ok=True)
S.render.resolution_x=int(px)
S.render.resolution_percentage=100
S.render.resolution_y=round(int(px)*(9/20 if 'Wide' in folder else 9/16))
S.cycles.samples=int(ns)
S.render.threads_mode='FIXED'
S.render.threads=6
S.render.use_persistent_data=True
def setflag(flag):
    if flag=='Key':O['Main'].hide_render=True
    elif flag=='Opaque':toggle('Through',0)
    elif flag=='PlainSea':toggle('SeaContrast',0)
    elif flag=='Dry':toggle('Caustic',0)
    elif flag in ['Air','Palette','Contact','Window']:toggle(flag,0)
    elif flag=='Human':
        for c in C:
            if c.name.startswith(('Clothes_','Hands_','Faces_','Visitors','Skeleton')):c.hide_render=True
    elif flag=='Particles':
        assert not any(len(o.particle_systems) for o in O)
        S['particle_audit']='没有粒子系统，原样重拍作为空白对照。'
    elif flag=='Still':
        # 保持共同承重时刻的几何、灯光和材质，在独立后台进程内将动作曲线取为常数。
        for act in bpy.data.actions:
            for fc in act.fcurves:
                val=fc.evaluate(52)
                for k in fc.keyframe_points:
                    k.co.y=val
                    k.handle_left.y=val
                    k.handle_right.y=val
                fc.update()
        S.frame_set(52)
    elif flag=='Shaft':O['Shaft_Main'].hide_render=True
    elif flag=='Glass':
        for o in C['Display'].objects:
            if o.name.startswith('Case_Glass'):o.hide_render=True
    elif flag=='Clay':bpy.context.view_layer.material_override=M['SC_clay']
    else:raise KeyError(flag)
for opt in names:
    if opt.startswith('!'):
        setflag(opt[1:])
        continue
    angle,_,frame=opt.partition('-')
    S.frame_set(int(frame or 52))
    S.camera=O['Cam_'+angle]
    file=dst/(opt+'.png')
    if file.exists():raise FileExistsError(file)
    S.render.filepath=str(file)
    bpy.ops.render.render(write_still=True)
    print('原幅出图',file.name,flush=True)