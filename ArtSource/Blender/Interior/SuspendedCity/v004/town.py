"""步行层、梯井与街坊体块。所有层标高取完成面。"""
from kit import *

def floors(edge,entry=5.64):
    group('Ground')
    box('Walk_Street',(-22,-36,-.45),(22,144,0),'shell',0,'floor')
    box('Walk_Home',(-32,12,-.35),(-22,24,0),'shell',0,'floor')
    box('Walk_Lift',(-32,2,-.35),(-22,10,0),'shell',0,'floor')
    box('Walk_Right',(22,-25,-.4),(45,90,0),'shell',0,'floor')
    box('Walk_Far',(-43,36,-.35),(-22,144,0),'shell',0,'floor')
    box('Walk_Hall',(22,90,-.4),(60,144,0),'shell',0,'floor')
    for x in [-8,8]:
        slab('LaneJoint',[(x,-7),(x+.07,-7),(x+.07,36),(x,36)],.001,.005,'dark',0,'ignore')
    for a,b,y in [(-22,-8.25,4.57),(-22,-8.25,7.40),(-13.9,-8.25,19.8),(-22,-8.25,22),(8.1,22,4.6),(8.1,22,7.4),(8.1,22,28.6),(8.1,22,31.4)]:
        box('Approach',(a,y,.001),(b,y+.07,.006),'dark',0,'ignore')
    slab('Turn_Lift',[(-11,6),(-9.5,5.12),(-9.5,5.70),(-7.32,5.70),(-7.32,6.30),(-9.5,6.30),(-9.5,6.88)],.003,.01,'dark',0,'ignore')
    for y in [1.4,4.3]:
        box('Entry_Post',(-14,y-.18,0),(-13.60,y,3.2),'dark',.04)
    box('Entry_Canopy',(-14.6,-6,3.2),(-5.2,entry,3.68),'dark',.08)
    box('Entry_Fascia',(-14.6,entry-.14,3.37),(-5.2,entry+.02,3.68),'shell',.05)
    box('Entry_Back',(-14,-6,0),(-13.6,1.45,3.2),'shell',.04)
    box('Entry_Gate',(-13.6,-5,0),(-5.7,-4.5,3.2),'dark',.06)
    # 檐面朝回程，在地面箭头上方保留一枚同向的实心指示牌
    box('Wayfinding',(-13.98,entry-.01,2.77),(-11.22,entry+.14,3.61),'dark',.036)
    rib('Arrow_Lift',[(-13.73,3.18),(-12.96,2.86),(-12.96,3.07),(-11.55,3.07),(-11.55,3.31),(-12.96,3.31),(-12.96,3.53)],entry+.142,entry+.18,'warm')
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
    rail=[(-32,9.6),(-28.8,9.6),(-26.45,5.65),(-25.26,4.445),(-18,edge),(-18,1.22),(-32,1.22)]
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

def port_codes(label,y):
    """号码直接放在接口门面与门楣，给平进与沿街各一个观察距离。"""
    group('East')
    box(label+'_Plate',(25.73,y-1.187,1.278),(25.81,y+1.187,2.24),'dark',.043)
    for pos in (y-1.26,y+1.26):
        box(label+'_Track',(25.59,pos-.065,0),(25.95,pos+.065,2.88),'shell',.025)
    box(label+'_Joint',(25.78,y-.018,.014),(25.81,y+.018,1.29),'dark',.006)
    for part,x,z,size,color in [('Number',25.706,1.77,.91,'shell'),('Approach',21.345,3.385,.455,'dark')]:
        key=label+'_'+part
        f=bpy.data.curves.new(key+'_Text','FONT')
        f.body=label
        f.size=size
        f.align_x='CENTER'
        f.align_y='CENTER'
        f.extrude=.006
        f.resolution_u=4
        # 转成真实网格供离线预览和遮挡检查共同使用
        o=obj(key,f)
        o.matrix_world=Matrix(((0,0,-1,x),(-1,0,0,y),(0,1,0,z),(0,0,0,1)))
        bpy.context.view_layer.update()
        dg=bpy.context.evaluated_depsgraph_get()
        data=bpy.data.meshes.new_from_object(o.evaluated_get(dg),depsgraph=dg)
        o.hide_render=True
        o.hide_viewport=True
        face=obj(key+'_Mesh',data)
        face.matrix_world=o.matrix_world.copy()
        face.data.materials.append(MATS[color])
        face['role']='solid'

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
        port_codes(label,y)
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


def street_turn():
    """先沿 Y 轴走，沿圆弧绕到交通厅后方，末段藏进厅侧。"""
    # 外侧铺装在转角后向内渐收，两个端点均在交通厅背后。
    for r in (58,42):
        def edge(radius):
            stop = math.acos(12/radius)
            line=[(50-radius,36)]
            for i in range(25):
                t=i/24
                a=stop*t
                inset=max(0,t*2-1)
                line.append((50-radius*math.cos(a),40+radius*math.sin(a)-(radius-42)*.31*inset*inset))
            return line
        strip = edge(r) + edge(r-.34)[::-1]
        slab('Turn_Joint',strip,.001,.009,'dark',0,'ignore')


