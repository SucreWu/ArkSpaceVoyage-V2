"""近街住户构件。门框、挂梁与窗座沿局部 X 向外，米制。"""
from terrace_kit import *
def shoot(c,x,y,z,height,turn,lean,style=0):
    p=Vector((x,y,z))
    axis=Vector((cos(turn),sin(turn),0))
    top=p+(Vector((0,0,1))+axis*lean)*height
    c.rod('Laurel',p,top,height*.019,4,height*.008,False)
    for i in range(6):
        a=turn+i*2.39996
        along=Vector((cos(a),sin(a),0))
        side=Vector((-sin(a),cos(a),0))
        scale=height*(.59-.035*i)
        base=p.lerp(top,.2+.146*i)
        length=along*scale
        shoulder=base+length*.46+Vector((0.,0.,scale*(.25+.052*i)))
        tip=base+length+Vector((0.,0.,scale*(.022+i*.108)))
        width=scale*(.20 if style==0 else .30)
        middle=shoulder+Vector((0,0,width*.29))
        pts=[base,shoulder-side*width,middle,shoulder+side*width,tip]
        faces=[(0,1,2),(2,1,4),(0,2,3),(3,2,4)]
        color=(('Laurel','Fern','Leaf','Laurel','Leaf','Tender'),('Laurel','Leaf','Leaf','Moss','Tender','Tender'))[style][i]
        pts.append(shoulder-Vector((0,0,width*.08)))
        c.mesh(pts,faces+[tuple(5 if j==2 else j for j in reversed(f)) for f in faces],color)

def planter(c,x,y,z,w,d=.39,h=.4,style=0,col='Petrol',scale=1.):
    # 双层金属壳，排水边收进承台，枝叶围绕株心展开。两类叶簇的节距不同。
    b=c.box
    b('Graphite',x-d*.43,x+d*.43,y-w*.5+.045,y+w*.5-.045,z,z+h*.18,.027,2)
    b(col,x-d*.5,x+d*.5,y-w*.5,y+w*.5,z+h*.16,z+h-.025,.041,2)
    b('Copper' if style==0 else 'Bone',x-d*.5-.015,x+d*.5+.015,y-w*.5-.018,y+w*.5+.018,z+h-.05,z+h,.046,2)
    b('Soil',x-d*.5+.028,x+d*.5-.028,y-w*.5+.033,y+w*.5-.033,z+h-.012,z+h+.009,.032,2)
    count=max(2,round(w/(.255*scale)))
    for k in range(count):
        f=(k+.5)/count
        shoot(c,x+d*.19*sin(k*2.4),y+(f-.5)*w*.96,z+h,scale*(.27+.178*(.5+.5*sin(k*1.82+.1+style))),k*2.36-.75*style,.32+(k%2)*.155,style)

def drape(c,x,y1,y2,z1,z2,night=False):
    n=max(3,round((y2-y1)/.113))
    for i in range(n):
        y=y1+(y2-y1)*(i+.5)/n
        h=(y2-y1)/n*.5
        a=y+h*.07*sin(i*1.7)
        low=z1+.019*sin(i*2.1)
        # 纵褶的顶边从轨道落下。折峰靠外，底部略散开。
        pts=[(x,y-h,low),(x+.047,a,low-.016),(x,y+h,low),
            (x,y-h,z2),(x+.03,y,z2),(x,y+h,z2)]
        c.mesh(pts,[(0,1,4,3),(1,2,5,4)],('Dusk','Basalt') if night else ('Sheer','Shade'))

def table_lamp(c,x,y,z,scale=1.):
    def center(q):return (x,y,z+scale*q)
    c.rod('Bronze',center(0.),center(.045),.166*scale,10)
    c.rod('Graphite',center(.03),center(.565),.022*scale,6)
    c.rod('Milk',center(.371),center(.61),.231*scale,12,.15*scale)
    c.rod('Light',center(.359),center(.378),.214*scale,12)
    c.rod('Copper',center(.607),center(.631),.126*scale,10)

def library(c,x,y,z,w,h,lit=True):
    b=c.box
    b('Wood' if lit else 'Basalt',x-.09,x,y,y+w,z,z+h,.035)
    for i in (0,w-.047):b('Oak',x-.018,x+.225,y+i,y+i+.047,z,z+h)
    for i in range(4):
        k=z+i*h/3.
        b('Oak' if lit else 'Graphite',x,x+.247,y+.017,y+w-.017,k,k+.039)
        if i==3:continue
        if i==2:
            c.rod('Clay',(x+.132,y+w*.38,k+.042),(x+.132,y+w*.38,k+.268),.082,9,.126)
            continue
        for j,r in enumerate((.29,.245,.32,.26,.31)):
            t=y+.091+.067*j+(w-.496)*i
            b(['Pages','Sage','Clay','Pages','Moss'][j] if lit else 'Basalt',x+.024,x+.191,t,t+.059,k+.04,k+.04+r*h/1.63)
    if lit:b('Wick',x+.205,x+.229,y+.08,y+w-.12,z+h-.011,z+h+.002)

