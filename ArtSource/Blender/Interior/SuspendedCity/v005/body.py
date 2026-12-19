"""斜壳与内框。边柱、承力槽、檐下支点独立建件，沿边保留可见断面。"""
from form import *
P,G,T,B,I,A='porcelain','graphite','steel','brass','ink','sage'
def block(n,x,u,y,v,z,w,m,b=.008):
    return box(n,(x,y,z),(u,v,w),m,b)

def rear():
    group('Carcass')
    block('Deck_Interior',-18.94,-14.09,13.09,18.96,-.013,0,G,.002)
    block('Rear_Service',-18.995,-18.79,13.14,18.86,0,3.08,G,.025)
    for i in range(4):
        y=13.19+i*1.406
        block('Rear_Skin',-19,-18.947,y,y+1.399,.245,3.057,P,.014)
    for side,y in [(-1,13),(1,19)]:
        def panel(name,x,u,z,w,m,depth=.036,off=0,b=.007):
            y0,y1=sorted((y-side*off,y-side*(off+depth)))
            return block(name,x,u,y0,y1,z,w,m,b)
        def frame(name,x,u,z,w):
            panel(name,x,u,z,w,G,.154,.046,.009)
        panel('Corner_Back',-19,-18.73,0,3.075,P,.254,0,.051)
        if side<0:
            frame('Wall_S',-18.8,-14.91,0,3.076)
            for x,u in [(-18.74,-17.35),(-17.34,-16.03),(-16.02,-14.916)]:
                panel('Access_Panel',x,u,.39,3.067,P,.055,0,.012)
                panel('Kick',x,u,.062,.381,A,.051,0,.009)
        else:
            frame('Staff_Back',-18.84,-18.445,0,3.076)
            frame('Staff_Front',-17.305,-14.91,0,3.076)
            frame('Staff_Header',-18.445,-17.305,2.34,3.076)
            panel('Inset_Aft',-18.75,-18.438,.058,2.48,P,.052,0,.012)
            panel('Inset_Top',-18.75,-16.68,2.49,3.067,P,.052,0,.012)
            panel('Inset_Root',-17.31,-16.68,.391,2.482,P,.052,0,.012)
            panel('Side_Equipment',-16.67,-14.916,.392,3.067,P,.052,0,.012)
            panel('Side_Sill',-17.31,-14.916,.058,.382,A,.052,0,.008)
        # 柱脚经陶瓷壳内的暗肋落地，侧门处不跨台阶。
        if side<0:panel('Foot',-18.93,-14.9,0,.07,I,.15,.04)
        else:
            panel('Foot_Fwd',-17.32,-14.9,0,.07,I,.15,.04)
            panel('Foot_Aft',-18.93,-18.43,0,.07,I,.15,.04)
    group('Door')
    for x,u in [(-18.46,-18.40),(-17.35,-17.29)]:
        block('Door_Jamb',x,u,18.784,18.999,0,2.36,T,.008)
        block('Door_Seal',x+.012,u-.012,18.773,18.784,.012,2.32,I,.003)
    for x,u in [(-18.558,-18.461),(-17.289,-17.19)]:
        block('Door_Casing',x,u,18.967,18.999,.033,2.465,G,.008)
    block('Door_Trim',-18.558,-17.19,18.957,18.997,2.364,2.465,G,.012)
    block('Door_Lintel',-18.46,-17.29,18.78,19,2.28,2.37,G,.009)
    block('Door_Lamp',-18.158,-17.594,18.836,18.948,2.27,2.281,'lit',.005)
    block('Door_Track',-18.52,-16.084,18.652,18.778,2.362,2.47,G,.008)
    block('Door_Runner',-18.51,-16.10,18.697,18.726,2.35,2.365,T,.002)
    block('Door_Threshold',-18.40,-17.35,18.714,19.00,-.015,.001,T,.001)
    # 关闭时向两侧各搭接 20 毫米。开启时完全让出洞口，保留手指槽。
    def door(n,x,u,y,v,z,w,m,b=.008):
        o=block(n,x,u,y-.012,v-.012,z,w,m,b)
        o['travel']=1.13
        for frame,delta in [(1,1.13),(97,0),(193,1.13)]:
            o.location.x=delta
            o.keyframe_insert(data_path='location',index=0,frame=frame)
        for pt in o.animation_data.action.fcurves[0].keyframe_points:
            pt.interpolation='SINE'
            pt.easing='EASE_IN_OUT'
    door('Door_Leaf',-18.42,-17.33,18.689,18.76,.009,2.31,G,.012)
    door('Door_Inset',-18.355,-17.405,18.760,18.771,.226,2.222,A,.005)
    door('Door_Grip',-18.32,-18.23,18.771,18.781,.889,1.345,I,.004)
    door('Door_Pull',-18.303,-18.287,18.781,18.783,.904,1.33,B,.0008)
    door('Door_Base',-18.38,-17.375,18.76,18.771,.036,.195,T,.004)
    for x in [-18.32,-17.52]:
        door('Door_Wheel',x,x+.085,18.704,18.746,2.31,2.35,T,.004)

