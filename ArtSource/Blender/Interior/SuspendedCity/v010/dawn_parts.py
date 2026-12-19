"""从 v009 交换顶点取出一间住宅和一座早餐亭，保留角点纹理与坐标。只编辑新场景。"""
from pathlib import Path
import sys,struct,os,math,collections,json
from math import sin,cos,pi
import bpy, mathutils
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from buffer import *

if BASE.name=='D07Slice' and not (SRC/'dawn_source.json').exists():
    raise RuntimeError('缺少晨街专用输入，保持基线不变')
def pieces(name):
    with (GEO/(name+'.d7m')).open('rb') as f:
        fmt,count=struct.unpack('<2I',f.read(8))
        assert fmt==0x374d3031
        for i in range(count):
            b,n,m=struct.unpack('<64sII',f.read(72))
            v=np.frombuffer(f.read(72*n),'<f4').reshape(n,18).copy()
            tri=np.frombuffer(f.read(12*m),'<u4').reshape(m,3).copy()
            yield b.rstrip(b'\0').decode(),v,tri
def connect(v,tri):
    # 按同位角点追到整件支架，变换时保留共边以及原始切线和两套 UV。
    _,keys=np.unique(np.round(v[:,:3],5),axis=0,return_inverse=True)
    keys=keys.ravel()
    parent=list(range(int(keys.max())+1))
    def find(x):
        while parent[x]!=x:
            parent[x]=parent[parent[x]]
            x=parent[x]
        return x
    for a,b,c in keys[tri].tolist():
        aa,bb,cc=find(a),find(b),find(c)
        parent[bb]=aa
        parent[cc]=aa
    values=collections.defaultdict(list)
    for i,k in enumerate(keys.tolist()):values[find(k)].append(i)
    return [np.asarray(vs) for _,vs in sorted(values.items(),key=lambda x:min(keys[x[1]]))]
source=read(SRC/'dawn_source.json')
layout=source['layout']
actors={a['id']:a for a in layout['actors']}
materials=read(SRC/'kit_index.json')['materials']
newNames=['Home_Bay','Kiosk_Frame','Hatch_L','Hatch_R']
newLabels={'Home_Bay':'SM_DS_Home','Kiosk_Frame':'SM_DS_Service','Hatch_L':'SM_DS_Hatch_L','Hatch_R':'SM_DS_Hatch_R'}
offsets=np.array([0.,-4.14,-.438])
drop=.318
def adjust(key,slot,v,t):
    if key=='Home_Bay':return
    if key.startswith('Hatch'):
        v[:,2]=1.064+(v[:,2]-1.064)*((1.696-drop-1.064)/.632)
        return
    glass=slot.endswith('_Glass')
    moved=[]
    for i,idx in enumerate(connect(v,t)):
        x,y,z=v[idx,:3].min(0)
        a,b,c=v[idx,:3].max(0)
        if not (x>13.86 and a<15.51 and y>-14.55 and b<-14.11 and z>1.005 and c<1.76):
            continue
        id=('G' if glass else 'B')+str(i)
        if 1.43<z<1.46 and c<1.48:
            assert id in ('G3','B129','B131','B154','B169'),id
            # 第三层托盘和托梁一起移到后方操作台。托梁最低点落在 1 米台面。
            v[idx,:3]+=offsets
            moved.append(id)
        elif 1.40<z<1.43 and c<1.431:
            v[idx,2]-=.116
        elif c>1.58:
            # 立柱只缩短中段，保护上部弯管半径、顶框截面和底部扣件。
            h=v[idx,2]
            w=np.clip((h-1.088)/.514,0.,1.)
            v[idx,2]=h-drop*w
    assert len(moved)==(1 if glass else 4),moved
    print('备餐台移入的托架和层板',moved)
def vec(p):
    return mathutils.Vector((float(p[1]),float(p[0]),float(p[2])))
def native(p):
    return np.array([p[1],p[0],p[2]],dtype=float)
