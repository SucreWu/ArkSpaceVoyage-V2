"""来自左上方的切光。用真实投影平面控制太阳直射的光斑，材质本身不发焦散光。"""
from loom import *
def projected():
    sun=O['Main'].data
    sun.angle=radians(.184)
    sun.energy=14.6
    sun.color=col('FFD295')[:3]
    # 只透射阴影射线。投影体不参与画面、反射、通行或环境遮蔽。
    m=mat('Irradiance','FFFFFF')
    o=mesh('LightStudy','SC_CutLight',[(-180,-180,34),(180,-180,34),(180,210,34),(-180,210,34)],[(0,1,2,3)],m)
    o.visible_camera=o.visible_diffuse=o.visible_glossy=o.visible_transmission=o.visible_volume_scatter=False
    o.display_type='WIRE'
    o['role']='ignore'
    g=Graph(m)
    px,py,pz=g.axis(g.position())
    x=g.add(px,34*.53)
    y=g.add(py,-34*.51)
    q=g.plane(x,g.mul(.76,y),0)
    drift=g.n('CombineXYZ',label='随水脊折射的偏移')
    for i,v in enumerate((-.135,.229,.045)):
        anim(drift.inputs[i],'default_value',[(1,-51*v/24),(52,0),(288,236*v/24)])
    linear(g.tree)
    v=g.vec('ADD',q,drift.outputs[0])
    def bend(s,power):
        a=g.noise(v,s,2,.41,.14)
        return g.mul(g.add(a,-.5),power)
    shifted=g.vec('ADD',v,g.plane(bend(.174,4.21),bend(.251,-2.8),0))
    def edge(p,scale):
        t=g.n('TexVoronoi',p,feature='DISTANCE_TO_EDGE',voronoi_dimensions='2D')
        t.inputs['Scale'].default_value=scale
        t.inputs['Randomness'].default_value=.86
        return t.outputs[0]
    e1=edge(shifted,.242)
    e2=edge(g.vec('ADD',shifted,(2,3,0)),.461)
    fine=g.mul(g.rng(e1,.036,.003),g.rng(g.noise(v,.49,2),.35,.63,.16,1))
    thin=g.mul(g.rng(e2,.042,.003),g.rng(g.noise(v,.89,2),.31,.66,0,.70))
    line=g.add(fine,thin)
    # 光缝横过脚下街面，入户处与远端有阴影。宽束和焦散强度互相独立。
    along=g.add(g.add(x,g.mul(.72,y)),g.mul(9.2,g.add(g.noise(q,.081,3),-.5)))
    zone=g.ramp(g.rng(along,-29,116),[(0,(.14,.14,.14,1)),(.14,(.28,.28,.28,1)),(.222,(.105,.105,.105,1)),(.297,(1,1,1,1)),(.343,(.54,.54,.54,1)),(.386,(.11,.11,.11,1)),(.465,(.59,.59,.59,1)),(.612,(.125,.125,.125,1)),(.78,(.52,.52,.52,1)),(1,(.19,.19,.19,1))])
    diffuse=g.rng(g.noise(q,.138,3,.48,.58),.328,.665,.21,1)
    blend=g.mul(zone,diffuse)
    strength=g.factor('Caustic',1,'折射焦散')
    network=g.mul(strength,g.mul(g.mul(g.add(.17,blend),line),1.43))
    amount=g.add(.015,g.add(g.mul(.53,blend),network))
    clear=g.n('BsdfTransparent',amount)
    g.finish(clear.outputs[0])
    g.arrange()
    return o
def fixtures():
    def panel(name,loc,focus,w,h,power,hue):
        d=bpy.data.lights.new(name,'AREA')
        d.shape='RECTANGLE'
        d.energy=power
        d.size=w
        d.size_y=h
        d.color=col(hue)[:3]
        ob=obj('Glow',name,d)
        ob.location=loc
        ob.rotation_euler=(V(focus)-V(loc)).to_track_quat('-Z','Y').to_euler()
        return ob
    # 现有檐内照明，工作位比货架更集中。
    for n,pow in [('Shop_Till',83),('Shop_Cook',79),('Shop_Fill',34)]:O[n].data.energy=pow
    panel('Slot_Kraft',(-15.21,17.31,3.56),(-14.18,16.22,1.19),1.1,.72,58,'FFCA87')
    panel('Bread',(-14.16,14.735,1.692),(-14.45,14.732,1.248),1.47,.08,14,'FFCC80')
    panel('Door_Courtesy',(20.32,30,3.09),(17.9,30,.12),2.4,.76,245,'FFAE62')
    panel('Tree_Fill',(8,34.79,16),(12,25,7),7.8,4,3450,'FFD188')
    panel('Way_High',(-23,59,13.12),(-3,48,9),12,5,7250,'FFA35A')
    panel('Hall_Light',(23,57,10),(0,52,3),11,4,4350,'FFAE62')
    panel('Sea_below',(-25,76,34),(-24,79,38.4),6,2.9,2850,'FFCF84')
    panel('Cool_Tide',(17,54,36),(11,44,42),28,16,7560,'5FDDE9')
    panel('Track_Rim',(63,83,35),(54,88,29),21,5,4180,'8CCFFF')
    panel('Window_East',(48,78,29),(56,76,29),22,5,5400,'FFE4B5')
    panel('Cab_Eye',(-31.33,5.9,20.86),(-32,6,18.14),2.6,.42,104,'FFD294')