"""从米制零件重建层界，保存 Blender 母版、可导入的 GLB 和 06 号泊位；--render 输出检验机位。"""

import importlib.util
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[4]
OUT = PROJECT / "ArtSource/Derived/M0/E04"
Z = Vector((0, 0, 1))
X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
RNG = random.Random(61304)


def mat(name, rgb, metal, rough, emission=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if emission:
        p.inputs["Emission Color"].default_value = (*rgb, 1)
        p.inputs["Emission Strength"].default_value = emission
    return m


def materials():
    return {k: mat(n, rgb, metal, rough, *strength) for k,n,rgb,metal,rough,*strength in (
        ("shell","M_Layer_Alloy",(.32,.335,.35),.54,.40),
        ("light","M_Layer_Pearl",(.49,.49,.465),.50,.39),
        ("mid","M_Layer_Grey",(.225,.245,.265),.64,.38),
        ("dark","M_LS_Gunmetal",(.062,.077,.088),.68,.38),
        ("edge","M_LS_MachinedEdge",(.42,.42,.395),.75,.31),
        ("void","M_LS_Cavity",(.012,.017,.023),.35,.49),
        ("brass","M_LS_FrameBronze",(.295,.18,.068),.65,.39),
        ("lamp","M_LS_HabitatAmber",(1,.53,.20),.1,.27,3.8),
        ("cool","M_LS_WorkLight",(.68,.82,.94),.04,.25,2.6),
        ("glass","M_LS_SmokeGlass",(.045,.079,.10),.51,.20),
        ("drive","M_LS_DriveCore",(.16,.48,1),.08,.20,7.2),
        ("drive_rim","M_LS_IonChannel",(.045,.145,.30),.50,.27,0.55),
        ("mirror","M_LS_SegmentedMirror",(.097,.035,.15),.93,.34),
    )}


class Part:
    def __init__(self):
        self.v, self.faces, self.slots, self.smooths, self.mats = [], [], [], [], []
        self.by_co = {}

    def face(self, points, material, smooth=False):
        idx = []
        for v in points:
            v = tuple(round(float(k),5) for k in v)
            if v not in self.by_co:
                self.by_co[v] = len(self.v)
                self.v.append(v)
            if not idx or idx[-1] != self.by_co[v]:
                idx.append(self.by_co[v])
        if idx and idx[0] == idx[-1]:
            idx.pop()
        if len(set(idx)) < 3:
            return
        if material not in self.mats:
            self.mats.append(material)
        self.faces.append(idx)
        self.slots.append(self.mats.index(material))
        self.smooths.append(bool(smooth))

    def solid(self, low, high, top, side, bottom=None):
        self.face(high,top)
        self.face(list(reversed(low)),bottom or side)
        self.join(low,high,side)

    def join(self, low, high, material):
        for i in range(len(low)):
            j=(i+1)%len(low)
            self.face([low[i],low[j],high[j],high[i]],material)

    def box(self, center, along, out, length, width, height, material):
        center,along,out = Vector(center),Vector(along),Vector(out)
        if along.cross(out).z < 0:
            out = -out
        low = [center + along*(a*length/2) + out*(b*width/2) - Z*height/2 for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
        self.solid(low,[v+Z*height for v in low],material,material)

    def beam(self, a, b, radius, material, sides=6):
        a,b=Vector(a),Vector(b)
        d=(b-a).normalized()
        t=d.cross(Z if abs(d.z)<.8 else Y).normalized()
        u=d.cross(t)
        offsets=[radius*(t*math.cos(math.tau*i/sides)+u*math.sin(math.tau*i/sides)) for i in range(sides)]
        self.solid([a+off for off in offsets],[b+off for off in offsets],material,material)

    def finish(self,name):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.faces)
        for material in self.mats:
            mesh.materials.append(material)
        mesh.polygons.foreach_set("material_index",self.slots)
        mesh.polygons.foreach_set("use_smooth",self.smooths)
        mesh.update()
        mesh.validate(verbose=False,clean_customdata=False)
        obj=bpy.data.objects.new(name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


def area(poly):
    return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,poly[1:]+poly[:1]))/2


def ccw(poly):
    return list(poly) if area(poly)>0 else list(reversed(poly))


def cross(a,b,p):
    return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])


def halfpoly(poly,a,b,keep_inside):
    if not poly:
        return []
    result=[]
    last=poly[-1]
    sd=cross(a,b,last)*(1 if keep_inside else -1)
    for pt in poly:
        d=cross(a,b,pt)*(1 if keep_inside else -1)
        if (d>=0)!=(sd>=0):
            f=sd/(sd-d)
            result.append((last[0]+(pt[0]-last[0])*f,last[1]+(pt[1]-last[1])*f))
        if d>=0:
            result.append(pt)
        last,sd=pt,d
    return result if len(result)>2 and abs(area(result))>.002 else []


def clip(poly,mask):
    for a,b in zip(mask,mask[1:]+mask[:1]):
        poly=halfpoly(poly,a,b,True)
        if not poly:
            break
    return poly


def subtract(poly,mask):
    if not clip(poly,mask):
        return [poly]
    pieces=[]
    for a,b in zip(mask,mask[1:]+mask[:1]):
        outside=halfpoly(poly,a,b,False)
        if outside:
            pieces.append(outside)
        poly=halfpoly(poly,a,b,True)
        if not poly:
            break
    return pieces


def scale(poly,f,center=(0,0)):
    return [(center[0]+(x-center[0])*f,center[1]+(y-center[1])*f) for x,y in poly]


def shaped(half):
    return ccw(half+[(-x,y) for x,y in reversed(half)])


def xyz(poly,z):
    return [Vector((x,y,z)) for x,y in poly]


def convex_pieces(poly):
    if all(cross(poly[i-1],poly[i],poly[(i+1)%len(poly)])>=-1e-5 for i in range(len(poly))):
        return [poly]
    from mathutils.geometry import tessellate_polygon
    return [ccw([poly[i] for i in tri]) for tri in tessellate_polygon([xyz(poly,0)])]


def window_poly(cx,cy,rx,ry,corner):
    return ccw([(cx+x,cy+y) for x,y in ((-rx+corner,-ry),(rx-corner,-ry),(rx,-ry+corner),
                (rx,ry-corner),(rx-corner,ry),(-rx+corner,ry),(-rx,ry-corner),(-rx,-ry+corner))])


