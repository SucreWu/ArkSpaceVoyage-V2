"""一跨住宅。第一个可进入门廊和转角窗。禁止铺设第二间室内层。"""
from atelier import *
P,G,T,A,B,I='porcelain','graphite','steel','sage','brass','ink'
def b(k,x0,x1,y0,y1,z0,z1,m='shell',rad=.01):
    return box('Home_'+k,(x0,y0,z0),(x1,y1,z1),m,rad)
def plan(k,points,z0,z1,m,r=.012):
    return loft('Home_'+k,[[(x,y,z) for x,y in points]for z in (z0,z1)],m,r)
def walls(angled):
    group('Home_Structure')
    b('West',-32,-31.66,12.02,23.98,0,8.54,P,.025)
    b('South',-31.66,-22.48,12.02,12.48,0,4.08)
    b('North',-31.66,-27.25,23.56,23.98,0,4.08)
    for x,u,z0,z1 in [(-27.25,-22.48,0,.55),(-27.25,-22.48,3,4.08)]:b('NorthRC',x,u,23.56,23.98,z0,z1)
    b('Corner',-22.56,-22,23.63,23.99,0,4.08,G,.038)
    b('Core',-22.64,-22,12.04,13.30,0,3.34,G,.025)
    b('Pier',-22.64,-22,17,17.40,0,3.34,G,.013)
    b('Base',-22.55,-22,13.30,17,0,.55)
    b('Sill',-22.56,-22,21.60,23.63,0,.55)
    b('PocketEast',-22.18,-22,17.40,18.80,0,3.34,P,.015)
    b('PocketWest',-22.64,-22.46,17.40,18.80,0,3.34,G,.009)
    b('StopFront',-22.18,-22,21.20,21.54,0,3.34,G,.009)
    b('StopReturn',-22.64,-22.46,21.2,21.54,0,3.34,G,.009)
    b('Receiver',-22.46,-22.18,21.243,21.54,0,3.34,'rubber',.006)
    b('Beam',-22.68,-22.01,12.03,23.62,3.34,4.08,'shell',.044)
    b('Lintel',-22.64,-22.015,12.04,17.40,3,3.34,G,.008)
    b('Lintel',-22.64,-22.015,21.54,23.63,3,3.34,G,.008)
    b('TrackFace',-22.18,-22.02,18.8,21.20,3,3.34,G,.012)
    b('TrackRear',-22.64,-22.46,18.8,21.20,3,3.34,G,.012)
    group('Home_Splay')
    inner=21.84 if angled else 21.60
    plan('Reveal',[(-22.48,21.54),(-22,21.54),(-22,21.60),(-22.48,inner)],.55,3,P,.006)
    b('RevealBase',-22.48,-22,21.54,21.60,0,.55,P,.007)
    group('Home_Deck')
    soft('Home_Deck',-32,-22.01,12.01,23.99,4.08,4.50,.29,P,.028)
    for y in (12.23,16.94,21.407,23.78):
        b('SoffitBeam',-31.61,-22.65,y-.159,y+.159,3.66,4.081,G,.025)
        if y>12.5 and y<23:
            b('Spine',-28.49,-28.15,y-.159,y+.159,0,3.67,G,.018)
    b('BearingWall',-28.53,-28.15,12.48,23.55,0,3.66)
    b('EdgeBeam',-22.68,-22.014,12.02,23.98,4.085,4.43,G,.014)
    group('Home_Brace')
    # 上梁经两翼斜肋将荷载传给临街边梁和两端角柱。避免在楼梯口增加落地杆。
    for y in [12.11,23.11]:
        section('Home_Diagonal',[(-23.31,4.50),(-22.41,4.50),(-22.46,4.86),(-27.86,8.91),(-28.58,8.91),(-28.36,8.17)],y,y+.78,P,.059)
    for ymin,x in [(12.08,-22.05),(17.04,-22.04),(23.64,-22.04)]:
        width=.78 if ymin<13 else .306
        loft('Home_Column',[ring(x-.56,x+.02,y,y+width,z,.052,4)for y,z in [(ymin,.025),(ymin,.34),(ymin+(.41 if ymin<13 else 0),3.38)]],P,.016)
    group('Home_Upper')
    soft('Home_Roof',-32,-28.15,12.02,23.98,8.53,9,.33,P,.042)
    b('UpperSouth',-31.68,-28.15,12.02,12.61,4.5,8.54)
    b('UpperNorth',-31.68,-28.15,23.39,23.98,4.5,8.54)
    b('TopBeam',-28.89,-28.15,12.61,23.39,7.90,8.54,G,.045)
    b('UpperFront',-28.65,-28.15,12.61,13.37,4.50,7.9,P,.04)
    b('UpperEnd',-28.65,-28.15,22.63,23.39,4.50,7.9,P,.04)
    b('TopSill',-28.72,-28.17,13.37,22.63,4.50,4.63,G,.019)
    group('Home_Threshold')
    # 三块门槛与两条地导轨并排嵌入楼板预留口，完成面严格共高，不叠在地板上。
    for x0,x1 in [(-22.64,-22.401),(-22.381,-22.26),(-22.24,-22.0)]:
        o=b('Threshold',x0,x1,18.8,21.2,-.016,0,T,0)
        o['role']='floor'
        o['layer']='Ground'
    for x in [-22.25,-22.391]:
        b('Rail',x-.041,x+.041,17.41,21.236,3.157,3.245,G,.006)
        for sign in (-1,1):
            i=x+sign*.025
            b('Runner',i-.009,i+.009,17.41,21.236,3.115,3.158,T,.004)
        o=b('Guide',x-.01,x+.01,18.8,21.2,-.016,0,I,0)
        o['role']='floor'
        o['layer']='Ground'
    # 净宽 2400。两扇长 1240，关闭时互搭 40，两头各埋入墙袋或止口 20。
    for tag,x,y,run in [('A',-22.25,17.52,1.26),('B',-22.391,17.45,2.53)]:
        group('Home_Leaf_'+tag)
        o=b('Door_'+tag,x-.044,x+.044,y,y+1.24,.010,3.021,'sage',.012)
        o['travel_m']=run
        o['closed_y0']=y+run
        o['pivot_world']=[x,y,.01]
        for pt in [.188,1.05]:
            b('Hanger',x-.009,x+.009,y+pt-.026,y+pt+.026,3.021,3.116,T,.003)
            b('Shoe',x-.026,x+.026,y+pt-.048,y+pt+.048,3.09,3.114,'rubber',.006)