def sides():
    group('Piers')
    for s in (-1,1):
        def yv(a,b):
            return sorted([16+s*a,16+s*b])
        def face(n,xz,a,b,m,bev=.007):
            y,w=yv(a,b)
            return section(n,xz,y,w,m,bev)
        # 压缩到暗骨的力由两只独立的柱脚承受。前柱不占用导槽。
        y,u=yv(2.22,2.91)
        block('Pier_Fill',-14.94,-14.764,y,u,0,3.125,G,.009)
        block('Pier_Spine',-14.784,-14.47,y,u,0,3.125,G,.017)
        y,u=yv(2.222,2.416)
        block('Pier_Node',-14.55,-14.04,y,u,0,3.11,G,.012)
        y,u=yv(2.15,2.226)
        block('Pier_Reveal',-14.68,-14.066,y,u,0,3.074,T,.009)
        y,u=yv(2.154,2.975)
        block('Pier_Boot',-14.94,-14.018,y,u,0,.126,I,.017)
        y,u=yv(2.216,2.41)
        block('Pier_Flange',-14.079,-13.968,y,u,1.957,2.847,G,.016)
        for bottom,top,xa,xb,m in [(.105,.39,-14.0,-14.0,A),(.399,1.004,-14.,-14.,P),(1.015,2.147,-14.,-14.218,P),(2.158,3.078,-14.22,-14.42,P)]:
            d=max(.0,(bottom-1)*.11)
            e=max(.0,(top-1)*.11)
            rings=[]
            for z,x,k in [(bottom,xa,d),(top,xb,e)]:
                a,b=yv(2.423,3.-k*.45)
                rings.append([(xx,yy,z) for xx,yy in [
                    (-14.911,a), (x-.082,a), (x,a+.068), (x,b-.068),
                    (x-.082,b),(-14.911,b),(-14.955,b-.068),(-14.955,a+.068)]])
            loft('Pier_Shroud',rings,m,.013)
        # 迎街倾斜构件与铜压条沿原型受力边收口。
        lip=[(-14.13,.108),(-13.984,.108),(-13.984,.997),(-14.397,3.077),(-14.556,3.077),(-14.155,.969)]
        face('Pier_Rake',lip,2.203,2.426,G,.014)
        face('Pier_Edge',[(-13.976,.14),(-13.954,.14),(-13.954,1.0),(-14.367,3.074),(-14.39,3.074),(-13.976,.995)],2.391,2.42,B,.004)
        face('Pier_Pad',[(-14.07,.034),(-13.945,.034),(-13.945,.251),(-14.07,.251)],2.19,2.44,A,.013)
        face('Pier_Web',[(-14.48,2.034),(-14.04,2.034),(-14.04,2.776),(-14.47,3.03)],2.23,2.393,G,.014)

