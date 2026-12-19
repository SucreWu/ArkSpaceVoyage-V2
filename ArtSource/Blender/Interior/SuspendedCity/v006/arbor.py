"""主树。承接已核对的枝干中心线，所有次枝和叶柄从父节点生长。"""
from atelier import *
import random
ctl=json.loads((HERE/'tree_profiles.json').read_text('utf8'))
def point(x,y,z,*rest):return V((12+.8*x+.6*y,25-.6*x+.8*y,z))
def arc(name,profile,a,b,mat,step=3,bevel=0):
    closed=abs(b-a-360)<.001
    n=math.ceil((b-a)/step)
    verts=[];faces=[]
    h=len(profile)
    for i in range(n if closed else n+1):
        ang=radians(a+i*(b-a)/n)
        verts.extend([(12+r*cos(ang),25+r*sin(ang),z)for r,z in profile])
    for i in range(n):
        for k in range(h):
            u=i*h
            v=(i+1)%n*h if closed else u+h
            j=(k+1)%h
            faces.append((u+k,u+j,v+j,v+k))
    if not closed:faces.extend([tuple(range(h)),tuple(reversed(range(len(verts)-h,len(verts))))])
    return mesh(name,verts,faces,mat,bevel)
def basin(detail):
    group('Basin')
    arc('Basin_Plinth',[(2.33,0),(2.74,0),(2.78,.14),(2.934,.302),(2.956,.357),(2.36,.357)],0,360,'graphite',3,.009)
    arc('Basin_Apron',[(2.744,.054),(2.803,.081),(2.878,.191),(2.929,.256),(2.902,.302),(2.77,.165)],0,360,'porcelain',3,.008)
    arc('Basin_Drain',[(2.316,.219),(2.481,.304),(2.481,.454),(2.42,.497),(2.356,.492)],0,360,'sage',3,.008)
    rod('Basin_Soil',(12,25,.024),(12,25,.335),2.361,'soil',96,.009)
    for i,(low,high) in enumerate([(137,206),(211,269),(289,336),(30,100)]):
        arc('Basin_Beam',[(2.451,.341),(2.953,.341),(2.953,.399),(2.451,.399)],low,high,'steel',3.5,.007)
        for n,(r,s) in enumerate([(2.488,2.634),(2.643,2.817),(2.826,3)] if detail else [(2.49,3)]):
            arc('Basin_Seat_%d_%d'%(i,n),[(r,.396),(s-.01,.396),(s,.404),(s,.438),(s-.013,.45),(r,.45)],low,high,'timber',2,.005)
        if detail:
            for a in [low+.96,(low+high)/2,high-.96]:
                arc('Basin_Gusset',[(2.746,.084),(2.97,.313),(2.967,.352),(2.74,.34)],a-.81,a+.81,'graphite',.5,.006)
            for a in [low+.49,high-.49]:
                arc('Basin_Handle',[(2.49,.443),(2.99,.443),(2.981,.612),(2.952,.639),(2.514,.634)],a-.61,a+.61,'graphite',.51,.021)
                arc('Basin_Wood',[(2.511,.616),(2.965,.616),(2.944,.659),(2.534,.659)],a-.62,a+.62,'timber',.51,.011)
    if detail:
        for a,c in [(100.51,136.44),(269.35,288.65),(336.4,389.63)]:
            arc('Basin_Return',[(2.473,.331),(2.933,.321),(2.968,.347),(2.961,.432),(2.516,.449)],a,c,'shell',2,.014)
def palette_tree():
    for k,c,r in [('soil',(.044,.028,.016),.93),('timber',(.389,.16,.061),.51),('bark',(.121,.058,.028),.82),('root',(.073,.051,.026),.85),('sap',(.216,.146,.063),.65),('ivy',(.061,.149,.032),.69),('bay',(.136,.258,.06),.54),('juniper',(.082,.191,.084),.5),('lime',(.332,.452,.073),.58),('sprout',(.408,.487,.115),.47)]:
        material(k,c,r)