def move_doors():
    for tag,run in [('A',1.26),('B',2.53)]:
        for o in bpy.data.collections['Home_Leaf_'+tag].objects:
            o['travel_m']=run
            for f,k in [(1,1),(8,1),(52,0),(199,0),(243,1),(250,1),(288,0)]:
                o.location.y=k*run
                o.keyframe_insert(data_path='location',index=1,frame=f)
            for pt in o.animation_data.action.fcurves[0].keyframe_points:
                pt.interpolation='SINE'
                pt.easing='EASE_IN_OUT'
def cameras():
    look('Bay',(-2.6,33.4,7.8),(-26.24,18,4.14),43)
    look('HomeFace',(-4,18,4.46),(-26,18,4.46),ortho=17.65)
    look('HomeSide',(-27,38,4.46),(-27,18,4.46),ortho=17.65)
    look('HomeTurn',(-19.12,27.05,2.24),(-23.883,22.65,1.61),27)
    look('HomeBack',(-44,5,7.32),(-27,18,4.45),36)
    look('HomeDoor',(-18.15,18.98,1.62),(-22.2,19.82,1.58),28)
    look('WalkIn',(-22.92,20,1.62),(-26.14,19.85,1.63),25)
    look('WalkOut',(-25,20,1.62),(-22.12,20,1.54),21)
    look('Jamb',(-21.03,21.10,1.69),(-22.34,21.90,1.63),32)
    look('GateHead',(-21.507,19.34,2.52),(-22.42,18.84,3.02),30)
    look('Gasket',(-21.825,21.515,1.36),(-22.531,21.897,1.49),49)
    look('Sill',(-21.32,20.90,.311),(-22.31,21.38,.19),31)
    look('ApronBeam',(-21.29,22.88,2.91),(-23.85,24.09,4.01),30)
    look('Slope',(-18.3,26.9,8.81),(-25.98,22.01,6.18),37)
    look('Pocket',(-22.317,20.61,1.75),(-22.317,18.50,1.74),33)
    look('Terrace',(-23.356,20.94,6.12),(-28.54,17.683,5.92),21)
    look('SplitHome',(-.25,39.2,22.5),(-26.78,18.55,7.55),ortho=31)