def clamp(c,x,y,z,depth=.38,high=.36,style=0):
    # 连接节点用水平短梁、斜撑和可见压板闭合。
    c.box('Graphite',x-.035,x+.064,y-.065,y+.065,z-high,z,.018)
    c.box('Titanium' if style else 'Graphite',x,x+depth,y-.058,y+.058,z-.07,z,.019,1)
    c.strut('Bronze' if style else 'Titanium',(x+.028,y,z-high+.055),(x+depth*.89,y,z-.045),.073,.08)
    c.rod('Bronze',(x+.066,y-.088,z-high+.087),(x+.066,y+.088,z-high+.087),.051,8)

def lights(c,x,y1,y2,z):
    # 灯板只朝下安装，外侧有遮光沿。
    c.box('Graphite',x-.112,x+.115,y1,y2,z-.077,z,.036,2)
    c.box('Light',x-.073,x+.069,y1+.055,y2-.055,z-.091,z-.067,.019,2)

def suite(c,name,width=5.34,kind=0):
    b=c.box
    # 小进深窗座与一扇闭合的分户门。1.48 米门套与窗在同一支承梁下。
    w=width;win=w-1.58;top=2.87
    c.part(name+'_Sill',(w-.78,2.6),1.38)
    b('Basalt',-.38,.033,.005,w-.004,.006,.601,.06)
    b('Petrol',-.06,.158,.066,win-.014,.03,.51,.04)
    b('Chalk',-.159,.215,.047,win+.018,.506,.64,.041,2)
    for y in (.133,win*.5,win-.133):
        b('Graphite',.156,.172,y-.018,y+.018,.086,.46)
    b('Ceramic',-.562,.071,.012,w-.012,2.75,3.31,.057)
    b('Graphite',-.125,.39,.032,w-.032,2.715,2.803,.076,2)
    b('Bronze',.36,.406,.12,w-.12,2.776,2.833,.03)
    b('Bone',-.36,.075,.013,.191,.0,2.785,.035)
    b('Bone',-.298,.091,win-.045,win+.161,.0,2.783,.033)
    b('Chalk',-.396,.083,w-.179,w-.012,.0,2.783,.037)
    for y in (.125,win+.031,w-.115):
        clamp(c,.083,y,2.719,.304,.288,1)
    lights(c,.216,win+.24,w-.24,2.722)
    c.part(name+'_Window',(1.364,1.435),.966,True)
    a=.203;end=win-.054
    for z in (.622,2.626):b('Graphite',-.24,.121,a,end,z,z+.096,.018)
    b('Copper',.121,.162,a,end,.676,.709,.009)
    for y in (a,a+(end-a)*.336,a+(end-a)*.716,end-.05):
        b('Graphite',-.217,.126,y,y+.052,.641,2.663,.009)
    b('Ink',-.568,-.514,a-.04,end+.02,.36,2.751)
    b('Wood' if kind==0 else 'Fabric',-.49,-.447,a,end,.528,2.708)
    b('Warm' if kind==0 else 'Dusk',-.44,-.428,a+.055,end-.055,1.15,2.511)
    # 从侧边可见的真实浅层，留出书架、灯和窗帘的分层距离。
    b('Wood',-.493,-.036,a,end,.63,.806,.029)
    b('Oak',-.456,-.022,a,end,.801,.857,.02)
    b('Fabric',-.414,-.114,1.193,end-.53,.86,1.031,.046)
    b('Clay',-.323,-.137,1.312,1.683,1.03,1.349,.053)
    b('Moss',-.334,-.159,1.703,2.11,1.03,1.403,.07)
    table_lamp(c,-.221,1.024,.862,1.17)
    library(c,-.413,end-.997,.861,.85,1.553,kind==0)
    drape(c,-.088,a+.03,.728 if not kind else 1.012,.76,2.642,bool(kind))
    drape(c,-.068,end-(.298 if not kind else 1.15),end-.004,.765,2.64,bool(kind))
    c.rod('Bronze',(-.051,1.962,1.521),(-.051,1.962,2.64),.008,5)
    c.rod('Wick' if not kind else 'Ink',(-.051,1.962,1.524),(-.051,1.962,1.648),.153,10,.059)
    c.part(name+'_Lobby',(w-.76,2.579),1.55)
    h=win+.135;t=w-.163
    b('Graphite',-.42,.025,h,t,.03,2.681,.046)
    b('Ink',.017,.056,h+.041,t-.041,.065,2.545,.041)
    b('Wood' if kind==0 else 'Petrol',.049,.068,h+.078,t-.078,.072,2.488,.044)
    b('Bronze',.07,.097,h+.152,h+.178,.12,2.388)
    b('Titanium',.077,.125,h+.228,h+.271,.853,1.458,.018)
    b('Ink',.064,.104,t-.252,t-.125,1.138,1.424,.025)
    b('Teal',.104,.109,t-.225,t-.154,1.328,1.371)
    b('Titanium',-.12,.217,h,t,.0,.066,.022,2)
    b('Warm',.021,.071,h+.132,t-.131,2.556,2.665,.021)

