"""步行层、梯井与街坊体块。所有层标高取完成面。"""
from kit import *

def floors(edge):
    group('Ground')
    box('Walk_Street',(-22,-36,-.45),(22,144,0),'shell',0,'floor')
    box('Walk_Home',(-32,12,-.35),(-22,24,0),'shell',0,'floor')
    box('Walk_Lift',(-32,2,-.35),(-22,10,0),'shell',0,'floor')
    box('Walk_Right',(22,-25,-.4),(45,90,0),'shell',0,'floor')
    box('Walk_Far',(-43,36,-.35),(-22,144,0),'shell',0,'floor')
    box('Walk_Hall',(22,90,-.4),(60,144,0),'shell',0,'floor')
    for x in [-8,8]:
        slab('LaneJoint',[(x,-7),(x+.07,-7),(x+.07,70),(x+3,94),(x+16,109),(x+15.86,109),(x+2.91,94),(x,70)],.001,.005,'dark',0,'ignore')
    # 地面转角用两侧有宽度的分缝，跨过时仍由整块连续底面承托
    for x in [-8.4,8.15]:
        slab('Turn_Joint',[(x,36),(x+.22,36),(x+.22,67),(x+1.5,80),(x+4.6,93),(x+10,103),(x+22.2,114),(x+21.68,114),(x+9.64,103),(x+4.31,93),(x+1.22,80),(x,67)],.001,.004,'dark',0,'ignore')
    for a,b,y in [(-22,-8.25,4.57),(-22,-8.25,7.40),(-13.9,-8.25,19.8),(-22,-8.25,22),(8.1,22,4.6),(8.1,22,7.4),(8.1,22,28.6),(8.1,22,31.4)]:
        box('Approach',(a,y,.001),(b,y+.07,.006),'dark',0,'ignore')
    slab('Turn_Lift',[(-11,6),(-9.5,5.12),(-9.5,5.70),(-7.32,5.70),(-7.32,6.30),(-9.5,6.30),(-9.5,6.88)],.003,.01,'dark',0,'ignore')
    for y in [1.4,4.3]:
        box('Entry_Post',(-14,y-.18,0),(-13.60,y,3.2),'dark',.04)
    box('Entry_Canopy',(-14.6,-6,3.2),(-5.2,4.3,3.68),'dark',.08)
    box('Entry_Fascia',(-14.6,4.16,3.37),(-5.2,4.32,3.68),'shell',.05)
    box('Entry_Back',(-14,-6,0),(-13.6,1.45,3.2),'shell',.04)
    box('Entry_Gate',(-13.6,-5,0),(-5.7,-4.5,3.2),'dark',.06)
    # 檐面朝回程，在地面箭头上方保留一枚同向的实心指示牌
    box('Wayfinding',(-13.98,4.29,2.77),(-11.22,4.44,3.61),'dark',.036)
    rib('Arrow_Lift',[(-13.73,3.18),(-12.96,2.86),(-12.96,3.07),(-11.55,3.07),(-11.55,3.31),(-12.96,3.31),(-12.96,3.53)],4.442,4.48,'warm')
    box('Entry_Inlet',(-11.3,-4.46,.01),(-7.5,-4.38,2.85),'warm',.05)
    group('Lift')
    box('Car_Floor',(-36,4,-.26),(-32,8,0),'dark',0,'car')
    box('Car_Rear',(-36,4,0),(-35.86,8,3.22),'shell',.035,'cab')
    box('Car_Ceiling',(-36,4,3.1),(-32,8,3.25),'shell',.03,'cab')
    box('Car_Recess',(-35.84,4.7,.5),(-35.78,7.3,2.6),'warm',.02,'cab')
    box('Shaft_Back',(-36.48,3.4,-1),(-36.11,8.6,23),'dark')
    for s in [-1,1]:
        y=6+s*1.92
        box('Car_Side',(-36,y-.075,0),(-32,y+.075,3.1),'shell',.02,'cab')
        y=6+s*2.26
        box('Shaft',(-36.3,y-.21,-1),(-32.08,y+.21,23),'dark')
        for z in [0,18]:
            y=6+s*2.175
            box('LiftDoor_'+('G' if not z else 'U')+('_N' if s==1 else '_S'),(-31.96,y-.725,z+.015),(-31.84,y+.725,z+3.02),'warm',.025,'liftDoor')
            y=6+s*2.79
            box('Lift_Jamb',(-31.8,y-1.33,z),(-31.38,y+1.33,z+3.42),'dark',.04)
    for z in [0,18]:
        box('Lift_Lintel',(-31.98,2,z+3.02),(-31.36,10,z+3.95),'shell',.06)
        box('Lift_Arch',(-31.34,4.6,z+3.05),(-31.28,7.4,z+3.34),'warm',.03)
    box('Shaft_Infill',(-31.96,2,3.94),(-31.28,10,17.64),'dark')
    box('Lift_Roof',(-36.5,1.8,22),(-30.9,10.2,22.4),'shell',.06)
    box('Lift_Hall',(-31.4,2,3.61),(-22,10,4.48),'shell',.08)
    for y in [2,9.5]:
        box('Lift_Flank',(-32,y,0),(-22,y+.5,3.8),'shell',.035)
        box('Landing_Brace',(-30,y,4.4),(-27.8,y+.48,17.7),'dark',.05)
    group('Lookout')
    # 顺 A 至 F 的走线收进迎街边。连续托梁沿前沿走，留出原站位俯视通道。
    rail=[(-32,9.6),(-28.8,9.6),(-26.45,5.65),(-25.26,4.445),(-18.35,edge),(-18,edge),(-18,1.22),(-32,1.22)]
    slab('Lookout_Deck',rail,17.52,18,'shell',0,'floor')
    for a,b in zip(rail,rail[1:]):
        beam('Rail_Grip',(*a,19.18),(*b,19.18),.026,'dark',sides=12)
        beam('Rail_Base',(*a,18.035),(*b,18.035),.044,'dark',sides=8)
        beam('Rail_Post',(*a,18),(*a,19.2),.046)
        # 观景段采用下沉连续槽座承托分片栏板，端柱固定扶手回折，不跨窗设中柱。
        if a[0]==-25.26:
            vx,vy=b[0]-a[0],b[1]-a[1]
            length=math.hypot(vx,vy)
            nx,ny=-vy/length,vx/length
            seat=[(p[0]+dx*nx,p[1]+dx*ny) for p,dx in ((a,-.072),(b,-.072),(b,.072),(a,.072))]
            slab('Guard_Channel',seat,17.62,18.025,'dark',.015)
        elif math.dist(a,b)>4:
            x,y=[(m+n)*.5 for m,n in zip(a,b)]
            beam('Rail_Mid',(x,y,18),(x,y,19.19),.04)
    # 透明栏板在白模阶段只保留防跌落代理，渲染看上下边框
    for a,b in zip(rail,rail[1:]):
        dx,dy=b[0]-a[0],b[1]-a[1]
        t=.013/math.hypot(dx,dy)
        q=[(a[0]+dy*t,a[1]-dx*t),(b[0]+dy*t,b[1]-dx*t),(b[0]-dy*t,b[1]+dx*t),(a[0]-dy*t,a[1]+dx*t)]
        o=slab('Guard_Clear',q,18.02,19.18,'dark',0,'solid')
        o.hide_render=True
        o.display_type='WIRE'
    for y in [1.5,4.79]:
        rib('Deck_Truss',[(-27,9),(-26,9),(-18.5,17.52),(-21.5,17.52)],y,y+.44,'dark',.07)
    box('Lift_Core',(-31,2.1,4.45),(-26,9.7,17.52),'shell',.1)