def lighting():
    for o in bpy.data.collections['01_Studio'].objects:
        if o.type=='LIGHT':o.hide_render=True
    g=bpy.data.objects['Studio_Ground']
    g.data.transform(Matrix.Translation((-26,18,0))@Matrix.Diagonal((2.0,2.0,1.0,1.0))@Matrix.Translation((16,-16,0)))
    group('HouseLights')
    light('Key_House',(-15,12,16),(-23,18,3),6200,8,(1,.84,.63))
    light('Fill_House',(-15,29,7),(-26,20,4),3200,6,(.62,.84,1))
    light('Edge_House',(-34,30,14),(-26,18,5),6400,5)
    light('Front_House',(-18,22,4),(-22.34,21.7,1.41),450,4)
    light('Return_House',(-31,12,13),(-27,15,6),2600,5)
def sash(key,a,c,z,h,x,bays,side=False):
    """内外压条夹持独立玻璃，靠框的遮边留出 85 毫米可见框面。"""
    group('Home_Glass_'+key)
    def panel(tag,x0,x1,u,v,bot,top,m,r):
        vals=(u,v,x0,x1) if side else (x0,x1,u,v)
        return b(key+'_'+tag,*vals,bot,top,m,r)
    edges=[a]+[a+(c-a)*k/bays-.0425 for k in range(1,bays)]+[c-.085]
    for pos in edges:
        panel('Stile',x-.104,x,pos,pos+.085,z,h,G,.006)
        panel('Crown',x,x+.003,pos+.013,pos+.072,z+.016,h-.016,T,.00125)
        panel('Press',x-.047,x-.017,pos+.003,pos+.082,z+.049,h-.049,B,.003)
    for u,v in zip(edges,edges[1:]):
        start=u+.085
        for height in (z,h-.085):
            panel('Cross',x-.104,x,start,v,height,height+.085,G,.006)
        panel('Pane',x-.058,x-.042,start+.004,v-.004,z+.089,h-.089,'glass',.0015)
        for p0 in [start,v-.016]:
            panel('Seal',x-.042,x-.026,p0,p0+.016,z+.085,h-.085,'rubber',.002)
            panel('Inner',x-.079,x-.058,p0,p0+.016,z+.085,h-.085,'rubber',.002)
        for height in (z+.085,h-.101):
            panel('SealEnd',x-.042,x-.026,start+.016,v-.016,height,height+.016,'rubber',.001)
        for p0 in (start+.05,v-.10):
            panel('Seat',x-.072,x-.028,p0,p0+.05,z+.084,z+.089,'rubber',.001)

