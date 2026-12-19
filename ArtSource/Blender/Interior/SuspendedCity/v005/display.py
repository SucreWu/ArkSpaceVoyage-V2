"""弧顶陈列柜。台面为标高一米，取盘方向沿负 X。"""

from math import cos, sin, pi, tau, exp, sqrt
from form import *


def _block(name, a, b, mat, r=.001):
    return box('Case_' + name, a, b, mat, b=r)


def _linked(child, base):
    """把拉手、盘边及食物随各自的活动件一起移动。"""
    child.parent = base
    child.matrix_parent_inverse = base.matrix_basis.inverted_safe()
    return child


def _profile(r, rear=-14.482):
    """竖面与顶面用相切圆弧衔接。"""
    pts = [(-14.302+r, 1.052)]
    for i in range(25):
        a = pi*i/48
        pts.append((-14.302+r*cos(a), 1.558+r*sin(a)))
    return pts + [(rear, 1.558+r)]


def _shell(name, levels, mat, bevel=0, smooth=False, end=True):
    """相邻剖环逐片连接，保留物件自身的闭合边界。"""
    n = len(levels[0])
    vs = [p for row in levels for p in row]
    fs = []
    for k in range(len(levels)-int(end)):
        a = k*n
        b = ((k+1)*n) % len(vs)
        fs.extend((a+i, a+(i+1)%n, b+(i+1)%n, b+i) for i in range(n))
    if end:
        fs.extend([tuple(range(n-1,-1,-1)), tuple(range(len(vs)-n,len(vs)))])
    ob = mesh('Case_'+name, vs, fs, mat, b=bevel, smooth=smooth)
    return ob


def _panel(name, poly, y0, y1, mat, bevel=.0006):
    return _shell(name, [[(x,y,z) for x,z in poly] for y in (y0,y1)], mat, bevel)


def _bent(name, y0, y1, r0, r1, mat):
    """按四边截面扫出实厚弧玻璃和折边，弧段光滑、端面保留棱线。"""
    levels = []
    for a,b in zip(_profile(r0),_profile(r1)):
        levels.append([(p[0],y,p[1]) for p,y in ((a,y0),(a,y1),(b,y1),(b,y0))])
    obj = _shell(name,levels,mat)
    for edge in obj.data.edges:
        i,j = edge.vertices
        if i//4 != j//4 or i//4 in (0,len(levels)-1):
            edge.use_edge_sharp = True
    for face in obj.data.polygons:
        if len(face.vertices)==4:
            face.use_smooth=True
    return obj


def _cabinet():
    _block('Foot',(-14.533,13.884,1),(-14.133,15.486,1.012),'rubber',.004)
    _block('Pan',(-14.54,13.87,1.012),(-14.12,15.50,1.042),'graphite',.007)
    _block('Liner',(-14.483,13.888,1.042),(-14.141,15.482,1.046),'steel')
    # 底槽夹持玻璃下缘。前唇与玻璃前表面齐平，玻璃呈八毫米的实体截面。
    _block('ChannelBed',(-14.146,13.874,1.042),(-14.12,15.496,1.050),'brass')
    _block('Gasket',(-14.135,13.886,1.050),(-14.12,15.484,1.052),'rubber',.0005)
    _block('ChannelBack',(-14.146,13.886,1.050),(-14.130,15.484,1.077),'steel')
    _block('Seal',(-14.130,13.886,1.052),(-14.128,15.484,1.073),'rubber',.0005)
    _bent('Glass_Curve',13.888,15.482,.174,.182,'glass')
    for tag,lo,hi in [('L',13.870,13.888),('R',15.482,15.500)]:
        y = .5*(lo+hi)
        _bent('Bead_'+tag,lo,hi,.163,.182,'brass')
        _panel('Glass_'+tag,_profile(.163)+[(-14.482,1.052)],y-.003,y+.003,'glass')
        _block('Socket_'+tag,(-14.492,lo,1.042),(-14.136,hi,1.052),'brass')
        _block('EndPost_'+tag,(-14.533,lo,1.042),(-14.482,hi,1.74),'steel',.003)
    _block('UpperGuide',(-14.54,13.888,1.696),(-14.482,15.482,1.74),'graphite',.004)
    _block('LowerGuide',(-14.54,13.888,1.042),(-14.482,15.482,1.064),'graphite',.002)


