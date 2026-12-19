"""从经校验的 v006 样板另存光照与运动验证母版。不可覆盖输入。"""
import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import *
import water
name,*flags=sys.argv[sys.argv.index('--')+1:]
target=HERE/(name+'.blend')
if target.exists():raise FileExistsError(target)
if not bpy.app.background or bpy.data.filepath:raise RuntimeError('仅限空白后台进程')
if hashlib.sha256(PREV.read_bytes()).hexdigest()!='4632b3c434ecfb13b3f03cbdbf7af7c3df62e8067002a3b3a6e04b32386f388c':raise RuntimeError('输入与第 3 段记录不符')
bpy.ops.wm.open_mainfile(filepath=str(PREV),load_ui=False,use_scripts=False)
import loom
S=loom.S=bpy.context.scene
for module in [water,loom]:
    module.S=S
    module.O=bpy.data.objects
    module.C=bpy.data.collections
    module.M=bpy.data.materials
O,C,M=loom.O,loom.C,loom.M
S.name='D07_Tide'
S.frame_set(52)
S.view_settings.exposure=-.31
S.view_settings.gamma=1
S.view_settings.use_white_balance=True
S.view_settings.white_balance_temperature=6500
S.view_settings.white_balance_tint=0
S.cycles.use_animated_seed=False
S.cycles.seed=64
S.cycles.use_adaptive_sampling=False
S.cycles.sample_clamp_indirect=3.8
S.cycles.caustics_refractive=False
S.cycles.caustics_reflective=False
S.render.threads=18
S.world.color=col('416779')[:3]
sun=O['Main']
sun.rotation_euler=V((.53,-.51,-1)).to_track_quat('-Z','Y').to_euler()
sun.data.color=col('FFCB8C')[:3]
sun.data.angle=radians(1.06)
sun.data.energy=6.3
for ob in C['Lighting'].objects:
    if ob.type!='LIGHT' or ob==sun:continue
    if ob.name.startswith(('Street','North','South','Rail_Fill')):
        ob.data.energy*=.24
        ob.data.color=col('81BFCF')[:3]
    if ob.name in ('Ocean_Key','Wave_Fill'):
        ob.data.energy*=.475
        ob.data.color=col('9BE3D7')[:3]
    if ob.name=='Shop_Fill':
        ob.data.color=col('B6C6C9')[:3]
        ob.data.energy=48
water.surface()
water.shader()
water.study()
import project
if 'Mask' in flags:project.projected()
if 'Lamp' in flags:project.fixtures()
import city
if 'Paint' in flags:city.deck();city.windows();city.finishes()
import balance
if 'Reflect' in flags:balance.reflection()
if 'Case' in flags:balance.case()
if 'Aerial' in flags:balance.aerial();balance.glass()
import port
if 'Port' in flags:port.create()
if 'Metro' in flags:port.train()
import motion
if 'Live' in flags:motion.build()
import rays
if 'Tint' in flags:rays.pencil()
if 'Scatter' in flags:rays.haze('Fan' in flags)
import accent
if 'Accent' in flags:accent.cast()
import finish
if 'Soft' in flags:finish.soft()
if 'Clear' in flags:finish.clarity()
S['input']='v006 / SC_D07_Close.blend'
S['camera']='固定 v004 光心及 88° 水平视角。曝光 −0.31 EV、白平衡 6500 K、AgX 中高对比。'
save(target,'A')