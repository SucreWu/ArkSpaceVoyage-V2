"""悬海使用一张连续母面。波动系数、光学遮罩与切块寻址均以同一组参数计算。"""
from loom import *
import sea
ROWS=list(range(-117,-100))+[i/2 for i in range(-200,53)]+list(range(27,66))
COLS=[*range(-97,-15)]+[q[0] for q in sea._profile(sea.W2)]+list(range(16,50))
WIDTH=len(COLS)
TIMES=[*range(1,289,3),52,288]
def weights(s,u):
    rim=smooth(min(s+117,65-s,u+97,49-u)/5.5)
    a=1-smooth((abs(s)/26-.13)/.87)
    b=1-smooth(abs(s+69)/31)
    k=(a+b)
    lip=k*exp(-((u-3.11)/1.46)**2)
    band=k*exp(-((u-4.05)/1.95)**2)
    return rim*(.62+.38*k),lip,band,1
def phase(frame,i):
    # 同一方向的长涌浪和逆向短涌浪分开。以第 52 帧的几何为零位。
    angle=(frame-52)*tau/24/(9.7 if i<2 else 5.1)
    return sin(angle) if i%2==0 else cos(angle)-1
def basis(x,y,z,w):
    a=.157*x+.214*y+.049*z+.71*sin(y*.107)
    b=.482*x-.29*y+.25*sin(.29*y-.07*x)
    return ((.115*w*cos(a),.037*w*cos(a),.174*w*sin(a)),
            (.115*w*sin(a),.037*w*sin(a),-.174*w*cos(a)),
            (-.031*w*sin(b),.029*w*sin(b),.059*w*cos(b)),
            (.031*w*cos(b),-.029*w*cos(b),.059*w*sin(b)))
def surface():
    ob=O['Ocean_W2']
    me=ob.data
    assert not me.shape_keys and len(me.vertices)==len(ROWS)*WIDTH+2*(len(ROWS)+WIDTH-2)+1
    count=len(ROWS)*WIDTH
    points=[v.co.copy() for v in me.vertices]
    mask=[weights(s,u) for s in ROWS for u in COLS]
    for k,n in enumerate(('Drift','Edge','Foam','Preserve')):
        a=me.attributes.new(n,'FLOAT','POINT')
        a.data.foreach_set('value',[x[k] for x in mask]+[0.0]*(len(points)-count))
    T=[basis(*p,m[0]) for p,m in zip(points,mask)]
    ob.shape_key_add(name='Base')
    for j,n in enumerate(['LongA','LongB','ShortA','ShortB']):
        key=ob.shape_key_add(name=n,from_mix=False)
        key.slider_min=-2
        key.slider_max=2
        for i,v in enumerate(T):key.data[i].co=points[i]+V(v[j])
        anim(key,'value',[(f,phase(f,j)) for f in sorted(set(TIMES))])
    linear(me.shape_keys)
    ob['motion']='两对行波形态键。基准第 52 帧，封边无位移。'
    ob['profile']='W2 连续主脊，近端同面 W1，四周封口。'
    ob.visible_shadow=False
def shader():
    m=mat('Tide','07364F',.19)
    assign(O['Ocean_W2'],m)
    g=Graph(m)
    b=g.b.inputs
    b['IOR'].default_value=1.333
    b['Specular IOR Level'].default_value=.38
    b['Coat Weight'].default_value=.11
    base=g.position()
    edge=g.attr('Edge')
    ridge=g.attr('Foam')
    x,y,z=g.axis(base)
    # 大波推开水腹，细波沿岸斜走。纹理使用世界坐标，形态键仍决定真实遮挡。
    flow=g.n('CombineXYZ',label='斜向水纹平移')
    for i,sl in enumerate([.128,-.195,.035]):
        anim(flow.inputs[i],'default_value',[(1,-51*sl/24),(288,236*sl/24),(52,0)])
    linear(g.tree)
    p=g.vec('ADD',base,flow.outputs[0])
    long=g.vec('MULTIPLY',p,(1.04,.51,1.62))
    broad=g.noise(long,.128,5,.55,.53)
    swell=g.vec('ADD',long,g.vec('MULTIPLY',broad,(6.3,3.2,2.1)))
    small=g.noise(swell,.66,4,.58,.26)
    gliss=g.noise(swell,2.6,2,.55,.16)
    h=g.add(g.mul(broad,.53),g.add(g.mul(small,.35),g.mul(gliss,.12)))
    normal=g.bump(h,.68,.54)
    nx,ny,nz=g.axis(normal)
    # 朝向和厚度共同影响亮度，防止小纹波盖住内卷。
    r=g.add(g.mul(h,.73),g.mul(g.rng(nx,-.85,.9),.27))
    q=g.add(g.rng(r,.25,.8),g.mul(edge,.38))
    pal=g.ramp(q,[(0,'031525'),(.24,'03233B'),(.45,'05415A'),(.61,'096071'),(.762,'138E92'),(.91,'52C7B5'),(1,'B3EDCF')],label='深腹到透光沿')
    c=g.factor('SeaContrast',1,'水腹深浅')
    water=g.blend(c,col('12445B'),pal)
    ribbon=g.rng(g.mth('ABSOLUTE',g.add(g.add(broad,-.476),g.mul(g.add(small,-.5),.42))),.031,.002)
    crest=g.mul(ribbon,g.mul(g.rng(gliss,.36,.64,.06,.92),g.rng(q,.36,.8,.04,.68)))
    lace=g.mul(g.add(crest,g.mul(ridge,g.rng(small,.54,.75,0,.76))),c)
    water=g.blend(lace,water,col('93DCE0'))
    g.link(water,b['Base Color'])
    g.link(g.rng(gliss,.35,.66,.092,.28),b['Roughness'])
    # 与光缝相邻的琥珀色透光带，不把大面积海腹做成灯板。
    light=g.factor('Through',.94,'薄沿透光')
    bridge=g.mul(light,g.mul(g.mul(edge,edge),g.rng(h,.36,.66,.06,.81)))
    temp=g.rng(x,-23.8,-29,.04,.82)
    glow=g.blend(temp,col('6FEBD6',1.4),col('FFD38A',3.15))
    glow=g.blend(bridge,water,glow)
    g.link(glow,b['Emission Color'])
    g.link(g.add(.50,g.add(g.mul(bridge,1.42),g.mul(lace,1.28))),b['Emission Strength'])
    # 对薄沿做一次局部透明混合，实心体内侧另可见。透明度不影响主体和接缝。
    tr=g.n('BsdfTransparent',col('B2F5E7')).outputs[0]
    g.finish(g.mixs(g.mul(bridge,.24),g.b.outputs[0],tr))
    g.arrange()
    return m
def study():
    cam('W2',(-13.2,64,33),(-24,80,40.2),36)
    cam('Lip',(-17,77.2,36),(-24,80,39.18),24)
    cam('W1',(-14.1,18.32,32),(-24,11,43),28)