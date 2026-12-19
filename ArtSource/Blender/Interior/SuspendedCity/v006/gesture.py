"""交接骨架。用两节定长臂、外侧肘引导点和三个接触区求解，无运行时脚本。"""
from atelier import *
REST=52
ORIGIN={'Clerk':V((-14.80,15.95,0)),'Guest':V((-13.48,16.306,0))}
HAND={'Pinch':V((-14.322,16.285,1.403)),'Rest':V((-14.556,15.747,1.091)),
      'Base':V((-14.012,16.277,1.049)),'Side':V((-14.020,16.104,1.185))}
# 两人各用自身的左侧为正。顾客以右掌接底、左手扶袋侧。
ARMS={'Clerk':('Pinch','Rest'),'Guest':('Base','Side')}
SIDES={'Pinch':1,'Rest':-1,'Base':1,'Side':-1}
def pace(f,a,b):
    t=max(0,min(1,(f-a)/(b-a)))
    return t*t*(3-2*t)
def cargo(f):
    return V((.288*pace(f,77,126),.032*pace(f,86,124),-.08*(1-pace(f,7,28))+.06*pace(f,73,111)-.061*pace(f,119,163)))
def effector(tag,f):
    p=HAND[tag].copy()
    if tag=='Pinch':
        p+=cargo(min(f,69))
        p+=V((-.016,-.008,.088))*pace(f,57,72)
        p+=V((-.25,-.112,-.224))*pace(f,72,121)
    if tag=='Base':
        p+=cargo(max(f,29))+V((.24,.068,-.008))*(1-pace(f,23,47))-Z*.005*(pace(f,30,42)-pace(f,42,49))
    if tag=='Side':
        p+=cargo(max(f,28))-Z*.036+V((.166,-.106,-.051))*(1-pace(f,18,42))
    return p

def axes(a,b,ref):
    a,b=V(a),V(b)
    u=(b-a).normalized()
    w=u.cross(ref).normalized()
    v=w.cross(u)
    return Matrix((v,u,v.cross(u))).transposed().to_4x4()

def solve(a,b,pole,l1,l2):
    d=b-a
    n=d.length
    if n>=l1+l2 or n<=abs(l1-l2):raise ValueError(('臂展越界',a,b,n))
    d.normalize()
    t=(l1*l1+n*n-l2*l2)/(2*n)
    return a+d*t+(pole-d*pole.dot(d)).normalized()*math.sqrt(l1*l1-t*t)

def root(who):
    return (ORIGIN[who],1,.086) if who=='Clerk' else (ORIGIN[who],-1,-.056)
def joints(who,f,high=False):
    base,d,lean=root(who)
    def p(a,b,h):return base+V((a*d,b,h))
    reach=pace(f,3,32)-pace(f,80,130) if d==1 else pace(f,15,49)-pace(f,79,133)
    breath=.004*sin(tau*(f-REST)/100)
    shoulderX=.139 if d==1 else .135
    reachX=shoulderX-(1-reach)*(.032 if d==1 else .07)
    neck=p(reachX,lean,1.473+breath)
    hip=p(.004,.015*d,.906)
    out={}
    def bone(k,a,b,ref=Y,par='',rot=None):
        mat=axes(a,b,ref) if rot is None else rot.copy()
        mat.translation=a
        out[k]=(a,b,mat,par)
    bone('Root',base,base+Z*.3)
    bone('Spine',hip,neck,Y,'Root')
    for s in [-1,1]:
        label='L' if s*d>0 else 'R'
        advance=.077*s*d
        a=p(.004,s*.092,.91)
        knee=p(advance*.51+.052,s*.128,.515)
        ankle=p(advance,s*.146,.105)
        bone('Thigh_'+label,a,knee,Y,'Root')
        bone('Calf_'+label,knee,ankle,Y,'Thigh_'+label)
        bone('Foot_'+label,ankle,ankle+V((d*.165,0,-.061)),Y,'Calf_'+label)
    tilt=radians(9+8*reach+2*math.sin(tau*(f-REST)/163))
    yaw=(.249 if d>0 else pi+.047)+(.045 if d>0 else -.052)*pace(f,70,108)
    head=Matrix.Rotation(yaw,4,'Z')@Matrix.Rotation(tilt,4,'Y')
    pivot=neck+V((.006*d,0,.067))
    bone('Neck',neck,pivot,Y,'Spine')
    bone('Head',pivot,pivot+head.to_3x3()@Z*.19,Y,'Neck',head@Matrix.Rotation(pi/2,4,'X'))
    for tag in ARMS[who]:
        s=SIDES[tag]
        q=p(reachX+(s*.026 if d==1 else .007),lean+s*.165,1.402+breath)
        t=effector(tag,f)
        pole=V((-.22*d,s*(.38 if not high else 1.64),-1))
        if tag=='Pinch':pole=V((-.19,1.27,-.82))
        if tag=='Side' and not high:pole=V((.20,.155,-1))
        if tag=='Base' and not high:pole=V((.07,.075,-1))
        if tag=='Rest':pole=V((-.72,-.57,-.34))
        elbow=solve(q,t,pole,.313,.263)
        plane=(elbow-q).cross(t-elbow).normalized()
        bone('Clavicle_'+tag,neck,q,Z,'Spine')
        bone('Arm_'+tag,q,elbow,plane,'Clavicle_'+tag)
        bone('Fore_'+tag,elbow,t,plane,'Arm_'+tag)
        tilt=pace(f,61,79)*radians(-20) if tag=='Pinch' else 0
        rot=Matrix.Rotation(tilt,4,'Y')@Matrix.Rotation(-d*pi/2,4,'Z')
        bone('Palm_'+tag,t,t+rot.to_3x3()@Y*.095,Y,'Fore_'+tag,rot)
        if tag=='Pinch':
            for name,side,pt in [('Index',1,(-14.212,16.272,1.424)),('Thumb',-1,(-14.275,16.231,1.418))]:
                m=rot@Matrix.Rotation(side*radians(23)*pace(f,54,64),4,'X')
                a=t+rot.to_3x3()@Matrix.Rotation(pi/2,3,'Z')@(V(pt)-HAND[tag])
                bone(name,a,a+m.to_3x3()@Y*.064,Y,'Palm_Pinch',m)
    return out