def _hatches():
    """两扇后门反向错轨，移动任意一扇可让出同侧托盘。"""
    for tag,x,y,direction in [('L',-14.526,13.905,1),('R',-14.501,14.665,-1)]:
        rear = _block('Hatch_'+tag,(x,y,1.064),(x+.006,y+.8,1.696),'glass',.0006)
        rear['open_y'] = direction*.76
        for i,q in enumerate((y,y+.784)):
            _linked(_block('Stile_'+tag+str(i),(x-.003,q,1.064),
                           (x+.009,q+.016,1.696),'steel',.0018),rear)
        for i,h in enumerate((1.064,1.683)):
            _linked(_block('Shoe_'+tag+str(i),(x-.002,y+.016,h),
                           (x+.008,y+.784,h+.013),'steel'),rear)
        q = y+(.008 if direction==1 else .792)
        _linked(_block('Pull_'+tag,(x-.013,q-.008,1.266),
                       (x-.003,q+.008,1.398),'brass',.003),rear)
    for i,x in enumerate((-14.539,-14.515,-14.49)):
        for j,h in enumerate((1.064,1.688)):
            _block('Rail_%d%d'%(i,j),(x,13.899,h),(x+.004,15.471,h+.008),'steel',.0005)


def _shelves():
    """后立柱直接坐在底盘上，托臂和斜肋受力，玻璃不承托食物。"""
    for j,y in enumerate((13.912,14.685,15.458)):
        _block('Spine_%d'%j,(-14.479,y-.013,1.046),(-14.451,y+.013,1.693),'graphite',.003)
        for k,z in enumerate((1.245,1.457)):
            key='%d%d'%(j,k)
            _block('Arm_'+key,(-14.454,y-.012,z-.019),(-14.169,y+.012,z),'steel',.002)
            _panel('Rib_'+key,[(-14.451,z-.112),(-14.287,z-.019),
                                (-14.343,z-.019),(-14.451,z-.083)],
                   y-.006,y+.006,'brass',.0015)
            rod('Case_Pin_'+key,(-14.464,y-.015,z-.033),(-14.464,y+.015,z-.033),.006,'brass',n=16,b=.0008)
    for k,z in enumerate((1.245,1.457)):
        _block('Deck_'+str(k),(-14.449,13.899,z),(-14.17,15.471,z+.009),'glass')
        _block('Nose_'+str(k),(-14.170,13.899,z-.003),(-14.158,15.471,z+.011),'brass',.002)


def _tray(key, y, floor):
    """由底板过渡到外翻盘边，保留中间开口与后部抽拉唇。"""
    x=-14.31
    def rim(w,l,z,r):
        pts=[]
        for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for j in range(6):
                angle=(i+j/5)*pi/2
                pts.append((x+a*(w-r)+r*cos(angle),y+b*(l-r)+r*sin(angle),floor+z))
        return pts
    levels = [rim(.123,.33,0,.017),rim(.128,.335,.002,.019),
              rim(.135,.341,.015,.022),rim(.135,.341,.019,.022),
              rim(.131,.337,.019,.020),rim(.124,.33,.006,.017)]
    tray = _shell('Tray_'+key,levels,'steel',.0008)
    tray['withdraw_x'] = -.405
    _linked(_block('Grip_'+key,(x-.146,y-.085,floor+.008),
                   (x-.133,y+.085,floor+.021),'graphite',.003),tray)
    return tray