def mass(label,x,y,b,side,z,h,depth,step=0,windows=(),cuts=2):
    """按单独确定的截面组织街坊，梁带、转角和内退开口各有实际厚度。"""
    def band(tag,d1,d2,ya,yb,a,c,m='shell',bev=.055):
        u,v=sorted((x+d1*side,x+d2*side))
        return box(label+tag,(u,ya,a),(v,yb,c),m,bev)
    def cham(tag,z1,z2,d1,d2,cb,ct,mat):
        def ring(near,cut,z):
            return [(x+side*near,y+cut,z),(x+side*(near+cut),y,z),(x+side*depth,y,z),(x+side*depth,b,z),(x+side*(near+cut),b,z),(x+side*near,b-cut,z)]
        return loft(label+tag,ring(d1,cb,z1),ring(d2,ct,z2),mat,.075)
    cham('_Core',z+.065,z+h-.105,1.8,1.8+step,.85,.85,'dark')
    cham('_Plinth',z+.01,z+.71,.17,.05,1,1.15,'shell')
    cham('_Hood',z+h-1.14,z+h,step,step+.54,1,1.8,'shell')
    # 分组的生活开口埋入退台，避免形成连续六条水平亮窗
    for lo,hi,start,end in windows:
        d=1.75+step*(lo+hi)*.5/h
        band('_Life',d-.12,d+.24,start,end,z+lo,z+hi,'warm',.025)
        band('_Sill',d-1.16,d+.26,start-.45,end+.45,z+lo-.50,z+lo-.04,'shell')
        if end-start>7:
            k=start+.63*(end-start)
            band('_Mullion',d-.2,d+.29,k,k+.25,z+lo,z+hi,'dark')
    for t in ([.065,.85] if cuts==2 else [.045,.42,.89] if cuts==3 else [.07]):
        a=y+1.15+t*(b-y-3.8)
        p=[(x+side*.02,z+.2),(x+side*2,z+.2),(x+side*(step+2.9),z+h-.55),(x+side*(step+.25),z+h-.55)]
        rib(label+'_Fin',p,a,a+1.02,'shell',.08)
    for ya in (y,b-.64):
        # 让端墙、窗带、窗台错开深度，避免端墙与芯体共面
        dy=1 if ya==y else -1
        def fac(tag,x0,x1,back,front,z1,z2,col):
            plane=ya if dy==1 else ya+.64
            l,r=sorted((plane-back*dy,plane-front*dy))
            band('_Return'+tag,x0,x1,l,r,z+z1,z+z2,col)
        fac('',3.8,depth-.08,-.12,.13,.6,h-.85,'shell')
        fac('Slot',4.55,depth-1.28,.12,.21,h*.38,h*.65,'dark')
        fac('Light',5.0,min(depth*.72,depth-1.5),.20,.26,h*.41,h*.60,'warm')
        if h>8:
            fac('Deck',3.54,depth-.92,.10,1.18,h*.36-.26,h*.36+.08,'shell')
            fac('Low',5.1,depth-.8,.10,.23,.72,3.1,'dark')
            fac('Door',depth*.61,depth*.76,.2,.26,.76,2.76,'warm')
        if h>12:
            fac('Top',4.5,depth-1.1,.1,.24,h-4.28,h-1.78,'dark')
            fac('TopPane',depth*.55,depth-.93,.22,.28,h-3.97,h-2.06,'warm')
            fac('Header',3.9,depth-1.1,.12,1.56,h-4.78,h-4.3,'shell')