def palette(tag,color):
    m=bpy.data.materials.get(tag)
    if m:return m
    m=bpy.data.materials.new(tag)
    m.diffuse_color=(*color[:3],1.)
    m.roughness=.57
    if tag in materials and 'Base' in materials[tag]:
        meta=materials[tag]['Base']
        m.use_nodes=True
        nodes=m.node_tree.nodes
        bc=nodes.new('ShaderNodeTexImage')
        bc.location=(-340,250)
        bc.image=bpy.data.images.load(str(TEX/(meta['name']+'.png')),check_existing=True)
        bc.image.pack()
        uv=nodes.new('ShaderNodeUVMap')
        uv.location=(-555,260)
        uv.uv_map='UV'+str(meta['uv'])
        m.node_tree.links.new(uv.outputs[0],bc.inputs[0])
        m.node_tree.links.new(bc.outputs[0],nodes.get('Principled BSDF').inputs['Base Color'])
    if tag.endswith('_Glass'):
        m.diffuse_color=(.31,.48,.54,.16)
    return m
def objmesh(name,col,pts,faces,material,point,used=False):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(pts,[],faces)
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    col.objects.link(ob)
    ob.location=point
    ob.data.materials.append(material)
    if used:ob['d07_kind']='Base'
    return ob
if os.environ.get('D07_FROM_EDIT')=='1':
    scene=bpy.context.scene
    assert scene.name=='D07_Dawn'
else:
    scene=bpy.data.scenes.new('D07_Dawn')
    bpy.context.window.scene=scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=1.
    scene.unit_settings.length_unit='METERS'
scene['d07_version']='v010'
def group(label):
    col=bpy.data.collections.get(label)
    if not col:
        col=bpy.data.collections.new(label)
        scene.collection.children.link(col)
    return col
def original(a,editable):
    key=a['id']
    destination=group(('Source_' if editable else 'Context_')+a['group'])
    point=np.array(a['pos'])*.01
    for slot,v,t in pieces(a['mesh']):
        v[:,:3]=v[:,:3]*.01+point
        if editable:adjust(key,slot,v,t)
        positions=(v[:,:3]-point)[:,[1,0,2]]
        mat=palette(slot,(.32,.32,.30,1.))
        ob=objmesh('D07_'+key+'_'+slot.split('_')[-1],destination,positions.tolist(),t.tolist(),mat,vec(point),True)
        ob['d07_id']=key
        ob['d07_slot']=slot
        ob['d07_edit']=editable
        mesh=ob.data
        for layer in range(2):
            uv=mesh.uv_layers.new(name='UV'+str(layer))
            pairs=v[t.ravel(),10+2*layer:12+2*layer].copy()
            pairs[:,1]=1.-pairs[:,1]
            uv.data.foreach_set('uv',pairs.ravel())
        mesh.polygons.foreach_set('use_smooth',np.ones(len(t),dtype=bool))
        mesh.normals_split_custom_set_from_vertices(v[:,[4,3,5]].tolist())
        mesh.update()

# 细节件只为取景窗和早餐亭各合并一个材质槽。颜色为线性，末位控制表面类型。
swatches={
'Bronze':(.38,.156,.065,.19),'Copper':(.627,.314,.124,.26),'Graphite':(.048,.069,.068,.36),
'Ivory':(.705,.56,.364,.67),'Stone':(.34,.317,.287,.69),'Blue':(.026,.109,.128,.71),
'Teak':(.28,.111,.048,.54),'Ash':(.492,.272,.132,.51),'Pages':(.641,.554,.387,.75),
'Teal':(.023,.134,.141,.73),'Spice':(.458,.141,.051,.71),'Flax':(.75,.575,.366,.94),
'Jade':(.064,.238,.083,.81),'Fern':(.123,.315,.071,.84),'Stem':(.14,.149,.041,.81),
'Lamp':(1.,.59,.235,.018),'Opal':(.884,.57,.267,.062),'Steel':(.31,.324,.323,.33)}
def detail(name,color,verts,faces,center,bev=0,smooth=False):
    ob=objmesh(name,group('Detail_'+owner),verts,faces,palette('DS_'+color,swatches[color]),center)
    ob['d07_kind']='Detail'
    ob['d07_id']=owner
    ob['d07_rgb']=list(swatches[color])
    if bev:
        modifier=ob.modifiers.new('RoundEdge','BEVEL')
        modifier.width=bev
        modifier.segments=2
        modifier.harden_normals=True
        normal=ob.modifiers.new('FaceWeight','WEIGHTED_NORMAL')
        normal.keep_sharp=True
    if smooth:
        for p in ob.data.polygons:p.use_smooth=True
    return ob