def door():
    for tag,x,y in [('A',-22.25,17.52),('B',-22.391,17.45)]:
        group('Home_Leaf_'+tag)
        for sign in (-1,1):
            face=x+.044*sign
            def front(k,d,u,v,bot,top,mat,r):
                ax,cx=sorted((face,face+sign*d))
                return b(k,ax,cx,y+u,y+v,bot,top,mat,r)
            front('LeafShell',.009,.057,1.184,.213,2.957,'graphite',.003)
            front('Protect',.011,.095,1.145,.245,2.916,'oak' if sign<0 else 'shade',.005)
            front('Kick',.011,.025,1.216,.044,.174,T,.003)
            front('Fin',.012,.023,.048,.042,2.986,'rubber',.002)
            if tag=='B':
                front('Tab',.015,.895,1.072,.846,1.312,I,.005)
                front('Autogrip',.019,.951,.993,.875,1.275,B,.005)
    group('Home_Threshold')
    b('Pad',-22.013,-21.979,21.256,21.455,.95,1.291,I,.012)
    b('Sense',-21.979,-21.970,21.282,21.427,.985,1.128,'sage',.004)
    b('ButtonLight',-21.976,-21.966,21.292,21.413,1.218,1.233,'lit',.004)
    b('DoorTrackHead',-22.46,-22.18,17.402,21.239,3.252,3.334,G,.005)
    b('DoorArch',-22.025,-21.938,18.80,21.2,3.026,3.195,B,.016)
    b('PorchLight',-22.03,-21.96,18.963,21.037,3.016,3.026,'lit',.004)
    b('Plate',-22.006,-21.962,17.56,18.492,1.353,1.671,G,.012)
    # 以窄铸字标识门牌，保留可编辑字体对象。
    label=bpy.data.curves.new('Number','FONT')
    label.body='D07   /   06'
    label.size=.181
    label.align_x='CENTER'
    label.align_y='CENTER'
    label.extrude=.003
    label.bevel_depth=.001
    label.materials.append(M['brass'])
    ob=obj('Home_Tag',label)
    ob.location=(-21.959,18.024,1.513)
    ob.rotation_euler=(pi/2,0,pi/2)
    for y in (18.71,21.326):
        b('PorchUpright',-22.03,-21.927,y-.054,y+.054,0,.883,G,.017)
        b('WeatherShoe',-22.051,-21.898,y-.089,y+.089,0,.194,A,.015)
        b('HeadJamb',-22.03,-21.928,y-.054,y+.054,1.316,3.28,G,.013)
    group('Home_Canopy')
    section('Home_Porch',[(-22.018,3.285),(-21.145,3.285),(-21.075,3.37),(-21.225,3.76),(-22.018,3.887)],18.156,21.518,P,.056)
    section('Home_Drip',[(-21.156,3.323),(-21.077,3.332),(-21.054,3.364),(-21.097,3.446),(-21.173,3.402)],18.186,21.502,B,.009)
    b('PorchSeat',-21.946,-21.208,18.256,21.418,3.246,3.30,G,.014)
    for y in (18.23,21.389):
        section('Home_Arm',[(-21.986,2.852),(-21.914,2.82),(-21.268,3.19),(-21.26,3.263),(-21.59,3.263),(-21.998,3.046)],y-.067,y+.067,G,.018)
        for x,z in [(-21.923,2.941),(-21.37,3.201)]:
            rod('Home_Clevis',(x,y-.087,z),(x,y+.087,z),.057,B,24,.004)

