"""斜边观景栏。所有轨槽以第一转角为局部原点，不借助隐藏防跌边界取得视野。"""
from atelier import *
A=V((-25.26,4.445,18))
F=V((-18,6.84,18))
L=(F-A).length
D=(F-A).normalized()
N=Z.cross(D)
def loc(s,u,h):
    return A+D*s+N*u+Z*h
def segment(name,s0,s1,profile,m,r=.002):
    return loft(name,[[loc(s,u,h)for u,h in profile]for s in [s0,s1]],m,r)
def rect(name,s0,s1,u,v,z,w,m,r=.002):
    return segment(name,s0,s1,[(u,z),(v,z),(v,w),(u,w)],m,r)
def pane_mat():
    p=material('laminate',(.401,.767,.716),.049)
    p.inputs['IOR'].default_value=1.50
    p.inputs['Transmission Weight'].default_value=1
    m=M['laminate']
    m.diffuse_color=(.44,.73,.74,.17)
    nt=m.node_tree
    o=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    # 保留轻微斜入射反光，直视方向优先读出街谷。
    clear=nt.nodes.new('ShaderNodeBsdfTransparent')
    clear.inputs[0].default_value=(.966,.991,.992,1)
    fres=nt.nodes.new('ShaderNodeFresnel')
    fres.inputs[0].default_value=1.44
    mix=nt.nodes.new('ShaderNodeMixShader')
    # 高斜角时限制二次折射，实体仍保留正反两面和边缘。
    value=nt.nodes.new('ShaderNodeMath')
    value.operation='MINIMUM'
    value.inputs[1].default_value=.105
    nt.links.new(fres.outputs[0],value.inputs[0])
    nt.links.new(value.outputs[0],mix.inputs[0])
    nt.links.new(clear.outputs[0],mix.inputs[1])
    nt.links.new(p.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],o.inputs[0])
def build(detail=True,stand=False):
    pane_mat()
    group('Guard_Foundation')
    segment('Guard_Base',0,L,[(-.148,-.38),(.053,-.38),(.084,-.27),(.084,-.04),(.067,-.016),(-.101,-.016),(-.105,-.254),(-.148,-.254)],'graphite',.007)
    rect('Guard_Bed',0,L,-.073,.073,-.017,.012,'steel',.002)
    for side in (-1,1):
        low,high=sorted([.017*side,.063*side])
        rect('Guard_Shoe',0,L,low,high,.011,.047,'graphite',.003)
        low,high=sorted([.011*side,.017*side])
        rect('Guard_Packing',.013,L-.013,low,high,.011,.052,'rubber',.001)
    group('Guard_Panels')
    count=6
    pitch=(L-.122)/count
    for i in range(count):
        a=.061+i*pitch+.004
        b=a+pitch-.008
        rect('Guard_Pane_%02d'%i,a,b,-.011,.011,.012,1.09,'laminate',.0015)
        if detail:
            # 不跨越玻璃接缝设置立柱。鞍座使扶手与栏板留出指腹空间。
            q=(a+b)*.5+(.185 if i==2 else 0)
            rect('Guard_Cap',a,b,-.016,.016,1.09,1.101,'graphite',.003)
            rect('Guard_Neck',q-.039,q+.039,-.012,.012,1.101,1.161,'steel',.004)
            rect('Guard_Saddle',q-.061,q+.061,-.021,.021,1.15,1.169,'brass',.005)
            for t in [a+.13,b-.13]:
                rect('Guard_Bite',t-.054,t+.054,-.039,.039,.041,.071,'steel',.004)
    group('Guard_Grip')
    rod('Guard_Hand',loc(0,0,1.18),loc(L,0,1.18),.026,'brass',40,.001)
    for i,t in enumerate([0,L]):
        d=1 if i==0 else -1
        rect('Guard_Return',t-.044,t+.044,-.044,.044,.042,1.149,'graphite',.009)
        rect('Guard_Heel',t-.071,t+.071,-.065,.065,.012,.161,'steel',.012)
        rod('Guard_Turn',loc(t,0,1.117),loc(t,0,1.206),.049,'brass',36,.006)
        if detail:
            lo,hi=sorted((t+.05*d,t+.108*d))
            rod('Guard_Ferrule',loc(lo,0,1.18),loc(hi,0,1.18),.0305,'steel',36,.0015)
            for h in [.181,1.059]:
                rod('Guard_Pin',loc(t,-.049,h),loc(t,.049,h),.014,'steel',20,.001)
    if detail:
        group('Guard_Bearers')
        for k in range(5):
            t=.29+(L-.58)*k/4
            segment('Guard_Lug',t-.067,t+.067,[(-.42,-.48),(.096,-.48),(.096,-.218),(.069,-.184),(-.049,-.208)],'graphite',.011)
            rod('Guard_Key',loc(t,-.067,-.317),loc(t,.118,-.317),.032,'steel',24,.004)
    if stand:
        group('Sample_Deck')
        rect('Guard_Slab',-.08,L+.08,-1.381,.0,-.48,0,'shell',.024)
        proxy=rect('Guard_Clear',0,L,-.013,.013,.02,1.18,'ink',0)
        proxy.hide_render=True
        proxy.display_type='WIRE'
        proxy['role']='solid'
def cameras():
    look('RailShop',loc(L*.1,-5.58,2.02),loc(.49*L,0,.532),21)
    look('RailFace',loc(L*.5,-7,.41),loc(L*.5,0,.41),ortho=8.35)
    look('RailCut',loc(-3,0,.43),loc(.11,0,.43),ortho=3.524)
    look('Heel',loc(.691,-.494,.195),loc(.309,.0,.064),42)
    look('Grip',loc(1.287,-.936,1.58),loc(.616,0,1.134),49)
    look('Socket',loc(L-.755,-.338,1.27),loc(L-.046,-.006,1.153),55)
    look('Fix',loc(1.03,1.007,-.792),loc(.347,.0,-.248),51)
    look('SplitRail',loc(L*.5,-6.424,3.55),loc(L*.5,0,1.04),ortho=9.6)
def studio_rail():
    for o in bpy.data.collections['01_Studio'].objects:o.hide_render=True
    group('Rail_Test')
    rect('Guard_Stage',-21,L+20,-9,21,-.81,-.80,'floor')
    light('Rail_Key',loc(-.1,-2.95,3.91),loc(3,0,.3),465,3,(1,.87,.65))
    light('Rail_Back',loc(6,3,4.11),loc(3,0,.85),896,4)
    light('Rail_Fill',loc(5,-6,2.35),loc(2,0,.69),364,5,(.73,.86,1))
