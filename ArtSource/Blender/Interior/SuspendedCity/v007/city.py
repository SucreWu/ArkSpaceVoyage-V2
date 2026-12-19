"""精模陶瓷与金属、远端开口、街道路面。着色开关与相机无关。"""
from loom import *
def modulate(g,surface,ao=False,air=False,matte=True):
    if matte:
        grey=g.n('BsdfDiffuse',col('91999A'),.55).outputs[0]
        surface=g.mixs(g.factor('Palette',1,'材料与灰模'),grey,surface)
    if ao:
        oc=g.n('AmbientOcclusion',samples=3,label='局部接触阴影')
        oc.inputs['Distance'].default_value=.53
        amt=g.mul(g.factor('Contact',1,'局部环境遮蔽'),g.rng(oc.outputs['AO'],0,1,.65,0))
        # 用有色反射衰减，不改变体量。
        shade=g.n('BsdfDiffuse',col('121D23'),.71).outputs[0]
        surface=g.mixs(amt,surface,shade)
    if air:
        dist=g.n('CameraData').outputs['View Distance']
        a=g.mul(g.factor('Air',1,'空气透视'),g.rng(dist,28,142,0,.29))
        a=g.mul(a,g.n('LightPath').outputs['Is Camera Ray'])
        fill=g.n('Emission',col('7B9FA4'),.9).outputs[0]
        surface=g.mixs(a,surface,fill)
    g.finish(surface)
    g.arrange()
def put(m,c,r,metal=0):
    g=Graph(m)
    m.diffuse_color=col(c)
    b=g.b.inputs
    for k,v in [('Base Color',col(c)),('Roughness',r),('Metallic',metal)]:b[k].default_value=v
    return g
def seam(g,x,period,width,blur):
    q=g.mth('PINGPONG',x,period*.5)
    return g.rng(q,width+blur,width)
def deck():
    m=mat('DeckTile','8F9088',.51,.13)
    g=Graph(m)
    b=g.b.inputs
    p=g.position()
    x,y,z=g.axis(p)
    # 管线检修带以 X=±8 米净带为边界，台板整模数拼接，通行面保持连续。
    off=g.mth('ABSOLUTE',x)
    edge=g.mth('ABSOLUTE',g.add(off,-8.03))
    rim=g.rng(edge,.282,.256)
    channel=g.rng(edge,.103,.098)
    outer=g.rng(edge,.186,.168)
    sx=seam(g,x,2,.006,.009)
    sy=seam(g,y,3,.007,.009)
    f=g.mth('MAXIMUM',sx,sy)
    groove=g.mth('MAXIMUM',f,g.rng(g.mth('ABSOLUTE',g.add(edge,-.249)),.018,.007))
    control=g.plane(g.mth('FLOOR',g.mul(x,.5)),g.mth('FLOOR',g.mul(y,1/3)))
    rnd=g.noise(control,1.11,1,.33,0)
    stone=g.blend(g.rng(rnd,.27,.76),col('858984'),col('ADA99A'))
    dust=g.noise(p,3.5,4,.54,.18)
    pores=g.noise(p,42,2,.63,0)
    grain=g.mul(g.rng(dust,.19,.76,.1,.42),pores)
    stone=g.blend(grain,stone,col('7E837E'))
    stone=g.blend(g.rng(off,7.96,8.12,0,.36),stone,col('B4A889'))
    stone=g.blend(rim,stone,col('38494A'))
    stone=g.blend(outer,stone,col('866D51'))
    stone=g.blend(channel,stone,col('293535'))
    stone=g.blend(g.mul(groove,.84),stone,col('303B40'))
    g.link(stone,b['Base Color'])
    g.link(g.rng(g.add(grain,rim),0,.69,.46,.306),b['Roughness'])
    g.link(g.add(.063,g.mul(.619,rim)),b['Metallic'])
    h=g.add(g.mul(pores,.014),g.add(g.mul(dust,.16),g.mul(-.62,groove)))
    g.bump(h,.69,.018)
    modulate(g,g.b.outputs[0],False,True)
    for o in O:
        if o.name.startswith(('Walk_Street','Walk_Lift','Walk_Right','Walk_Far','Walk_Hall','Lookout_Deck','Deck_Floor','Walk_Home','Walk_Jamb')):assign(o,m)
    trim=mat('Road_Insert','8C633D',.32,.63)
    for o in O:
        if o.name.startswith(('LaneJoint','Approach','Turn_Joint','Turn_Lift')):assign(o,trim)
