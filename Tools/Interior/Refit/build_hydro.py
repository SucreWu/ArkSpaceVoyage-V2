"""D08 首格制作。模型按米定义，导出时转成厘米，以槽心或苗根作为原点。"""
import json
import math
import os
import random
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = Path(os.environ["ARK_REFIT_ART"])
MESH = HERE / "Meshes"
MAPS = HERE / "Bake"
for directory in (MESH, MAPS):
    directory.mkdir(exist_ok=True)
TAU = math.tau
sin, cos = math.sin, math.cos
CLAMP = lambda value: min(1.,max(0.,value))
# 将相似质感归并成连续色块，纹理坐标使用左上角像素。
FIELDS = {
    "leaf0":(0,0,224,544), "leaf1":(224,0,448,544), "leaf2":(448,0,672,544),
    "stem":(672,0,752,544),
    "ceramic":(752,0,888,136), "steel":(888,0,1024,136),
    "enamel":(752,136,888,272), "rubber":(888,136,1024,272),
    "brass":(752,272,888,408), "clay":(888,272,1024,408),
    "supply":(752,408,888,544), "return":(888,408,1024,544),
    "panel":(0,544,1024,672), "wet":(0,672,1024,776),
    "rail":(0,776,1024,864), "porcelain":(0,864,1024,944),
    "milk":(0,944,768,1024), "mint":(768,944,896,1024), "gold":(896,944,1024,1024)
}
# 每个栽培杯的根位、生长阶段、绕轴方向及缩放。前排中间为展开和成熟株。
PLACES=[
    ( .96,-.22,1, 27,.93), (.48,-.22,2,125,.88), (0,-.22,2,-22,1.06),
    (-.48,-.22,1, 82,1.04),(-.96,-.22,0,162,1.15),
    ( .96, .22,0, 5,1.12), (.48,.22,1,-31,1.07),(0,.22,-1,0,1),
    (-.48, .22,2, 66,1.0),(-.96,.22,2,-94,.88)]
NAMES=["Sprout", "Leaf", "Heart", "Tray"]


def uv(field,u,v):
    x,y,r,b=FIELDS[field]
    p=9 if field.startswith("leaf") else 10
    return ((x+p+(r-x-2*p)*CLAMP(u))/1024, 1-(b-p-(b-y-2*p)*CLAMP(v))/1024)


def turn(a,b):
    return Vector((cos(a),sin(a),b))


