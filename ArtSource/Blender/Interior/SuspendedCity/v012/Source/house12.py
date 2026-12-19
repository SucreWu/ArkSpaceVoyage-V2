"""在已签收的 Arc07 檐口以内嵌入分户窗、收口与遮阳构件。使用近街的参数色和原有分户材质。"""
from math import floor, sin, cos, pi
from mathutils import Vector
from terrace_kit import palette
from span12 import Run
import street12

original_bar=Run.bar
original_terrace=Run.terrace
glass=[]
def sequence(k):
    return (sin(k*11.83+1.319)*2357.01)%1.

def band(r,c,a,b,d,z,h,m):
    # 沿折角分片，板带正面朝临街侧。两边翼面由挑板与墙垛封口。
    steps=[a]+[x for x in r.st if a+.002<x<b-.002]+[b]
    for u,v in zip(steps,steps[1:]):
        c.panel(m,[r.pos(u,d,z),r.pos(v,d,z),r.pos(v,d,z+h),r.pos(u,d,z+h)])

def frame(r,c,a,b,d,z,h,depth,color,side='Graphite'):
    edge=d-depth
    p=lambda s,k,w:r.pos(s,k,z+w)
    c.mesh([p(a,d,0.),p(a,edge,0.),p(b,edge,0.),p(b,d,0.),p(a,d,h),p(a,edge,h),p(b,edge,h),p(b,d,h)],
       [(0,1,5,4),(1,2,6,5),(2,3,7,6)], [side,color,side])

def tint_at(code,z,seed,wing):
    # 依照 M_CT_Apartments 中的户号相位，求出纹理起点，避免沿大弯角整排同步亮灯。
    high=z>=22.3 and wing in ('Bend_WestRidge','Bend_Crescent')
    if code=='Bay':
        mode='Off' if sequence(seed+2)>.23 else 'Shade'
    elif code=='Tea':
        mode='Shade' if sequence(seed+3)<.48 else 'Open'
    else:mode='Open'
    if high and mode=='Open' and sequence(seed+41)<.69:mode='Shade'
    if high and mode=='Shade' and sequence(seed+82)<.29:mode='Off'
    # 不改原材质。将高层开灯户的注入值收在较窄的暗区，削弱顶层与浪沿的竞争。
    brightness=(.12+.21*sequence(seed+8)) if high else (.32+.57*sequence(seed+11))
    if mode=='Off':brightness=.12+.51*sequence(seed+1)
    if code=='Linen' and not high:brightness=.74+.22*sequence(seed+7)
    if code=='Tea' and not high:brightness*=.71
    alpha=round(255*brightness)/255.
    phase=.849*alpha+.277*floor(z*.26)+.053
    desired={'Off':.09,'Shade':.373 if not high else .329,'Open':.69}[mode]+.048*sequence(3*seed)
    k=min(range(19),key=lambda key:abs((.371*key+phase)%1.-desired))
    red=.074 if high else (1. if code in ('Linen','Amber') else .63)
    return k,alpha,red,mode,high,(.371*k+phase)%1.

def window(r,c,a,b,d,z,h,code,key):
    k,tint,red,mode,high,light=tint_at(code,z+h*.50,key,c.key)
    tag=c.name
    c.part(tag+'_Windows')
    pieces=[a]+[x for x in r.st if a+.008<x<b-.008]+[b]
    if not hasattr(c,'windows'):c.windows={}
    rows=c.windows.setdefault(c.name,[])
    for s,q in zip(pieces,pieces[1:]):
        coords=[r.pos(s,d,z),r.pos(q,d,z),r.pos(q,d,z+h),r.pos(s,d,z+h)]
        c.panel('Apt' if mode=='Open' else ('Glass' if mode=='Off' else 'Shade'),coords)
        lo,hi=[(k+.004+.992*(value-a)/(b-a))/.492 for value in (s,q)]
        rows.append([lo,hi,z+.5*h,h,tint,red])
    glass.append(dict(wing=c.key,part=tag,center=r.pos(.5*(a+b),d,z+.5*h),state=mode,upper=high,phase=round(light,5),paint=red,seed=round(tint,5)))
    c.part(tag)