def horizon():
    group('Turn')
    street_turn()
    # 街外弧的叠退住宅。每跨沿弧线切向布置，门、窗、挑板均有退进，控制端面不过街。
    def bay(label, p, q, z, h, depth, side, lights):
        dx,dy=q[0]-p[0],q[1]-p[1]
        span=math.hypot(dx,dy)
        u,v=dx/span,dy/span
        def part(tag,a,b,lo,hi,f,g,mat):
            outline=[(p[0]+u*t-side*v*d,p[1]+v*t+side*u*d) for t,d in ((a,f),(b,f),(b,g),(a,g))]
            slab(label+tag,outline,z+lo,z+hi,mat,.054)
        part('_Core',0,span,0,h-.48,.65,depth,'dark')
        part('_Roof',-.24,span+.18,h-.82,h,-1.18,depth,'shell')
        part('_Foot',0,span,0,.52,.07,depth,'shell')
        for a in [.35,span-1.42]:
            part('_Pier',a,a+1.06,.24,h-.55,-.26,1.05,'shell')
        for a,b,base in lights:
            part('_Home',a*span,b*span,base,base+2.42,.47,.88,'warm')
            part('_Deck',a*span-.55,b*span+.63,base-.72,base-.22,-.56 if label=='Hub_Elbow' else -1.12 if label=='Hub_Inner' else -1.24,1.01,'shell')
            part('_Reveal',a*span+.44,a*span+.75,base,base+2.42,.28,.96,'dark')
    # 转角前后错开端墙。高处住宅后退，避免一道横梁横封整个街心。
    bay('Bend_Court',(-10.8,65),(-1.7,79),0,9,8,1,[(.14,.52,1.15),(.32,.83,5.45)])
    bay('Bend_Wrap',(-18.8,68),(-11.65,63.9),0,9,4,1,[(.19,.75,1.35),(.26,.62,5.3)])
    bay('Bend_Arcade',(-1.9,79.8),(11,92.3),0,8.9,11,1,[(.15,.55,1.1),(.62,.83,1.1),(.27,.75,5.5)])
    bay('Bend_Shade',(13.2,94.4),(23.2,99.7),0,4.5,10,1,[(.12,.43,1.3),(.51,.83,1.3)])
    bay('Bend_Balcony',(11,96.7),(21.2,102.2),4.5,9,8,1,[(.2,.65,1.1),(.49,.79,5.72)])
    bay('Bend_Side',(-5.7,89),(5.7,103),0,13.5,13,1,[(.13,.54,1.25),(.62,.84,1.25),(.39,.81,6.2),(.14,.53,9.86)])
    bay('Bend_Home',(-11,94),(-.3,107.3),13.5,9,9,1,[(.23,.66,1.33),(.5,.88,5.54)])
    bay('Bend_Lower',(5.4,103.6),(19.7,114.4),0,8.95,14,1,[(.12,.31,1.18),(.41,.79,1.18),(.37,.87,5.2)])
    bay('Bend_Rise',(1.4,110.5),(15.7,121.3),8.95,9,10,1,[(.15,.71,1.6),(.34,.65,5.6)])
    bay('Bend_End',(15.8,107.1),(37.6,120),0,13.5,14,1,[(.14,.4,1.4),(.51,.84,5.6),(.13,.39,9.87)])
    # 内弧使用三段折进的交通厅，让最后一段铺装在右侧短翼后消失。
    bay('Hub_Inner',(17.5,59),(17.75,66),0,13.55,8,-1,[(.24,.73,1.3),(.25,.77,5.45),(.35,.71,9.55)])
    bay('Hub_Elbow',(18.15,66),(25.55,72),0,13.67,6,-1,[(.26,.64,1.2),(.34,.74,5.68),(.2,.68,9.7)])
    bay('Hub_Front',(27.8,54),(16.75,58.7),0,13.32,5,-1,[(.17,.48,1.4),(.35,.81,5.4),(.16,.65,9.85)])
    bay('Hub_Hall',(25.55,72),(40.2,78.5),0,13.77,7,-1,[(.16,.79,1.45),(.2,.55,5.58),(.45,.81,9.63)])
    # 背景沿错开的纵向侧翼向上收，封舱只在最后一组住户之后露出。
    mass('Rear_West',-14,105,131,-1,0,26,22,4,[(1.2,3.6,109,119),(10,12.5,112,127),(15,17.2,107,113),(20,23,116,127)],3)
    bay('Upper_West',(-28,112),(-12,125),26,9,9,1,[(.16,.66,1.5),(.44,.86,5.64)])
    bay('Rear_Middle',(-10,119),(8,134),0,26,10,1,[(.24,.64,10.5),(.16,.48,15.1),(.3,.81,20.3)])
    slab('Rear_Service',[(-21,125),(-14,122),(1,134),(-6,143),(-21,137)],0,26,'dark',.09)
    bay('Rear_Spire',(-14,123),(.6,135),26,6.5,10,1,[(.18,.76,1.2)])
    slab('East_Service',[(14,121),(36.6,130),(35,143),(12,140)],0,13.5,'dark',.09)
    bay('Rear_East',(16.4,118),(36.6,130),13.5,13.5,11,1,[(.34,.81,1.5),(.17,.44,6.2),(.46,.69,10.0)])
    bay('Side_Seal',(40.15,79),(40.15,121),0,14,1.2,-1,[(.21,.58,1.08),(.39,.88,6.6)])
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