class Model:
    def __init__(self):
        self.verts=[]
        self.faces=[]
        self.fields=[]
        self.coords=[]
        self.smooth=[]
        self.weld={}

    def vertex(self,p):
        key=tuple(round(float(v),7) for v in p)
        if key not in self.weld:
            self.weld[key]=len(self.verts)
            self.verts.append(key)
        return self.weld[key]

    def face(self,points,field,coords=None,soft=False,reference=None):
        ids=[self.vertex(p) for p in points]
        if len(set(ids))<len(ids):
            raise ValueError(("重复顶点",field,ids))
        if coords is None:
            coords=[(0,0),(1,0),(1,1),(0,1)] if len(ids)==4 else [(.5+.47*cos(TAU*i/len(ids)),.5+.47*sin(TAU*i/len(ids))) for i in range(len(ids))]
        if reference is not None:
            a,b,c=(Vector(p) for p in points[:3])
            if (b-a).cross(c-a).dot(Vector(reference)) < 0:
                ids=ids[::-1]
                coords=coords[::-1]
        self.faces.append(ids)
        self.fields.append(field)
        self.smooth.append(soft)
        self.coords.append([uv(field,*p) for p in coords])

    def box(self,center,size,field,edge=0,faceplate=None,rot=0):
        # 截面的倒角沿长边连续，宽窄高光由几何决定。
        x,y,z=[v*.5 for v in size]
        e=min(edge,.85*y,.85*z)
        section=[(-y,-z),(y,-z),(y,z),(-y,z)]
        if e>0:
            section=[(-y+e,-z),(y-e,-z),(y,-z+e),(y,z-e),(y-e,z),(-y+e,z),(-y,z-e),(-y,-z+e)]
        def make(s):
            return [(center[0]+s*x*cos(rot)-a*sin(rot),center[1]+s*x*sin(rot)+a*cos(rot),center[2]+b) for a,b in section]
        left,right=make(-1),make(1)
        self.face(left[::-1],field)
        self.face(right,field)
        for i,(a,b) in enumerate(section):
            j=(i+1)%len(section)
            outer=faceplate if faceplate and abs(a)==y and section[j][0]==a else field
            coords=[(0,0),(1,0),(1,1),(0,1)] if a>0 else [(1,0),(0,0),(0,1),(1,1)]
            if section[j][1] < b:
                coords=[(u,1-v) for u,v in coords]
            self.face([left[i],right[i],right[j],left[j]],outer,coords,
                      reference=(-sin(rot)*(section[j][1]-b), cos(rot)*(section[j][1]-b),a-section[j][0]))

    def tube(self,a,b,r,field,n=10,cap=True,soft=True):
        a,b=Vector(a),Vector(b)
        axis=(b-a).normalized()
        u=axis.orthogonal().normalized()
        v=axis.cross(u)
        ring=[r*(u*cos(i*TAU/n)+v*sin(i*TAU/n)) for i in range(n)]
        if cap:
            self.face([a+d for d in ring[::-1]],field)
            self.face([b+d for d in ring],field)
        for i in range(n):
            j=(i+1)%n
            self.face([a+ring[i],a+ring[j],b+ring[j],b+ring[i]],field,
                      [(i/n,0),((i+1)/n,0),((i+1)/n,1),(i/n,1)],soft)

    def spin(self,x,y,profile,n):
        # 环切截面从外缘向中心走，最后一段沉入槽内。
        def ring(radius,height):
            return [(x+radius*cos(i*TAU/n),y+radius*sin(i*TAU/n),height) for i in range(n)]
        last=None
        for radius,z,field in profile:
            cur=ring(radius,z)
            if last is not None:
                for i in range(n):
                    j=(i+1)%n
                    if radius<=0:
                        self.face([last[i],last[j],cur[i]],field,[(0,0),(1,0),(.5,1)])
                    else:
                        self.face([last[i],last[j],cur[j],cur[i]],field,
                                  [(i/n,0),((i+1)/n,0),((i+1)/n,1),(i/n,1)])
            last=cur


