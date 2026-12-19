"""把四个踏面嵌入西侧新户门前的原台口。仅在本版派生流局部开口，源网格只读。"""
from blockmesh import *
# 门、斜肋和相邻窗的约束都在街道坐标中。此处 UE 的 X 与 Y 互换。
LOW=30.607
HIGH=31.981
BACK=-23.063

def landing(c):
    def b(col,x1,x2,y1,y2,z1,z2,r=0.):
        c.box(col,x1,x2,y1,y2,z1,z2,r,1)
    c.part('Entry_Nosing',(31.23,2.92),2.12)
    with c.shift(-c.origin[0],-c.origin[1],-c.origin[2]):
        # 留在原台口两端的收边向后扣，不进入街上可走区域。
        for y in (LOW,HIGH):
            b('Ceramic',BACK-.056,-22.042,y-.063,y+.063,.002,.733,.039)
            b('Graphite',BACK-.033,-22.051,y-.057,y+.057,.732,.768,.017)
        b('Basalt',BACK-.031,BACK+.057,LOW,HIGH,.002,.712)
        for i in range(4):
            lead=-22.068-i*.266
            top=(i+1)*.1775
            rear=lead-.269 if i!=3 else BACK-.015
            b('Sand' if i!=3 else 'Ceramic',rear,lead-.014,LOW+.05,HIGH-.05,.005,top-.027)
            b('Chalk',rear,lead,LOW+.058,HIGH-.058,top-.031,top,.008)
            b('Bronze',lead-.007,lead+.005,LOW+.115,HIGH-.115,top-.045,top-.022)
        for y in (LOW+.006,HIGH-.006):
            b('Titanium',-22.185,-22.075,y-.058,y+.058,.759,.979,.031)
            b('Milk',-22.077,-22.071,y-.033,y+.033,.814,.931,.007)

def partition(poly,axis,level,sign):
    out=[];inside=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        d0=(a[axis]-level)*sign
        d1=(b[axis]-level)*sign
        if d0>=0:inside.append(a)
        if d0<=0:out.append(a)
        if d0*d1<0:
            q=a+(b-a)*(d0/(d0-d1))
            out.append(q);inside.append(q)
    return out,inside

def inset():
    prev='SM_CT_West'
    groups=[]
    planes=[(0,LOW*100.,1),(0,HIGH*100.,-1),(1,BACK*100.,1)]
    report=dict(original=prev,cut=dict(y=[LOW,HIGH],x=[BACK,-22.],z=[0.,.711]),kept=[],replaced=0)
    for k,v,t in pieces(prev):
        p=v[t,:3]
        focus=(p[:,:,0].min(1)<HIGH*100)&(p[:,:,0].max(1)>LOW*100)&(p[:,:,1].max(1)>BACK*100)&(p[:,:,2].min(1)<71.1)
        if not focus.any():
            groups.append((k,v,t))
            continue
        assert k=='M_CT_Wall' and p[focus,:,2].max()<71.1 and p[focus,:,1].min()>-3600
        new=[];ii=[]
        for triangle in t[focus]:
            q=[v[i].astype('f8') for i in triangle]
            for axis,level,direction in planes:
                if not q:break
                outside,q=partition(q,axis,level,direction)
                if len(outside)<3:continue
                for j in range(1,len(outside)-1):
                    a,b,c=outside[0],outside[j],outside[j+1]
                    area=np.cross(b[:3]-a[:3],c[:3]-a[:3])
                    if np.linalg.norm(area)<.0002:continue
                    ii.append([len(new),len(new)+1,len(new)+2])
                    new.extend([a,b,c])
        new=np.array(new,'<f4')
        for offset in (3,6):new[:,offset:offset+3]/=np.linalg.norm(new[:,offset:offset+3],axis=1,keepdims=True)
        verts,idx=join([(v,t[~focus]),(new,np.asarray(ii,np.uint32))])
        report.update(replaced=int(focus.sum()),inserted=len(ii),difference=len(ii)-int(focus.sum()))
        groups.append((k,verts,idx))
    assert report['replaced']==14
    result=emit('SM_TW_Approach',groups)
    # 构建器不计原版共线角点，原始交换流按原样保留。以实际装配的非零面验收。
    for part,(_,vertices,indices) in zip(result['parts'],groups):
        a=vertices[indices,:3]
        null=np.count_nonzero(np.linalg.norm(np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]),axis=1)==0)
        part['sourceTriangles']=part['triangles']
        part['oldDegenerates']=int(null)
        part['triangles']-=int(null)
    assert sum(p['triangles'] for p in result['parts'])==read(SRC/'ue_load.json')[prev]['triangles']+report['difference']
    report.update(result)
    report['sourceSha']=sha(GEO/(prev+'.d7m'))
    write(SRC/'inset.json',report)
    print('嵌入踏步的原面及局部调整面',report['replaced'],report['inserted'])