def rect(name,color,p,size,e=.003):
    vert=[vec((x*size[0]*.5,y*size[1]*.5,z*size[2]*.5)) for z in (-1,1) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    faces=[(0,1,2,3),(7,6,5,4),(4,5,1,0),(5,6,2,1),(6,7,3,2),(7,4,0,3)]
    return detail(name,color,vert,faces,vec(p),min(e,min(size)*.29))
def turned(name,color,p,levels,n=20,smooth=True):
    verts=[(r*cos(2*pi*i/n),r*sin(2*pi*i/n),h) for h,r in levels for i in range(n)]
    faces=[]
    for j in range(len(levels)-1):
        for k in range(n):
            i=j*n+k
            a=j*n+(k+1)%n
            faces.append((i,a,a+n,i+n))
    faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    obj=detail(name,color,verts,faces,vec(p),smooth=smooth)
    obj.data.polygons[-1].use_smooth=False
    obj.data.polygons[-2].use_smooth=False
    return obj
def rod(name,color,a,b,r,n=10):
    d=vec(b)-vec(a)
    ob=turned(name,color,a,[(0.,r),(d.length,r)],n)
    ob.rotation_euler=d.to_track_quat('Z','X').to_euler()
    return ob
def drape():
    # 内侧轨道承重，布帘退至左窗边。褶底留在台面以上。
    rect('CurtainTrack','Graphite',(22.73,-22.683,2.923),(1.62,.044,.035))
    for x in [21.957,22.731,23.514]:
        rect('TrackBracket','Bronze',(x,-22.643,2.942),(.038,.142,.054))
    pts=[]
    faces=[]
    for k in range(9):
        v=k/8
        for i in range(41):
            u=i/40
            phase=u*2*pi*4.+.31*sin(v*pi)
            pts.append(vec((u*(.225+.065*v)+.03*sin(v*pi),.043*sin(phase)*(1.+.14*v),-v*(2.135+.012*cos(phase)))))
            if i<40 and k<8:
                j=k*41+i
                faces.append((j,j+1,j+42,j+41))
    detail('WindowLinen','Flax',pts,faces,vec((21.958,-22.683,2.906)),smooth=True)
    # 卷帘只遮住玻璃上沿，保留桌面和侧窗视差。
    for x in [22.29,23.36]:
        rod('LiftCord','Bronze',(x,-22.721,2.902),(x,-22.721,2.496),.003,6)
    for i in range(7):
        slat=rect('AshBlind','Ash',(22.84,-22.724,2.865-.057*i),(1.342,.07,.011),.002)
        slat.rotation_euler.y=.60
    rect('BlindPull','Teak',(22.84,-22.723,2.494),(1.34,.049,.031))
def houseplant(name,base,size=1.):
    x,y,z=base
    profile=[(h*size,r*size) for h,r in [(0.,.069),(.012,.075),(.14,.1),(.164,.1),(.17,.106),(.188,.106),(.193,.092)]]
    turned(name+'Bowl','Blue',base,profile)
    turned(name+'Soil','Teak',base,[(.193*size,.091*size),(.201*size,.09*size)])
    for i in range(13):
        phi=2.39996*i
        span=size*(.116+.046*cos(phi*.61))
        high=size*(.313+.078*(i%4))
        foot=np.array([x,y,z+.193*size])
        stem=np.array([x+span*cos(phi),y+span*sin(phi),z+high])
        rod(name+'Stem','Stem',foot,stem,.0036*size,6)
        tangent=np.array([-sin(phi),cos(phi),0.])
        forward=np.array([cos(phi),sin(phi),0.])
        pts=[];faces=[]
        for k in range(6):
            t=k*.2
            center=t*forward*size*.185+np.array([0.,0.,size*(.119*sin(t*2.38)+t*.024*(i%3))])
            width=size*(.002+(.032+.007*(i%3))*sin(pi*t)**.76)
            pts.extend([vec(center+sgn*width*tangent+[0.,0.,-.42*abs(sgn)*width]) for sgn in (-1,0,1)])
            if k<5:
                j=k*3
                faces.extend([(j,j+3,j+4,j+1),(j+1,j+4,j+5,j+2)])
        detail(name+'Blade','Jade' if i%3 else 'Fern',pts,faces,vec(stem),smooth=True)
def home():
    global owner
    owner='Home_Bay'
    drape()
    # 檐口上下两折，水沿集水槽走到立管。金属止于门窗交界，不跨过滑门。
    rect('DripTray','Bronze',(22.618,-21.901,.528),(2.034,.160,.028),.006)
    rect('DripLip','Copper',(22.618,-21.821,.497),(2.034,.023,.083),.004)
    rod('DrainDrop','Bronze',(21.629,-21.882,.055),(21.629,-21.882,.515),.033,12)
    for h in [.092,.398]:
        rect('DrainSaddle','Graphite',(21.629,-21.941,h),(.08,.123,.024))
    # 窗后真实写字台。正立面窗内侧退约六十厘米，保留侧窗和通行。
    rect('WritingTop','Ash',(22.817,-23.421,.789),(1.263,.544,.052),.009)
    for x in [22.26,23.38]:
        for y in [-23.614,-23.228]:
            rect('DeskPost','Teak',(x,y,.3815),(.059,.059,.763),.005)
        rect('DeskSideRail','Teak',(x,-23.421,.70),(.055,.427,.134))
    rect('DrawerApron','Teak',(22.818,-23.228,.698),(1.086,.056,.131))
    for i in range(2):
        x=22.549+.538*i
        rect('Drawer','Ash',(x,-23.191,.699),(.529,.022,.108))
        rect('DrawerPull','Bronze',(x,-23.175,.722),(.15,.029,.015))
    lamp=(22.468,-23.383,.815)
    turned('DeskBase','Bronze',lamp,[(.0,.132),(.012,.135),(.031,.129),(.046,.056),(.056,.034)])
    rod('DeskStem','Copper',(lamp[0],lamp[1],.873),(lamp[0],lamp[1],1.51),.014,14)
    turned('DeskSocket','Graphite',lamp,[(.655,.031),(.687,.031),(.74,.096)])
    turned('MilkShade','Opal',lamp,[(.696,.115),(.708,.163),(.739,.201),(.806,.204),(.856,.181),(.885,.13),(.895,.057)],28)
    turned('LampBrim','Bronze',lamp,[(.727,.192),(.736,.211),(.754,.211),(.758,.203)],28)
    turned('LampCap','Copper',lamp,[(.89,.067),(.904,.066),(.916,.032)])
    houseplant('WindowFern',(23.159,-23.431,.815),1.22)
    for j,color in enumerate(['Spice','Blue','Teak']):
        x=22.827-.012*j
        h=.815+.048*j
        rect('Spine',color,(x,-23.365,h+.022),(.242-.012*j,.224,.044))
        rect('BookEdge','Pages',(x,-23.248,h+.022),(.219-.012*j,.014,.033))
    # 灯槽与墙面装裱同宽，按后墙位置固定，两侧支架后收。
    rect('PrintLightHousing','Bronze',(20.016,-25.944,2.448),(2.36,.099,.078),.011)
    rect('PrintLightDiffuser','Lamp',(20.016,-25.942,2.405),(2.245,.054,.011),.002)
    for x in (19.,21.025):rect('PrintLightReturn','Graphite',(x,-26.058,2.449),(.068,.155,.056))
    # 台座不占用门扇与回程，盆器底直接落在木凳上。
    houseplant('HouseHerb',(19.002,-25.917,.458),.79)
def kitchen():
    global owner
    owner='Kiosk_Frame'
    # 操作灯藏入承重搁板下侧，分为两格，避免穿过后架的中央支撑。
    for x,width in [(14.549,2.093),(16.783,1.902)]:
        for z in [1.544,2.127]:
            rect('ShelfLightBack','Bronze',(x,-18.371,z-.016),(width,.07,.032))
            rect('ShelfLightCover','Lamp',(x,-18.369,z-.035),(width-.072,.042,.011))
    # 展柜低前沿的灯杯朝面包盘，不穿过两道推拉后板。
    rect('CaseHousing','Bronze',(14.686,-14.293,1.400),(1.565,.063,.021))
    rect('CaseDiffuser','Lamp',(14.686,-14.293,1.387),(1.514,.039,.007),.001)
    for x in (13.894,15.479):
        rect('CaseTab','Steel',(x,-14.294,1.399),(.039,.068,.026),.002)
    # 后架靠右的搪瓷杯和托碟。
    for j,(x,y) in enumerate([(16.117,-18.482),(16.391,-18.462),(16.662,-18.49)]):
        turned('Plate','Stone',(x,y,2.175),[(.0,.059),(.004,.082),(.018,.095),(.025,.094),(.016,.077),(.012,.044)],18)
        turned('EnamelCup','Ivory',(x,y,2.187),[(.0,.037),(.012,.054),(.055,.063),(.095,.064),(.099,.064),(.098,.056),(.019,.044)],18)
        turned('CupBand','Blue',(x,y,2.18),[(.092,.065),(.099,.065)],18)
        for a in range(6):
            def pt(i):return x+.059+.035*sin(i*pi/6),y,2.245+.03*cos(i*pi/6)
            rod('CupEar','Ivory',pt(a),pt(a+1),.006,6)
    for j in range(3):
        turned('PlatePile','Ivory',(17.074,-18.445,1.592+j*.016),[(0,.094),(.008,.115),(.027,.134),(.03,.133),(.016,.096)],20)
    houseplant('CounterBasil',(13.608,-18.396,1.),.724)
def ref_cameras():
    for view in read(SURVEY/'views.json')['views']:
        if view['id'] not in ('G','D','H','J'):continue
        name='Eye_'+view['id']
        camera=bpy.data.cameras.new(name)
        camera.sensor_fit='HORIZONTAL'
        camera.angle=math.radians(88.)
        ob=bpy.data.objects.new(name,camera)
        ob.location=vec(np.array(view['eye'])*.01)
        p,y=map(math.radians,(view['pitch'],view['yaw']))
        ob.rotation_euler=vec([cos(y)*cos(p),sin(y)*cos(p),sin(p)]).to_track_quat('-Z','Y').to_euler()
        group('Reference').objects.link(ob)
        if view['id']=='G':scene.camera=ob
    scene.render.resolution_x=1920
    scene.render.resolution_y=1080
    scene.render.resolution_percentage=100
def bind():
    # 保留 v009 所有相机和曲线，只有两盘的位移和四个模型引用有差异。
    for key in ['L3','R3']:
        act=actors[key]
        act['pos']=(np.array(act['pos'])+100*offsets).round(4).tolist()
    if os.environ.get('D07_FROM_EDIT')!='1':
        for key in newNames:original(actors[key],True)
        for key in ['L1','L2','L3','R1','R2','R3','Slide_A','Slide_B','Staff_Door','Roller','Cup_L','Cup_R','Bag','Filter_Left','Filter_Right']:
            original(actors[key],False)
        home()
        kitchen()
        ref_cameras()
        bpy.context.view_layer.update()
    for key in newNames:
        actors[key]['mesh']=newLabels[key]
def points_of(mesh):
    pts=np.empty(len(mesh.vertices)*3,'f')
    mesh.vertices.foreach_get('co',pts)
    return pts.reshape((-1,3))
def mapped(ob,mesh,pivot):
    m=np.asarray(ob.matrix_world)
    return ((points_of(mesh)@m[:3,:3].T+m[:3,3])[:,[1,0,2]]*100.-pivot).round(5)
def extra(key,dg,pivot):
    data=[];inds=[];off=0
    count=0
    for ob in scene.objects:
        if ob.get('d07_kind')!='Detail' or ob.get('d07_id')!=key:continue
        ev=ob.evaluated_get(dg)
        mesh=ev.data
        mesh.calc_loop_triangles()
        tri=np.empty(len(mesh.loop_triangles)*3,'i')
        mesh.loop_triangles.foreach_get('loops',tri)
        tri=tri.reshape((-1,3))
        lo=np.empty(len(mesh.loops),'i')
        mesh.loops.foreach_get('vertex_index',lo)
        pos=mapped(ev,mesh,pivot)[lo]
        n=np.empty(len(mesh.loops)*3,'f')
        mesh.corner_normals.foreach_get('vector',n)
        n=n.reshape((-1,3))@np.linalg.inv(np.asarray(ev.matrix_world)[:3,:3])
        n=n[:,[1,0,2]]
        n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1.e-8)
        tangent=np.cross(np.where(abs(n[:,2:3])>.95,[0.,1.,0.],[0.,0.,1.]),n)
        tangent=tangent/np.maximum(np.linalg.norm(tangent,axis=1,keepdims=True),1.e-8)
        color=np.tile(np.asarray(ob['d07_rgb']),(len(pos),1))
        data.append(section(pos,n,np.column_stack((tangent,np.ones(len(n)))),[pos[:,:2]*.01,pos[:,[1,2]]*.01],color))
        inds.append(tri+off)
        off+=len(pos)
        count+=1
    if count:
        print(key,'新增实物构件',count,'三角面',sum(len(i) for i in inds))
        return 'M_DS_Objects',np.concatenate(data),np.concatenate(inds)