def ivy(stage,lod):
    """按同一螺旋序列生成叶片。每片的正背主脉分离、轮廓相接，保留真实折面。"""
    g=Model()
    seed=random.Random(7719+stage)
    capacity=[5,8,10][stage]
    tier_scale=[.455,.764,1.0][stage]
    for i in range(capacity):
        a=2.399963*i+.38*stage+seed.uniform(-.19,.19)
        frac=(i+.5)/capacity
        reach=(.251-.211*frac**1.83)*tier_scale*seed.uniform(.89,1.04)*[1.27,1.08,1.0][stage]
        length=(.083+.325*frac**.91)*tier_scale*seed.uniform(.88,1.03)*[.86,.96,1.0][stage]
        curl=(.174-.085*frac)*tier_scale*seed.uniform(.84,1.11)
        width=(.096-.037*frac**1.6)*tier_scale*seed.uniform(.80,1.09)*[1.10,.9,1.][stage]
        skew=seed.uniform(-.28,.28)
        twist=seed.uniform(-.38,.38)
        phase=seed.random()*TAU
        if lod==1 and i not in ([0,1,2,4] if stage==0 else [0,1,2,3,5,7] if stage==1 else [0,1,2,3,4,5,7,9]):
            continue
        if lod==2 and i not in ([0,1,2,4] if stage==0 else [0,1,2,6] if stage==1 else [0,1,2,7]):
            continue
        forward=turn(a,0)
        across=turn(a+math.pi*.5,0)
        up=Vector((0,0,1))
        def center(s):
            # 外层叶舒展下垂，成熟株的心叶从三分之二处向心回卷。
            inward=.027*frac**3*tier_scale*stage*s**5
            return (forward * (reach*(.19*s+.81*s**1.43)-inward)+
                    across * reach*skew*s*s + up*(length*s+curl*sin(math.pi*s)*(.65+.35*s)))
        intro=.096 if lod==0 else .013
        if lod==0:
            g.tube(up*(-.004),center(intro+.008),.0046*tier_scale,"stem",4,True,False)
        steps=[7,3,2][lod]
        leaf="leaf2" if frac>.68 else "leaf1" if frac>.28 else "leaf0"
        base=center(intro)
        tip=center(1)
        rings=[]
        for q in range(1,steps):
            t=q/steps
            s=intro+(1-intro)*t
            core=center(s)
            normal=across.cross(center(s-.01)-center(s+.01)).normalized()
            w=width*(sin(math.pi*(t**1.32))**.55)*(.71+.36*t)
            lift=w*(.15+.10*sin(t*math.pi)+.19*frac*frac)
            row=[]
            for side in (-1,1):
                scallop=.955+.093*cos(17*t+phase+side)
                wave=twist*t*side+.155*sin(t*17+phase+side)
                p=core+across*(w*side*scallop)+normal*(lift+w*wave)
                row.append(p)
            rings.append((row[0],core,row[1],normal))
        # 正反两组三角形共享叶缘；把法线保留在叶柄和顶点之间，远处保持闭合外形。
        for side in (1,-1):
            prev=[]
            for q,(l,m,r,n) in enumerate(rings,1):
                t=q/steps
                row=[l,m+n*(.0019*side*tier_scale),r]
                for k in (0,1):
                    u=k*.5
                    if not prev:
                        p=[base,row[k+1],row[k]]
                        tex=[(.5,0),(u+.5,t),(u,t)]
                    else:
                        p=[prev[k],prev[k+1],row[k+1],row[k]]
                        tex=[(u,t-1/steps),(u+.5,t-1/steps),(u+.5,t),(u,t)]
                    if side==1:
                        p,tex=p[::-1],tex[::-1]
                    g.face(p,leaf,tex)
                    if q==steps-1:
                        p=[row[k],row[k+1],tip]
                        tex=[(u,t),(u+.5,t),(.5,1)]
                        if side==1:
                            p,tex=p[::-1],tex[::-1]
                        g.face(p,leaf,tex)
                prev=row
    if lod<2:
        g.tube((0,0,-.014),(0,0,.040*tier_scale),.012*tier_scale,"stem",6 if lod==0 else 4)
    return g