def main_stem(detail):
    group('Arbor')
    for i,ctrl in enumerate(ctl['枝干']):
        pts=[point(*c) for c in ctrl]
        rings=[]
        n=18 if i==0 else (12 if ctrl[0][3]>.1 else 8)
        for k,pt in enumerate(pts):
            axis=(pts[min(k+1,len(pts)-1)]-pts[max(0,k-1)]).normalized()
            if k==0:side=axis.orthogonal().normalized()
            side=(side-axis*side.dot(axis)).normalized()
            alt=axis.cross(side)
            def rib(a):
                w=ctrl[k][3]*(1+.113*sin(4*a+k*.51)+.051*cos(7*a-k*.42))
                return pt+(cos(a)*side+sin(a)*alt)*w
            rings.append([rib(tau*s/n)for s in range(n)])
        if detail:
            # 端部支撑环避免细分收短，把原本相接的枝叉拉开。
            start=[v.lerp(w,.019) for v,w in zip(rings[0],rings[1])]
            end=[v.lerp(w,.982) for v,w in zip(rings[-2],rings[-1])]
            rings.insert(1,start)
            rings.insert(len(rings)-1,end)
        o=loft('Tree_Bole' if i==0 else 'Tree_Limb_%02d'%i,rings,'bark',0,True)
        if detail:
            subdiv(o,2 if i==0 else 1)
            # 木纹仅保留主根和大杈的两侧起脊。
            if i==0 or i==40:
                for u in range(0,n,3):
                    ridge=[pt.lerp(loop[(u+1)%n],.935) for pt,loop in zip(pts,[rings[0],*rings[2:-2],rings[-1]])]
                    radii=[c[3]*(.02 if k in (0,len(pts)-1) else .09)for k,c in enumerate(ctrl)]
                    subdiv(sweep('Tree_Flute',ridge,radii,'root',8),2)
    group('Arbor')
    if detail:
        for k in range(9):
            a=tau*k/9
            d=V((cos(a),sin(a),0))
            pts=[point(0,0,1.02)+.14*d,point(0,0,.679)+.292*d,point(0,0,.46)+.523*d,point(0,0,.344)+d*(.848+.2*cos(4*a)),point(0,0,.316)+d*1.44]
            subdiv(sweep('Tree_Foot',pts,[.079,.118,.132,.074,.015],'bark',10),2)
def templates():
    group('Envelope')
    for k,(centre,w,d,h,yaw,ph) in enumerate(ctl['冠幅']):
        rings=[]
        for f,z in [(.073,-.5),(.64,-.34),(1,.04),(.754,.33),(.028,.57)]:
            ring0=[]
            for i in range(16):
                a=tau*i/16
                x,y=f*w*(1+.13*sin(3*a+ph))*cos(a),f*d*(1+.08*cos(5*a-ph))*sin(a)
                ring0.append(point(centre[0]+x*cos(yaw)-y*sin(yaw),centre[1]+x*sin(yaw)+y*cos(yaw),centre[2]+h*z))
            rings.append(ring0)
        loft('Crown_Envelope_%02d'%k,rings,'juniper',0,True)
def cameras():
    look('TreeHero',(1.304,9.006,3.424),(12,25,5.934),27)
    look('TreeFace',(-3,5,6.29),(12,25,6.29),ortho=23.4)
    look('TreeEnd',(32,10,6.29),(12,25,6.29),ortho=23.4)
    look('TreeBase',(6.71,20.71,1.62),(11.36,24.03,.96),29)
    look('Seat',(8.945,22.248,1.21),(10.145,23.696,.46),38)
    look('Branch',(7.54,21.61,2.16),(11.836,24.515,3.534),38)
    look('Leaves',(9.556,21.223,5.266),(10.167,22.98,5.228),35)
    look('Overtree',(-3,14,20),(12,25,6.82),28)
def studio_tree():
    for o in bpy.data.collections['01_Studio'].objects:
        if o.type=='LIGHT':o.hide_render=True
    g=bpy.data.objects['Studio_Ground']
    g.data.transform(Matrix.Translation((12,25,0))@Matrix.Diagonal((2.3,2.3,3,1))@Matrix.Translation((16,-16,0)))
    group('Tree_Studio')
    light('Tree_Key',(1,18,19),(12,25,3),8723,7,(1,.893,.653))
    light('Tree_Edge',(15,29,13),(12,25,5),5187,6,(1,.771,.528))
    light('Tree_Sky',(20,17,9),(12,25,4),2480,7,(.61,.83,1))
def build(detail=False):
    palette_tree()
    basin(detail)
    main_stem(detail)
    if detail:
        weld()
        leaves()
    else:templates()

def weld():
    """在独立网格上融合粗枝。控制环仍保留在不参与出图的枝干集合。"""
    controls=bpy.data.collections['Arbor']
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    v=[];fs=[]
    for o in controls.objects:
        ev=o.evaluated_get(dg)
        m=ev.to_mesh()
        z=len(v)
        v.extend(ev.matrix_world@pt.co for pt in m.vertices)
        fs.extend(tuple(i+z for i in p.vertices)for p in m.polygons)
        ev.to_mesh_clear()
    controls.name='Arbor_Profiles'
    controls.hide_render=True
    controls.hide_viewport=True
    group('Arbor')
    o=build_batch('Tree_Sapwood',v,fs,['bark'])
    bpy.context.view_layer.objects.active=o
    o.select_set(True)
    o.data.remesh_voxel_size=.014
    o.data.remesh_voxel_adaptivity=.16
    bpy.ops.object.voxel_remesh()
    o.select_set(False)
    for p in o.data.polygons:p.use_smooth=True
    s=o.modifiers.new('Junction','SMOOTH')
    s.factor=.82
    s.iterations=5
    o['source']='Arbor_Profiles'
    o['upper_fork']=[.37,.18,3.74]
def build_batch(name,verts,faces,mats,indices=None):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    for material in mats:data.materials.append(M[material])
    o=obj(name,data)
    if indices is not None:data.polygons.foreach_set('material_index',indices)
    data.update()
    return o

