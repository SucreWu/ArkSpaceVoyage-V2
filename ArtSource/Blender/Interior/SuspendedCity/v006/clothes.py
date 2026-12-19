"""从站立负重、肘内压缩和背包受力设计衣片。所有服饰随可编辑骨架运动。"""
from gesture import *
def build(who,r,j):
    group('Clothes_'+who)
    clerk=who=='Clerk'
    fabric='ivory' if clerk else 'suit'
    skin='skin' if clerk else 'tan'
    base,d,lean=root(who)
    def p(x,y,z):return base+V((x*d,y,z))
    def name(k):return who+'_'+k
    def tweak(o,body='Spine',layer=1,mix=None):
        bind(o,r,body,mix)
        return subdiv(o,layer) if layer else o
    def tube(k,pts,rr,mat,b='Spine',flat=1,axis=X,n=12):
        return tweak(sweep(name(k),[p(*a) for a in pts],rr,mat,n,flat,axis),b)
    def cloth(k,rows,m,b='Spine',mix=None,fold=0,n=28):
        rings=[]
        for h,(x,y,z,w,u) in enumerate(rows):
            pts=[]
            for i in range(n):
                t=tau*i/n
                amp=1+fold*(.5*cos(t*6+z*8)+.25*sin(t*4-z*10)+.21*cos(t*10-z*3))
                pts.append(p(x+w*cos(t)*amp,y+u*sin(t)*amp,z+fold*.094*sin(4*t+z*9)))
            rings.append(pts)
        return tweak(loft(name(k),rings,m,0,True),b,1,mix)
    def panel(k,a,b,mat,bevel,bone='Spine'):
        pa,pb=p(*a),p(*b)
        o=box(name(k),tuple(min(v,w)for v,w in zip(pa,pb)),tuple(max(v,w)for v,w in zip(pa,pb)),mat,bevel)
        if bevel>=.015:
            o.modifiers['Edge'].segments=6
            for f in o.data.polygons:f.use_smooth=True
        return tweak(o,bone,0)
    # 领口与颈部有两条重叠的收束圈，避免转头时出现空洞。
    cloth('Neck',[(.124,lean,1.419,.073,.065),(.14,lean,1.477,.061,.055),(.143,lean,1.526,.05,.047),(.148,lean,1.576,.055,.05),(.143,lean,1.599,.061,.059)],skin,'Neck',('Head',lambda v:(v.z-1.50)/.077))
    rows=[(-.003,.014*d,.821,.118,.171),(-.003,.014*d,.91,.128,.182),(.004,0,.958,.114,.166),(.002,0,1.006,.117,.16),(.006,lean*.35,1.03,.13,.177),(.022,lean*.47,1.072,.12,.15),(.041,lean*.54,1.094,.107,.147),(.045,lean*.64,1.13,.117,.161),(.072,lean*.79,1.193,.121,.161),(.091,lean*.92,1.246,.133,.177),(.109,lean*.98,1.303,.142,.173),(.13,lean,1.357,.135,.177),(.14,lean,1.418,.107,.196),(.141,lean,1.449,.102,.18),(.139,lean,1.473,.083,.118),(.14,lean,1.483,.072,.072),(.137,lean,1.479,.069,.064)]
    cloth('Shirt',rows,fabric,'Spine',('Root',lambda v:(1-v.z)/.142),.036,40)
    cloth('Collar',[(.138,lean,1.439,.086,.091),(.14,lean,1.464,.081,.081),(.136,lean,1.5,.072,.073),(.136,lean,1.505,.071,.071),(.136,lean,1.505,.063,.064),(.138,lean,1.473,.062,.061)],'seam' if clerk else 'piping')
    tube('Facing',[(.207,lean,1.48),(.24,lean,1.431),(.269,lean,1.369),(.257,lean,1.306),(.23,lean,1.245),(.19,lean*.78,1.19),(.155,lean*.52,1.107),(.135,lean*.28,1.03)],.005,'seam' if clerk else 'twill','Spine',1.96,Y)
    pant='strap' if clerk else 'twill'
    cloth('Waist',[(-.012,.014*d,.78,.111,.167),(-.006,.01*d,.824,.136,.187),(-.009,.009*d,.906,.145,.19),(.002,.006*d,.954,.134,.181),(.002,.002*d,.982,.121,.178),(.001,0,.99,.109,.165)],pant,'Root',None,.017)
    cloth('Belt',[(0,.005*d,.942,.137,.186),(0,.005*d,.948,.138,.186),(.006,0,.98,.134,.183),(.005,0,.984,.133,.181)],'leather','Root')
    panel('Clasp',(.132,-.034,.941),(.146,.035,.984),'brass',.004,'Root')
    for s in [-1,1]:
        side='L' if s*d>0 else 'R'
        upper,lower,sole='Thigh_'+side,'Calf_'+side,'Foot_'+side
        a=.077*s*d
        def tr(f,z,w,u):
            return (f,s*(.146-.053*max(0,z-.21)/.7),z,w,u)
        leg=[tr(*t) for t in [(a,.143,.066,.062),(a,.147,.072,.066),(a-.003,.169,.068,.066),(a+.001,.179,.079,.072),(a+.003,.20,.082,.074),(a+.002,.225,.065,.068),(a-.002,.243,.077,.073),(a-.008,.32,.083,.078),(a-.013,.393,.081,.076),(a*.72+.027,.442,.073,.072),(a*.66+.042,.458,.087,.084),(a*.56+.049,.478,.075,.076),(a*.55+.059,.512,.089,.083),(a*.52+.044,.553,.083,.074),(a*.48+.047,.587,.092,.084),(a*.4+.04,.679,.107,.09),(.028+a*.3,.762,.115,.094),(.003+a*.2,.831,.116,.095),(-.004,.882,.104,.09)]]
        cloth('Trousers_'+side,leg,pant,upper,(lower,lambda v:(.596-v.z)/.132),.034)
        cloth('Ankle_'+side,[tr(a,h,rx,ry) for h,rx,ry in [(.116,.064,.061),(.135,.067,.063),(.152,.067,.065),(.164,.068,.066)]],'strap',lower)
        # 布面压在鞋舌后面，足跟和前掌都落在 Z 零面。
        def foot(sec):return [(a+x,s*.146,z,dx,dy)for x,z,dx,dy in sec]
        cloth('Outsole_'+side,foot([(.059,0,.134,.051),(.059,0,.138,.054),(.061,.016,.145,.059),(.061,.03,.145,.061),(.061,.035,.14,.057)]),'sole',sole)
        cloth('Welt_'+side,foot([(.061,.028,.142,.06),(.061,.032,.147,.062),(.061,.041,.146,.062),(.061,.047,.141,.059)]),'seam' if clerk else 'suede',sole)
        cloth('Shoe_'+side,foot([(.061,.038,.14,.059),(.061,.045,.145,.061),(.062,.074,.136,.057),(.048,.09,.126,.054),(.016,.104,.093,.054),(-.004,.134,.068,.058),(-.003,.159,.069,.061),(-.003,.18,.072,.06),(-.003,.185,.068,.055)]),'leather' if clerk else 'suede',sole)
        for k in range(4):
            x=a+.05+.015*k
            z=.124-.008*k
            tube('Lace',[(x+.004,s*.146-.042,z-.021),(x,s*.146-.022,z),(x,s*.146+.022,z),(x-.006,s*.146+.041,z-.021)],.003,'sole',sole)
        if not clerk:
            for rad in [0,.014]:
                panel('Cargo',(-.042+a*.3,s*(.148+rad),.632),(.086+a*.3,s*(.199+rad),.759 if not rad else .743),'suit',.009,upper)
            panel('Flap',(-.044+a*.3,s*.182,.714),(.088+a*.3,s*.22,.767),'piping',.005,upper)
    if clerk:
        # 斜裁围裙包覆下腹，胸带沿肩绕回背后。
        shape=[(.005,.015,.638, .222,.269),(.005,.003,.65,.216,.256),(.02,.004,.805,.176,.236),(.005,.008,.927,.164,.213),(.006,.003,.982,.155,.202),(.012,lean*.29,1.075,.138,.163),(.046,lean*.66,1.13,.14,.153),(.079,lean*.8,1.194,.144,.155),(.109,lean,1.286,.162,.141),(.115,lean,1.326,.161,.133),(.116,lean,1.332,.161,.132)]
        apron=[]
        for x,y,z,w,u in shape:
            lim=1.86 if z<1 else (1.51 if z<1.15 else 1.20)
            apron.append([p(x+w*cos(t)+.004*sin(7*t),y+u*sin(t),z-.015*cos(t)) for t in [lim*(k-18)/18 for k in range(37)]])
        vs=[v for ring0 in apron for v in ring0]
        fs=[(i*37+k,i*37+k+1,i*37+k+38,i*37+k+37) for i in range(len(apron)-1)for k in range(36)]
        apron=tweak(mesh(name('Apron'),vs,fs,'russet',0,True),'Spine',2,('Root',lambda v:(1.053-v.z)/.135))
        apron.modifiers.new('Hem','SOLIDIFY').thickness=.0045
        for s in [-1,1]:
            tube('ApronStrap',[(.22,lean+s*.096,1.284),(.239,lean+s*.089,1.319),(.255,lean+s*.086,1.352),(.25,lean+s*.091,1.392),(.236,lean+s*.091,1.431),(.209,lean+s*.086,1.47),(.15,lean+s*.084,1.49),(.087,lean+s*.089,1.474),(.04,lean+s*.078,1.439),(.005,lean+s*.07,1.359),(-.031,lean*.91+s*.064,1.293),(-.064,lean*.75+s*.063,1.198),(-.083,lean*.52+s*.063,1.115),(-.125,lean*.32+s*.053,1.05),(-.124,s*.048,.968)],.016,'leather','Spine',.36,Y)
            tweak(ball(name('Buckle'),p(.244,lean+s*.087,1.321),(.009,.009,.01),'brass',14),'Spine',0)
    else:
        # 两道背带经肩峰、腋下与包体相连，肩垫加厚处不碰颈部。
        for s in [-1,1]:
            tube('Harness',[(.015,lean*.6+s*.164,1.134),(.122,lean*.7+s*.16,1.206),(.197,lean*.84+s*.122,1.254),(.24,lean+s*.094,1.306),(.256,lean+s*.088,1.358),(.241,lean+s*.09,1.411),(.202,lean+s*.09,1.464),(.151,lean+s*.085,1.485),(.079,lean+s*.087,1.474),(.03,lean+s*.09,1.45),(-.051,lean+s*.105,1.387),(-.102,lean+s*.107,1.25)],.022,'strap','Spine',.46,Y)
            tube('Loop',[(.044,lean*.7+s*.163,1.152),(-.049,lean*.68+s*.157,1.119),(-.146,lean+s*.127,1.066)],.016,'strap','Spine',.33,Z)
        panel('Pack',(-.245,lean-.159,1.018),(-.066,lean+.159,1.416),'canvas',.058)
        panel('Lid',(-.26,lean-.162,1.309),(-.082,lean+.162,1.445),'strap',.05)
        panel('Gusset',(-.274,lean-.127,1.075),(-.233,lean+.127,1.268),'suede',.019)
        panel('Patch',(-.278,lean-.059,1.191),(-.272,lean+.059,1.232),'strap',.002)
        # 包体随背部倾斜，肩部远离腰部的间隙由背垫承压。
        panel('PackPad',(-.106,lean-.126,1.067),(.007,lean+.126,1.399),'strap',.046)
        for s in [-1,1]:
            panel('Webbing',(-.267,lean+s*.081,1.263),(-.258,lean+s*.113,1.389),'leather',.002)
            panel('Hook',(-.278,lean+s*.075,1.292),(-.267,lean+s*.119,1.322),'brass',.005)
        for k in range(3):
            panel('Badge',(-.28,lean-.042+k*.012,1.199+k*.008),(-.277,lean+.042,1.204+k*.008),'seam',.001)
        for o in bpy.data.collections['Clothes_Guest'].objects:
            if o.name.startswith(tuple('Guest_'+part for part in ['Pack','Lid','Gusset','Patch','Webbing','Hook','Badge'])):
                mat=Matrix.Translation(p(-.15,lean,1.042))
                o.data.transform(mat@Matrix.Rotation(-.17,4,'Y')@mat.inverted())
    for tag in ARMS[who]:
        arm,fore='Arm_'+tag,'Fore_'+tag
        a,t=j[arm][:2]
        u=j[fore][1]
        side=SIDES[tag]
        upper=t-a
        lower=u-t
        def sleeve(k,rows,m,bone,part):
            rings=[]
            for k0,(h,w) in enumerate(rows):
                mid=a.lerp(t,h) if part==0 else t.lerp(u,h)
                axis=(upper if part==0 else lower).normalized()
                v=axis.cross(Y).normalized()
                l=v.cross(axis)
                vs=[]
                for i in range(24):
                    angle=tau*i/24
                    tight=1+.023*cos(6*angle+8*h)+.018*sin(3*angle+7*h)
                    dist=w*tight
                    if part==1 and m==skin:dist=w
                    vs.append(mid+dist*(cos(angle)*v+sin(angle)*l)+axis*(0 if m==skin else .004*cos(angle*3+3*h)))
                rings.append(vs)
            return tweak(loft(tag+'_'+k,rings,m,0,True),bone,1)
        sleeve('Sleeve',[(-.189,.021),(-.165,.055),(-.093,.078),(.013,.084),(.154,.083),(.313,.076),(.444,.073),(.489,.079),(.554,.067),(.608,.08),(.718,.069),(.736,.078),(.817,.067),(.882,.072),(.938,.069),(1.012,.068),(1.133,.06),(1.18,.043),(1.201,.022)],fabric,arm,0)
        sleeve('Forearm',[(-.16,.021),(-.12,.034),(-.087,.042),(.021,.05),(.236,.052),(.458,.047),(.72,.036),(.88,.03),(1.025,.029),(1.075,.019)],skin,fore,1)
        h=.20 if clerk else .67
        if clerk:
            sleeve('Roll',[(.858,.067),(.883,.073),(.914,.073),(.934,.079),(.954,.078),(.985,.077),(1.026,.078),(1.044,.074),(1.075,.063)],'ivory',arm,0)
        else:
            sleeve('Raglan',[(-.224,.028),(-.193,.055),(-.09,.061),(.072,.069),(.121,.067),(.182,.074),(.223,.068),(.277,.068),(.354,.058),(.414,.062),(.497,.056),(.531,.061),(.558,.057),(h,.046)],fabric,fore,1)
            sleeve('Cuff',[(.537,.054),(.56,.06),(.599,.06),(.67,.059),(.711,.055),(.735,.051),(.741,.041)],'piping',fore,1)
            if tag=='Side':
                sleeve('Monitor',[(.768,.036),(.79,.04),(.886,.04),(.911,.039),(.921,.031)],'strap',fore,1)
                tweak(ball(name('Button'),t.lerp(u,.839)+Z*.036,(.021,.019,.008),'brass',20),fore,0)