HULL=shaped([(108,195),(192,151),(256,81),(282,67),(282,-78),(273,-92),(250,-94),
             (250,-124),(197,-168),(184,-168),(166,-198),(143,-208)])
# 中层在右前侧绕开主镜，尾肩朝机舱削入；顶层基本横向铺开，向尾偏置。
TIER2=ccw([(-187,47),(-166,68),(-91,76),(-65,69),(-54,58),(-25,58),(-8,78),
           (48,73),(71,60),(74,36),(90,16),(110,4),(127,4),(139,-6),(180,-11),
           (197,-5),(224,-23),(218,-65),(195,-72),(195,-97),(176,-108),(164,-153),
           (145,-153),(140,-178),(50,-178),(39,-169),(3,-169),(-7,-179),(-126,-177),
           (-141,-152),(-195,-142),(-199,-117),(-227,-101),(-227,-34),(-205,-16),(-205,14)])
TIER3=ccw([(-149,-26),(-124,-12),(-53,-10),(-36,-20),(-5,-20),(5,-7),
           (88,-9),(103,-22),(127,-25),(145,-42),(140,-63),(115,-66),(114,-80),
           (136,-86),(121,-107),(94,-114),(89,-144),(56,-151),(8,-148),(-4,-138),
           (-63,-138),(-78,-155),(-103,-148),(-109,-134),(-143,-130),(-149,-108),
           (-165,-100),(-165,-67),(-147,-61)])
MIRROR_CENTER=(159,53)
MIRROR_HOLE=scale(ccw([(88,35),(95,69),(119,102),(174,111),(212,96),(231,67),(227,32),(201,2),(155,-5),(113,3)]),1.14,MIRROR_CENTER)
TRENCHES=[ccw([(-100,82),(-83,83),(-61,101),(-53,130),(-51,147),(-63,144),(-79,119),(-95,103)]),
          ccw([(38,86),(50,83),(63,99),(73,132),(72,151),(60,147),(49,122),(42,102)])]
TOP_SLOT=ccw([(-37,-84),(-17,-88),(38,-82),(48,-77),(30,-72),(-23,-77)])


def crown_delta(x,y,level):
    # 舰桥中央仍为水平工作区。两侧承力肩、前庭及尾翼在不同位置各下降数米。
    def ramp(n):
        return max(0.,min(1.,n))
    mid=-4.2*ramp((x-.18*y-87)/37)-3.4*ramp((-x+.10*y-114)/37)
    high=-4.8*ramp((-x+.11*y-52)/39)-3.4*ramp((x+.19*y-46)/33)
    if level<=43:
        return mid*max(0.,(level-29)/14)
    return mid+(high-mid)*min(1.,(level-43)/12)


def skew_geometry(part):
    for i,(x,y,z) in enumerate(part.v):
        if z>29.1:
            part.v[i]=(x,y,z+crown_delta(x,y,z))


def plate_cells(pieces,level):
    # 顶板、阴影衬板和下表皮沿同一组折线分面。即使是百米整板，其三角化也不会使衬板穿上来。
    if level<=29:
        return pieces
    spans=[(1,-.18,87,124),(-1,.1,114,151)]
    if level>43:
        spans.extend([(-1,.11,52,91),(1,.19,46,79)])
    cells=pieces
    for dx,dy,lo,hi in spans:
        for t in (lo,hi):
            px=t/dx
            a,b=(px,0),(px-dy*500,dx*500)
            cells=[p for cell in cells for side in (True,False) if (p:=halfpoly(cell,a,b,side))]
    return cells


class Region:
    def __init__(self,hull,holes):
        self.hull,self.holes=ccw(hull),[ccw(h) for h in holes]
        self.cells=convex_pieces(self.hull)
        self.cuts=[p for h in self.holes for p in convex_pieces(h)]
        xs,ys=zip(*hull)
        self.bounds=(min(xs),min(ys),max(xs),max(ys))

    def contains_xy(self,x,y,margin=0.):
        def inside(poly):
            result=False
            for a,b in zip(poly,poly[1:]+poly[:1]):
                if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
                    result=not result
            return result
        if not inside(self.hull) or any(inside(h) for h in self.holes):
            return False
        if margin:
            for p in [self.hull]+self.holes:
                for a,b in zip(p,p[1:]+p[:1]):
                    dx,dy=b[0]-a[0],b[1]-a[1]
                    t=max(0.,min(1.,((x-a[0])*dx+(y-a[1])*dy)/max(1e-7,dx*dx+dy*dy)))
                    if math.hypot(x-a[0]-t*dx,y-a[1]-t*dy)<margin:
                        return False
        return True

    def cut(self,poly):
        parts=[p for a in convex_pieces(ccw(poly)) for cell in self.cells if (p:=clip(a,cell))]
        for hole in self.cuts:
            parts=[part for p in parts for part in subtract(p,hole)]
        return parts


def deck(part,region,z,mats,spacing):
    # 以承力区分别排板。窄舷肩、宽主板和尾翼相交处折转，分缝不贯穿全舰。
    for piece in plate_cells(region.cut(region.hull),z):
        part.face(xyz(piece,z-.55),mats["mid"])
    rng=random.Random(int(z*971))
    bands=[-365,-183,-103,-28,76,160,236,365]
    for k,(left,right) in enumerate(zip(bands,bands[1:])):
        slope=(-.38,.22,.10,-.09,-.30,.34,.18)[k]
        drift=.09 if z==29 else -.07
        v=-270.
        while v<270:
            height=spacing*rng.uniform(1.22,2.52)
            width=right-left
            cuts=[left,right]
            if width>71 and rng.random()<.70:
                cuts.insert(1,left+width*rng.uniform(.34,.65))
            for start,end in zip(cuts,cuts[1:]):
                gap=.12
                def station(u,w):
                    y=w+slope*(u-left)
                    return (u+drift*y,y)
                corner=min((end-start)*.13,height*.28)*rng.uniform(.48,1.15)
                outline=ccw([station(start+gap,v+gap),station(end-gap,v+gap),
                    station(end-gap,v+height-corner),station(end-corner,v+height-gap),
                    station(start+gap,v+height-gap)])
                panel=rng.choices([mats["shell"],mats["light"],mats["mid"]],[79,13,8])[0]
                top=z+rng.uniform(-.035,.045)
                for p in plate_cells(region.cut(outline),z):
                    part.face(xyz(p,top),panel)
                # 被切下的转角采用相邻的窄锁板，不在三角剖分的内部边界制造假板缝。
                if corner>2:
                    key=ccw([station(end-gap,v+height-corner+.3),station(end-gap,v+height-gap),
                             station(end-corner+.3,v+height-gap)])
                    for p in plate_cells(region.cut(key),z):
                        part.face(xyz(p,top-.08),mats["mid"] if k in (1,5) else panel)
            v+=height