def _crescent(tag,x,y,z,scale,tilt):
    """弯月卷沿弯曲中轴逐层收尖，每圈开口错开，压出真实的卷层。"""
    rings=[]
    for i in range(69):
        t=2*i/68-1
        w=max(0,1-t*t)
        envelope=.008+.039*w**1.2
        row=[]
        for j in range(20):
            a=tau*j/20
            fold=cos(t*pi*8+.58*sin(a)-.25*t*cos(a))
            r=envelope*(1-.17*((fold+1)*.5)**3)
            dx=scale*(.079*t*t-.036 + r*cos(a))
            dy=scale*(.096*t)
            h=scale*max(0,envelope*.89+r*sin(a))
            row.append((x+dx*cos(tilt)-dy*sin(tilt),y+dy*cos(tilt)+dx*sin(tilt),z+h))
        rings.append(row)
    pastry=_shell(tag,rings,'toast',smooth=True)
    pastry.data.materials.append(M['crust'])
    for f in pastry.data.polygons:
        i=f.index//20
        if cos((2*(i+.5)/68-1)*pi*8)>.94:
            f.material_index=1
    return pastry


def _bun(tag,x,y,z,s,angle,dark):
    """先定烤盘接触圆，再将起酥裂口压入圆顶。"""
    rings=[]
    cuts=[(.56,0),(.82,.06),(.98,.29),(1,.49),(.96,.63),(.88,.72),(.78,.80),
          (.67,.865),(.59,.903),(.47,.942),(.35,.972),(.22,.99),(.09,1)]
    for radius,t in cuts:
        row=[]
        for j in range(44):
            a=tau*j/44
            u,v=radius*cos(a),radius*sin(a)
            notch=min(abs(u),abs(v))
            depth=.011*exp(-notch*notch/.006)*(t**2.6)
            w=.074*s*(1+.013*cos(5*a+angle))
            row.append((x+w*u*cos(angle)-w*v*sin(angle),
                        y+1.15*w*u*sin(angle)+1.15*w*v*cos(angle),z+.106*s*t-depth))
        rings.append(row)
    ob=_shell(tag,rings,'crust' if dark else 'toast',smooth=True)
    ob.data.materials.append(M['toast' if dark else 'cream'])
    for f in ob.data.polygons:
        if f.index>=5*44 and f.index%11 in (0,10):
            f.material_index=1
    return ob


def _roll(tag,x,y,z,scale,phase):
    """螺旋面团的底部压平，深色夹层顺着卷曲方向逐圈收拢。"""
    rings=[]
    for i in range(84):
        t=i/83
        a=tau*2.65*t+phase
        r=scale*(.004+.065*t)
        thick=scale*(.008+.008*min(1,8*t))*(1-.32*max(0,(t-.91)/.09))
        h=scale*(.073+.029*(1-t)+.004*cos(2*a))
        rings.append([(x+(r+thick*u)*cos(a),y+(r+thick*u)*sin(a),z+h*v)
                      for u,v in ((-1,0),(-1,.68),(-.82,.89),(-.5,.98),(0,1),
                                  (.56,.978),(.88,.86),(1,.62),(1,0))])
    ob=_shell(tag,rings,'toast',smooth=True)
    ob.data.materials.append(M['crust'])
    for p in ob.data.polygons:
        if p.index%9 in (0,1,6,7):
            p.material_index=1
    return ob


def build():
    """安装柜体、两块悬托层板与六盘随盘抽出的早餐。"""
    group('Display')
    _cabinet()
    _hatches()
    _shelves()
    for j,x in enumerate((-14.41,-14.230)):
        _block('Rest_'+str(j),(x,13.894,1.046),(x+.022,15.476,1.078),'steel',.002)
    for level,base in enumerate((1.078,1.254,1.466)):
        for side,centre in enumerate((14.28,15.09)):
            key=('L','R')[side]+str(level+1)
            tray=_tray(key,centre,base)
            for j,dy in enumerate((-.208,0,.208)):
                x=-14.301+(.007,-.012,.016)[(level+j+side)%3]
                y=centre+dy
                z=base+.006
                label=key+'_'+str(j)
                angle=(-.14,.09,-.04)[j] + .18*side
                s=(.97,1.0,.91)[(j+level+side)%3]
                if level==0:
                    bread=_crescent('Crescent_'+label,x,y,z,s,angle)
                elif level==1 and side:
                    bread=_roll('Roll_'+label,x,y,z,s,angle+j)
                else:
                    bread=_bun('Bun_'+label,x,y,z,s,angle+.74,level==1)
                _linked(bread,tray)