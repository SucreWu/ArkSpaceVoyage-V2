"""只调整已存在的设备表面与灯组。对照图保留上一版。"""
from loom import *
def soft():
    toggle('Shaft',.49)
    n=O['North_Rim']
    n.data.energy=1510
    n.location=(2.3,122,34)
    n.rotation_euler=V((-2.1,22,5)).to_track_quat('-Z','Y').to_euler()
    n.data.size=50
    n.data.size_y=21
    n=O['Near_Amber']
    n.data.energy=2520
    O['Reveal'].data.energy=346
    O['Kiosk_Rim'].data.energy=123
    # 改善透明栏板在低采样下的噪声。实际玻璃仍保留边缘、反射和背板层。
    g=Graph(M['SC_laminate'])
    top=g.out.inputs[0].links[0].from_node
    top.inputs[0].default_value=.855
    g=Graph(M['SC_Pressure'])
    g.ns['Air'].outputs[0].default_value=.53
def clarity():
    # 把侧窗上方横梁的高光限制在结构折边，避免在海体中出现第二条假浪脊。
    assign(O['Frame'],M['SC_graphite'])
    m=M['SC_Tide']
    g=Graph(m)
    bright=g.ns['Through'].outputs[0]
    bright.default_value=.79
    # 近景体量沿原有外侧照明与开口受光。无新增门窗。
    for o in [O['Ocean_Key'],O['Sea_below']]:
        o.data.shape='DISK';o.data.size=6.87
    O['Sea_below'].data.energy=1310
    O['Window_East'].data.color=col('FFBE73')[:3]
    O['Window_East'].data.energy=2920
    O['Cool_Tide'].data.color=col('66D5F8')[:3]