def terrace():
    group('Home_Balcony')
    def panel(a,c,n):
        a=V((*a,0));c=V((*c,0))
        u=(c-a).normalized()
        side=Z.cross(u)
        def seg(k,i,l,h,t,w,mat,bev=.004):
            verts=[a+u*p+side*q for p,q in [(i,-w),(l,-w),(l,w),(i,w)]]
            return loft('Home_'+k,[[v+z*Z for v in verts] for z in [h,t]],mat,bev)
        length=(c-a).length
        seg('BalconyBase',0,length,4.50,4.606,.061,G,.009)
        rod('Home_BalconyGrip',a+5.6*Z,c+5.6*Z,.0275,B,32,.002)
        for k in range(n):
            s=k*length/n
            e=(k+1)*length/n
            seg('BalconyPanel',s+.025,e-.025,4.592,5.562,.012,'glass',.003)
            seg('BalconyClamp',s+.016,e-.016,4.582,4.638,.022,T)
        for k in range(n+1):
            s=k*length/n
            seg('Baluster',s-.018,s+.018,4.588,5.591,.025,G)
            seg('BrassJoint',s-.031,s+.031,5.524,5.581,.031,B)
    panel((-22.216,12.529),(-22.216,23.466),7)
    for y in [12.529,23.466]:panel((-22.216,y),(-22.709,y),1)
    # 门窗后有一层窗帘与遮阳盒，远端实体墙保持可见纵深。
    for x in (-22.245,-22.417):
        b('EdgeWater',x-.027,x+.027,12.98,23.02,4.499,4.502,'drain',.001)
    b('Gutter',-22.071,-21.952,12.153,23.865,4.349,4.449,B,.017)
    b('LowerLip',-22.028,-21.979,12.156,23.855,4.28,4.35,'drain',.012)
    b('Soffit',-22.043,-21.987,12.102,23.88,4.102,4.282,G,.02)
    # 砖块拼缝跟随板跨，不在入口落地位置添加构件。
    for y0,y1 in [(12.916,16.953),(16.974,21.415),(21.436,23.086)]:
        b('OuterTile',-22.014,-21.948,y0,y1,3.409,4.043,P,.026)
        b('UnderSeam',-22.185,-21.964,y0,y1,3.326,3.409,G,.007)
        for x in [-27.915,-26.13,-24.35]:
            b('Ceiling',x,x+1.743,y0+.148,y1-.176,4.031,4.085,'shell',.012)
    for y in [12.108,23.108]:
        for edge in [-.011,.778]:
            section('Home_Gusset',[(-23.54,4.712),(-23.37,4.715),(-27.94,8.141),(-28.143,8.15)],y+edge,y+edge+.016,G,.005)
        b('BraceFoot',-23.648,-22.329,y-.037,y+.815,4.506,4.684,G,.036)
        for x,z in [(-22.955,4.789),(-28.113,8.506)]:
            rod('Home_Pin',(x,y-.034,z),(x,y+.816,z),.135,T,36,.007)
            for dy in [-.056,.815]:
                rod('Home_Bearing',(x,y+dy,z),(x,y+dy+.024,z),.085,B,32,.003)
    # 上檐翻边和根部留检修空隙。
    section('Home_UpperEave',[(-28.312,7.855),(-27.308,7.855),(-27.262,7.996),(-27.715,8.503),(-28.34,8.487)],13.055,22.936,P,.041)
    b('UpperFascia',-27.456,-27.257,13.088,22.903,7.866,7.989,B,.019)
    for y in (13.33,17.94,22.462):
        section('Home_UpperArm',[(-28.201,7.363),(-28.137,7.361),(-27.405,7.788),(-27.401,7.86),(-27.641,7.861),(-28.226,7.545)],y,y+.114,G,.014)
    for y0,y1 in [(13.55,17.757),(18.204,22.398)]:
        b('UpperLamp',-27.804,-27.718,y0,y1,7.839,7.863,'lit',.008)
    # 首层斜柱与转角收边，避免在门袋范围内加穿透件。
    for y0,y1 in [(12.055,12.94),(17.036,17.362),(23.614,23.973)]:
        b('PostFoot',-22.723,-21.892,y0,y1,0,.332,G,.023)
        b('DrainEnd',-21.93,-21.879,y0+.008,y1-.008,.19,.32,A,.008)
        section('Home_PostCap',[(-22.49,3.155),(-21.948,3.048),(-21.857,3.391),(-21.872,4.068),(-22.612,4.089)],y0,y1,G,.033)
    for y0,y1 in [(13.33,16.98),(21.633,23.59)]:
        b('Splash',-22.025,-21.963,y0,y1,.042,.49,A,.014)
        b('Drip',-22.229,-21.899,y0-.03,y1+.03,.474,.544,T,.015)
    b('CornerDrip',-27.262,-22.485,23.926,24,.055,.482,A,.023)
    for x in [-30.936,-28.886,-27.94]:
        b('ReturnTrim',x,x+.13,23.958,24,.23,3.80,G,.018)
    for k in range(10):
        x=-28.62
        z=2.025+.086*k
        b('Vent',x,x+.58,23.95,24,z,z+.043,G,.009)