def basin(lod):
    g=Model()
    near=lod==0
    mid=lod<2
    sides=[12,8,6][lod]
    # 白釉承力框、下层线束槽和浅池。杯座随槽底向回水端缓降。
    g.box((0,0,-.028),(2.70,1.016,.124),"ceramic",.021 if mid else 0,"panel")
    g.box((0,0,-.087),(2.57,.96,.027),"enamel",.007 if near else 0)
    g.box((0,0,.043),(2.47,.921,.025),"wet")
    for s in (-1,1):
        y=.514*s
        g.box((0,y,.051),(2.58,.044,.073),"ceramic",.009 if mid else 0,"porcelain")
        g.box((0,.541*s,.011),(2.38,.022,.049),"enamel",.005 if near else 0,"rail")
        if mid:
            g.box((0,.481*s,.061),(2.37,.021,.034),"steel",.003 if near else 0)
            g.box((0,.548*s,-.024),(2.37,.015,.012),"rubber")
            g.box((.874,.555*s,.010),(.232,.009,.012),"mint")
        if near:
            for x in (-1.06,-.45,.45,1.06):
                g.box((x,.544*s,-.03),(.064,.025,.102),"steel",.009)
                g.box((x,.559*s,-.018),(.036,.009,.033),"enamel",.004)
                g.tube((x,.560*s,-.049),(x,.565*s,-.049),.009,"brass",6,True,False)
        g.box((1.16*s,0,.064),(.068,.90,.048),"enamel",.009 if near else 0)
    # 实体浅池底板；供水口在正 X 端，回水口在负 X 端。
    def z(x):
        return .071+.009*x
    pts=[(-1.139,-.457),(1.139,-.457),(1.139,.457),(-1.139,.457)]
    g.face([(x,y,z(x)) for x,y in pts],"wet",[(0,0),(1,0),(1,1),(0,1)])
    if mid:
        for i, (x,y) in enumerate(pts):
            x1,y1=pts[(i+1)%4]
            g.face([(x,y,.055),(x1,y1,.055),(x1,y1,z(x1)),(x,y,z(x))],"wet")
    for ix,(x,y,stage,_,_) in enumerate(PLACES):
        h=z(x)
        if near:
            profile=[(.145,h-.003,"wet"),(.14,h+.014,"rubber"),(.128,h+.026,"steel"),
                     (.118,h+.058,"enamel"),(.12,h+.067,"ceramic"),(.112,h+.073,"ceramic"),
                     (.089,h+.073,"porcelain"),(.084,h+.065,"enamel"),
                     (.077,h+(.018 if stage<0 else .057),"rubber"),(0,h+(.018 if stage<0 else .06),"rubber" if stage<0 else "clay")]
        elif mid:
            profile=[(.135,h-.008,"rubber"),(.113,h+.069,"enamel"),(.084,h+.069,"ceramic"),
                     (0,h+.055,"clay" if stage>=0 else "rubber")]
        else:
            profile=[(.133,h-.004,"rubber"),(.106,h+.071,"enamel"),(0,h+.068,"ceramic")]
        g.spin(x,y,profile,sides)
        if near:
            for angle in (0,math.pi):
                g.box((x+.111*cos(angle),y,h+.066),(.048,.052,.014),"supply" if ix%3==1 else "enamel",.004)
    # 原有立柱与下层灯不改。灯体定在净空内侧，前后挡光眉及一对吊挂插头与灯下沿分层。
    g.box((0,0,.729),(2.45,.774,.058),"enamel",.012 if mid else 0)
    for s in (-1,1):
        g.box((0,s*.256,.694),(2.31,.139,.025),"milk",.007 if mid else 0)
        g.box((0,s*.356,.687),(2.39,.04,.055),"steel",.009 if near else 0)
        if mid:
            g.box((0,s*.16,.699),(2.31,.02,.023),"brass")
        g.box((s*1.206,0,.715),(.10,.871,.07),"steel",.012 if mid else 0)
        if near:
            for t in (-1,1):
                g.box((s*1.245,t*.438,.732),(.105,.095,.054),"enamel",.008)
                g.tube((s*1.24,t*.30,.686),(s*1.24,t*.48,.686),.027,"brass",8)
    # 不穿过下层承力板。给水和回水分别贴两侧立柱外沿绕到底部泵盖，接头处才出现湿痕。
    for sign in (-1,1):
        supply=sign==1
        col="supply" if supply else "return"
        x=sign*1.418
        y=-.245
        h=.10 if supply else .064
        r=.032 if supply else .043
        g.box((sign*1.245,y,h-.052),(.17,.26,.172 if supply else .211),"enamel",.018 if mid else 0)
        if mid:
            g.box((sign*1.245,y,h+.033),(.17,.26,.042),col,.008 if near else 0)
            g.box((sign*1.19,y,h-.002),(.17,.116,.047),"steel")
        path=[(sign*1.268,y,h),(sign*1.374,y,h),(x,y,h-.042),(x,y,-1.043),
              (x-sign*.051,y,-1.102),(sign*1.158,y,-1.102),(sign*1.158,-.13,-1.102)]
        if lod==2:
            path=[path[0],(x,y,h),(x,y,-1.102),path[-1]]
        for i,(a,b) in enumerate(zip(path,path[1:])):
            axis=(Vector(b)-Vector(a)).normalized()
            g.tube(Vector(a)-axis*.011,Vector(b)+axis*.011,r,"steel" if near and i in (1,3) else col, sides,False)
        if mid:
            for z0 in ((-.037,-.154,-.811,-.983) if near else (-.082,-.833)):
                g.tube((x,y,z0-.038),(x,y,z0+.038),r+.013,"brass" if z0>-.10 else "steel",sides,True,False)
            g.box((sign*1.352,y,-.811),(.19,.101,.051),"enamel")
            g.tube((sign*1.15,0,-1.035),(sign*1.15,0,-.925),.206,"steel",sides)
            if near:
                # 手拧检修盘与四个紧固点贴在底泵外侧，给水箭头朝上、回水箭头朝下。
                ax=sign*1.145
                g.tube((ax,-.117,-1.146),(ax,-.218,-1.146),.123,"steel",12)
                g.tube((ax,-.217,-1.146),(ax,-.233,-1.146),.092,col,12)
                g.tube((ax,-.232,-1.146),(ax,-.244,-1.146),.052,"enamel",8)
                g.box((ax,-.249,-1.146),(.052,.014,.013),"brass")
                for j in range(4):
                    d=.075*cos(j*math.pi*.5+.785)
                    e=.075*sin(j*math.pi*.5+.785)
                    g.tube((ax+d,-.232,-1.146+e),(ax+d,-.24,-1.146+e),.009,"steel",6,True,False)
                g.box((x,y-r,-.539),(.076,.018,.161),"enamel",.004)
                symbol="mint" if supply else "gold"
                a=-.539+.022*sign
                b=y-r-.01
                g.face([(x-.023,b,a-.01*sign),(x+.023,b,a-.01*sign),(x,b,a+.027*sign)],symbol,reference=(0,-1,0))
                g.box((x,b,-.539-.017*sign),(.012,.0024,.06),symbol)
                g.tube((x,y,-.38),(x,y,-.35),r+.004,"mint" if supply else "gold",sides)
                g.tube((x,y,-.418),(x,y,-.403),r+.004,"ceramic",sides)
                g.tube((x,y,-.26),(x,y,-.19),r+.0015,"wet",sides)
                for i in range(3):
                    g.box((sign*1.331,y-.065+.065*i,h-.049),(.01,.028,.061),"rubber",.004)
    return g


