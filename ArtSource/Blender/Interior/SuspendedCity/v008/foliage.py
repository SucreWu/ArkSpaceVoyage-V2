"""树干取原控制截面，叶片取原叶柄分布。四幅自制叶簇由三维折面承载。"""
from elements import *
import geometry
from atlas import volume
import bpy
profiles=read(SRC.parent/'v006/tree_profiles.json')
def anchor(x,y,z,*rest):return np.array((12+.8*x+.6*y,25-.6*x+.8*y,z))
def woody(b,lod):
    tips=[]
    for j,curve in enumerate(profiles['枝干']):
        if lod==2:
            if j>=17 and curve[0][3]<.087:continue
            if len(curve)>3:curve=[curve[0],curve[len(curve)//2],curve[-1]]
        if lod==1 and j>18 and len(curve)>2:curve=[curve[0],curve[-1]]
        count=[9,7,6][lod] if j==0 else [6,5,4][lod] if curve[0][3]>.10 else [4,3,3][lod]
        ring_mesh(b,'Bole_%02d'%j,[anchor(*p)for p in curve],[p[3]for p in curve],'bark',count)
        tips.append(anchor(*curve[-1]))
    return np.asarray(tips)
def dots(o):
    n=len(o.data.vertices)
    pts=np.empty(n*3,np.float32)
    o.data.vertices.foreach_get('co',pts)
    return pts.reshape(-1,3).astype(np.float64)
def leaves(b,lod,tips):
    rng=np.random.default_rng(127)
    vertices=[];faces=[];uv=[];rgba=[];normals=[];tangent=[]
    sources=[];links=[]
    for j in range(len(profiles['冠幅'])):
        o=geometry.O['Tree_Spray_%02d'%j]
        pts=dots(o)
        sources.append(pts)
        base=pts[::8]
        center=base.mean(axis=0)
        # 叶柄分布决定屡次分组的中心。尽量保留各个轮廓尖点，不把冠幅做成球体。
        count=([21,11,5][lod] if len(base)>650 else [17,9,4][lod])
        nearest=np.sum((base-center)**2,axis=1)
        picks=[]
        for k in range(count):
            q=base[np.argmax(nearest)]
            picks.append(q)
            nearest=np.minimum(nearest,((base-q)**2).sum(axis=1))
        centers=np.array(picks)
        for _ in range(3):
            ix=np.argmin(((base[None,:,:]-centers[:,None,:])**2).sum(2),axis=0)
            centers=np.array([base[ix==k].mean(axis=0) if np.any(ix==k)else q for k,q in enumerate(centers)])
        # 从最近主枝末端分出承托细枝，收进分布最远的几个叶簇根部。
        stem=tips[np.argmin(np.linalg.norm(tips-center,axis=1))]
        near=np.linalg.norm(centers-stem,axis=1)
        for i in range([3,2,1][lod]):
            idx=int(np.argmax(near))
            if near[idx]<.22:break
            links.append((stem,len(vertices)+6*idx))
            near=np.minimum(near,np.linalg.norm(centers-centers[idx],axis=1))
        for k,loc in enumerate(centers):
            a=k*2.399963+j*1.74
            yaw=np.array([cos(a),sin(a),rng.uniform(.1,.94)])
            axis=norm(yaw*.54+(loc-center)*.62)
            lateral=norm(np.cross(axis,[.14,.27,1]))
            normal=norm(np.cross(lateral,axis))
            width=[.885,1.156,1.705][lod]*rng.uniform(.74,1.14)
            length=width*rng.uniform(.83,1.22)
            start=loc-axis*length*.484
            offset=len(vertices)
            n=j*13+k
            shade=rng.uniform(.62,1.0)
            for row in range(3):
                t=row*.5
                p=start+axis*length*t+normal*(.118*length*sin(pi*t))
                for side in [-1,1]:
                    vertices.append(p+.5*side*width*lateral)
                    uv.append([((n%2)+(.017 if side<0 else .983))*.5,((n//2)%2+.017+.966*t)*.5])
                    rgba.append([shade*(.89+.11*t),shade,.70+.26*t,1])
                    normals.append(norm(normal-axis*.29*cos(t*pi)))
                    tangent.append(lateral)
            for r in (0,2):
                t=offset+r
                faces.extend([(t,t+1,t+3),(t,t+3,t+2)])
    pts=np.asarray(vertices)
    source=np.concatenate(sources,axis=0)
    # 固定群落的外包边界。顶点实高 12.4 米，叶贴裁齐后的剪影单独量测。
    mn=source.min(axis=0);mx=source.max(axis=0)
    scale=(mx-mn)/np.ptp(pts,axis=0)
    pts=(pts-pts.min(axis=0))*scale+mn
    for j,(start,index) in enumerate(links):
        end=np.mean(pts[index:index+4],axis=0)
        if np.linalg.norm(end-start)>.12:
            ring_mesh(b,'Twig_%03d'%j,[start,end],[.022,.006],'bark',3)
    ns=norm(np.asarray(normals)/scale)
    ts=norm(np.asarray(tangent)*scale)
    b.add('LeafFans',pts,faces,'leafCard',uv=np.asarray(uv,np.float32),normal=ns.astype(np.float32),tangent=ts.astype(np.float32),rgba=np.array(rgba,np.float32))
def arc(b,name,profile,a,d,n,m):
    full=abs(d-a-360)<.001
    pts=[];faces=[]
    h=len(profile)
    for i in range(n if full else n+1):
        angle=radians(a+(d-a)*i/n)
        pts.extend([(12+r*cos(angle),25+r*sin(angle),z)for r,z in profile])
    for i in range(n):
        u=i*h;v=(i+1)%n*h if full else (i+1)*h
        for k in range(h):
            j=(k+1)%h
            faces.extend([(u+k,v+k,v+j),(u+k,v+j,u+j)])
    if not full:
        off=n*h
        for k in range(1,h-1):
            faces.extend([(0,k,k+1),(off,off+k+1,off+k)])
    b.add(name,pts,faces,m,'soft')
def fern_cards(b,lod):
    # 用原来蕨丛的根部取样。与树冠共用已烘焙的叶片，不增透明材质层级。
    if lod==2:return
    pts=dots(geometry.O['Basin_Ferns']).reshape(-1,16,8,3)
    positions=[];faces=[];normals=[];uv=[];mask=[];tangents=[]
    for j,clump in enumerate(pts[::(2 if lod==0 else 4)]):
        center=clump[0,0]
        width=(.51 if lod==0 else .66)*(.94+.13*sin(j*.31))
        rise=max(.23,np.max(clump[:,:,2])-center[2])
        center=center-np.asarray([0,0,.029])
        for k in range(2):
            az=2.39996*j+pi*k*.5
            side=np.array([cos(az),sin(az),0.])
            out=np.array([-sin(az),cos(az),0.])
            a=len(positions)
            t=(j+k)%4
            for r in [0,.5,1]:
                point=center+np.array([0,0,rise*r])+out*(width*(.08*r+.25*r*r))
                normal=norm(np.cross(side,[0,0,rise])+np.array([0,0,width*(.08+.50*r)]))
                for sign in [-1,1]:
                    positions.append(point+side*width*.5*sign)
                    normals.append(normal)
                    tangents.append(side)
                    uv.append([(t%2+.5+.483*sign)*.5,(t//2+.017+.966*r)*.5])
                    mask.append([.52+.27*r,.65+.35*r,.61+.19*r,1])
            faces.extend([(a,a+1,a+3),(a,a+3,a+2),(a+2,a+3,a+5),(a+2,a+5,a+4)])
    b.add('Fronds',positions,faces,'leafCard',uv=np.asarray(uv,np.float32),normal=vertexList(normals),tangent=vertexList(tangents),rgba=np.asarray(mask,np.float32))
def bowl(lod):
    b=Bundle('Pool','Tree',(12,25,0),'树池与弧形座椅。以树心地面装配，半径 3 米。','接触边界取座面外缘，独立半径代理。')
    n=[48,32,20][lod]
    arc(b,'Basin_Shell',[(2.33,0),(2.74,0),(2.78,.14),(2.934,.302),(2.956,.357),(2.36,.357)] if not lod else [(2.33,0),(2.74,0),(2.956,.357),(2.36,.357)],0,360,n,'graphite')
    arc(b,'Basin_Drain',[(2.316,.219),(2.481,.304),(2.481,.454),(2.42,.497),(2.356,.492)],0,360,n,'sage')
    lathe(b,'Basin_Soil',(12,25,.024),[(2.361,0),(2.361,.311)],n,'soil')
    for j,(a,d) in enumerate([(137,206),(211,269),(289,336),(30,100)]):
        k=max(4,int((d-a)/[4.8,7.4,12.5][lod]))
        arc(b,'Basin_Beam_'+str(j),[(2.451,.341),(2.953,.341),(2.953,.399),(2.451,.399)],a,d,k,'steel')
        bands=[(2.488,2.634),(2.643,2.817),(2.826,3)] if lod==0 else [(2.488,3)]
        for z,(r,u) in enumerate(bands):
            arc(b,'Basin_Seat_%d_%d'%(j,z),[(r,.396),(u,.396),(u,.438),(u-.012,.45),(r,.45)],a,d,k,'timber')
        if lod<2:
            for t in (a+.51,d-.51):
                arc(b,'Basin_Rest',[(2.49,.443),(2.99,.443),(2.968,.65),(2.514,.634)],t-.61,t+.61,1,'graphite')
    for a,d in [(100.51,136.44),(269.35,288.65),(336.4,389.63)]:
        arc(b,'Basin_Outer',[(2.473,.331),(2.933,.321),(2.968,.347),(2.961,.432),(2.516,.449)],a,d,max(3,int((d-a)/[6,9,15][lod])),'shell')
    fern_cards(b,lod)
    return b
def arbor(level):
    t=Bundle('Arbor','Tree',(12,25,0),'实测枝干与叶柄分布，四张自制枝叶遮罩。树顶 12.4 米。','叶面双面裁切，树干由树池包络保护。')
    tips=woody(t,level)
    leaves(t,level,tips)
    return [t,bowl(level)]