def plated_slope(part,ring1,z1,ring2,z2,mats,skip_tail=False):
    # 舷缘由斜面拼接而成，槽缝落在真正的装甲折面上。
    a1,a2=xyz(ring1,z1),xyz(ring2,z2)
    for i in range(len(a1)):
        j=(i+1)%len(a1)
        if skip_tail and (a1[i].y+a1[j].y)/2 < -194:
            continue
        a,b,c,d=a1[i],a1[j],a2[j],a2[i]
        part.face([a,b,c,d],mats["dark"])
        n=(b-a).cross(d-a).normalized()
        count=max(2,math.ceil((b-a).length/12))
        for k in range(count):
            f0,f1=(k+.022)/count,(k+.977)/count
            low0,low1=a.lerp(b,f0),a.lerp(b,f1)
            high0,high1=d.lerp(c,f0),d.lerp(c,f1)
            p=[low0.lerp(high0,.025),low1.lerp(high1,.025),low1.lerp(high1,.977),low0.lerp(high0,.977)]
            outer=[v+n*.28 for v in p]
            skin=RNG.choices([mats["shell"],mats["mid"],mats["light"]],[69,24,7])[0]
            if z1>=38 and (i%7 in (1,4) or i%5==0 and k/count>.52):
                skin=mats["dark"] if z2<math.ceil(z2) else mats["mid"]
            part.join(p,outer,mats["edge"])
            part.face(outer,skin)


def horizontal(part,poly,z,m,reverse=False):
    points=xyz(poly,z)
    part.face(list(reversed(points)) if reverse else points,m)


def hull(upper,lower,m):
    lo=scale(HULL,.88)
    lower_rim=scale(HULL,.995)
    horizontal(lower,lo,-32,m["mid"],True)
    plated_slope(lower,lo,-32,scale(HULL,.955),-20,m,True)
    plated_slope(lower,scale(HULL,.955),-20,lower_rim,-6,m,True)
    plated_slope(lower,lower_rim,-6,scale(HULL,.994),.8,m,True)
    horizontal(lower,scale(HULL,.994),.8,m["dark"])
    under=scale(HULL,.995)
    cover=[(x*.90,y*(.818 if y>0 else .926)) for x,y in HULL]
    for piece in Region(under,[MIRROR_HOLE]+TRENCHES).cut(under):
        horizontal(upper,piece,13.85,m["dark"],True)
    plated_slope(upper,under,13.85,HULL,16.5,m,True)
    plated_slope(upper,HULL,16.5,scale(HULL,.97),21.6,m,True)
    plated_slope(upper,scale(HULL,.97),21.6,cover,29,m,True)
    deck(upper,Region(cover,[scale(TIER2,.96),MIRROR_HOLE]+TRENCHES),29,m,25.0)
    return cover


SHOULDERS={
    29:[
        [(-8,158,25,26,.20),(-9,140,33,27,3.8),(-12,109,31,27,4.05),(-15,82,25,23,3.65),(-14,63,18,20,.44)],
        [(102,148,9,11,.35),(98,132,14,12,3.15),(87,108,14,13,3.50),(75,86,11,10,3.35),(69,69,7,7,.45)],
        [(-141,113,7,10,.35),(-132,104,21,15,2.9),(-119,90,23,12,4.4),(-107,77,18,8,.6)]],
    43:[
        [(-174,11,8,13,.5),(-146,20,16,23,3.0),(-106,26,19,20,5.0),(-75,21,18,12,2.8),(-53,15,11,7,.45)],
        [(197,-36,8,7,.4),(188,-48,13,12,3.0),(175,-69,18,13,5.5),(162,-90,12,9,2.8),(151,-104,7,6,.45)]],
    55:[
        [(-76,-118,9,9,.30),(-52,-115,16,19,2.2),(-17,-110,17,19,4.65),(33,-114,16,11,2.4),(61,-123,8,10,.35)],
        [(-143,-109,8,8,.38),(-130,-88,9,10,2.65),(-116,-66,11,9,2.90),(-102,-46,9,8,2.7),(-88,-25,5,7,.23)]]}