def buildings():
    group('West')
    box('West_Back',(-48,-36,0),(-37,105,34),'dark')
    box('West_Gate',(-31,-32,0),(-22,2,17.5),'shell',.24)
    box('West_Cover',(-22.08,-28,3.5),(-20.64,1.5,4.25),'shell',.11)
    box('West_Recess',(-22.2,-21,5.6),(-21.80,.25,9.36),'dark',.13)
    box('West_Opening',(-21.95,-8,6.24),(-21.65,-2,8.72),'warm',.1)
    box('West_Landing',(-31,10,0),(-22,12,9),'shell',.10)
    mass('W_Lower',-22,24.12,36,-1,0,9,13,1.2,[(1.1,3.75,25.35,29.9),(5.65,7.64,29.5,34.4)])
    mass('W_Home',-28.15,12,24,-1,4.5,9,11,1.1,[(5.4,7.5,14.4,21.4),(1.25,3.25,18.5,22.3)])
    mass('W_Shoulder',-25,25,35,-1,9,9,12,1.35,[(1.45,3.6,26,32.15)])
    mass('W_Attic',-31,18,34,-1,18,9,11,1.7,[(1,3.4,21,27),(5.6,7.6,25,32)])
    box('W_AtticSupport',(-37,18,13.4),(-32,27,18),'dark')
    box('W_LintelBase',(-39,36,0),(-34,52,9.1),'dark',.12)
    box('W_Gallery_Floor',(-36,35.95,-.4),(-22,52,0),'shell',0,'floor')
    mass('W_Bridge',-22,36,52,-1,9,4.5,15,.55,[(1.04,2.92,38,49.7)])
    for y in [36.08,50.95]:
        rib('W_BridgeFoot',[(-30,0),(-27.5,0),(-22.1,9),(-24.9,9)],y,y+.9,'shell',.09)
    mass('W_Garden',-18,52,72,-1,0,13.5,18,2.65,[(1.2,3.5,54.3,68),(6.5,8.4,57,64),(10,11.8,65,70)])
    mass('W_Crest',-24,56,70,-1,13.5,9,12,2.15,[(1.5,3.95,58,66.5),(5.4,7.2,64.4,68.2)])
    mass('W_Slope',-19,76,99,-1,0,18,17,4.5,[(2,4,79,90),(7,9,86,97),(13.6,15.85,79.7,95)],3)
    mass('W_Sky',-25,82,96,-1,18,9,13,1.5,[(1.4,3.6,83.8,92),(5.6,7.45,87,94)])
    group('East')
    # 留出两个平进接口与各自的门后落脚区
    for label,y in [('D08',6),('D06',30)]:
        box(label+'_Back',(26,y-2,0),(26.6,y+2,4.5),'dark',.04)
        box(label+'_Door',(25.8,y-1.25,0),(25.99,y+1.25,2.86),'warm',.05)
        for e in [-1,1]:
            j=y+e*1.79
            box(label+'_Jamb',(21.5,j-.17,0),(26.4,j+.17,3.90),'dark',.05)
        box(label+'_Lintel',(21.4,y-2,3.05),(26.5,y+2,4.5),'shell',.08)
        box(label+'_Sign',(21.36,y-1.15,3.18),(21.4,y+1.15,3.60),'warm',.04)
    mass('E_Gate',22,-24,4,1,0,13.5,16,1,[(1.4,3.6,-4,1.8),(7,10,-16,-6)])
    mass('E_Rise',22,8,20,1,0,13.5,14,2,[(1.2,3.6,10,16),(6,8,13,18)])
    mass('E_Court',22,20,28,1,0,4.5,18,0,[(1,3.1,21.2,26.7)])
    box('E_Stair_Landing',(22,32,0),(43,42,4.5),'dark',.04)
    for i in range(25):
        x=14.5+i*.3
        box('E_Stairs',(x,32.25,0),(x+.3,37,.18*(i+1)),'shell',.009)
    rib('Stair_Flank',[(14.4,0),(22,0),(22,4.98),(14.4,.51)],37,37.32,'shell',.05)
    mass('E_Upper',22,20,42,1,4.5,9,21,.0,[(1.15,3.65,23,31.6),(5.3,7.58,27,39.8)],3)
    for a,b in [(21,30.75),(33,39.6)]:
        beam('E_UpperRail',(22.3,a,14.56),(22.3,b,14.56),.05)
        for yy in (a,b):beam('E_UpperPost',(22.3,yy,13.5),(22.3,yy,14.56),.06)
    for yy in (24,33.5):
        box('Terrace_Bed',(22.55,yy-.8,13.5),(23.45,yy+.8,13.97),'shell',.06)
        ball('Terrace_Shrub',(23,yy,14.05),(.57,1.05,.59),'sea')
    mass('E_Low',27,42,64,1,0,9,15,2.5,[(1.2,3.6,45,56),(5.5,7.55,52,61)])
    mass('E_Relay',28,64,89,1,0,13.5,16,2.45,[(1,3.65,68,80),(5.45,7.2,73,85),(9.5,11.7,67,78)],3)
    mass('E_Ridge',35,72,87,1,13.5,4.5,10,1,[(1.1,3.2,74,84)])

