"""近街的导向板和地面标识。字牌沿既有舱号及楼层高度设置，不引入其他舱段。"""
from living import *

paths={
'D':[(.06,.02),(.06,.98),(.465,.98),(.683,.758),(.683,.236),(.468,.02),(.06,.02)],
'0':[(.188,.02),(.062,.172),(.062,.82),(.185,.98),(.535,.98),(.664,.826),(.664,.172),(.535,.02),(.188,.02)],
'7':[(.029,.979),(.657,.979),(.657,.894),(.242,.014)],
'1':[(.127,.712),(.371,.965),(.371,.007)],
'8':[(.15,.019),(.062,.136),(.062,.419),(.167,.523),(.062,.652),(.062,.865),(.163,.978),(.555,.978),(.659,.846),(.659,.629),(.558,.52),(.667,.418),(.667,.138),(.56,.019),(.15,.019)],
'A':[(.019,.01),(.31,.962),(.443,.962),(.742,.01)],
'B':[(.054,.012),(.054,.98),(.489,.98),(.646,.853),(.646,.62),(.493,.512),(.671,.42),(.671,.146),(.497,.012),(.054,.012)],
'M':[(.034,.004),(.034,.974),(.347,.473),(.683,.974),(.683,.004)]}

def word(c,txt,x,y,z,h,col='Milk'):
    # 无贴花的挤压字，只有 D07 和 A 平台高度。斜视时能读到适度厚度。
    u=y-(len(txt)*.958-.224)*h*.5
    for ch in txt:
        pts=paths[ch]
        lines=list(zip(pts,pts[1:]))
        if ch=='8':lines.append(((.142,.516),(.592,.516)))
        if ch=='A':lines.append(((.151,.385),(.619,.385)))
        if ch=='B':lines.append(((.062,.515),(.548,.515)))
        for p,q in lines:
            a=Vector((x,u+p[0]*h,z+p[1]*h));b=Vector((x,u+q[0]*h,z+q[1]*h))
            d=(b-a).normalized()*h*.021
            c.strut(col,a-d,b+d,max(.014,h*.061),h*.101,(1.,0.,0.))
        u+=.958*h

def arrow(c,col,x,y,z,s=1.,up=False):
    # 立面箭头的两个斜角分别指向入口或垂直通道。
    def point(p):
        return (x,y+(p[1] if up else p[0])*s,z+(p[0] if up else p[1])*s)
    for a,b in [((-.51,.0),(.432,.0)),((.109,.321),(.464,.0)),((.109,-.321),(.464,.0))]:
        c.strut(col,point(a),point(b),.026,.112*s,(1.,0.,0.))

def chevron(c,x,y,side=1.,size=.54,col='Sand',along=False):
    for d in (-1,1):
        a=(x+size*.32*d,y-size*.25*side,.012)
        b=(x,y+size*.17*side,.012)
        if not along:
            a=(x-size*.25*side,y+size*.32*d,.012)
            b=(x+size*.17*side,y,.012)
        c.strut(col,a,b,.008,size*.132,(0,0,1))

def embedded(c):
    b=c.box
    c.part('FootRoute')
    # 两条原标线内侧加入导向，不遮盖原回梯箭头。所有接缝为 2 厘米以下嵌平铺条。
    b('Graphite',-1.209,-.871,7.0,25.25,.001,.009,.045,2)
    b('Sage',-1.135,-.944,6.962,25.168,.009,.012)
    b('Bronze',-1.168,-1.108,6.97,25.165,.012,.015)
    b('Graphite',-7.226,-1.946,5.818,6.155,.001,.009,.051,2)
    b('Sage',-7.206,-1.967,5.886,6.067,.009,.013)
    c.panel('Sage',[(-2.013,6.061,.013),(-1.952,5.884,.013),(-.959,6.944,.013),(-1.14,7.019,.013)])
    for y in (21.61,21.196,11.023,10.61):
        chevron(c,-1.046,y,-1.,.723,'Chalk',True)
    for x in (-4.11,-4.52):chevron(c,x,5.964,-1.,.761,'Milk')
    b('Sage',-29.248,-11.16,5.871,6.065,.002,.008,.047,2)
    b('Handrail',-29.21,-11.198,5.896,5.976,.008,.013)
    for x in (-14.81,-15.252,-20.03,-20.47,-26.,-26.448):
        chevron(c,x,5.965,-1.,.761,'Chalk')
    b('Sage',-20.763,-20.568,6.053,20.793,.002,.011,.096,2)
    b('Bronze',-20.641,-20.592,6.061,20.783,.011,.015)
    for y in (17.63,17.194,10.483,10.046):
        chevron(c,-20.67,y,-1.,.62,'Chalk',True)
    # 梯口等候区在轿厢门扇扫掠区外，沿 Y 两端在原有进深内结束。
    b('Titanium',-30.38,-30.09,4.317,7.68,.003,.011,.059,2)
    for y in (4.59,5.207,5.824,6.441,7.058):
        b('Sand',-30.338,-30.14,y,y+.333,.011,.017,.018,2)

def rib(c,x,y,z,w,h,slope=1):
    # 斜肋承接上层梁，靠脚垫和上肩连成一副构件。
    b=c.box
    c.strut('Ceramic',(x,y,z+.016),(x,y+slope,z+h-.03),.656,w,(1.,0.,0.))
    c.strut('Basalt',(x+.332,y,z+.195),(x+.332,y+slope,z+h-.089),.114,w*.661,(1.,0.,0.))
    b('Petrol',x-.453,x+.449,y-w*.687,y+w*.687,z,z+.664,.087,2)
    b('Bronze',x-.354,x+.444,y-w*.614,y+w*.614,z+.641,z+.738,.071,2)
    b('Bone',x-.456,x+.507,y+slope-w*.661,y+slope+w*.661,z+h-.326,z+h+.027,.06,2)

def approach():
    # 原候梯标志的一个立柱穿过行走范围。仅在本版把该段改为悬臂，保留路标、入口和屋面。
    from blockmesh import pieces
    name='SM_CT_Ground';slots=[];num=0
    for k,v,t in pieces(name):
        if k=='M_CT_Metal':
            p=v[t,:3]
            mask=(p[:,:,1].min(1)>-1401)&(p[:,:,1].max(1)<-1359)&(p[:,:,0].min(1)>411)&(p[:,:,0].max(1)<431)
            assert mask.sum()==108 and p[mask,:,2].min()>=-.1 and p[mask,:,2].max()<321
            num=int(mask.sum())
            use,index=np.unique(t[~mask].reshape(-1),return_inverse=True)
            v=v[use];t=index.reshape(-1,3)
        slots.append((k,v,t))
    result=emit('SM_TR_Threshold',slots)
    for s,(_,v,t) in zip(result['parts'],slots):
        p=v[t,:3]
        count=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)==0
        s['sourceTriangles']=s['triangles']
        s['oldDegenerates']=int(count.sum())
        s['triangles']-=int(count.sum())
    assert sum(e['triangles'] for e in result['parts'])==read(SRC/'ue_load.json')[name]['triangles']-num
    result.update(original=name,sourceSha=sha(GEO/(name+'.d7m')),cut=dict(x=[-14.,-13.6],y=[4.12,4.3],z=[0.,3.2]),difference=-num)
    write(SRC/'threshold.json',result)