def shoulders(part,level,m):
    # 每组均从原甲板高度起坡后重新落回；脊线、压边和中间钢板共同构成一块承力整流肩。
    masks=[]
    for group,stations in enumerate(SHOULDERS[level]):
        rows=[]
        for i,(x,y,wl,wr,height) in enumerate(stations):
            p=stations[max(i-1,0)]
            q=stations[min(i+1,len(stations)-1)]
            across=Vector((q[1]-p[1],p[0]-q[0],0)).normalized()
            center=Vector((x,y,level))
            rows.append([center+across*off+Z*up for off,up in
                        ((-wl,.14),(-wl*.73,height*.96),(-wl*.17,height),(wr*.70,height*.97),(wr,.18))])
        shape=ccw([tuple(row[0].xy) for row in rows]+[tuple(row[-1].xy) for row in reversed(rows)])
        masks.append(shape)
        for i,(a,b) in enumerate(zip(rows,rows[1:])):
            for j in range(4):
                # 同一大块冠面先形成有转折的横坡，再在少数跨内分板。
                shape=[a[j],a[j+1],b[j+1],b[j]]
                if (shape[1]-shape[0]).cross(shape[2]-shape[0]).z<0:
                    shape.reverse()
                center=sum(shape,Vector())/4
                skin=m["mid"] if j==0 and (group+i)%3==1 else m["light"] if j==2 and i%3==1 else m["shell"]
                plate=[v.lerp(center,.010)+Z*.12 for v in shape]
                part.face(plate,skin)
            if i in (1,2) and (group!=2 or i==1):
                # 端接肋沿肩的斜脊连续走两跨：托座包住板边，成对压条之间露出可检修的浅槽。
                j=1 if group%2==0 else 3
                start=a[j].lerp(b[j],.08)+Z*.29
                end=a[j].lerp(b[j],.92)+Z*.29
                along=(end-start).normalized()
                side=along.cross(Z).normalized()
                frame=[start+side*.98,start+along*1.25-side*1.48,end-along*.72-side*1.14,end+side*.74]
                if (frame[1]-frame[0]).cross(frame[2]-frame[0]).z<0: frame.reverse()
                part.solid(frame,[v+Z*.40 for v in frame],m["dark"],m["mid"])
                for offset in (-.75,.64):
                    part.beam(start+side*offset+along*1.5+Z*.59,end+side*offset-along*.8+Z*.59,.23,m["edge"],5)
                for t in ((.17,.74) if i==1 else (.34,)):
                    pos=start.lerp(end,t)+Z*.74
                    part.beam(pos-side*1.12,pos+side*1.00,.32,m["brass"] if t==.74 else m["mid"],4)
            for j in (0,-1):
                foot=[Vector((v.x,v.y,level+.04)) for v in (a[j],b[j])]
                edge=[foot[0],foot[1],b[j],a[j]]
                if j==0: edge.reverse()
                part.face(edge,m["mid"])
        for row in (rows[0],rows[-1]):
            for a,b in zip(row,row[1:]):
                wall=[(a.x,a.y,level+.04),(b.x,b.y,level+.04),b,a]
                part.face(wall if row is rows[0] else list(reversed(wall)),m["mid"])
    return masks