def horizon():
    group('Turn')
    mass('Left_Rear',-4,112,134,-1,0,22.5,25,6,[(1.7,4,115,127),(6,8.2,121,132),(11.3,13.8,114,121),(15.3,18,119,132)],3)
    mass('Far_Step',8,131,143,-1,0,13.5,12,2.4,[(2,4.6,132.7,138),(8.6,11.2,135,141)])
    mass('Outer_Turn',31,117,140,1,0,16,12,2.5,[(1.2,4.3,118,134),(7.5,10.8,123,136)])
    # 把交通厅转向右舷，回廊在弯道后收住
    shape=[(16,96),(29,96),(44,111),(36,116)]
    slab('Hub',shape,.02,17,'dark',.12)
    slab('Hub_Top',[(14.7,95.6),(30,95.6),(45,111),(35.5,116.4)],16.6,18,'shell',.24)
    for z in [1,6.4,11.2]:
        slab('Hall_Beam',[(15,96),(30,96),(44,111),(35,116)],z,z+.95,'shell',.09)
        slab('Hall_Life',[(17,97.88),(31,111.88),(31.5,111.85),(17.5,97.85)],z+1.35,z+3.57,'warm',.04)
    # 交通厅底层门向街内侧斜转，楼上的活动窗错开首层门
    for z,x0,x1 in [(.32,17.2,20.7),(6.05,19.7,26.5),(11.02,18.5,24.2)]:
        box('Hub_Reveal',(16.75,95.48,z),(28.1,96.46,z+4.30),'dark',.065)
        box('Hub_Use',(x0,95.39,z+.27),(x1,95.52,z+3.46),'warm',.085)
        box('Hub_Sill',(16.32,94.2,z+3.80),(29.11,96.35,z+4.42),'shell',.095)
    for x in [16,27.5]:
        box('Hub_Rib',(x,95.01,0),(x+.90,96.27,17.1),'shell',.095)
    for e in [1.4,9.8,17]:
        u,v=16+e,96+e
        loft('Hall_Spar',[(u-1.2,v,0),(u,v,0),(u+1.1,v+1.1,0),(u-.1,v+1.1,0)],[(u-2,v-.9,17),(u-.8,v-.9,17),(u+.3,v+.2,17),(u-.9,v+.2,17)],'shell',.09)
    box('Side_Seal',(38,116,0),(40,142,25),'dark',.2)
    # 后排抬起半跨，街面切向右后方。背板藏到廊底
    box('Rear_West',(-40,139,0),(5.2,144,21),'dark',.24)
    box('Rear_East',(26,139,0),(52,144,24),'dark',.24)
    box('Rear_Span',(4.7,138,8.6),(27,143,14),'shell',.18)
    slab('Rear_Beam',[(4.5,129),(28,137),(28,142),(4.5,139)],8.2,9.1,'shell',.08)
    for x in [5.28,24.32]:
        box('Rear_Leg',(x,135,0),(x+1.44,143,8.56),'shell',.10)
    box('Rear_Side',(20,141.25,0),(25,143,8.32),'dark',.10)
    # 斜向引出下一段住宅，避免把正对街心的开口做成平直的门洞
    slab('Left_Corner',[(-6,112),(-4,112),(7.65,127.4),(9,138),(-6,138)],.012,8.47,'dark',.08)
    for z in [0.38,4.52,8.47]:
        slab('Left_Porch',[(-5.35,111.5),(-3.54,111.5),(9.65,126.5),(9.91,135),(-5.35,135)],z,z+.54,'shell',.07)
    for x,y in [(-3.82,113.15),(.23,118.49),(4.42,124.1)]:
        for z in [1.18,5.12]:
            slab('Left_Inlet',[(x-.52,y+.68),(x+.82,y-.65),(x+3.32,y+2.65),(x+2,y+4.05)],z,z+2.75,'warm',.04)
        box('Left_Foot',(x+1.02,y-.3,0),(x+1.68,y+.58,8.7),'shell',.055)
    box('Rear_Shop',(20.1,141.08,.38),(23.8,141.36,3.9),'warm',.075)
    slab('Corner_Terrace',[(6,133),(9,133),(20,141),(19,143),(8,139)],5.35,6.07,'shell',.07)
    box('Rear_Lift',(-15,134,0),(-7.8,142,33.6),'shell',.15)
    box('Rear_LiftSlot',(-13.64,133.7,3),(-10.4,134.32,31),'dark',.14)
    box('Rear_LiftCar',(-13.1,133.25,25),(-10.8,134,28.5),'warm',.08)
    for x,z,w in [(-26,14,17),(-8,15,12),(3.8,9,11.2),(24,8,14),(31,16,13)]:
        box('Rear_House',(x,136,z),(x+w,142,z+12),'shell',.3)
        box('Rear_Opening',(x+1,135.7,z+1.2),(x+w-1,136.1,z+4.4),'dark',.08)
        box('Rear_Warm',(x+2,135.58,z+2.1),(x+w*.53,135.74,z+4.1),'warm',.08)
        box('Rear_Terrace',(x-.5,134,z+5.4),(x+w+.4,136,z+6.5),'shell',.07)
    group('Hull')
    box('Hull_N',(-72,144,-2),(72,145,54),'dark')
    box('Hull_S',(-72,-37,-2),(72,-36,54),'dark')
    box('Hull_W',(-73,-36,-2),(-72,144,54),'dark')
    box('Hull_E',(72,-36,-2),(73,144,54),'dark')
    box('Hull_Floor',(-72,-36,-2),(72,144,-1),'dark')
    box('South_Base',(-24,-36,0),(22,-27,13.5),'shell',.21)
    box('South_Stack',(-35,-36,13.5),(30,-30,27),'dark',.19)
    box('South_Deck',(-20,-30,19),(28,-24,20.3),'shell',.2)
    box('South_Return',(-10,-27.43,0),(2,-26.78,4.06),'dark',.055)
    box('South_Right',(6,-27.44,0),(15,-26.75,4.06),'dark',.075)
    for x in [-11,4,16]:
        rib('South_Fin',[(x,0),(x+1.28,0),(x,13.6),(x-1.2,13.6)],-27.5,-25.3,'shell',.095)
    box('South_Slot',(-19,-27,4.1),(17,-26,8.3),'dark',.05)
    box('South_Warm',(-16,-26,5),(-1,-25.91,7.5),'warm',.08)
    # 窄窗、侧墙与地标塔，保留暗背景
    rib('Starboard',[(41,0),(72,0),(72,29),(65,29)],-18,144,'shell',.1)
    box('Sill',(64,22,27),(72,143,28.3),'dark',.12)
    box('Frame',(63,17,39),(72,144,42),'shell',.24)
    for y in [16,53,91,128]:
        rib('Port_Rib',[(57,20),(60,20),(72,43),(69,43)],y,y+1.9,'shell',.12)
    shape=[(44,110),(46,108),(51,108),(53,110),(53,119),(45,119)]
    slab('Tower',shape,0,39,'dark',.12)
    box('Tower_Cab',(47.5,107.90,5),(49.2,108.1,36.7),'warm',.09)
    for x in [45,51]:
        box('Tower_Mast',(x,107.4,0),(x+1,110,39.4),'shell',.08)
    for z in [15,23,32]:
        box('Tower_Stop',(44.8,106.8,z),(52.4,110,z+1.06),'shell',.09)
    group('Rail')
    for x in [55.94,57.06]:
        box('Rail_Path',(x-.09,15,27.90),(x+.09,140,28.12),'dark',.028)
    box('Rail_Spine',(55.5,16,27.34),(57.5,138,27.86),'shell',.07)
    for y in [25,48,72,96,120,137]:
        rib('Rail_Pier',[(50,0),(52.25,0),(57.6,27.32),(55.68,27.32)],y,y+.98,'dark',.12)
        beam('Rail_Brace',(55.94,y+.5,22.7),(55.94,y-3.75,27.39),.31,'dark')
        beam('Rail_Brace',(55.94,y+.5,22.7),(55.94,y+4.75,27.39),.31,'dark')
    group('Train')
    for n,(a,b) in enumerate([(67,77.98),(78.37,89.63),(90.02,101)]):
        front=1.48 if n==0 else .18
        back=1.39 if n==2 else .18
        form=[(a,28.32),(b,28.32),(b,29.09),(b-back,30.31),(a+front,30.31),(a,29.09)]
        loft('Train_Body',[(55.24,y,z) for y,z in form],[(57.76,y,z) for y,z in form],'shell',.13,'train')
        box('Train_Belt',(55.185,a+front,28.97),(55.26,b-back,29.93),'dark',.05,'train')
        box('Train_Glow',(55.16,a+front+.21,29.21),(55.19,b-back-.21,29.72),'warm',.024,'train')
        box('Train_Base',(55.45,a+.4,28.22),(57.5,b-.5,28.42),'dark',.035,'train')