def counter():
    group('Counter')
    block('Toe_Rail',-14.507,-14.165,13.85,18.15,.001,.136,I,.011)
    block('Counter_Base',-14.528,-14.103,13.85,18.15,.136,.925,G,.013)
    for a,c in [(13.857,14.671),(14.679,15.491),(15.5,16.943),(16.951,18.142)]:
        block('Counter_Door',-14.105,-14.065,a,c,.153,.889,'graphite',.008)
        block('Counter_Pull',-14.10,-14.064,a,c,.884,.897,T,.004)
    block('Counter_Step',-14.53,-14.057,13.858,18.142,.914,.932,I,.006)
    soft('Counter_Top',-14.54,-14.,13.85,18.15,.932,1,.044,T,.009)
    block('Counter_Hem',-14.008,-14.0001,13.906,18.094,.944,.952,B,.002)

def brackets():
    group('Arms')
    for s in [-1,1]:
        y=16+s*2.32
        for z in [2.083,2.719]:
            block('Fork_Base',-14.03,-13.918,y-.088,y+.088,z-.102,z+.102,G,.018)
            for h in [-.056,.056]:
                block('Fork_Cheek',-13.936,-13.795,y+h-.014,y+h+.014,z-.067,z+.067,T,.012)
        p1=(-13.844,2.083)
        p2=(-13.044,2.719)
        p3=(-13.844,2.719)
        # 两根压杆与斜向支撑围成开口三角形，保留支点和可换衬套。
        for (x,z),(u,h),w in [(p1,p2,.092),(p2,p3,.09),(p3,p1,.065)]:
            v=Vector((z-h,u-x)).normalized()*w*.5
            poly=[(x+v.x,z+v.y),(u+v.x,h+v.y),(u-v.x,h-v.y),(x-v.x,z-v.y)]
            section('Arm_Web',poly,y-.038,y+.038,G,.011)
        block('Arm_Cleat',-13.272,-12.913,y-.077,y+.077,2.78,2.82,T,.012)
        for a in [-.055,.055]:
            block('Arm_Lug',-13.109,-12.972,y+a-.014,y+a+.014,2.687,2.8,G,.013)
        for x,z in [p1,p2,p3]:
            def hub(n,r,dy,m):
                rod(n,(x,y-dy,z),(x,y+dy,z),r,m,40,.003)
            hub('Arm_Bearing',.073,.041,G)
            hub('Arm_Bush',.056,.072,B)
            hub('Arm_Axle',.034,.08,T)
            hub('Arm_Hex',.016,.0815,I)
        block('Load_Riser',-14.08,-13.744,y-.094,y+.094,2.79,3.07,G,.011)

def canopy():
    group('Canopy')
    block('Canopy_MainBeam',-14.065,-13.735,13.502,18.498,3.05,3.263,G,.012)
    section('Canopy_Panel',[(-13.731,2.876),(-12.84,2.867),(-12.84,2.942),(-13.731,3.26)],13.356,18.644,G,.012)
    section('Canopy_Weather',[(-13.742,3.242),(-12.838,2.928),(-12.838,2.959),(-13.742,3.275)],13.348,18.652,B,.006)
    soft('Canopy_Soffit',-13.739,-12.81,13.34,18.66,2.82,2.875,.08,I,.012)
    soft('Canopy_Lip',-12.93,-12.80,13.34,18.66,2.831,2.955,.055,B,.012)
    block('Canopy_Gutter',-12.841,-12.810,13.393,18.607,2.955,2.971,B,.006)
    for y0 in [13.336,18.610]:
        section('Canopy_Return',[(-13.732,2.844),(-12.886,2.844),(-12.886,2.952),(-13.732,3.268)],y0,y0+.054,B,.007)
    for y,v in [(13.92,15.44),(15.55,16.91),(17.02,18.065)]:
        block('Task_Tray',-13.48,-13.26,y,v,2.818,2.832,G,.006)
        block('Task_Lens',-13.456,-13.284,y+.023,v-.023,2.816,2.819,'lit',.004)