def hallway():
    group('Home_Vestibule')
    b('EntryWall',-26.42,-26.13,17.18,22.398,0,4.08,'shade',.026)
    b('EntryNear',-26.135,-22.65,17.017,17.29,0,3.662,P,.027)
    b('EntryFar',-26.135,-23.854,22.202,22.403,0,3.666,P,.022)
    b('NorthSeat',-26.102,-25.742,18.364,21.613,.201,.458,'oak',.041)
    b('NorthBase',-26.127,-25.89,18.398,21.58,.008,.247,G,.023)
    b('CeilingEntry',-26.14,-22.584,17.27,22.2,3.513,3.661,'shell',.019)
    for x in [-25.36,-23.43]:
        b('Downlight',x-.085,x+.085,18.21,21.737,3.482,3.524,G,.016)
        b('LightSlot',x-.046,x+.046,18.319,21.628,3.472,3.484,'lit',.006)
    for z in [.071,3.351]:
        b('Edge',-26.128,-26.052,17.33,22.175,z,z+.118,G,.009)
    # 三个可替换的相册位。内放几何剪影纸卡作定位，不绑定游戏相册或存档。
    for k,y0 in enumerate([18.864,19.673,20.482]):
        y=y0+.316
        b('AlbumDock_'+str(k),-26.14,-26.031,y-.333,y+.333,1.118,2.089,G,.025)
        b('AlbumFrame_'+str(k),-26.041,-26.012,y-.318,y+.318,1.135,2.068,B,.012)
        b('AlbumMount_'+str(k),-26.012,-25.998,y-.301,y+.301,1.157,2.05,'cream',.006)
        b('AlbumCard_'+str(k),-25.998,-25.994,y-.254,y+.254,1.252,2.002,['sage','shade','oak'][k],.001)
        cy=y+[-.076,.091,.038][k]
        rod('Home_AlbumDisk',(-25.994,cy,1.763),(-25.99,cy,1.763),[.137,.074,.107][k],'cream',36,.001)
        for layer in [0,1]:
            xx=-25.989+layer*.004
            yz=[(y-.254,1.262),(y-.254,1.498-layer*.078),(y-.076+.035*k,1.68-layer*.137),(y+.081,1.523-layer*.078),(y+.18,1.612-layer*.095),(y+.254,1.504-layer*.10),(y+.254,1.262)]
            loft('Home_PaperRelief',[[(x,w,z)for w,z in yz] for x in [xx,xx+.003]],'shell' if not layer else 'graphite',.0007)
        b('AlbumLatch',-26.011,-25.978,y-.075,y+.075,1.178,1.219,T,.005)
    # 接口朝 +Y，后方为封闭预留墙，自此止步。
    b('OxygenDock',-25.94,-24.128,17.29,17.391,.021,2.7,G,.044)
    b('OxygenSeam',-25.862,-24.202,17.389,17.415,.073,2.617,I,.011)
    b('OxygenPanel',-25.79,-24.281,17.414,17.45,.119,2.552,'sage',.014)
    b('OxygenLatch',-24.537,-24.458,17.449,17.48,.874,1.294,B,.012)
    for x1,r in [(-25.36,.129),(-25.014,.065)]:
        rod('Home_OxygenJack',(x1,17.449,1.376),(x1,17.503,1.376),r,T,32,.003)
        rod('Home_OxygenCap',(x1,17.502,1.376),(x1,17.515,1.376),r*.79,G,32,.002)
    b('SideShelf',-25.762,-24.109,21.933,22.201,1.101,1.173,'oak',.018)
    b('Hanger',-25.502,-24.333,22.134,22.20,1.839,1.928,'sage',.011)
    for x in [-25.346,-25.084,-24.814,-24.509]:rod('Home_Hook',(x,21.99,1.884),(x,22.153,1.884),.018,B,16,.003)

