"""先复核骨架、三个接触区、肩带与站姿。只用于姿态筛选。"""
from gesture import *

def build(who,high=False,skeleton=False):
    r,j=rig(who,high)
    group('Pose_'+who)
    def fix(o,b):return bind(o,r,b)
    base,d,lean=root(who)
    if skeleton:
        for k,(a,b,*_) in j.items():
            if k=='Root':continue
            fix(rod(who+'_'+k,a,b,.012,'brass',10),k)
            fix(ball(who+'_Joint',a,(.023,)*3,'sage',12),k)
        return
    def p(x,y,z):return base+V((x*d,y,z))
    def vol(name,rows,m,b):
        return fix(subdiv(loft(who+'_'+name,[[p(x+dx*cos(i*pi/8),y+dy*sin(i*pi/8),z) for i in range(16)] for x,y,z,dx,dy in rows],m,0,True),1),b)
    vol('Torso',[(-.005,.014*d,.802,.12,.174),(0,0,.974,.132,.18),(.031,lean*.46,1.08,.103,.15),(.075,lean,1.274,.146,.188),(.134,lean,1.369,.141,.196),(.142,lean,1.451,.116,.202),(.146,lean,1.504,.077,.079)],'linen' if d>0 else 'coat','Spine')
    vol('Skull',[(.23,lean,1.468,.051,.037),(.224,lean,1.522,.089,.076),(.184,lean,1.606,.111,.088),(.157,lean,1.703,.105,.089),(.134,lean,1.762,.047,.056)],'linen','Head')
    fix(ball(who+'_Neck',p(.16,lean,1.51),(.067,.06,.104),'linen'),'Neck')
    if d<0:fix(ball(who+'_Satchel',p(-.13,lean,1.24),(.118,.16,.243),'oak'),'Spine')
    for s in [-1,1]:
        leg='L' if s*d>0 else 'R'
        for part,radius,r2 in [('Thigh_',.106,.075),('Calf_',.078,.056)]:
            b=part+leg
            a,t=j[b][:2]
            fix(sweep(who+'_'+b,[a,a.lerp(t,.55),t],[radius,radius*.91,r2],'coat',12),b)
        fix(ball(who+'_Shoe',p(.077*s*d+.05,s*.146,.069),(.146,.064,.069),'ink'),'Foot_'+leg)
    for tag in ARMS[who]:
        arm='Arm_'+tag
        fore='Fore_'+tag
        a,t=j[arm][:2]
        u=j[fore][1]
        fix(ball(tag+'_Cap',a,(.079,)*3,'coat'),arm)
        fix(sweep(tag+'_Upper',[a,a.lerp(t,.7),t],[.082,.074,.057],'coat',16),arm)
        fix(ball(tag+'_Joint',t,(.057,)*3,'linen'),fore)
        fix(sweep(tag+'_Lower',[t,t.lerp(u,.43),u],[.057,.054,.034],'linen',16),fore)
        b='Palm_'+tag
        h=HAND[tag]
        aft={'Base':(-14.185,16.247,1.061),'Side':(-14.129,16.123,1.188),'Rest':(-14.423,15.701,1.034),'Pinch':(-14.190,16.272,1.411)}[tag]
        fix(sweep(tag+'_Palm',[h,h.lerp(V(aft),.43),V(aft)],[.035,.038,.028],'linen',16,.65,Y),b)
        if tag=='Pinch':
            fix(sweep('Finger',[aft,(-14.151,16.27,1.381),(-14.14,16.27,1.35)],.014,'linen'),'Index')
            fix(sweep('Thumb',[(-14.24,16.22,1.415),(-14.205,16.22,1.352)],.015,'linen'),'Thumb')