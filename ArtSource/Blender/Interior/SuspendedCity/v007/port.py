"""真正开通的厚舷窗、遮光肋、窗外球体与三节短列车，沿用原承台和轨位。"""
from loom import *
from city import modulate,seam
import bmesh,random
def shade():
    m=mat('Pressure','273944',.56,.37)
    g=Graph(m)
    p=g.position()
    x,y,z=g.axis(p)
    # 沿舱壁的耐压板分段与受力横梁对应，不向居住区增加可走楼层。
    u=g.add(g.add(x,y),g.mul(z,.31))
    rib=g.rng(g.mth('PINGPONG',u,4.75),.48,.34)
    gap=g.mth('MAXIMUM',seam(g,u,9.5,.072,.09),seam(g,z,4.5,.044,.076))
    p2=g.plane(g.mth('FLOOR',g.mul(u,1/9.5)),g.mth('FLOOR',g.mul(z,1/4.5)))
    n=g.noise(p2,1.56,2,.54,0)
    base=g.blend(n,col('162932'),col('475861'))
    base=g.blend(rib,base,col('445458'))
    base=g.blend(g.mul(.92,gap),base,col('091A20'))
    g.link(base,g.b.inputs['Base Color'])
    g.bump(g.add(g.mul(-1,gap),g.mul(.69,rib)),.74,.137)
    modulate(g,g.b.outputs[0],False,True)
    for ob in [O[n] for n in ['Starboard','Hull_N','Hull_W','Hull_S','South_Stack','Sill']]:assign(ob,m)
    return m
def create():
    c='Porthole'
    skin=shade()
    # 封板保留在文件中，改用四段同厚立面留出实洞。
    prev=O['Hull_E']
    prev.hide_render=True
    prev.hide_set(True)
    prev['role']='backup'
    prev['closed_reference']=True
    for n,a,b in [('Foot',(72,-36,-2),(73,144,28.3)),('Head',(72,-36,39),(73,144,54)),('South',(72,-36,28.3),(73,17,39)),('Turn',(72,142,28.3),(73,144,39))]:
        box(c,'Shell_'+n,a,b,skin)
    gasket=mat('Hull_Gasket','142129',.46,.43)
    glass=mat('Hull_Pane','121E29',.21,.21)
    g=Graph(glass)
    transparent=g.n('BsdfTransparent',col('DCECF9')).outputs[0]
    g.finish(g.mixs(.968,g.b.outputs[0],transparent))
    g.arrange()
    # 窗片压入实心边框，窗外星际体物理位于海体和外壁之外。
    for a,b in [(17,53),(53,91),(91,128),(128,142)]:
        box(c,'Hull_Seal',(70.26,a,28.28),(72.4,a+.54,39),gasket,.085)
        pane=box(c,'Hull_Glass',(71.68,a+.49,28.30),(71.81,b,39),glass,.04)
        pane.visible_shadow=False
    for z in [28.30,38.71]:
        box(c,'Hull_Retainer',(68.4,17,z),(72.24,142,z+.29),gasket,.035)
    for side in [16,53,91,128]:
        # 斜肋上对接窗框的承压封套。白模肋的位置、承台和锚点均不动。
        assign(O['Port_Rib'+(['','.001','.002','.003'][[16,53,91,128].index(side)])],M['SC_dark'])
    space()