def lighting(g,name):
    """实体网格离线射线求遮蔽和灯下可见度，给每个顶点的第二套坐标，并累计图集烘焙样本。"""
    bvh=BVHTree.FromPolygons(g.verts,g.faces)
    normals=[]
    for ids in g.faces:
        a,b,c=[Vector(g.verts[i]) for i in ids[:3]]
        n=(b-a).cross(c-a).normalized()
        if n.length<.9:
            raise ValueError(("发现无面积表面",name,ids))
        normals.append(n)
    lights=[Vector((x,y,.681 if name=="Tray" else .55)) for y in (-.24,.24) for x in (-.82,0,.82)]
    depth=.32 if name=="Tray" else .14
    quality=28 if name=="Tray" else 44
    samples=[(math.sqrt((i+.5)/quality)*cos(i*2.39996),math.sqrt((i+.5)/quality)*sin(i*2.39996),
              math.sqrt(1-(i+.5)/quality)) for i in range(quality)]
    unique={}
    shading=[]
    for ids,n,field,coords in zip(g.faces,normals,g.fields,g.coords):
        u=n.orthogonal().normalized()
        v=n.cross(u)
        rays=[u*i+v*j+n*k for i,j,k in samples]
        perface=[]
        for idx,(a,b) in zip(ids,coords):
            key=(idx,tuple(round(x,2) for x in n))
            if key not in unique:
                start=Vector(g.verts[idx])+n*.00055
                hits=[bvh.ray_cast(start,r,depth)[3] for r in rays]
                occ=1-sum((1-t/depth)**1.2 for t in hits if t is not None)/quality
                lux=0
                for lamp in lights:
                    vec=lamp-start
                    le=vec.length
                    vec.normalize()
                    if vec.dot(n)>0 and bvh.ray_cast(start,vec,max(.001,le-.005))[3] is None:
                        lux+=max(0,n.dot(vec))/(1+1.9*le*le)
                unique[key]=(max(.18,occ),CLAMP(lux*.52))
            ao,lux=unique[key]
            perface.append((ao,1-lux))
            BAKED.append((a,1-b,ao,lux))
        shading.append(perface)
    return shading