def linen():
    group('Home_Inner')
    # 只留窗后浅生活层和面向门廊的转角书架。
    for y0,y1 in [(13.306,14.092),(16.442,16.99),(22.987,23.548),(21.769,22.009),(13.427,14.864),(20.158,20.914),(21.721,22.568)]:
        upper=y0 in (13.427,20.158,21.721)
        x=-28.97 if upper else -22.996
        low,high=(4.669,7.889) if upper else (.196,3.116)
        def line(z,t):
            return [(x+.059*cos(i*pi/3+t),y0+(y1-y0)*i/46,z+.011*sin(i*pi/3))for i in range(47)]
        verts=[pt for pts in [line(low,.22),line((low+high)*.5,.12),line(high,0)] for pt in pts]
        ids=[(i,i+1,i+48,i+47) for i in list(range(46))+list(range(47,93))]
        c=mesh('Home_Curtain',verts,ids,'linen',0,True)
        c.modifiers.new('Return','SOLIDIFY').thickness=.006
    for x,y0,y1,h in [(-27.197,13.65,16.58,0),(-26.775,22.59,23.42,0),(-31.06,14.882,17.764,4.5)]:
        b('BooksBack',x-.088,x,y0,y1,h+.17,h+2.68,'shade',.015)
        for s in [0,1,2,3,4,5]:
            z=h+.26+s*.47
            b('Shelf',x,x+.344,y0,y1,z,z+.04,'oak',.007)
            if s in [1,3]:
                for i,(w,width) in enumerate([(.134,.071),(.21,.124),(.362,.08),(.451,.094),(.558,.056)]):
                    b('Volume',x+.046,x+.311,y0+w,y0+w+width,z+.04,z+.04+[.318,.266,.312,.274,.335][i],['sage','shell','linen','oak','graphite'][i],.006)
    group('Home_InteriorLight')
    light('Room_Album',(-24.713,19.91,3.413),(-26.23,19.8,1.55),111,2.844,(1,.542,.249),.409)
    light('Room_Entry',(-23.505,19.976,3.452),(-22.462,19.92,.5),71,2.21,(1,.708,.459),.269)
    light('Room_Side',(-25.553,22.816,3.55),(-24.546,23.024,.842),110,1.411,(1,.64,.321))
    light('Room_South',(-25.127,14.347,3.75),(-26.957,15.23,1.218),148,2.811,(1,.731,.492))
    light('Room_Terrace',(-29.71,16.02,8.3),(-30.961,16.47,6.14),284,4,(1,.65,.353))
    light('Room_Porch',(-21.682,20,3.202),(-22.328,20,.34),44,1.778,(1,.759,.419),.18)

def details(angled=True):
    material('shade',(.128,.104,.078),.51,.04)
    material('drain',(.061,.184,.153),.42,.28)
    sash('Street',13.30,17,.55,3,-22.48,2)
    sash('Corner',21.84 if angled else 21.60,23.63,.55,3,-22.48,2)
    sash('Return',-27.25,-22.56,.55,3,23.617,3,True)
    sash('Upper',13.37,22.63,4.63,7.9,-28.558,6)
    door()
    hallway()
    linen()
    terrace()
    material('herb',(.157,.292,.068),.49)
    finish()