def roof():
    group('Roof')
    loft('Crown_Aft',[ring(-19,-16.28,13.009,18.991,3.076,.16),ring(-18.99,-16.28,13.01,18.99,3.325,.16),ring(-18.757,-16.52,13.238,18.762,4.069,.236)],P,.018)
    loft('Crown_Cap',[ring(-18.726,-16.55,13.264,18.736,4.067,.211),ring(-18.536,-16.72,13.436,18.564,4.20,.236)],G,.015)
    for side,a,b in [(-1,13.,13.64),(1,17.98,19.)]:
        c=.21 if side<0 else 0
        d=.21 if side>0 else 0
        loft('Crown_Wing',[
          ring(-16.31,-14.061,a,b,3.072,.063),
          ring(-16.363,-14.12,a+.22*c,b-.22*d,3.315,.065),
          ring(-16.568,-14.55,a+c,b-d,4.063,.11)],P,.014)
        loft('Crown_Shade',[ring(-16.64,-14.591,a+c+.016,b-d-.016,4.064,.081),
           ring(-16.79,-14.763,a+c+.061,b-d-.061,4.145,.076)],G,.011)
        # 屋面沿内缘留独立导水槽和后角落水口。
        inner=b-.085 if side<0 else a+.085
        block('Drain_Trough',-16.59,-14.693,inner-.042,inner+.042,4.144,4.163,T,.006)
        for yy in [inner-.041,inner+.033]:
            section('Drain_Web',[(-16.57,4.152),(-14.698,4.152),(-14.698,4.193),(-16.57,4.176)],yy,yy+.008,T,.002)
        rod('Drain_Return',(-16.515,inner,4.16),(-16.515,inner,4.179),.029,I)
        # 两侧百叶只覆盖后厨送风口，天窗保持贯通。
        xmid=-15.58
        yy=a if side<0 else b
        def sy(z):
            return yy-side*(.042+(z-3.315)*.216)
        for x0,x1,z0,z1,m in [(-16.153,-15.007,3.408,3.861,G),(-16.095,-15.065,3.451,3.822,I)]:
            q=0 if m==G else .024
            offset=side*q
            loft('Louvre_Frame',[[(xx,sy(z)+offset+side*v,z) for xx,v in [(x0,0),(x1,0),(x1,.03),(x0,.03)]] for z in (z0,z1)],m,.009)
        for j in range(6):
            z=3.462+.059*j
            points=[(x,sy(z)+side*.066,z+.011) for x in (-16.075,-15.085)]
            block('Louvre_Slat',points[0][0],points[1][0],points[0][1]-.025,points[0][1]+.025,z,z+.018,T,.004)
    # 窗上陶瓷拱带后退，前梁两端坐在边柱上，屋面中央留出俯看窗口。
    for a,b in [(13.64,14.645),(14.653,16.871),(16.879,17.98)]:
        section('Crown_Brow',[(-14.061,3.084),(-13.732,3.251),(-14.242,4.052),(-14.465,4.052)],a,b,P,.012)
    section('Crown_Drip',[(-14.465,4.05),(-14.24,4.05),(-14.34,4.145),(-14.483,4.145)],13.605,18.017,G,.009)
    for a,b in [(13.055,13.649),(17.972,18.945)]:
        section('Crown_Bridge',[(-14.456,3.076),(-13.732,3.251),(-14.242,4.052),(-14.555,4.052)],a,b,P,.016)
    block('Lintel_Seat',-14.064,-13.733,13.54,18.46,3.237,3.267,B,.005)

def build():
    rear()
    sides()
    counter()
    brackets()
    canopy()
    roof()