def leaves():
    """木质梢、细枝、叶轴、叶片按同一套承力路径放样，保留枝间天空，不以球面填空。"""
    rng=random.Random(4387)
    rand=rng.uniform
    group('Arbor')
    wood=[];bark=[]
    def twig(a,b,w,t):
        n=5
        u=(b-a).normalized()
        v=u.orthogonal().normalized()
        alt=u.cross(v)
        k=len(wood)
        for pt,r in [(a,w),(b,t)]:
            wood.extend([pt+r*(cos(tau*i/n)*v+sin(tau*i/n)*alt) for i in range(n)])
        bark.append(tuple(k+i for i in reversed(range(n))))
        bark.append(tuple(k+n+i for i in range(n)))
        for i in range(n):
            j=(i+1)%n
            bark.append((k+i,k+j,k+j+n,k+i+n))
    crowns=[]
    colors=['ivy','bay','juniper','lime','sprout']
    def blade(pt,axis,side,length,w,color,verts,faces,indices):
        # 叶脉略高，两翼下垂，中心叶柄在原位。
        k=len(verts)
        p=pt+axis*length*.38
        t=pt+axis*length*.74
        end=pt+axis*length-Z*(length*.132)
        verts.extend([pt,p-side*w-Z*w*.36,p,t-side*.74*w-Z*w*.43,t-Z*(length*.037),end,t+side*.74*w-Z*w*.43,p+side*w-Z*w*.36])
        for a,b,c in [(0,1,2),(1,3,2),(2,3,4),(4,3,5),(4,5,6),(2,4,6),(2,6,7),(0,2,7)]:
            faces.append((k+a,k+b,k+c));indices.append(color)
    ends=[point(*ctrl[-1]) for ctrl in ctl['枝干']]
    for i,(center,rx,ry,h,yaw,phase) in enumerate(ctl['冠幅']):
        c=point(*center)
        start=min(ends,key=lambda p:(c-p).length)
        primary=max(9,int(17*rx*ry))
        verts=[];faces=[];indices=[]
        for j in range(primary):
            a=phase+j*2.399963
            depth=math.sqrt((j+.6)/primary)*rand(.76,1.06)
            x=rx*cos(a)*depth
            y=ry*sin(a)*depth
            z=h*(.22-.43*depth**2+rand(-.18,.24))
            end=point(center[0]+x*cos(yaw)-y*sin(yaw),center[1]+x*sin(yaw)+y*cos(yaw),center[2]+z)
            core=start.lerp(end,.53)+V((.049*sin(j),.04*cos(j),-.098*depth))
            twig(start,core,.022,.012)
            twig(core,end,.012,.004)
            for k in range(6):
                a=yaw+j*1.78+k*2.39996
                axis=V((cos(a),sin(a),rand(-.38,1.18))).normalized()
                mid=core.lerp(end,.25+.75*k/5)
                tip=mid+axis*rand(.199,.374)
                twig(mid,tip,.006,.0018)
                for q in range(10):
                    f=(q+.4)/10
                    node=mid.lerp(tip,f)
                    theta=a+(1 if q%2 else -1)*rand(.52,1.48)
                    vec=V((cos(theta),sin(theta),rand(-.81,.87))).normalized()
                    side=(Z.cross(vec)+Z*rand(-.54,.54)).normalized()
                    color=rng.choices([0,1,2,3,4],weights=[21,35,22,13,9] if node.z<c.z else [9,28,17,28,18])[0]
                    size=rand(.103,.205)
                    blade(node,vec,side,size,size*rand(.132,.269),color,verts,faces,indices)
        crowns.append((verts,faces,indices))
    # 最高一片的叶尖限制到 12.4，不缩放树干和低杈。
    top=max(p.z for vs,fs,indices in crowns for p in vs)
    def crown_limit(q):
        if q.z>11.69:q.z=11.69+(q.z-11.69)*.71/(top-11.69)
        return q
    build_batch('Tree_Twigs',[crown_limit(p.copy())for p in wood],bark,['bark'])
    group('Foliage')
    for i,(vs,fs,idx)in enumerate(crowns):
        ob=build_batch('Tree_Spray_%02d'%i,[crown_limit(p.copy())for p in vs],fs,colors,idx)
        ob['cluster']=i
        ob['leaf_count']=len(idx)//8
        ob['surface']='薄叶双面。根与梗共同受微风驱动。'
    group('Basin')
    vs=[];fs=[];idx=[]
    for j in range(238):
        a=j*2.39996
        radius=.65+1.49*math.sqrt((.2+j)/238)
        base=V((12+radius*cos(a),25+radius*sin(a),.333))
        s=rand(.16,.411)
        for k in range(16):
            theta=2.39996*k+a
            vec=V((cos(theta),sin(theta),rand(.47,2.73))).normalized()
            side=Z.cross(vec).normalized()
            blade(base,vec,side,s*rand(.7,1.2),s*rand(.061,.134),rng.choice([0,1,1,2,2,3]),vs,fs,idx)
    build_batch('Basin_Ferns',vs,fs,colors,idx)