def blind(c,x,y1,y2,z1,z2,n=6):
    b=c.box
    b('Titanium',x-.082,x+.024,y1-.031,y2+.031,z1-.026,z2+.026,.045)
    b('Ink',x+.02,x+.04,y1,y2,z1,z2,.017)
    gap=(z2-z1)/n
    for i in range(n):
        h=z1+(i+.5)*gap
        c.strut('Basalt',(x+.033,(y1+y2)*.5,h+.33*gap),(x+.109,(y1+y2)*.5,h-.26*gap),y2-y1-.035,.018)

def aperture(c,key,w,h=2.14,seed=.78,shade=.0):
    # 窗套分层留缝，原来的分户材质只用于有景深的窗芯。
    b=c.box
    c.part(key+'_Shell',(w*.61,h*.67),1.61)
    b('Graphite',-.12,.103,0,w,0,h,.052)
    b('Sage' if shade else 'Bronze',.102,.137,.063,w-.063,.06,h-.061,.038)
    c.part(key+'_Pane')
    c.panel('Apt',[(.144,.093,.098),(.144,w-.093,.098),(.144,w-.093,h-.096),(.144,.093,h-.096)])
    if not hasattr(c,'seeds'):c.seeds={}
    c.seeds[key+'_Pane']=seed
    c.part(key+'_Joinery',(w*.68,h),1.28)
    b('Graphite',.138,.246,.076,w-.076,.0,.111,.021,1)
    b('Graphite',.105,.238,.056,w-.056,h-.104,h,.022,1)
    for y in (.089,w-.089):
        b('Titanium',.089,.205,y-.032,y+.032,.09,h-.09)
    if shade>0.:
        drape(c,.148,.126,.126+shade,.115,h-.094,seed<.29)
    b('Bone',-.167,.404,-.088,w+.088,-.133,.017,.032,2)
    b('Copper' if seed>.6 else 'Titanium',.381,.415,-.052,w+.052,-.108,-.034,.015)
    b('Bone',-.177,.553,-.085,w+.085,h,h+.107,.056,2)
    for y in (.108,w-.108):clamp(c,.163,y,h,.286,.273)

def guard(c,x,y1,y2,z,depth=.65,height=1.052,count=4,cap='Handrail',close=(True,True)):
    b=c.box
    b('Graphite',x-.067,x+.045,y1-.088,y2+.088,z,z+.109,.026,1)
    for i in range(count+1):
        y=y1+(y2-y1)*i/count
        b('Titanium',x-.048,x+.036,y-.035,y+.035,z+.07,z+height,.012)
        b('Basalt',x-.093,x+.076,y-.074,y+.074,z+.051,z+.213,.022)
        if i in (0,count):
            if close[int(i>0)]:
                b('Graphite',x-depth,x,y-.035,y+.035,z+.19,z+.261)
                b('Graphite',x-depth,x,y-.024,y+.024,z+.593,z+.631)
                b(cap,x-depth,x,y-.058,y+.058,z+height-.059,z+height+.034,.019,1)
                b('Graphite',x-depth,x-depth+.063,y-.036,y+.036,z,z+height)
    for h in (.296,.52,.742):
        b('Titanium',x-.049,x+.001,y1,y2,z+h,z+h+.035)
    b('Graphite',x-.051,x+.051,y1-.06,y2+.06,z+height-.13,z+height)
    b(cap,x-.075,x+.073,y1-.087,y2+.087,z+height-.04,z+height+.047,.021,1)

def pot(c,x,y,z,height=.51,spread=.26):
    def at(d):return (x,y,z+height*d)
    c.rod('Graphite',at(.0),at(.13),spread*.71,10)
    c.rod('Clay',at(.1),at(1.),spread*.72,10,spread)
    c.rod('Copper',at(.864),at(1.),spread*1.02,10)
    c.rod('Soil',at(.96),at(1.01),spread*.91,10)
    for i in range(5):
        a=2*pi*i/5
        shoot(c,x+.3*spread*cos(a),y+.3*spread*sin(a),z+height,height*(1.28+.45*cos(2.*a)),a,.57,1)

def porch_plate(c,x,y,z,scale=.45):
    # 挂架的小圆盖与轴销对齐，钉脚固定在斜肋靠梁一侧。
    w=scale
    c.box('Basalt',x-.125,x,y-w*.5,y+w*.5,z-w*.719,z+w*.64,.068)
    c.box('Titanium',x-.018,x+.045,y-w*.401,y+w*.401,z-w*.623,z+w*.347,.052)
    c.rod('Bronze',(x+.027,y,z),(x+.074,y,z),.182*w,8)
    c.rod('Ink',(x+.067,y,z),(x+.081,y,z),.079*w,6)
