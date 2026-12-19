"""连续 288 帧内演示上行。保留原往返动作供长路线，短片不传送车体或人物。"""
from loom import *
import numpy as np
def platform():
    parts=[o for o in S.objects if o.get('role') in ['car','cab','liftDoor']]
    if sum(o.get('role')=='liftDoor' for o in parts)!=4:raise RuntimeError('门扇数异常')
    # 先闭合厅门，停稳再解锁。行进中两层保持闭锁。
    rows=[(1,0,0,1),(12,0,0,1),(46,0,1,1),(54,0,1,1),(238,18,1,1),(246,18,1,1),(280,18,1,0),(288,18,1,0)]
    for o in parts:
        if o.animation_data and o.animation_data.action:
            old=o.animation_data.action
            old.use_fake_user=True
            o['roundtrip']=old.name
            o.animation_data.action=bpy.data.actions.new('Ascent_'+o.name)
        door=o.get('role')=='liftDoor'
        if door:
            level=3 if min(v.co.z for v in o.data.vertices)>9 else 2
            sign=-1 if min(v.co.y for v in o.data.vertices)>6 else 1
        anim(o,'location',[(r[0],(0,1.45*sign*r[level],0) if door else (0,0,r[1])) for r in rows])
        for curve in o.animation_data.action.fcurves:
            for k in curve.keyframe_points:
                k.interpolation='SINE'
                k.easing='EASE_IN_OUT'
    for name,f in [('Lift_Locked',46),('Lift_Depart',54),('Lift_Dock',238),('Lift_Clear',280)]:
        S.timeline_markers.new(name,frame=f)
    cam('Lift',(-26.74,5.37,1.62),(-32.17,6,1.3),25)
    cam('UpperLift',(-26.79,5.3,19.62),(-32.17,6,19.34),25)
    cam('Roof',(-31.47,6,21),(-34,6,1),16)
def breeze():
    # 每片叶子的八个顶点按叶柄旋转，叶根位移始终为零。两个行波由高度和树冠位置控制相位。
    for o in C['Foliage'].objects:
        n=len(o.data.vertices)
        assert n==o['leaf_count']*8
        buf=np.empty(n*3,dtype=np.float32)
        o.data.vertices.foreach_get('co',buf)
        pts=buf.reshape((-1,8,3))
        root=pts[:,0,:]
        v=pts-root[:,None,:]
        phase=.86*root[:,0]-.47*root[:,1]+.38*root[:,2]
        flex=np.clip((root[:,2]-2)/9,.22,1)
        t=flex*(.16+.034*np.cos(16*phase))
        wind=np.array([-.38,.79,.484],np.float32)
        turn=np.cross(wind,v)
        o.shape_key_add(name='Stem')
        for j,w in enumerate([np.cos(phase)*t,np.sin(phase)*t]):
            key=o.shape_key_add(name='Breeze'+str(j),from_mix=False)
            key.slider_min=-2
            key.slider_max=2
            key.data.foreach_set('co',(pts+turn*w[:,None,None]).reshape(-1).astype(np.float32))
            anim(key,'value',[(i,sin((i-52)*tau/85.1) if not j else cos((i-52)*tau/85.1)-1) for i in sorted(set([*range(1,289,3),52,288]))])
        linear(o.data.shape_keys)
def build():
    platform()
    breeze()
    S.render.fps=24
    S.render.fps_base=1
    S.frame_start=1
    S.frame_end=288
    S.frame_set(52)
    S['range']='12 秒、24 帧/秒。左梯上行，列车单程，无粒子分支。'
    S['sample']='海面四个形态键、薄沿遮罩、太阳投光板、门扇与人物动作分别求值。'