def windows():
    # 对原有远景开口分组，亮度以整户开关，保留后板和外台的轮廓。无房间贴图。
    instances=[o for o in O if o.type=='MESH' and o.active_material==M['SC_warm']]
    for axis in ('X','Y'):
        m=mat('RoomGroup'+axis,'253038',.31,.14)
        g=Graph(m)
        b=g.b.inputs
        loc=g.n('TexCoord').outputs['Generated']
        x,y,z=g.axis(loc)
        u=x if axis=='X' else y
        info=g.n('ObjectInfo')
        hue=info.outputs['Color']
        day=info.outputs['Alpha']
        # 大开口的内框和侧帘是室内明暗分界，不增加远处可进房间。
        vx=g.rng(g.mth('PINGPONG',u,.5),.015,.033)
        vz=g.rng(g.mth('PINGPONG',z,.5),.044,.094)
        midd=g.rng(g.mth('PINGPONG',u,.125),.004,.014)
        blind=g.rng(g.mth('ABSOLUTE',g.add(u,-.255)),.09,.124,.19,1)
        curtain=g.rng(g.mth('ABSOLUTE',g.add(u,-.818)),.077,.111,.328,1)
        bound=g.mul(g.mul(vx,vz),g.mul(midd,g.mul(blind,curtain)))
        zone=g.ramp(z,[(0,'2B221A'),(.21,'604536'),(.43,'CE9069'),(.69,'F2D3B1'),(.89,'A58161'),(1,'2B3741')])
        amount=g.mul(g.mul(bound,day),g.factor('Window',1,'成组暖窗'))
        bottom=g.mul(g.rng(z,.10,.46,.29,1),g.noise(g.plane(g.mul(u,8),g.mul(z,1.2)),1.09,2,.68,0))
        amount=g.mul(amount,g.rng(bottom,.02,.8,.18,1.4))
        g.link(g.blend(g.mul(.82,bound),col('17272C'),col('28404C')),b['Base Color'])
        g.link(g.blend(1,hue,zone,'MULTIPLY'),b['Emission Color'])
        g.link(g.mul(amount,5.47),b['Emission Strength'])
        g.link(g.rng(bound,0,1,.43,.25),b['Roughness'])
        modulate(g,g.b.outputs[0],False,True,False)
        for o in instances:
            if not any(i in o.name for i in ['_Life','ReturnLight','ReturnTopPane','_Home','_Warm','West_Opening','_ReturnDoor']):continue
            if (o.dimensions.x>=o.dimensions.y)!=(axis=='X'):continue
            center=o.matrix_world@sum([V(v) for v in o.bound_box],V())/8
            x0,y0,z0=center
            a=int(abs(x0*.91+y0*.67+z0*2.05))%9
            hue=['FFC77E','FFEACB','FEBE79','F3C995','FFC359','96BDCE','FFF1C7','FFAD62','FFF1D9'][a]
            strength=[.94,.47,.34,.16,.82,.083,.015,.71,.034][a]
            o.color=(*col(hue)[:3],strength)
            o['group_day']=a
            assign(o,m)
    brass=mat('Opening','5E5342',.39,.55)
    signs=mat('SignLight','DD9F56',.4,.26,col('FFBB63',1.61))
    for o in instances:
        if o.active_material!=M['SC_warm'] or o.name.startswith(('Train','Visitor','Axis','Ruler')):continue
        assign(o,brass if 'Door' in o.name else signs)
def finishes():
    for key,h,r,t in [('dark','303E46',.46,.39),('urban','B9B5A6',.52,.13),('shell','D7D1BE',.48,.016),('porcelain','E6D9BC',.37,.03),('graphite','394448',.41,.68),('brass','BB7F51',.32,.78),('steel','8E9B99',.24,.90),('bark','62402B',.8,0)]:
        g=put(M['SC_'+key],h,r,t)
        p=g.position()
        b=g.b.inputs
        f=g.noise(p,6,3,.54,0)
        if key in ['urban','dark']:
            o=g.n('ObjectInfo').outputs['Random']
            c=g.blend(g.mul(o,.30),col(h),col('827C6D' if key=='urban' else '192F36'))
            x,y,z=g.axis(p)
            yline=g.mth('MAXIMUM',seam(g,g.add(x,y),4.8,.005,.013),seam(g,z,2.25,.006,.013))
            g.link(g.blend(g.mul(.29,yline),c,col('191D1E')),b['Base Color'])
            g.bump(yline,.41,-.009)
        elif key=='brass':
            # 活动销轴和握持区保留亮铜。导水处单独使用氧化材质。
            g.link(g.rng(f,.29,.68,.247,.387),b['Roughness'])
        elif key=='bark':
            thin=g.vec('MULTIPLY',p,(8,8,1.15))
            q=g.noise(thin,3.8,3,.47,.11)
            g.link(g.blend(q,col('382319'),col('906A4A')),b['Base Color'])
            g.bump(q,.43,.011)
        else:
            g.link(g.rng(f,.24,.72,r-.036,r+.04),b['Roughness'])
        modulate(g,g.b.outputs[0],key in ['urban','shell','porcelain','graphite','dark'],key in ['urban','dark'])
    oxid=mat('Downspout','976441',.44,.51)
    g=Graph(oxid)
    p=g.position()
    band=g.rng(g.noise(p,3.37,3),.48,.68,.04,.73)
    g.link(g.blend(band,col('A96539'),col('45756D')),g.b.inputs['Base Color'])
    modulate(g,g.b.outputs[0])
    for o in O:
        if o.name.startswith(('Home_Drip','Home_Collar','Home_Downpipe')):assign(o,oxid)
    for t in ['ivy','bay','juniper','lime','sprout','herb']:
        m=M.get('SC_'+t)
        if not m:continue
        g=Graph(m)
        live=g.b.inputs['Base Color'].default_value[:]
        f=g.noise(g.position(),.92,2)
        v=g.blend(g.rng(f,.31,.63,.0,.46),live,col('A39A35'))
        g.link(v,g.b.inputs['Base Color'])
        tr=g.n('BsdfTranslucent',v)
        modulate(g,g.mixs(.31,g.b.outputs[0],tr.outputs[0]))
    for m in M:
        if m.name in {'SC_linen','SC_cream','SC_twill','SC_suede','SC_paper','SC_skin','SC_canvas','SC_ink','SC_steelX','SC_laminate','SC_suit','SC_umber','SC_tan','SC_sage','SC_leather','SC_lit','SC_coffee','SC_russet','SC_timber','SC_raven','SC_oak'}:
            g=Graph(m)
            modulate(g,g.b.outputs[0],False,False)