def infill(r,c,a,b,d,z,h,pattern,span=4.5,bar=.18,base='Deep'):
    n=max(1,round((b-a)/span))
    width=(b-a)/n
    domestic=c.key in ('Bend_WestRidge','Bend_Crescent','Bend_Interchange')
    close=c.key=='Bend_Gallery'
    key=floor(a*5+b*13+d*37+z*93)
    for i in range(n):
        code=pattern[i%len(pattern)]
        s=a+i*width;q=s+width
        frame(r,c,s+.008,s+bar*.97,d+.064,z-.23,h+.51,.345,'Petrol' if i%4==0 else 'Titanium','Basalt')
        if code=='-':
            if z<13.:
                # 立管井与进风百叶嵌在不开窗的跨间，沿用近街氧化绿封板和钛边收口。
                left=s+bar+.16;right=q-.2
                flank=left+.206*(right-left)
                band(r,c,left,right,d-.088,z+.076,h-.15,'Basalt')
                band(r,c,left,flank,d-.135,z+.09,h-.18,'Petrol')
                band(r,c,flank,flank+.044,d-.139,z+.094,h-.188,'Bronze')
                band(r,c,flank+.11,right-.074,d-.125,z+.19,h*.295,'Graphite')
                band(r,c,flank+.11,right-.074,d-.143,z+h*.65,h*.25,'Ink')
                for k in range(4):
                    band(r,c,flank+.12,right-.084,d-.174,z+h*(.667+.063*k),.056,'Titanium')
                band(r,c,flank+.11,right-.074,d-.115,z+.095,.068,'Copper')
            continue
        lo=s+bar+.022;hi=q-.069
        inside=d-.077
        # 首层部分带展台，一些二层窗将卷帘放下到遮阳高度。变化以整跨为单位。
        profile=(i+key)%8
        low=.29 if z<3. and profile in (1,4,5) else .0
        drop=min(h-2.14,.49 if z<3. else .335) if (profile in (0,2,6) and z<8. or close and i==1) else .0
        if low:
            band(r,c,lo,hi,d-.115,z,low,'Petrol' if profile==5 else 'Basalt')
            band(r,c,lo,hi,d-.126,z+low-.056,.056,'Handrail')
        if drop>.01:
            band(r,c,lo,hi,d-.129,z+h-drop,drop,'Graphite')
            band(r,c,lo,hi,d-.134,z+h-drop,.069,'Bronze')
        sections=2 if width>3.25 else 1
        split=lo+(hi-lo)*(.43,.55,.49,.58)[(i+key)%4]
        limits=[lo,split,hi] if sections==2 else [lo,hi]
        for idx,(u,v) in enumerate(zip(limits,limits[1:])):
            mood=code
            if idx and sequence(key+7*i)>.49:
                mood={'Amber':'Tea','Tea':'Bay','Linen':'Tea','Bay':'Bay' if domestic else 'Tea'}[code]
            if close and ((i==0 and z>4.) or (i==1 and z<3.)) and mood in ('Linen','Amber'):
                mood='Tea' if z<3. else 'Bay'
            if z<8. and idx and sequence(key+i*27+2)<.305 and mood in ('Linen','Amber'):
                mood='Bay'
            window(r,c,u,v,inside,z+low,h-drop-low,mood,key+i*9+idx)
        if sections==2:
            band(r,c,split-.041,split+.041,d-.128,z-.03,h+.06,'Graphite')
        # 窗座进深在街面形成斜亮边，收银层保留深色檐下的铜质下折边。
        if close or z<12.75:
            steps=[lo-.037]+[t for t in r.st if lo-.023<t<hi+.034]+[hi+.054]
            for left,right in zip(steps,steps[1:]):
                cap=d-(.394 if close else .287)
                c.panel('Bone' if i%3 else 'Titanium',[r.pos(left,cap,z),r.pos(right,cap,z),r.pos(right,d+.01,z),r.pos(left,d+.01,z)])
                band(r,c,left,right,cap,z-.107,.107,'Copper' if (i%3!=1 or close) else 'Petrol')
            band(r,c,lo,hi,d-.184,z+h-.028,.106,'Graphite')
        else:
            band(r,c,lo,hi,d-.217,z-.11,.106,'Bone')
        if close:
            for edge in [lo,hi]:
                frame(r,c,edge-.038,edge+.038,d-.052,z-.08,h+.16,.215,'Graphite','Bronze')
            # 只在能近看的凹廊加一层实体侧帘，其他户的拉帘由 v011 窗材质表现。
            if code!='Bay':
                sign=1 if i%2==0 else -1
                top=lo+.026 if sign>0 else hi-.026
                for j in range(6):
                    f=top+sign*j*.073
                    g=f+sign*.073
                    x=d-.13-.061*(j%2);y=d-.13-.061*((j+1)%2)
                    pts=[r.pos(f,x,z+.061),r.pos(g,y,z+.061),r.pos(g,y,z+h-drop-.012),r.pos(f,x,z+h-drop-.012)]
                    c.panel('Sheer' if j%2 else 'Shade',pts if sign>0 else pts[::-1])

def terrace(r,c,a,b,d,e,z,t=1.,top='Roof',edge='Lime',back='Flank'):
    original_terrace(r,c,a,b,d,e,z,t,top,edge,back)
    # 折回檐沿下缘的嵌条不超过原鼻端。桥面仍采用 Arc07 原始坡度。
    finish='Bronze' if c.key in ('Bend_Market','Bend_Gallery','Bend_Interchange') else 'Petrol'
    band(r,c,a+.038,b-.038,d-.014,z-.589*t,.121*t,finish)
    if z<14. and b-a>4.:
        band(r,c,a+.05,b-.05,d-.016,z-.465*t,.036*t,'Copper')

def bar(r,c,a,b,d,e,z,w,m,ends=None):
    if m=='Tin' and abs(w-z-.128)<.001:
        m=['Graphite','Petrol','Handrail','Handrail']
    elif m=='Tin' and abs(w-z-.069)<.001:m='Petrol'
    original_bar(r,c,a,b,d,e,z,w,m,ends)

def convert(c):
    # 所有外墙与植物只引用近街调色板。原 V12 体块色不会送往运行端。
    aliases={'Lime':'Chalk','Shell':'Ceramic','Flank':'Bone','Shade':'Basalt','Dark':'Graphite','Deep':'Ink','Tin':'Titanium','Roof':'Bone','Linen':'Wick','Tea':'Copper','Gilt':'Bronze','Pine':'Soil'}
    for key,(pts,fs,tones) in c.objs.items():
        for i,nm in enumerate(tones):
            if not nm.startswith('V12'):continue
            k=nm[3:]
            if k in palette:tones[i]=k
            if k in aliases:tones[i]=aliases[k]
            assert tones[i] in palette and not tones[i].startswith('V12'),(nm,key)
    c.build()

def attach():
    Run.infill=infill
    Run.terrace=terrace
    Run.bar=bar