def space():
    m=mat('Planet','19294C')
    g=Graph(m)
    nor=g.n('NewGeometry').outputs['Normal']
    x,y,z=g.axis(nor)
    lit=g.rng(g.add(g.add(g.mul(-.49,y),g.mul(.92,z)),g.mul(x,.16)),.12,1.03)
    view=g.n('LayerWeight',.5).outputs['Facing']
    # 与入射角有关的薄层散射。球面极暗侧也有可见的轮廓。
    cloud=g.noise(g.vec('MULTIPLY',nor,(1.7,.87,4.5)),3.62,6,.61,1.8)
    field=g.blend(g.rng(cloud,.365,.635),col('102039'),col('496E9E'))
    surface=g.blend(lit,col('061225'),field)
    band=g.rng(view,.61,.968,0,1)
    rim=g.blend(band,col('154E91'),col('A0DCFA',2.9))
    hue=g.blend(g.mul(g.rng(view,.39,.99),g.add(.08,lit)),surface,rim)
    g.finish(g.n('Emission',hue,1.34).outputs[0])
    g.arrange()
    me=bpy.data.meshes.new('SC_OuterOrb')
    bm=bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=6,radius=46.1)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:f.use_smooth=True
    me.materials.append(m)
    orb=obj('Beyond','OuterOrb',me)
    orb.location=(154,108,1.8)
    orb.visible_shadow=False
    orb['role']='ignore'
    # 星体在窗外不同深度，不用穹顶或全景贴图。
    # 透出真实开口的射线使用纯深空底色，照明沿用既定的环境色。
    prior=tuple(S.world.color)+(1,)
    S.world.use_nodes=True
    t=S.world.node_tree
    ambient=next(i for i in t.nodes if i.type=='BACKGROUND')
    output=next(i for i in t.nodes if i.type=='OUTPUT_WORLD')
    ambient.inputs[0].default_value=prior
    ambient.inputs[1].default_value=1
    sky=t.nodes.new('ShaderNodeBackground')
    sky.inputs[0].default_value=col('071225')
    ray=t.nodes.new('ShaderNodeLightPath')
    mix=t.nodes.new('ShaderNodeMixShader')
    t.links.new(ray.outputs['Is Camera Ray'],mix.inputs[0])
    t.links.new(ambient.outputs[0],mix.inputs[1])
    t.links.new(sky.outputs[0],mix.inputs[2])
    t.links.new(mix.outputs[0],output.inputs[0])
    for q,loc in [(ray,(-550,250)),(ambient,(-550,0)),(sky,(-550,-250)),(mix,(-195,0)),(output,(100,0))]:q.location=loc
    seed=random.Random(32)
    for rgb,size,qty,power in [('CDE5FE',.072,182,1.92),('BBD9FF',.131,24,2.34),('FFC98A',.09,13,2.0)]:
        v=[];f=[]
        for i in range(qty):
            pos=V((seed.uniform(122,270),seed.uniform(24,297),seed.uniform(23,85)))
            s=size*seed.uniform(.3,1.32)
            a=len(v)
            v.extend([pos+V(e)*s for e in [(1,0,0),(-1,0,0),(0,1,0),(0,0,1),(0,-1,0),(0,0,-1)]])
            for j in range(4):
                q=(j+1)%4
                f.append((a,a+2+j,a+2+q))
                f.append((a+1,a+2+q,a+2+j))
        points=mesh('Beyond','Star',v,f,mat('Star'+rgb,rgb,.54,0,col(rgb,power)))
        points.visible_shadow=False
        points['role']='ignore'
def train():
    c='Train'
    paint=mat('Metro','DBD8C5',.35,.34)
    bronze=mat('Metro_Bronze','B87245',.34,.49)
    chassis=mat('Bogie','13212B',.54,.63)
    edge=mat('MetroCab','18303B',.18,.57)
    light=mat('MetroInside','75442A',.27,.21,col('FFD191',1.65))
    head=mat('Headlamp','EFF9FF',.28,.22,col('FFEED2',5.7))
    tail=mat('Tail','BE3423',.31,.3,col('FF5423',2.96))
    assign(O['Rail_Spine'],M['SC_dark'])
    for n,(a,b) in enumerate(((67,77.98),(78.37,89.63),(90.02,101))):
        postfix=['','.001','.002'][n]
        for tag,m in [('Train_Body',paint),('Train_Belt',edge),('Train_Glow',light),('Train_Base',chassis)]:
            assign(O[tag+postfix],m)
        first=a+(1.48 if n==0 else .18)
        last=b-(1.39 if n==2 else .18)
        box(c,'Metro_Skirt',(55.197,a+.085,28.395),(55.33,b-.085,28.661),bronze,.052)
        for j in range(1,6):
            y=first+j*(last-first)/6
            box(c,'Metro_Mullion',(55.127,y-.061,29.177),(55.197,y+.061,29.761),edge,.018)
        for j in [a+1.91,b-1.91]:
            box(c,'Bogie_Bridge',(55.66,j-.787,28.167),(57.34,j+.787,28.269),chassis,.043)
            for x in [55.94,57.06]:
                box(c,'Bogie_Shoe',(x-.077,j-.69,28.121),(x+.077,j+.69,28.181),chassis,.021)
        if n:
            box(c,'Coupling',(55.515,a-.41,28.489),(57.435,a+.023,29.869),chassis,.064)
        else:
            for x in (55.52,57.48):box(c,'Marker',(x-.083,a-.014,28.71),(x+.083,a+.10,28.86),head,.03)
        if n==2:
            for x in (55.52,57.48):box(c,'Marker',(x-.083,b-.10,28.71),(x+.083,b+.014,28.86),tail,.03)
    # 无回卷，三节车在轨道实长内行进，首尾均留在本次播放范围。
    for o in C[c].objects:
        o['role']='train'
        o['direction']='-Y'
        anim(o,'location',[(1,6.12),(52,0),(288,-28.32)],1)
        linear(o)
    cam('Bogie',(48.98,68,25),(56,75,28.72),43)
    cam('RailWide',(41.18,73,24.84),(56.5,82,30.11),15)
    cam('SideLine',(50.55,85,29.57),(55.17,84.6,29),27)