def create(g,name,lod,mat):
    ident="SM_Hydro"+name+"_L"+str(lod)
    baked=lighting(g,name)
    data=bpy.data.meshes.new(ident)
    data.from_pydata([(x*100,-y*100,z*100) for x,y,z in g.verts],[],[p[::-1] for p in g.faces])
    data.materials.append(mat)
    if data.validate(verbose=True):
        raise ValueError("网格自检出现修正 "+ident)
    data.update()
    tex=data.uv_layers.new(name="UVMap")
    light=data.uv_layers.new(name="Bake")
    for p,uvs,ambient,smooth in zip(data.polygons,g.coords,baked,g.smooth):
        p.use_smooth=smooth
        for at,t,l in zip(p.loop_indices,uvs[::-1],ambient[::-1]):
            tex.data[at].uv=t
            light.data[at].uv=l
    tex.active_render=True
    data.uv_layers.active_index=0
    data.calc_loop_triangles()
    t=len(data.loop_triangles)
    bad=sum(1 for tri in data.loop_triangles if tri.area<.000001)
    if bad:
        raise ValueError((ident,"三角面退化",bad))
    pos=np.asarray(g.verts)
    obj=bpy.data.objects.new(ident,data)
    bpy.context.collection.objects.link(obj)
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    f=MESH/(ident+".fbx")
    bpy.ops.export_scene.fbx(filepath=str(f),use_selection=True,object_types={"MESH"},apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",use_space_transform=True,axis_forward="-Y",axis_up="Z",mesh_smooth_type="FACE",
        use_mesh_modifiers=False,use_triangles=True,use_tspace=False,add_leaf_bones=False,bake_anim=False,
        path_mode="STRIP",use_custom_props=False)
    obj.select_set(False)
    record={"文件":f.name,"三角形":t,"点":len(g.verts),"原点":"槽心" if name=="Tray" else "栽培杯根颈",
            "最小米":pos.min(axis=0).tolist(),"最大米":pos.max(axis=0).tolist(),"UV通道":2,"材质槽":1}
    return obj,record


def make_collection():
    global BAKED
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=.01
    bpy.context.preferences.filepaths.save_version=0
    mat=bpy.data.materials.new("HydroAtlas")
    mat.use_nodes=True
    cards={}
    data={}
    BAKED=[]
    for stage,name in enumerate(NAMES):
        entries=[]
        for lod in range(3):
            cnt=len(BAKED)
            obj,info=create(basin(lod) if stage==3 else ivy(stage,lod),name,lod,mat)
            if lod==0:
                cards[stage]=obj
            else:
                del BAKED[cnt:]
            obj.hide_render=True
            obj.hide_viewport=True
            entries.append(info)
        assert entries[0]["三角形"]>entries[1]["三角形"]>entries[2]["三角形"]
        if stage!=3:
            assert all(e["三角形"]<=limit for e,limit in zip(entries,(650,140,32)))
        data[name]=entries
    np.save(MAPS/"遮蔽射线.npy",np.asarray(BAKED,dtype=np.float32))
    cards[3].hide_render=False
    cards[3].hide_viewport=False
    spots=[]
    for k,(x,y,stage,angle,scale) in enumerate(PLACES):
        root=.129+.009*x
        spots.append({"x":x,"y":y,"z":round(root,6),"stage":stage,"yaw":angle,"scale":scale})
        if stage==-1:
            continue
        p=cards[stage].copy()
        p.name="定植_"+str(k+1)
        p.hide_render=p.hide_viewport=False
        bpy.context.collection.objects.link(p)
        p.location=(100*x,-100*y,root*100)
        p.rotation_euler[2]=-math.radians(angle)
        p.scale=(scale,)*3
        assert root+data[NAMES[stage]][0]["最大米"][2]*scale<.65
    scene["工艺"]="食用叶菜潮汐浅槽 · 入口右首中格 · 供液位于正 X 端，负 X 回流"
    scene["图集"]="1024 像素，UV0 共用表面，UV1 保存由本模型烘焙的可见比例与灯条覆盖"
    (HERE/"单格.json").write_text(json.dumps({"网格":data,"杯位":spots,"图集":FIELDS,"离线样本":len(BAKED),
        "来源":"本项目原创几何与参数材质，Blender 4.5.16 手工定义剖面、叶序与控点。无第三方模型或纹理。"},ensure_ascii=False,indent=2),encoding="utf-8")
    print("模型三角形",{k:[r["三角形"] for r in vs] for k,vs in data.items()})
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/"D08_Hydro.blend"),compress=True)


if __name__=="__main__":
    make_collection()