def floors(frame,roof,outline,base,top,m,next_tier=None):
    # 层间向内退让的实体舱室与边缘桁架之间保留真实空隙。
    center=(sum(x for x,y in outline)/len(outline),sum(y for x,y in outline)/len(outline))
    rim=scale(outline,.996,center)
    plated_slope(roof,scale(outline,.98,center),top-4,rim,top-2.8,m)
    plated_slope(roof,rim,top-2.8,scale(outline,.982,center),top,m)
    face=scale(outline,.982,center)
    holes=[scale(next_tier,.96)] if next_tier else [TOP_SLOT]
    deck(roof,Region(face,holes),top,m,23 if next_tier else 19)
    underside=Region(scale(outline,.98,center),[] if next_tier else [TOP_SLOT])
    for piece in plate_cells(underside.cut(underside.hull),top):
        horizontal(roof,piece,top-4,m["dark"],True)
    inner=scale(outline,.88,center)
    tr=scale(outline,.974,center)
    for i,(a,b) in enumerate(zip(tr,tr[1:]+tr[:1])):
        p,q=Vector((*a,0)),Vector((*b,0))
        along=(q-p).normalized()
        normal=Vector((along.y,-along.x,0))
        count=max(1,round((q-p).length/(15 if i%4==0 else 21)))
        inside0,inside1=Vector((*inner[i],0)),Vector((*inner[(i+1)%len(inner)],0))
        # 舱室缩入轮廓，少数临空挑檐后方完全开敞，可穿过侧面看见下层甲板。
        if i%7 not in (1,4):
            frame.face([inside0+Z*base,inside1+Z*base,inside1+Z*(top-3.8),inside0+Z*(top-3.8)],m["void"])
        covered=0
        if i%6 in (1,3,5) and (q-p).length>26:
            # 挑檐末端由一整段宽斜压甲接入下层。支脚沿同一块板收束，不逐跨重复。
            covered=max(1,math.ceil(count*(.48 if i%6==1 else .72)))
            end=p.lerp(q,covered/count)
            reach=min((end-p).length*.16,6.5)
            bottom_left=p+along*reach+normal*(5.9 if i%6==3 else 3.8)+Z*(base+1.02)
            bottom_right=end+along*1.9+normal*5.0+Z*(base+1.02)
            top_left=p+normal*.25+Z*(top-3.9)
            top_right=end-along*1.8+normal*.25+Z*(top-3.9)
            faceplate=[bottom_left,bottom_right,top_right,top_left]
            frame.solid([v-normal*2.1 for v in faceplate],faceplate,m["dark"] if i%6==1 else m["mid"],m["dark"])
            seam=bottom_left.lerp(top_left,.28)
            frame.beam(seam,bottom_right.lerp(top_right,.28),.21,m["dark"],4)
            if i%6==3:
                h=bottom_left.lerp(bottom_right,.8)+Z*1.36
                for n in range(2):
                    frame.box(h+along*(n*1.45),along,normal,.88,.75,.64,m["lamp"])
        for k in range(count):
            if k<covered:
                continue
            left=p.lerp(q,k/count)
            right=p.lerp(q,(k+1)/count)
            mid=(left+right)/2
            bay=(i*3+k//2+(2 if next_tier else 0))%8
            frame.beam(left+Z*(base+.55),right+Z*(base+.55),.37,m["dark"],4)
            frame.beam(left+Z*(top-4.1),right+Z*(top-4.1),.34,m["dark"],4)
            if bay in (0,4,6):
                frame.beam(left+Z*(top-4.1),mid+Z*(base+.65),.59,m["brass"],4)
            frame.beam(mid+Z*(base+.65),right+Z*(top-4.1),.63,m["brass"] if bay!=5 else m["mid"],4)
            if k%3==1:
                frame.beam(left+Z*(base+.55),left+Z*(top-4),.67,m["dark"],4)
            if (k+2*i)%4 in (0,1):
                for w in (-1,0,1):
                    frame.box(mid-normal*2.1+along*(w*.92)+Z*(base+2.05),along,normal,.65,.15,1.15,m["lamp"])
    return face


def belt(part,scanner,m):
    rail=scale(HULL,.974)
    for i,(a,b) in enumerate(zip(rail,rail[1:]+rail[:1])):
        p,q=Vector((*a,0)),Vector((*b,0))
        along=(q-p).normalized()
        normal=Vector((along.y,-along.x,0))
        mid=(p+q)/2
        if mid.y>181 or mid.y<-195:
            continue
        count=max(2,round((q-p).length/22))
        for k in range(count):
            l=p.lerp(q,(k+.048)/count)
            r=p.lerp(q,(k+.955)/count)
            seg=(r-l).length
            v=(l+r)/2
            part.box(v-normal*3.7+Z*7,along,normal,seg+1.0,3.,12.2,m["void"])
            part.box(v+Z*1.15,along,normal,seg+.1,4,.65,m["mid"])
            part.box(v+Z*13.15,along,normal,seg+.1,3.8,.75,m["edge"])
            if abs(v.x)>80 and (k+i)%5 in (2,3):
                # 舷侧若干实体承力肩直接跨过腰缝，打破环绕全舰的等距窗带。
                foot=[v+along*(seg*s)+normal*n+Z*h for s,n,h in ((-.48,2.,.86),(.28,2.,.86),(.52,1.1,5.6),(.41,.85,13.6),(-.29,.85,13.6),(-.43,1.1,10.4))]
                part.solid([p-normal*2.4 for p in foot],foot,m["mid"] if k%3 else m["shell"],m["edge"])
                part.beam(foot[2]+Z*.1,foot[3]+Z*.1,.35,m["dark"],4)
                for step in (-2,0,2):
                    part.box(v+along*step+normal*2.15+Z*3.2,along,normal,.90,.14,.62,m["lamp"] if k%3==1 else m["dark"])
            elif (k+i)%4 in (0,2):
                part.beam(l+Z*1.4,r+Z*12.5,.76,m["brass"],4)
                part.beam(l+Z*12.5,r+Z*1.4,.45,m["dark"],4)
                for j in (0,1,2):
                    part.box(l+along*(1+j*1.2)-normal*1.7+Z*8.,along,normal,.72,.30,1.0,m["lamp"])
            else:
                fins=max(4,int(seg/1.9))
                for n in range(fins):
                    v0=l.lerp(r,(n+.10)/fins)
                    v1=l.lerp(r,(n+.56)/fins)
                    lean=along*2.3
                    part.face([v0+Z*1.8, v1+Z*1.8, v1+lean+Z*12.5, v0+lean+Z*12.5],m["mid"])
                    part.beam(v0+Z*1.8,v0+lean+Z*12.5,.20,m["edge"],4)
    # 中轴间距 13 米，给 06 栈桥和观察机留出贯穿壳缝的通行净空。
    for cx in (-74,-27.7,27.7,74):
        flat_port(scanner,cx,189.5,7.1,41.0,10.7,m,True)
    for lane in (-1,1):
        x=lane*7.2
        part.box((x,57,7.3),Y,X,249,1.1,12.3,m["void"])
        for y in range(-63,184,15):
            part.box((x-lane*.59,y,9.85),Y,X,2.1,.15,.32,m["lamp"])


def flat_port(part,cx,y,cz,width,height,m,front):
    # 截角口沿、夹层护框、深色内壁与后方功能面均有实际深度。
    direction=1 if front else -1
    outline=window_poly(cx,cz,width/2,height/2,min(2.15,height*.18))
    inner=scale(outline,.88,(cx,cz))
    back=scale(inner,.97,(cx,cz))
    y0=y-direction*4.3
    def rim(coords,yy):
        return [Vector((x,yy,z)) for x,z in coords]
    a,b,c,d=rim(outline,y-direction*.55),rim(scale(outline,.975,(cx,cz)),y),rim(inner,y-direction*.14),rim(back,y0)
    for aa,bb,ma in ((a,b,m["dark"]),(b,c,m["edge"]),(c,d,m["void"])):
        for i in range(len(aa)):
            j=(i+1)%len(aa)
            poly=[aa[i],aa[j],bb[j],bb[i]]
            if front: poly.reverse()
            part.face(poly,ma)
    part.face(d if not front else list(reversed(d)),m["void"])
    if front:
        for i in range(3):
            z=cz+(i-1)*2.03
            span=width*(.78 if i!=1 else .82)
            part.box((cx,y-direction*1.47,z),X,Y,span,2.20,.57,m["mid"])
            part.box((cx,y-direction*.40,z+.18),X,Y,span-.2,.17,.23,m["edge"])
        for off in (-.35,-.17,.17,.35):
            part.box((cx+off*width,y0+.7,cz),X,Y,.38,1.1,height*.75,m["dark"])
        return
    part.box((cx,y0-.21,cz),X,Y,width*.84,.26,height*.76,m["drive_rim"])
    for j in range(7):
        x=cx+(j-3)*width*.102
        span=height*(.66-.055*abs(j-3))
        part.box((x,y0-.42,cz),X,Y,width*.043,.32,span,m["drive"])
        part.box((x+width*.041,y0-.58,cz),X,Y,width*.025,.69,span+.23,m["dark"])


def propulsion(part,m):
    # 尾喷口只沿负 Y 开口；下层宽而多段，上层向前错退并明显缩短。
    for row,(y,z,halfw,ports) in enumerate(((-211,-12,135,6),(-198.5,14.4,75,3))):
        height=16 if row==0 else 12.7
        for side in (-1,1):
            width=halfw-5.
            x=side*(width/2+3.5)
            part.box((x,y+8.6,z),X,Y,width+3,6.9,height,m["void"])
            part.box((x,y+3,z+height*.50),X,Y,width+5,17,2.0,m["mid"])
            part.box((x,y+3,z-height*.50),X,Y,width+5,15.5,1.8,m["dark"])
            for dx in (-width/2,width/2):
                part.box((x+dx,y+2,z),X,Y,2.4,11.5,height,m["dark"])
            step=(width-8)/ports
            for i in range(ports):
                px=x-width/2+4+(i+.5)*step
                flat_port(part,px,y-.48,z,step-.92,height*.80,m,False)
                for side2 in (-1,1):
                    part.box((px+side2*step*.36,y-2.9,z+height*.55),X,Y,.48,.56,.27,m["lamp"] if i%3==0 else m["brass"])
    for x in (-155,-96,0,96,155):
        part.box((x,-191,-5),X,Y,2.5,13,27,m["dark"])
    # 变截面的斜肩将两排喷口嵌回机舱，两道深浅错开的围护甲板之间留维修廊。
    for side in (-1,1):
        cheek=ccw([(side*x,y) for x,y in ((77,-202),(91,-207),(132,-203),(155,-182),(137,-163),(87,-174))])
        def wedge(z,front):
            return [Vector((x,y,z+min(14,max(0,(abs(x)-79)*.18))+((y+204)*.19 if front else 0))) for x,y in cheek]
        low=wedge(-3,False)
        high=wedge(3,True)
        part.solid(low,high,m["mid"],m["dark"])
        for i in range(3):
            near=Vector((side*(97+i*13),-204+i*.7,4.4+i*2.17))
            far=near+Vector((side*4,14,3.4))
            part.beam(near,far,.44,m["edge"],5)
        for x in (84,92):
            part.box((side*x,-202.5,6.1),X,Y,1.7,.66,.9,m["lamp"])


def trenches(part,m):
    for outline,top,depth in [(p,29,3.8) for p in TRENCHES]+[(TOP_SLOT,55,3.2)]:
        ctr=np.mean(outline,axis=0)
        inner=scale(outline,.91,ctr)
        bottom=top-depth
        for i,(a,b) in enumerate(zip(outline,outline[1:]+outline[:1])):
            j=(i+1)%len(outline)
            part.face([(*a,top),(*inner[i],bottom),(*inner[j],bottom),(*b,top)],m["mid"])
            part.beam((*a,top+.18),(*b,top+.18),.30,m["edge"] if i%3 else m["dark"],4)
        horizontal(part,inner,bottom,m["mid"])
        _,directions=np.linalg.eigh(np.cov(np.asarray(inner).T))
        along=Vector((*directions[:,-1],0))
        across=Vector((-along.y,along.x,0))
        origin=Vector((*ctr,bottom))
        uv=[((Vector((*p,bottom))-origin).dot(along),(Vector((*p,bottom))-origin).dot(across)) for p in inner]
        left,right=min(x for x,y in uv),max(x for x,y in uv)
        def span(t):
            hits=[a[1]+(b[1]-a[1])*(t-a[0])/(b[0]-a[0]) for a,b in zip(uv,uv[1:]+uv[:1])
                  if min(a[0],b[0])<t<max(a[0],b[0])]
            return min(hits),max(hits)
        def pt(x,y,z):
            return origin+along*x+across*y+Z*z
        last=[]
        for k in range(16):
            t=left+(right-left)*(.06+.88*k/15)
            lo,hi=span(t)
            mid=(hi+lo)/2
            w=hi-lo
            anchors=[pt(t,lo+w*.20,1.0),pt(t,hi-w*.19,1.45)]
            if last:
                for a,b in zip(last,anchors):
                    part.beam(a,b,.43,m["edge"],6)
            last=anchors
            if 2<=k<=13:
                if k%5 in (0,1):
                    part.box(pt(t,mid,.97),along,across,(right-left)*.055,w*.58,1.75,m["dark"])
                else:
                    part.box(pt(t,mid,.65),along,across,.64,w*.62,.63,m["edge"])
            if k in (4,10):
                # 两个带封头的长段处于槽沿以下，可从侧前方看见其背部与两侧纵向导管。
                length=(right-left)*.15
                shell=pt(t,mid,depth-.93)
                for dx,height in ((-.12,.85),(.38,.41)):
                    part.box(shell+along*(dx*length),along,across,length*(.69 if dx<0 else .28),w*.42,height,m["mid"] if dx<0 else m["edge"])
            if k in (3,9):
                part.box(pt(t,hi-w*.18,1.8),along,across,1.85,.49,.4,m["lamp"])


def mirror(ring,part,m):
    cx,cy=MIRROR_CENTER
    outer=MIRROR_HOLE
    inside=scale(outer,.964,(cx,cy))
    basin=scale(outer,.927,(cx,cy))
    for i in range(len(outer)):
        j=(i+1)%len(outer)
        a,b=Vector((*outer[i],29.1)),Vector((*outer[j],29.1))
        c,d=Vector((*inside[i],28.1)),Vector((*inside[j],28.1))
        ring.face([a,b,d,c],m["edge"])
        ring.face([c,d,(*basin[j],23.4),(*basin[i],23.4)],m["dark"])
        span=b-a
        along=Vector((span.x,span.y,0)).normalized()
        outward=Vector((along.y,-along.x,0))
        # 沿环口组装长压条、液压夹座和限位指示；保持足够宽的透明镜面。
        ring.beam(a+Z*.45,b+Z*.45,.46,m["dark"],5)
        ring.beam(c+Z*.24,d+Z*.24,.27,m["brass"],5)
        for k in range(max(1,int(span.length/11))):
            t=(k+.5)/max(1,int(span.length/11))
            foot=c.lerp(d,t)
            ring.beam(foot,a.lerp(b,t)+Z*.36,.44,m["brass"],5)
        mount=a.lerp(b,.53)+outward*.90+Z*.68
        ring.box(mount,along,outward,min(6.,span.length*.29),2.35,1.35,m["dark"])
        for step in (-1.4,1.4):
            ring.box(mount+along*step+Z*.8,along,outward,.46,1.82,.35,m["edge"])
    horizontal(ring,basin,23.35,m["void"])
    # 七片主镜与经过孔沿裁切的边镜；图像和折光图案跨镜连续，不画假面板缝。
    half=25.
    sqrt3=math.sqrt(3)
    for q in range(-3,4):
        for r in range(-3,4):
            x=cx+half*1.5*q
            y=cy+half*sqrt3*(r+q*.5)
            hexagon=[(x+half*.989*math.cos(math.tau*k/6),y+half*.989*math.sin(math.tau*k/6)) for k in range(6)]
            piece=clip(hexagon,basin)
            if not piece or area(piece)<47:
                continue
            level=24.5+.00042*((x-cx)**2+(y-cy)**2)
            def glass_z(p):
                return level+.00084*((x-cx)*(p[0]-x)+(y-cy)*(p[1]-y))
            surface=[Vector((*p,glass_z(p))) for p in piece]
            part.solid([v-Z*.65 for v in surface],surface,m["mirror"],m["brass"])
            for a in surface:
                if RNG.random()<.25:
                    part.box(a+Z*.09,X,Y,.46,.46,.19,m["brass"])


def coat_mirror(obj,material):
    # 自带低频镀膜色差，坐标由望远镜的实际米制镜面统一投射。
    size=512
    y,x=np.mgrid[:size,:size].astype(np.float32)/size
    vein=np.maximum(0,np.cos(10*x+6*y+2*np.sin(4*x-6*y)))**12
    texture=.5+.5*np.sin(8*x-6*y+np.sin(10*y))
    px,py=75+170*x,-15+140*y
    near=np.full(x.shape,1e12)
    tint=np.ones(x.shape)
    for q in range(-3,4):
        for r in range(-3,4):
            mx=MIRROR_CENTER[0]+37.5*q
            my=MIRROR_CENTER[1]+25*math.sqrt(3)*(r+q*.5)
            dist=(px-mx)**2+(py-my)**2
            active=dist<near
            tint=np.where(active,.76+.38*(.5+.5*math.sin(q*4.7+r*8.9+.7)),tint)
            near=np.minimum(near,dist)
    intensity=(.27+.47*texture+.70*vein)*tint
    pixels=np.empty((size,size,4),np.float32)
    pixels[:,:,0]=.085+.255*intensity
    pixels[:,:,1]=.034+.093*intensity
    pixels[:,:,2]=.146+.305*intensity
    pixels[:,:,3]=1
    image=bpy.data.images.new("T_LS_MirrorCoating",width=size,height=size,alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    image.filepath_raw="//T_LS_MirrorCoating.png"
    shader=next(n for n in material.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    n=material.node_tree.nodes.new("ShaderNodeTexImage")
    n.image=image
    material.node_tree.links.new(n.outputs["Color"],shader.inputs["Base Color"])
    shader.inputs["Coat Weight"].default_value=.045
    shader.inputs["Coat Roughness"].default_value=.32
    material.node_tree.links.new(n.outputs["Color"],shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value=.17
    mesh=obj.data
    uv=mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        p=mesh.vertices[loop.vertex_index].co
        uv.data[loop.index].uv=((p.x-75)/170,(p.y+15)/140)


def docking(part,m):
    # 保持前代泊位的真实位置和外向法线。大段栈桥在上下壳之间通行。
    y=-72.566101
    part.box((0,y-1.0,7.8),X,Y,7.3,2,6.4,m["mid"])
    for x in (-4.35,4.35):
        part.box((x,y-2.2,7.8),X,Y,1.05,4.0,8.4,m["edge"])
        part.box((x,y-.1,10.4),X,Y,.49,.32,.48,m["lamp"])
    part.box((0,y-2.2,12.1),X,Y,9.8,4.0,.97,m["dark"])
    return y


def flank_radiators(part,m):
    lo=xyz(scale(HULL,.955),-20)
    hi=xyz(scale(HULL,.995),-6)
    for i in range(len(lo)):
        j=(i+1)%len(lo)
        a,b,c,d=lo[i],lo[j],hi[j],hi[i]
        mid=(a+b)/2
        if abs(mid.x)<210:
            continue
        normal=(b-a).cross(d-a).normalized()
        def at(t,h,lift):
            return a.lerp(b,t).lerp(d.lerp(c,t),h)+normal*lift
        left,right=.14,.82
        quad=[at(left,.06,.43),at(right,.06,.43),at(right-.05,.94,.43),at(left+.05,.94,.43)]
        part.face(quad,m["void"])
        for k in range(1,16):
            t=left+.045+(right-left-.14)*k/16
            part.face([at(t,.13,.62),at(t+.011,.13,.62),at(t+.058,.86,.85),at(t+.047,.86,.85)],m["edge"])
        for h in (.07,.93):
            part.beam(at(left+.05,h,.74),at(right-.04,h,.74),.34,m["dark"],4)


def studio():
    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new("层界 · 实物检验光场")
    scene.world.use_nodes=True
    nodes=scene.world.node_tree.nodes
    links=scene.world.node_tree.links
    light=nodes.get("Background")
    light.inputs["Color"].default_value=(.36,.42,.55,1)
    light.inputs["Strength"].default_value=.39
    distant=nodes.new("ShaderNodeBackground")
    distant.inputs["Color"].default_value=(.012,.019,.032,1)
    mix=nodes.new("ShaderNodeMixShader")
    links.new(nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"],mix.inputs[0])
    links.new(light.outputs[0],mix.inputs[1])
    links.new(distant.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],nodes.get("World Output").inputs[0])
    def lamp(name,kind,position,color,energy,size):
        data=bpy.data.lights.new(name,kind)
        data.energy=energy
        data.color=color
        if kind=="SUN": data.angle=math.radians(size)
        else: data.shape="DISK"; data.size=size
        obj=bpy.data.objects.new(name,data)
        scene.collection.objects.link(obj)
        obj.location=position
        obj.rotation_euler=(-Vector(position)).to_track_quat("-Z","Y").to_euler()
    lamp("斜照舰首的主光","SUN",(-480,380,720),(1,.915,.81),2.65,11)
    lamp("舷侧天光","AREA",(360,160,375),(.63,.79,1),2850000,380)
    lamp("尾部轮廓光","AREA",(-580,-240,210),(.9,.80,.68),2350000,260)
    def camera(name,eye,look,width):
        data=bpy.data.cameras.new(name)
        data.type="ORTHO"
        data.ortho_scale=width
        data.clip_end=5000
        obj=bpy.data.objects.new(name,data)
        scene.collection.objects.link(obj)
        obj.location=eye
        obj.rotation_euler=(Vector(look)-Vector(eye)).to_track_quat("-Z","Y").to_euler()
        return obj
    cams=[camera("层界 · 舰首右舷",(470,640,239),(1,-2,8),625),
          camera("层界 · 舰尾低视",(33,-920,164),(0,-15,8),682),
          camera("层界 · 舷侧镜组",(410,305,159),(132,64,18),269)]
    scene.camera=cams[0]
    scene.render.engine="CYCLES"
    scene.cycles.samples=20
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1440
    scene.render.resolution_y=740
    scene.render.resolution_percentage=100
    scene.render.film_transparent=False
    # UE 使用左手系；右舷前方看向舰体时，同位置 Blender 相机的画面左右相反。
    # 仅翻转实渲输出以便与 UE 同角度并排；实际几何、UV 与泊位坐标保持原米制坐标。
    scene.use_nodes=True
    cn=scene.node_tree.nodes
    flip=cn.new("CompositorNodeFlip")
    flip.axis="X"
    scene.node_tree.links.new(cn.get("Render Layers").outputs["Image"],flip.inputs["Image"])
    scene.node_tree.links.new(flip.outputs["Image"],cn.get("Composite").inputs["Image"])
    scene.view_settings.view_transform="AgX"
    for screen in bpy.data.screens:
        for area_ in screen.areas:
            if area_.type=="VIEW_3D":
                area_.spaces.active.region_3d.view_perspective="CAMERA"
                area_.spaces.active.overlay.show_overlays=False
    return cams


def gltf(p):
    return [round(float(p[0]),5),round(float(p[2]),5),round(float(-p[1]),5)]


def verify_and_export(objects,dock_y):
    from mathutils.bvhtree import BVHTree
    scene=bpy.context.scene
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    origin=Vector((0,285,7.8))
    ok,hit,normal,_,actor,_=scene.ray_cast(graph,origin,-Y,distance=400)
    assert ok and actor.name=="Layer_Dock06" and (hit-Vector((0,dock_y,7.8))).length<.001 and normal.dot(Y)>.999, (actor.name if actor else None,tuple(hit),tuple(normal))
    # 沿实际栈桥全长每 0.3 米测最近实体面。最近距离函数的变化不大于采样步长。
    trees=[BVHTree.FromObject(o,graph) for o in objects]
    nearest=100.
    for y in np.linspace(dock_y+3,285,1201):
        eye=Vector((0,float(y),7.8))
        nearest=min([nearest]+[d for tree in trees if (d:=tree.find_nearest(eye,nearest)[3]) is not None])
    assert nearest-.15>2.2, f"06栈桥净空不足：{nearest:.3f}米"
    coords=np.asarray([tuple(v.co) for o in objects for v in o.data.vertices])
    lo,hi=coords.min(axis=0),coords.max(axis=0)
    tris=0
    for obj in objects:
        obj.data.calc_loop_triangles()
        tris+=len(obj.data.loop_triangles)
    data={"file":"LayerSurveyHull.glb","source":"层界.blend","units":"metre",
          "gltf_axes":{"bow":[0,0,-1],"dorsal":[0,1,0],"stern":[0,0,1]},
          "triangles":tris,"size_wingspan_length_height_m":[round(float(n),4) for n in hi-lo],
          "gltf_bounds_min_m":[float(lo[0]),float(lo[2]),float(-hi[1])],"gltf_bounds_max_m":[float(hi[0]),float(hi[2]),float(-lo[1])],
          "deck_heights_m":[29,43,55],"primary_mirror_center_gltf_m":gltf((*MIRROR_CENTER,24.5)),
          "scanner_center_gltf_m":gltf((27.7,189.5,7.1)),"lower_drive_gltf_m":gltf((67,-211.5,-12)),
          "mesh_material_slots":{o.name:[mt.name for mt in o.data.materials] for o in objects},
          "dock":{"node":"Layer_Dock06","gltf_point_m":gltf(hit),"gltf_outward":gltf(normal),
                  "approach_start_gltf_m":gltf(origin),"tip_gltf_m":gltf((0,dock_y+3,7.8)),
                  "approach_ray_origin_gltf_m":gltf(origin),"approach_ray_direction_gltf":gltf(-Y),
                  "minimum_bridge_clearance_m":round(nearest-.15,4)},
          "habitat_lights_gltf_m":[gltf((117,23,34)),gltf((-93,80,34)),gltf((-144,-125,34))]}
    OUT.mkdir(parents=True,exist_ok=True)
    glb=OUT/"LayerSurveyHull.glb"
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects: obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    # glTF 切线要求三角面或四边面。保留可编辑的甲板多边形，只在输出时应用修改器。
    for obj in objects:
        mod=obj.modifiers.new("导出切线用三角化","TRIANGULATE")
        mod.min_vertices=5
        mod.ngon_method="CLIP"
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",use_selection=True,
        export_texcoords=True,export_normals=True,export_tangents=True,export_animations=False,
        export_yup=True,export_materials="EXPORT",export_extras=False,export_apply=True)
    (OUT/"LayerSurveyDocking.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"层界检查通过：{len(objects)} 组，{tris} 三角面，06 栈桥保守净空 {nearest-.15:.2f} 米",flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.name="层界 · 空间分光巡天舰"
    mats=materials()
    parts={key:Part() for key in ("Upper","Lower","Terraces","Frames","Scanner","Mirror","Engines","Service","Dock06")}
    a=parts
    cover=hull(a["Upper"],a["Lower"],mats)
    mid=floors(a["Frames"],a["Terraces"],TIER2,29,43,mats,TIER3)
    top=floors(a["Frames"],a["Terraces"],TIER3,43,55,mats)
    belt(a["Frames"],a["Scanner"],mats)
    flank_radiators(a["Frames"],mats)
    trenches(a["Service"],mats)
    mirror(a["Frames"],a["Mirror"],mats)
    propulsion(a["Engines"],mats)
    dock_y=docking(a["Dock06"],mats)
    spec=importlib.util.spec_from_file_location("layer_surface",HERE/"层界甲板细节.py")
    detail=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(detail)
    first=shoulders(a["Upper"],29,mats)
    second=shoulders(a["Terraces"],43,mats)
    third=shoulders(a["Terraces"],55,mats)
    decks=[(Region(cover,[TIER2,MIRROR_HOLE]+TRENCHES+first),29),
           (Region(mid,[TIER3]+second),43),(Region(top,[TOP_SLOT]+third),55)]
    detail.add_details(decks,mats,a["Service"])
    for key in ("Upper","Terraces","Frames","Service"):
        skew_geometry(a[key])
    objects={key:piece.finish("Layer_"+key) for key,piece in parts.items()}
    coat_mirror(objects["Mirror"],mats["mirror"])
    detail.apply_surface(list(objects.values()),mats)
    cams=studio()
    scene["巡航舰首"]="Blender +Y，glTF −Z，UE −Y"
    bpy.context.preferences.filepaths.save_version=0
    verify_and_export(list(objects.values()),dock_y)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/"层界.blend"),compress=True)
    if "--render" in sys.argv:
        out=HERE/"实渲"
        out.mkdir(exist_ok=True)
        for cam,name in zip(cams,("01-舰首右舷","02-舰尾引擎","03-主镜近景")):
            scene.camera=cam
            scene.render.filepath=str(out/(name+".png"))
            bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    main()