def rig(who,high=False):
    group('Skeleton')
    data=bpy.data.armatures.new('Bones_'+who)
    o=obj('Rig_'+who,data)
    o.show_in_front=True
    o.data.display_type='OCTAHEDRAL'
    bpy.context.view_layer.objects.active=o
    o.select_set(True)
    rest=joints(who,REST,high)
    bpy.ops.object.mode_set(mode='EDIT')
    for key,(a,b,m,par) in rest.items():
        e=data.edit_bones.new(key)
        e.head=a
        e.tail=b
        e.align_roll(m.to_3x3()@Z)
        if par:e.parent=data.edit_bones[par]
    bpy.ops.object.mode_set(mode='OBJECT')
    o.select_set(False)
    # 使用局部矩阵烘入常规骨骼通道，保留同一套真实可编辑的骨长。
    prior={}
    for frame in sorted(set(list(range(1,165))+list(range(165,289,4))+[28,42,48,52,54,58,64,72,77,126,288])):
        points=joints(who,frame,high)
        for k,(a,b,m,par) in points.items():
            if k.startswith(('Root','Thigh','Calf','Foot')):continue
            pb=o.pose.bones[k]
            basis=rest[k][2].inverted()
            if par:basis=basis@rest[par][2]@points[par][2].inverted()
            basis=basis@m
            loc,rot,sc=basis.decompose()
            if k in prior and rot.dot(prior[k])<0:rot.negate()
            prior[k]=rot
            pb.location=loc
            pb.rotation_mode='QUATERNION'
            pb.rotation_quaternion=rot
            for channel in ('location','rotation_quaternion'):pb.keyframe_insert(data_path=channel,frame=frame,group=k)
    o.animation_data.action.name='Act_'+who
    for curve in o.animation_data.action.fcurves:
        for key in curve.keyframe_points:key.interpolation='LINEAR'
    return o,rest

def bind(ob,rig,bone,profile=None):
    """网格蒙皮。弯肘、膝弯与腕口共享顶点组，硬质配件完整跟随。"""
    mod=ob.modifiers.new('Bind','ARMATURE')
    mod.object=rig
    mod.use_deform_preserve_volume=True
    vg=ob.vertex_groups.new(name=bone)
    if profile:
        other,fn=profile
        vg2=ob.vertex_groups.new(name=other)
        for v in ob.data.vertices:
            t=min(1,max(0,fn(v.co)))
            if t<1:vg.add([v.index],1-t,'REPLACE')
            if t>0:vg2.add([v.index],t,'REPLACE')
    else:vg.add(list(range(len(ob.data.vertices))),1,'REPLACE')
    return ob

def baggage():
    for ob in bpy.data.collections['Parcel'].objects:
        for f in [1,7,28,49,52,60,73,77,86,111,119,124,126,163,288]+list(range(2,164)):
            ob.location=cargo(f)+Z*.080
            ob.keyframe_insert(data_path='location',frame=f)
        for curve in ob.animation_data.action.fcurves:
            for pt in curve.keyframe_points:pt.interpolation='LINEAR'
    for f,s in [(1,'01_Lift'),(28,'02_Offer'),(52,'03_Share'),(68,'04_Release'),(126,'05_Take')]:
        S.timeline_markers.new(s,frame=f)

def cameras():
    look('Pair',(-14.11,11.1,.94),(-14.11,16.22,.94),ortho=3.58)
    look('PairEnd',(-9.11,16.13,.94),(-14.11,16.13,.94),ortho=3.58)
    look('Contact',(-13.80,15.475,1.46),(-14.19,16.232,1.238),51)
    look('Palm',(-14.32,16.90,1.225),(-14.18,16.240,1.226),43)
    look('Hands',(-13.09,15.52,1.55),(-14.134,16.212,1.287),35)
    look('Apron',(-13.64,15.51,1.68),(-14.64,16.039,1.467),43)
    look('Guest',(-14.32,15.57,1.67),(-13.621,16.23,1.47),40)
    look('SideGrip',(-13.01,15.82,1.79),(-14.229,16.249,1.366),36)
    look('Work',(-15.85,17.19,2.06),(-14.66,15.935,1.05),27)
    look('Pinch',(-13.84,16.56,1.529),(-14.19,16.24,1.363),53)
    look('Boots',(-12.8,17.21,.51),(-13.5,16.27,.24),46)
    look('Motion',(-13.31,15.53,1.54),(-14.18,16.17,1.289),26)
    look('SideStage',(-14.2,12.4,1.33),(-14.2,16.22,1.33),ortho=1.8)