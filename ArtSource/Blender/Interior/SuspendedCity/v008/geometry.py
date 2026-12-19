"""使用 v007 样板求值后的轮廓和截面。单件保留收口，远级减内件。原文件仅供读取。"""
import bpy,bmesh,math
from mathutils import Vector,Matrix
from elements import *
V=Vector
def scene():
    if not bpy.app.background or bpy.data.filepath:raise RuntimeError('必须从独立后台启动')
    if sha(PREV)!=SURVEY['SHA256']:raise RuntimeError('输入母版已经变更')
    bpy.ops.wm.open_mainfile(filepath=str(PREV),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    s.frame_set(52)
    global O,C,dg
    O=bpy.data.objects; C=bpy.data.collections
    dg=bpy.context.evaluated_depsgraph_get()
    return s
def take(b,o,lod,edge=False,angle=None,m=None,soft=False):
    # 仅在临时网格上应用简化后的截面，永不写回编辑件。
    name=o.name
    ob=o.evaluated_get(dg)
    p=bmesh.new()
    if o.type in ['CURVE','FONT']:
        me=ob.to_mesh()
        p.from_mesh(me)
        ob.to_mesh_clear()
    else:p.from_mesh(o.data)
    p.transform(ob.matrix_world)
    bev=next((k for k in o.modifiers if k.type=='BEVEL'),None)
    if edge and bev and bev.width>.0015 and lod==0:
        bmesh.ops.bevel(p,geom=list(p.edges),offset=bev.width,segments=1,clamp_overlap=True,affect='EDGES')
    if angle:
        bmesh.ops.dissolve_limit(p,angle_limit=radians(angle),verts=list(p.verts),edges=list(p.edges),use_dissolve_boundaries=False)
    bmesh.ops.dissolve_degenerate(p,dist=.000007,edges=list(p.edges))
    bmesh.ops.recalc_face_normals(p,faces=list(p.faces))
    bmesh.ops.triangulate(p,faces=list(p.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
    p.verts.index_update()
    v=[tuple(x.co) for x in p.verts]
    f=[tuple(x.index for x in q.verts) for q in p.faces]
    p.free()
    b.add(name,v,f,m or o.active_material.name,'soft' if soft else 'flat')
def lbox(b,o,m=None):
    # 仅对内部托座和架板使用实际轮廓外包盒，不借助它改写支撑面。
    ob=o.evaluated_get(dg)
    pts=[ob.matrix_world@v.co for v in ob.data.vertices]
    box(b,o.name,np.min(pts,axis=0),np.max(pts,axis=0),m or o.active_material.name)
def htag(b):
    # 门牌沿用原有 D07 / 06 的实体字位，简化为平面分段字形，保留外层装配板。
    s='D07/06'
    def bar(y,z,w,h):box(b,'UnitStroke',(-21.9595,y,z),(-21.958,y+w,z+h),'label')
    table={'0':'abcdef','7':'abc','6':'acdefg'}
    path={'a':(0,.11,.078,.011),'b':(.067,.063,.011,.047),'c':(.067,.011,.011,.049),'d':(0,0,.078,.011),'e':(0,.011,.011,.049),'f':(0,.063,.011,.047),'g':(.008,.055,.06,.011)}
    for i,c in enumerate(s):
        t=17.623+i*.14
        if c=='D':
            # D 的外转角收弧，和相邻的 0 区分。
            outer=[(0,0),(.044,0),(.066,.008),(.079,.028),(.079,.093),(.066,.113),(.044,.121),(0,.121)]
            inner=[(.012,.012),(.044,.012),(.059,.018),(.067,.031),(.067,.090),(.059,.103),(.044,.109),(.012,.109)]
            pts=[(x,t+y,1.459+z) for x in (-21.9595,-21.958)for y,z in outer+inner]
            faces=[]
            for j in range(8):
                k=(j+1)%8
                for q,r,l,h in [(j,k,k+16,j+16),(k+8,j+8,j+24,k+24),(j,j+8,k+8,k),(j+16,k+16,k+24,j+24)]:
                    faces.extend([(q,r,l),(q,l,h)])
            b.add('UnitLetter',pts,faces,'label')
        elif c=='/':
            pts=[(-21.9595,t+.004,1.455),(-21.9595,t+.018,1.455),(-21.9595,t+.079,1.585),(-21.9595,t+.065,1.585)]
            pts+= [(x+.0015,y,z) for x,y,z in pts]
            b.add('Oblique',pts,[(0,2,1),(0,3,2),(4,5,6),(4,6,7)]+[(k,(k+1)%4,4+k) for k in range(4)]+[((k+1)%4,4+(k+1)%4,4+k) for k in range(4)],'label')
        else:
            for tag in table[c]:
                y,z,w,h=path[tag]
                bar(t+y,1.459+z,w,h)
def blinds(b,o):
    # 窗帘截面保留折向和 6 毫米的衬里。封合背面后再三角化。
    points=[tuple(o.matrix_world@pt.co) for pt in o.data.vertices]
    samples=[*range(0,46,3),46]
    low=[points[i] for i in samples]
    up=[points[94+i] for i in samples]
    h=len(samples)
    pts=low+up+[(x-.006,y,z) for x,y,z in low+up]
    faces=[]
    for j in range(h-1):
        for ids in [(j,j+1,j+h+1,j+h),(j+2*h,j+3*h,j+3*h+1,j+2*h+1),(j,2*h+j,2*h+j+1,j+1),(j+h,j+h+1,j+3*h+1,j+3*h)]:
            q,r,s,t=ids
            faces.extend([(q,r,s),(q,s,t)])
    for q,r,s,t in [(0,h,3*h,2*h),(2*h-1,h-1,3*h-1,4*h-1)]:
        faces.extend([(q,r,s),(q,s,t)])
    b.add(o.name,pts,faces,'linen')
def home(lod):
    group='Home'
    base=Bundle('Home_Bay',group,(-22,12,0),'首层沿街装配角，二层实际后退 6.15 米。门槛嵌平，保留有纵深的转角窗。','独立墙体边界及门洞，门槛为支撑面')
    a=Bundle('Slide_A',group,(-22.25,17.52,.01),'门叶 A 开位下角','关闭时阻挡',{'type':'slide','openToClosed':[0,1.26,0]})
    b=Bundle('Slide_B',group,(-22.391,17.45,.01),'门叶 B 开位下角','关闭时阻挡',{'type':'slide','openToClosed':[0,2.53,0]})
    primary=('Home_Diagonal','Home_Beam','Home_EdgeBeam','Home_Deck','Home_Porch','Home_Corner_Stile','Home_Reveal','Home_EntryWall','Home_Side','Home_Roof','Home_Plinth','Home_BalconyBase','Home_Wall','Home_Door_')
    less=('Home_AlbumLatch','Home_Book','Home_Volume','Home_PostCap','Home_Grille','Home_Pin','Home_SolePin','Home_Bearing','Home_Hook','Home_Collar','Home_PinCap','Home_BalconyPin','Home_Shoe','Home_Curtain','Home_Latch')
    far=('Home_UpperArm','Home_Box','Home_Soil','Home_Rim','Home_Boot','Home_Protect','Home_Fin','Home_Kick','Home_Downpipe','Home_Runner','Home_Copper','Home_SideShelf','Home_Shadow','Home_Album','Home_Paper','Home_Shelf','Home_Oxygen','Home_Hanger','Home_Light','Home_Pad','Home_Weather','Home_Canopy')
    for coll in C:
        if not coll.name.startswith('Home_'):continue
        for o in coll.objects:
            if o.type not in ['MESH','CURVE','FONT'] or o.hide_render:continue
            n=o.name
            if n=='Home_Tag':
                if lod==0:htag(base)
                continue
            if n.startswith('Home_Curtain'):
                if lod==0:blinds(base,o)
                continue
            if n.startswith('Home_Herbs'):
                if lod==0:
                    # 按原有叶片尖端和根部收成封闭三棱叶簇。
                    vi=[tuple(o.matrix_world@pt.co) for pt in o.data.vertices]
                    faces=[];pts=[]
                    for i in range(0,len(vi)-11,72):
                        side=[vi[i+t] for t in [1,3,7,5,10]]
                        k=len(pts)
                        # 叶底压在两侧叶缘之下，避免从弯折叶尖向内反卷穿过上表面。
                        core=.5*(V(side[1])+V(side[3]))-V((0,0,.026))
                        pts.extend([*side,core])
                        for u,r,t in [(0,1,2),(0,2,3),(3,2,4),(1,4,2),(0,5,1),(1,5,4),(4,5,3),(3,5,0)]:
                            faces.append((k+u,k+r,k+t))
                    for q in range(0,len(faces),8):
                        vv=np.array(pts[q//8*6:q//8*6+6])
                        ff=np.array(faces[q:q+8])-q//8*6
                        from atlas import volume
                        if volume(vv,ff)<0:faces[q:q+8]=[(x,z,y) for x,y,z in faces[q:q+8]]
                    base.add(n,pts,faces,'herb')
                continue
            # 露台两端的双向扶手共用转角立柱与铜接头。两侧的构造件各计一次，避免叠面。
            if n in ('Home_BrassJoint.008','Home_BrassJoint.010','Home_Baluster.008','Home_Baluster.010'):continue
            if lod<2 and n in ('Home_Baluster','Home_Baluster.007'):
                y=12.529 if n=='Home_Baluster' else 23.466
                box(base,n,(-22.241,y-.025,4.588),(-22.191,y+.025,5.591),'graphite')
                continue
            bucket=a if coll.name=='Home_Leaf_A' else b if coll.name=='Home_Leaf_B' else base
            if lod>=1 and n.startswith(less):continue
            if lod==2:
                if n.startswith(far):continue
                if coll.name=='Home_Balcony' and not n.startswith(('Home_BalconyBase','Home_BalconyGrip','Home_BalconyPanel','Home_UpperEave')):continue
                if coll.name.startswith('Home_Glass') and not any(t in n for t in ['Stile','Pane','Crown','Sill','Mullion']):continue
                if coll.name=='Home_Vestibule' and not n.startswith(('Home_Entry','Home_North','Home_Ceiling','Home_OxygenPanel')):continue
                if coll.name=='Home_Threshold' and not n.startswith(('Home_Threshold','Home_Guide','Home_DoorTrackHead','Home_HeadJamb','Home_Plate')):continue
            circular=n.startswith(('Home_Curtain','Home_Disk','Home_Pin','Home_SolePin','Home_OxygenJack','Home_Hook','Home_Collar','Home_Bearing','Home_AlbumDisk','Home_BalconyGrip','Home_Hub','Home_OxygenCap','Home_Box','Home_Rim','Home_Soil'))
            take(bucket,o,lod,n.startswith(primary),[16,26,39][lod] if circular else None,soft=circular)
    # 母版把室内支撑面划到 Ground。空文件也必须有地面，门槛位置沿用原来四块嵌槽，不另加抬高面。
    for n in ['Walk_Home','Walk_JambS','Walk_JambN','Walk_Inset']:lbox(base,O[n])
    return [base,a,b]
def guard(lod):
    a=Bundle('Guard','Guard',(-25.26,4.445,18),'斜栏西南转折点，6 片夹层玻璃和承托梁。第三支座沿斜栏错开树梢。','独立防跌面。玻璃本身不参与通行。')
    for coll in C:
        if not coll.name.startswith('Guard_'):continue
        for o in coll.objects:
            if o.type!='MESH' or o.hide_render:continue
            n=o.name
            if lod and n.startswith(('Guard_Pin','Guard_Key','Guard_Seal','Guard_Bolt','Guard_Shim')):continue
            if lod==2 and not n.startswith(('Guard_Hand','Guard_Base','Guard_Cap','Guard_Pane','Guard_Neck','Guard_Lug','Guard_Turn')):continue
            roundpiece=len(o.data.vertices)>28
            take(a,o,lod,n.startswith(('Guard_Cap','Guard_Lug','Guard_Base','Guard_Neck')),([10,26,43][lod] if roundpiece else None),soft=roundpiece)
    return [a]
def cup(lod):
    at=(-14.251,17.589,1.085)
    b=Bundle('Cup','Kiosk',at,'以杯脚着陆中心为枢轴。第二只绕 Z 旋转 180 度。','取放件，先抬起再从后场取出',{'type':'lift','delta':[0,0,.008],'extract':[-.45,0,0]},[item('Cup_L',at),item('Cup_R',(-14.251,17.808,1.085),180)])
    profile=[(.024,0),(.028,.002),(.028,.006),(.039,.018),(.048,.072),(.046,.0775),(.043,.075),(.042,.052),(.034,.022),(.020,.013)]
    if lod==1:profile=[profile[i] for i in [0,2,3,4,5,6,8,9]]
    if lod==2:profile=[(.028,0),(.048,.072),(.045,.0775),(.016,.0775)]
    lathe(b,'Cup_Foot',at,profile,[14,10,7][lod],'porcelain')
    if lod<2:
        ear=[(44,61),(61,67),(74,61),(75,52),(70,40),(59,30),(39,25)]
        path=[(at[0],at[1]-r*.001,at[2]+h*.001) for r,h in ear]
        if lod:path=path[::2]
        ring_mesh(b,'Cup_Grip',path,[.0056]*len(path),'porcelain',6 if not lod else 4)
    return b
def goods(lod,key,slots):
    p=slots[0][1]
    b=Bundle('Tray_'+key,'Kiosk',p,'托盘后缘中点。实物留在盘上，背后抽出。','取放单元',{'type':'lift','delta':[0,0,.003],'extract':[-.405,0,0]},[item(n,v)for n,v in slots])
    row=slots[0][0]
    take(b,O['Case_Tray_'+row],lod,angle=(19,30,40)[lod])
    if lod<2:take(b,O['Case_Grip_'+row],lod)
    for i in range(3):
        name='Case_'+key+'_'+row+'_'+str(i)
        ob=O[name].evaluated_get(dg)
        coords=np.array([list(ob.matrix_world@p.co)for p in ob.data.vertices])
        lo=coords.min(0);hi=coords.max(0)
        center=.5*(lo+hi)
        w,h,z=(hi-lo)*.5
        if lod==2:
            if i==0:box(b,'TrayCargo',(center[0]-w,p[1]-.294,lo[2]),(center[0]+w,p[1]+.294,hi[2]),'toast')
            continue
        if key=='Crescent':
            curve=[];wid=[]
            for j in range(7 if not lod else 5):
                t=2*j/(6 if not lod else 4)-1
                curve.append(center+np.array([(t*t-.29)*w*1.27,t*h*.943,-.19*t*t*z]))
                wid.append((.168+.85*sqrt(1-t*t))*z)
            ring_mesh(b,name,curve,wid,'toast',7 if not lod else 5)
        else:
            r=min(w,h)
            profile=[(.49*r,-z),(.91*r,-.61*z),(r,.14*z),(.78*r,.67*z),(.27*r,z)]
            if lod:profile=[profile[i] for i in (0,2,4)]
            lathe(b,name,center,profile,10 if not lod else 7,'toast')
        # 依原件上下界和着色差保留支撑与烘焙层，上表面起壳，末端更深。
        data=b.components[-1][1]
        pts=data['v']+b.origin
        v=(pts-pts.min(0))/np.ptp(pts,axis=0)
        q=(v-.5)*2
        shade=(.96-.17*abs(q[:,2])-.06*i)
        if key=='Crescent':
            shade-=.25*abs(q[:,1])+.13*np.sin(q[:,1]*pi*3.9+.5)**2
        elif key=='Roll':
            shade-=.2*(q[:,2]>.45)+.105*np.sin(q[:,0]*pi*2.7)**2
        else:shade-=.28*(q[:,2]>.5)+.08*np.cos(q[:,1]*4)
        shade=np.clip(shade,.18,1.)
        data['rgba']=np.stack([np.sqrt(shade),shade**1.43,shade**1.64,np.ones(len(v))],axis=1).astype(np.float32)
        data['v']=vertexList(v*(hi-lo)+lo-b.origin)
    return b
def turning(b,o,axis,n,profile=None,tube=False):
    lo,hi=limits(np.asarray([list(o.matrix_world@pt.co) for pt in o.data.vertices]))
    c=.5*(np.asarray(lo)+hi)
    c[axis]=lo[axis]
    r=.5*(hi[(axis+1)%3]-lo[(axis+1)%3])
    h=hi[axis]-lo[axis]
    profile=profile if profile is not None else [(r,0),(r,h)]
    lathe(b,o.name,c,profile,n,o.active_material.name,axis,tube)
def kiosk(lod):
    base=Bundle('Kiosk_Frame','Kiosk',(-19,13,0),'营业态。西南地角，沿街朝 +X。采光口、前梁、玻璃底槽、双支架与杯机留在架体。','外壳固定，侧门及交互件分离')
    door=Bundle('Staff_Door','Kiosk',(-17.29,18.677,.009),'后厨滑门开位下角。','闭合时阻挡员工门',{'type':'slide','openToClosed':[-1.13,0,0]})
    shutter=Bundle('Roller','Kiosk',(-13.905,13.826,2.882),'卷轴左端。营业态卷帘简化为卷包和底唇。','仅营业态轮廓，关闭动作参考 v005',{'type':'stowed','guide':[-14.025,2.65],'source':'v005/SC_Kiosk.blend'})
    glass={k:Bundle('Hatch_'+k,'Kiosk',(x,y,1.064),'背后滑玻璃左下角。','陈列柜单侧开启',{'type':'slide','closedToOpen':[0,s,0]}) for k,x,y,s in [('L',-14.526,13.905,.76),('R',-14.501,14.665,-.76)]}
    grip={k:Bundle('Filter_'+k,'Kiosk',(-14.251,y,1.27),'粉碗竖向解锁中心，含金属耳、颈与手柄。','取放单元',{'type':'rotateZ','degrees':s,'delta':[0,0,-.019],'extract':[-.620,0,0]})for k,y,s in [('Left',17.589,28),('Right',17.808,-28)]}
    parcel=Bundle('Bag','Kiosk',(-14.18,16.24,1.08),'以第 52 帧袋底为枢轴。','手持物，非行走边界',{'type':'handoff','frame':52,'source':'v007/SC_Light.blend'})
    primary=('Counter_Top','Counter_Hem','Counter_Base','Pier_Spine','Pier_Shroud','Canopy_Panel','Canopy_Lip','Canopy_MainBeam','Arm_Web','Fork_Base','Corner_Back','Crown_Aft','Door_Leaf','Brew_Plinth','Brew_Pan','Brew_Panel','Brew_Cheek','Case_Pan','Case_Spine','Bag_Body','Bag_Lip')
    small=('Louvre_Slat','Louvre_Frame','Prep_Bowl','Inset_Grip','Jar','Brew_Pin','Brew_Jet','Brew_Gauge_Seat','Brew_Rear','Brew_Key','Brew_Vent','Brew_Guard','Brew_Latch','Brew_SeedSurface','Case_Pin','Case_Shoe','Case_Pull','Pier_Pad','Arm_Bush','Arm_Axle','Door_Grip','Door_Wheel','Door_Seal','Door_Casing','Roll_Wiper','Roll_Shim','Bag_Grain','Bag_Join','Brew_Index','Brew_Pad')
    far=('Brew_Valve','Brew_Gauge','Brew_Yoke','Brew_Hatch','Brew_Manifold','Brew_Warmer','Brew_CupShelf','Brew_Drain','Brew_Inlet','Brew_Seal','Brew_Sleeve','Brew_Pipe','Brew_Swivel','Brew_Socket','Brew_Needle','Brew_Tray','Brew_Lid','Case_Foot','Case_Rail','Case_Seal','Case_Socket','Case_Liner','Case_Nose','Case_Rib','Case_Bead','Case_UpperGuide','Case_LowerGuide','Case_Arm','Arm_Hex','Arm_Cleat','Arm_Lug','Arm_Bearing','Pier_Web','Pier_Edge','Corner_Back','Inset_Aft','Foot_Fwd','Foot_Aft','Access_Panel','Door_Pull','Door_Wheel','Door_Lintel','Door_Trim','Door_Lamp','Roll_Bearing','Roll_Bushing','Roll_Flange','Roll_Drum','Roll_Shoulder','Roll_Cap','Roll_Anchor','Roll_Access','Roll_Shaft','Roll_GuideRear','Roll_GuideFace','Roll_Seat','Crown_Brow','Drain','Counter_Pull')
    for coll in KIOSK:
        for o in C[coll].objects:
            if o.type not in ('MESH','CURVE','FONT') or o.hide_render:continue
            n=o.name
            if lod and n.startswith(small):continue
            if lod>1 and n.startswith(far):continue
            dest=base
            detail=None
            rounded=False
            if n.startswith(('Arm_Bearing','Arm_Bush','Arm_Axle','Arm_Hex')):
                turning(base,o,1,6 if n.startswith('Arm_Hex') else (12,8,6)[lod])
                continue
            if n.startswith(('Roll_Bearing','Roll_Bushing','Roll_Flange')):
                if lod and not n.startswith('Roll_Flange'):continue
                profile={'Bearing':(.058,.030,.016),'Bushing':(.02995,.02225,.016),'Flange':(.132,.0222,.007)}
                ro,ri,h=profile[n.split('_')[1]]
                turning(base,o,1,12 if not lod else 8,[(ri,0),(ro,0),(ro,h),(ri,h)],True)
                continue
            if coll=='Door' and o.get('travel') is not None:dest=door
            if coll=='Parcel':dest=parcel
            if coll=='Service':
                if lod==2 and not n.startswith(('Prep_Base','Prep_Top','Rack')):continue
                if n.startswith(('Prep_Bowl','Jar')):
                    if n.endswith(('.001','.003','.005','.007','.009')):continue
                    if n.startswith('Prep_Bowl'):
                        if n not in ('Prep_Bowl','Prep_Bowl.004','Prep_Bowl.008'):continue
                        turning(dest,o,2,10,[(.05,0),(.106,.064),(.114,.096),(.105,.096),(.088,.054),(.042,.017)])
                    elif n.startswith('Jar_Lid'):turning(dest,o,2,10)
                    else:turning(dest,o,2,10,[(.062,0),(.078,.012),(.078,.196),(.058,.232)])
                    continue
                if n.startswith(('Prep_Box','Box_Cap')):
                    if lod or n.startswith('Box_Cap'):lbox(dest,o);continue
                    detail=22
            if coll=='Shutter':
                if n=='Roll_Seal':
                    if lod:lbox(shutter,o)
                    else:take(shutter,o,lod)
                    continue
                if n.startswith('Roll_Slat_'):
                    i=int(n[-3:])
                    if i>9 or lod>0:continue
                    # 端点两侧各 0.25 毫米合为一脊，避免 4.344 米长的极窄三角面使切线归零。
                    ob=o.evaluated_get(dg)
                    raw=np.asarray([tuple(ob.matrix_world@pt.co) for pt in o.data.vertices])
                    assert raw.shape==(16,3)
                    pts=[];faces=[]
                    for a in [0,8]:
                        p=raw[a:a+8]
                        pts.extend([.5*(p[0]+p[1]),p[2],p[3],.5*(p[4]+p[5]),p[6],p[7]])
                    for j in range(6):
                        k=(j+1)%6
                        faces.extend([(j,j+6,k+6),(j,k+6,k)])
                    for j in range(1,5):faces.extend([(0,j,j+1),(6,j+7,j+6)])
                    shutter.add(n,pts,faces,'steel')
                    continue
                if n.startswith(('Roll_Drum','Roll_Shaft','Roll_Bar','Roll_GripEdge','Roll_Anchor','Roll_Shoulder')):dest=shutter
                if len(o.data.vertices)>50:detail=(19,29,40)[lod];rounded=True
                if n.startswith(('Roll_Bushing','Roll_Flange')) and lod>0:continue
            if coll=='Display':
                if n.startswith(('Case_Tray','Case_Grip','Case_Roll','Case_Bun','Case_Crescent')):continue
                for tag in ('L','R'):
                    if n.startswith(tuple('Case_'+k+'_'+tag for k in ['Hatch','Stile','Shoe','Pull'])):dest=glass[tag]
                if n.startswith(('Case_Bead','Case_Glass')):detail=(5,12,22)[lod];rounded=True
                if n.startswith('Case_Pin'):detail=29
            if coll=='Arms' and len(o.data.vertices)>30:detail=(18,27,38)[lod];rounded=True
            if coll=='Brew':
                if '_Keeper_' in n and lod==0:
                    # 按原卡槽保留 30 度解锁口。每 15 度一段，内孔保证能从收口穿出。
                    tag='Left' if 'Left' in n else 'Right'
                    x,y,z=grip[tag].origin
                    start=90+grip[tag].path['degrees']+15+int(n[-1])*180
                    verts=[];faces=[]
                    for i in range(11):
                        a=radians(start+i*15)
                        for r,h in ((.048,1.262),(.056,1.262),(.056,1.2663),(.048,1.2663)):
                            verts.append((x+r*cos(a),y+r*sin(a),h))
                        if i:
                            u=4*(i-1)
                            for j in range(4):
                                p=u+j;q=u+(j+1)%4
                                faces.extend([(p,p+4,q+4),(p,q+4,q)])
                    faces.extend([(0,1,2),(0,2,3),(40,42,41),(40,43,42)])
                    base.add(n,verts,faces,'steel')
                    continue
                if n.startswith(('Brew_Tick','Brew_SeedSurface','Brew_Left_Cup','Brew_Right_Cup','Brew_Left_Keeper','Brew_Right_Keeper')):continue
                if n in ('Brew_MillCase','Brew_MillMotor','Brew_DosingSeat'):
                    profile={'Brew_MillCase':[(.114,0),(.116,.012),(.101,.05),(.091,.203),(.107,.257)],'Brew_MillMotor':[(.107,0),(.111,.014),(.111,.125),(.080,.153),(.065,.191)],'Brew_DosingSeat':[(.050,0),(.076,0),(.076,.016),(.050,.016)]}
                    turning(base,o,2,[14,9,7][lod],profile[n],n=='Brew_DosingSeat')
                    continue
                if n in ('Brew_Tray','Brew_CupShelf'):lbox(base,o);continue
                if n in ('Brew_Pipe','Brew_Guard_0','Brew_Guard_1'):
                    if n=='Brew_Pipe':
                        pts=[(-14.54+.001*x,16.95+.001*y,1+.001*z) for x,y,z in [(361,1069,303),(376,1083,278),(388,1093,259),(397,1093,244),(402,1089,221),(411,1047,153)]]
                        ring_mesh(base,n,pts,[.006]*len(pts),'steel',8 if not lod else 5)
                    continue
                for tag in grip:
                    if n.startswith('Brew_'+tag+'_'):
                        k=n.split('_')[2]
                        if k.startswith(('Filter','Tab','Outlet','Neck','Collar','Grip','Stop')):dest=grip[tag]
                        if k in ('Seat','Race','Filter','Outlet','Flange') and dest:
                            choices={'Seat':[(.048,0),(.056,0),(.056,.005),(.048,.005)],'Race':[(.0555,0),(.058,0),(.058,.012),(.0555,.012)],'Filter':[(.019,0),(.04,.009),(.047,.023),(.047,.0595),(.041,.0595),(.041,.027),(.019,.009)],'Outlet':[(.008,0),(.013,0),(.021,.022),(.021,.027),(.008,.027)],'Flange':[(.052,0),(.056,.020),(.064,.025),(.064,.038)]}
                            if not(lod and k in ('Race','Seat')) and not(lod==2 and k=='Outlet'):
                                turning(dest,o,2,(28 if k=='Race' else 20) if lod==0 and k in ('Seat','Race','Filter') else [14,9,7][lod],choices[k],k!='Flange')
                            dest=None
                        if lod and k.startswith(('Tab','Stop','Race','Seat')):dest=None
                        if lod==2 and k.startswith(('Outlet','Collar')):dest=None
                if dest is None:continue
                if o.type!='MESH':continue
                if len(o.data.vertices)>30:detail=(22,31,42)[lod];rounded=True
            if coll=='Roof' and n.startswith('Drain_Return'):detail=(12,21,35)[lod]
            take(dest,o,lod,n.startswith(primary),detail,soft=rounded)
    lathe(shutter,'Roll_Stowed',(-13.905,13.826,2.882),[(.0785,.002),(.1165,.002),(.1165,4.346),(.0785,4.346)],[24,14,9][lod],'steel',1,True)
    if lod>0:box(shutter,'Roll_AtLip',(-14.028,13.828,2.702),(-14.020,18.172,2.893),'steel')
    cells={'L1':(-14.445,14.28,1.078),'L2':(-14.445,14.28,1.254),'L3':(-14.445,14.28,1.466),'R1':(-14.445,15.09,1.078),'R2':(-14.445,15.09,1.254),'R3':(-14.445,15.09,1.466)}
    trays=[goods(lod,key,[(n,cells[n])for n in count])for key,count in [('Crescent',['L1','R1']),('Roll',['R2']),('Bun',['L2','L3','R3'])]]
    return [base,door,shutter,*glass.values(),*grip.values(),parcel,cup(lod),*trays]
