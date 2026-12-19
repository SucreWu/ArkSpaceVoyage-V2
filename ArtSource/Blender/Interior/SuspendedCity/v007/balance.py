"""调光试验按次序打开，各阶段均保留原参数和机位。"""
from loom import *
def reflection():
    # 仅限制海底补光的镜面贡献。保留阳光、玻璃和水面本身的反射。
    for n in ['Cool_Tide','Sea_below','Wave_Fill','Ocean_Key','Track_Rim']:
        O[n].visible_glossy=False
def case():
    # 每层有自身的前内照明，光源置于弧面内侧，不增加可见零件。
    top=O['Bread']
    for i,z in enumerate([1.624,1.443,1.231]):
        if i:
            o=obj('Glow','Case_Lamp_'+str(i),top.data.copy())
        else:o=top
        o.location=(-14.222 if i==0 else -14.164,14.683,z)
        o.rotation_euler=V((-.127,0,-.128)).to_track_quat('-Z','Y').to_euler()
        o.data.size=1.431
        o.data.size_y=.023
        o.data.energy=[5.65,3.889,3.71][i]
        o.visible_glossy=False
    O['Shop_Fill'].data.energy=73
    O['Shop_Fill'].data.color=col('FCDAB6')[:3]
    O['Shop_Cook'].data.energy=117
    O['Slot_Kraft'].data.energy=81
    O['Shop_Till'].data.energy=112
def aerial():
    # 把气氛限制在可见纵深上，避免出口泛出一整片平光。
    for m in M:
        if not m.use_nodes:continue
        g=Graph(m)
        if 'Air' in g.ns:
            for node in g.ns:
                if node.type=='EMISSION':
                    node.inputs['Color'].default_value=col('577783')
                    node.inputs['Strength'].default_value=.76
    toggle('Caustic',.63)
    O['Main'].data.angle=radians(.129)
    O['Main'].data.energy=16.6
    for n in ['Way_High','Hall_Light']:O[n].data.energy*=.56
    O['Tree_Fill'].data.energy=6350
    O['Street_Fill'].data.energy=6260
    O['Rail_Fill'].data.energy=2800
    O['Track_Rim'].data.energy=2310
    O['Window_East'].data.energy=1770
    O['Cool_Tide'].data.energy=3270
def glass():
    m=M['SC_laminate']
    g=Graph(m)
    g.b.inputs['Roughness'].default_value=.012
    g.b.inputs['IOR'].default_value=1.48
    clear=g.n('BsdfTransparent',col('E9F7FA')).outputs[0]
    g.finish(g.mixs(.56,g.b.outputs[0],clear))
    g.arrange()