def export_all():
    result={}
    dg=bpy.context.evaluated_depsgraph_get()
    for key in newNames:
        pivot=np.array(actors[key]['pos'])
        layers=[]
        for slot,v,t in pieces('SM_SC_'+key):
            ob=next(o for o in scene.objects if o.get('d07_id')==key and o.get('d07_slot')==slot)
            assert len(ob.data.vertices)==len(v) and len(ob.data.polygons)==len(t)
            v[:,:3]=mapped(ob,ob.data,pivot)
            layers.append((slot,v,t))
        more=extra(key,dg,pivot)
        if more:layers.append(more)
        result[key]=emit(newLabels[key],layers,pivot.tolist())
    assert len(layout['actors'])==48
    assert read(SURVEY/'layout.json')['ground']==layout['ground'] and read(SURVEY/'layout.json')['upper']==layout['upper']
    write(SURVEY/'layout.json',layout)
    write(SRC/'dawn_geometry.json',dict(models=result,source=source['sha'],version='v010',change=dict(caseTop=[1.74,1.422],panels=[1.696,1.378],trayDelta=offsets.tolist())))
    assemble=read(SRC/'assembly.json')
    assemble['instances']=layout['actors']
    assemble['dawn']=result
    write(SRC/'assembly.json',assemble)
bind()
export_all()
if os.environ.get('D07_FROM_EDIT')!='1':
    path=Path(os.environ['D07_MODEL'])
    if path.exists():raise FileExistsError('母版路径已被占用，保留现有文件')
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=False)
print('已准备近窗和早餐亭网格')