def finish():
    group('Home_Return')
    # 边梁端部回到侧梁，消掉板边裸露的黑色断口。
    for top in [False,True]:
        y=23.944 if top else 12.056
        sy=1 if top else -1
        for key,z,h,x,u,mat,be in [('Fascia',4.089,4.288,-27.64,-22.026,G,.026),('Copper',4.29,4.421,-27.58,-22.0,B,.019),('Under',3.447,4.056,-27.317,-22.398,P,.029),('Lip',3.31,3.431,-27.339,-22.393,G,.014)]:
            b(key,x,u,y-.054,y+.054,z,h,mat,be)
        soft('Home_EndPlate',-22.612,-21.928,y-.169 if top else y-.056,y+.056 if top else y+.169,4.053,4.462,.093,G,.016)
        rod('Home_Hub',(-22.209,y-.069,4.219),(-22.209,y+.069,4.219),.097,T,32,.006)
        b('SideSill',-27.276,-22.483,y-.054,y+.054,.481,.543,T,.01)
    group('Home_Drain')
    for x,y in [(-27.519,23.975),(-27.519,12.046)]:
        b('Downpipe',x-.07,x+.07,y-.059,y+.023,.042,4.27,G,.019)
        for z in [.224,2.984,4.19]:b('Collar',x-.086,x+.086,y-.075,y+.025,z-.034,z+.034,B,.01)
    # 下方实墙前的检修格栅与侧窗落水口相接。
    for i in range(13):
        b('Grille',-22.008,-21.968,12.294,12.829,1.71+i*.077,1.75+i*.077,'shade',.007)
    for y in (13.094,17.188,23.773):
        section('Home_Boot',[(-22.022,.288),(-21.83,.288),(-21.80,.441),(-21.97,1.849),(-22.022,1.853)],y-.096,y+.096,G,.016)
        for z in [.372,1.787]:
            x=-21.816 if z<1 else -21.965
            rod('Home_SolePin',(x-.027,y,z),(x+.014,y,z),.041,T,24,.003)
    group('Home_Planter')
    for y0,y1 in [(13.562,15.721),(20.901,22.55)]:
        soft('Home_Box',-23.576,-22.879,y0,y1,4.59,4.927,.093,G,.018)
        b('BoxBase',-23.44,-22.998,y0+.081,y1-.081,4.5,4.61,A,.017)
        soft('Home_Rim',-23.592,-22.863,y0-.012,y1+.012,4.92,4.975,.112,B,.014)
        soft('Home_Soil',-23.54,-22.915,y0+.048,y1-.048,4.964,4.986,.091,'coffee',.007)
        verts=[];fs=[]
        # 以根部为中心放射的香草，弯折来自叶脉，不使用贴片图。
        for j in range(11):
            start=V((-23.246+.12*sin(4*j),y0+.182+(y1-y0-.364)*j/10,4.98))
            for i in range(17):
                a=2.39996*i+j
                u=V((cos(a),sin(a),0))
                side=Z.cross(u)
                h=.25+.125*cos(i*3.13+j)+.05*sin(i+j)
                pts=[start,start+.087*u+h*.62*Z,start+.173*u+h*.84*Z,start+.217*u+h*.677*Z]
                k=len(verts)
                for t,w in enumerate([.003,.035,.04,.001]):
                    verts.extend([pts[t]-side*w,pts[t]+Z*w*.46,pts[t]+side*w])
                fs.extend([(k+t,k+t+1,k+t+4,k+t+3) for t in [0,1,3,4,6,7]])
        herb=mesh('Home_Herbs',verts,fs,'herb',0,True)
        herb.modifiers.new('LeafThickness','SOLIDIFY').thickness=.001
    group('Home_InteriorLight')
    light('Room_UpperEave',(-27.396,17.94,7.77),(-23.07,18.6,4.574),208,7.61,(1,.743,.442),.26)
    light('Room_Books',(-25.833,14.66,3.522),(-26.94,14.56,1.83),68,2,(1,.66,.357),.12)

