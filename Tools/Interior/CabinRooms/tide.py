"""潮卫重型检修甲。统一使用正面工程图坐标，纵距以面罩上缘、足底两条基准线换算为米。"""
from contextlib import contextmanager
from math import cos, sin, radians
from mathutils import Vector
from parts import outline

CROWN = 14
SOLE = 954
UNIT = 2.093 / (SOLE-CROWN)
ENAMEL = "shield"
EDGE = "steel"
FRAME = "dark"
JOINT = "rubber"
SHADOW = "black"
ALLOY = "titan"
GOLD = "brass"
COLD = "ice"


def point(y, h, reach):
    """正视图右为正、向下为正。第三坐标是相对穿戴中心朝外的厚度。"""
    return Vector((-reach, y, SOLE-h))


@contextmanager
def mirror(g, side, back=False):
    with g.at(scale=(-1 if back else 1, side, 1)):
        yield


def shell(g, mat, sections, smooth=False, sides=12, power=.61):
    # 由一系列可偏心的完整截面放样。转折处使用窄肩边，避免从平面直接折成直角。
    rows = [(SOLE-h,-d,y,rx,ry) for h,y,d,ry,rx in reversed(sections)]
    g.body(rows,mat,sides,smooth,power,180/sides)


def block(g, y, h, d, width, height, depth, mat, cut=3, bevel=1.2, axis=0):
    g.box(point(y,h,d),(depth,width,height),mat,cut,bevel,axis)


def plate(g, outline_yh, depth, mat=ENAMEL, thick=8, bevel=1.5, lip=None, slope=(0.,0.)):
    # 在板件局部平面上内缩倒角。厚度沿法线方向的投影保持一致，允许逐角指定折线。
    seq = [Vector((v[0],v[1],depth+(v[2] if len(v)>2 else 0))) for v in outline_yh]
    if sum(a.x*b.y-b.x*a.y for a,b in zip(seq,seq[1:]+seq[:1]))<0:
        seq.reverse()
    center = sum(seq,Vector())/len(seq)
    def pos(q, z):
        return point(q.x,q.y,q.z+z+(q.x-center.x)*slope[0]+(q.y-center.y)*slope[1])
    bottom = g.add([pos(p,-thick) for p in seq])
    cap = g.add([pos(p,-bevel) for p in seq])
    g.face(bottom[::-1],mat)
    g.join(bottom,cap,mat)
    if bevel>.01:
        inner = []
        for a,b,c in zip(seq[-1:]+seq[:-1],seq,seq[1:]+seq[:1]):
            u=(b-a).xy.normalized()
            v=(c-b).xy.normalized()
            dr=Vector((-u.y-v.y, u.x+v.x,0.))
            dr*=min(bevel/max(.12,1+u.dot(v)),min((a-b).xy.length,(b-c).xy.length)*.39/max(.01,dr.length))
            inner.append(pos(b+dr,0))
        top=g.add(inner)
        g.join(cap,top,lip or mat)
    else:
        top=cap
    g.face(top,mat)


def pipe(g, a, b, radius, mat, bevel=0, n=10, end=None, smooth=True):
    g.rod(point(*a),point(*b),radius,mat,n,r2=end,b=bevel,smooth=smooth)


def piston(g, a, b, radius=7, reverse=False):
    # 缸体、活塞杆、止尘环及端部耳座共用同一条轴。
    a,b=Vector(a),Vector(b)
    if reverse:
        a,b=b,a
    for i,j,r,m in [(0,.18,1.58,FRAME),(.13,.24,1.56,EDGE),(.22,.268,1.39,ALLOY),
                    (.25,.714,1.,GOLD),(.695,.756,1.29,SHADOW),(.743,.857,1.64,ALLOY),
                    (.835,.888,1.68,EDGE),(.87,1.,1.43,FRAME)]:
        pipe(g,a.lerp(b,i),a.lerp(b,j),radius*r,m,0,10)


def cap(g, y, h, d, r, depth, mat, n=12, axis=0, bevel=0):
    g.cyl(point(y,h,d),r,depth,mat,axis,n,bevel,False,180/n)


def screw(g, y, h, d, mat=GOLD, r=2.15, axis=0):
    if not hasattr(g,"fasteners"):
        g.fasteners=[]
    direction=Vector((-1,0,0)) if axis==0 else Vector((0,1,0))
    scale=g.m.to_3x3()@direction
    g.fasteners.append((g.m@point(y,h,d),scale,mat,r))


def seat_fasteners(g):
    # 以最终曲面确定螺栓法线。帽沿嵌入板件，避免单靠正视图排布导致斜看时悬空。
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromPolygons(g.v,g.f)
    for pos,axis,tone,r in g.fasteners:
        u=axis.length
        out=axis.normalized()
        hit,n,_,_=tree.ray_cast(pos+axis*6,-out,29*u)
        if hit is None or n.dot(out)<.24:
            hit,n,_,_=tree.find_nearest(pos,6*u)
            if hit is None or n.dot(out)<.24:
                continue
        g.rod(hit-n*1.43*u,hit+n*.99*u,r*u,tone,6,r2=.91*r*u,smooth=False)
        g.rod(hit+n*.82*u,hit+n*1.35*u,r*.57*u,SHADOW,6,smooth=False)
    g.fasteners.clear()


def joint(g, y, h, d, r, width, axis=1):
    def core(offset,radius,thick,tone):
        cap(g,y+(offset if axis==1 else 0),h,d+(offset if axis==0 else 0),
            r*radius,thick,tone,n=16,axis=axis,bevel=1.6 if thick>7 else 0)
    core(0,1.,width,JOINT)
    core(width*.44,.965,9,ALLOY)
    core(width*.5,.84,5,GOLD)
    core(width*.5+3,.76,5,FRAME)
    core(width*.5+6,.51,3,SHADOW)
    core(width*.5+8,.34,2,ALLOY)


def arc_strip(g, path, mat, thickness=3, end=None, lip=None):
    """沿曲面铺设前、后各有一道折边的实心板，适用于肩甲、盔顶与靴面。"""
    a,b=path[0],path[-1]
    vertical=abs(a[0]-b[0])<abs(a[2]-b[2])
    rows=[]
    for y,h,d,half in path:
        # 以边缘窄斜面过渡到下翻沿，三维截面不依赖贴花。
        fold=min(half*.17,5.5)
        section=[(-half+fold,0),(half-fold,0),(half,fold*.8),(half-1,thickness),
                 (-half+1,thickness),(-half,fold*.8)]
        if vertical:
            row=[point(y+s,h+t,d) for s,t in section]
        else:
            row=[point(y,h+t,d+s) for s,t in section]
        rows.append(row)
    # 保持截面与行进方向一致。
    normal=(rows[0][1]-rows[0][0]).cross(rows[0][2]-rows[0][0])
    if normal.dot(point(*b[:3])-point(*a[:3]))<0:
        rows.reverse()
        if end:
            end=end[::-1]
    prev=None
    for i,row in enumerate(rows):
        ids=g.add(row)
        if prev is None:
            g.face(ids[::-1],mat)
        else:
            color=end[i-1] if end else mat
            for j in range(6):
                k=(j+1)%6
                g.face([prev[j],prev[k],ids[k],ids[j]],lip if lip and j in (1,5) else color)
        prev=ids
    g.face(prev,mat)


def helmet(g):
    # 独立的密封领、耳轴、面罩、颊架和下颌过滤盒。
    shell(g,JOINT,[(96,0,0,36,39),(129,0,-3,40,44),(172,0,0,43,41)])
    for h,r,m in [(117,46,FRAME),(128,49,ALLOY),(135,51,SHADOW),(141,54,ENAMEL)]:
        cap(g,0,h,0,r,7,m,16,2,1.2)
    shell(g,ENAMEL,[(15,0,-2,19,23),(19,0,-4,30,34),(27,0,-5,38,42),
                    (43,0,-5,45,49),(68,0,-3,47,52),(92,0,1,43,49),
                    (110,0,3,37,44),(122,0,6,32,37)],True,20,.91)
    arc_strip(g,[(0,44,46,12),(0,27,34,15),(0,18,17,18),(0,14,-6,18),
                 (0,17,-25,17),(0,28,-42,15),(0,44,-52,13)],FRAME,6)
    for s in (-1,1):
        with mirror(g,s):
            pipe(g,(14,43,45),(18,20,20),1.65,EDGE,0,6)
            pipe(g,(18,20,20),(19,16,-7),1.65,ALLOY,0,6)
            pipe(g,(19,16,-7),(16,29,-40),1.65,ALLOY,0,6)
            joint(g,42,67,-3,21,15)
            screw(g,57,66,-3,EDGE,3.8,1)
            # 黑晶面窗分为四条连续截面，颧侧向后包裹。
            facets=[
                [(0,43,50),(16,42,48),(31,40,41),(40,39,27)],
                [(0,54,58),(18,52,55),(32,50,46),(41,47,30)],
                [(0,80,63),(21,69,60),(34,62,46),(39,57,34)],
                [(0,98,61),(19,92,56),(29,81,45),(37,73,35)],
                [(0,122,58),(11,120,55),(17,103,52),(26,90,44)]]
            prev=None
            for i,row in enumerate(facets):
                ids=g.add([point(*p) for p in row])
                if prev:
                    g.join(prev,ids,SHADOW,smooth=True,closed=False)
                prev=ids
            for a,b in zip(facets[2],facets[2][1:]):
                pipe(g,(a[0],a[1],a[2]+1.2),(b[0],b[1],b[2]+1.2),1.94,COLD,0,6)
            plate(g,[(38,41,28),(46,51,17),(42,81,23),(34,96,32),(28,92,43),(37,66,40)],0,FRAME,10,2,ALLOY)
            plate(g,[(42,75,24),(41,87,30),(31,98,41),(17,124,55),(11,124,58),
                     (20,98,53),(34,86,39)],0,EDGE,6,1.5)
            plate(g,[(33,100),(42,89),(39,107),(25,126),(17,128)],34,ENAMEL,13,1.8,ALLOY,slope=(-.81,.08))
            screw(g,35,88,40,ALLOY,1.84)
            pipe(g,(31,40,41),(40,40,27),1.4,FRAME,0,6)
            with mirror(g,1,True):
                plate(g,[(5,43,53),(28,39,43),(39,48,28),(37,77,37),(20,70,51),(4,69,54)],0,FRAME,11,1.8)
                block(g,23,88,42,21,16,17,ALLOY,3,1)
    plate(g,[(-16,123),(-8,115),(8,115),(16,123),(12,137),(5,141),(-5,141),(-12,137)],
          63,ALLOY,22,3,EDGE)
    block(g,0,129,64,17,15,3,SHADOW,3,1)
    for j in range(3):
        block(g,0,124+4*j,66,12,1.5,1.7,ALLOY,.4,0)
    block(g,0,55,-54,26,9,6,JOINT,2,.8)

def cooler(g):
    # 一侧独立热交换单元。后背朝向正视图，分别做外框、可拆上盖、锁扣和出风口。
    shell(g,FRAME,[(146,68,81,27,21),(158,68,94,42,34),(191,68,96,46,39),
                   (269,68,96,44,36),(298,68,86,37,28),(308,68,85,27,19)])
    plate(g,[(27,170),(42,151),(95,151),(111,170),(109,240),(96,249),(38,249),(27,239)],137,ENAMEL,29,5,ALLOY)
    block(g,68,195,139,34,89,9,FRAME,4,1.8)
    block(g,68,165,146,25,31,11,ALLOY,4,2)
    block(g,68,162,153,19,22,6,GOLD,2,.9)
    block(g,68,157,157,17,6,4,SHADOW,1,0)
    block(g,68,166,157,15,3,4,EDGE,.6,0)
    block(g,68,246,139,78,18,11,EDGE,4,1.8)
    block(g,68,274,133,75,44,13,ALLOY,6,2.2)
    block(g,68,275,141,56,34,8,SHADOW,5,1)
    for i in range(5):
        block(g,68,262+6.3*i,146,48,2.6,4,ALLOY,1,0)
    for y in (39,97):
        for h,m in ((165,GOLD),(188,ALLOY),(228,GOLD),(246,FRAME)):
            screw(g,y,h,145 if h==246 else 138,m,2.55)
    for y in (60,68,76):
        plate(g,[(y-4,236),(y,231),(y+4,231),(y,236)],145,GOLD,2,0)
    for y in (47,89):
        pipe(g,(y,299,97),(y,324,70),7,JOINT,1)
        pipe(g,(y,296,105),(y,309,92),8,ALLOY,1)


def torso(g):
    # 承力骨架。穿戴者的肩关节和锁骨全在主盾之内，胸前只有一整张连续折板。
    shell(g,FRAME,[(121,0,-2,47,43),(132,0,-3,96,62),(154,0,-6,134,77),
                   (203,0,-1,143,89),(249,0,-1,125,83),(283,0,-5,109,73),
                   (321,0,0,91,63),(376,0,2,91,58),(402,0,0,100,63)],False,16,.73)
    shell(g,JOINT,[(263,0,1,106,76),(300,0,2,92,72),(361,0,2,79,64),(407,0,2,88,61)])
    for i,(h,w,d) in enumerate(((273,153,81),(309,129,76),(344,112,72),(379,110,70))):
        block(g,0,h,d,w,36,19,SHADOW,8,3)
        block(g,0,h-2,d+7,w-9,30,13,FRAME,6,2.2)
        block(g,0,h-13,d+14,w-29,1.6,2.4,ALLOY,.5,0)
        for sign in (-1,1):
            screw(g,sign*(w*.5-13),h+6,d+14,ALLOY,2.2)
    for s in (-1,1):
        with mirror(g,s):
            for h,shift in ((256,0),(280,-6),(304,-13)):
                plate(g,[(66+shift,h+17),(112+shift,h-14),(122+shift,h+5),(83+shift,h+37)],
                      48,ALLOY,36,3,FRAME,slope=(-.4,.02))
            piston(g,(101,275,41),(57,375,68),7.4)
            pipe(g,(109,263,31),(82,300,65),6,EDGE,1)
            cap(g,80,300,66,10,15,FRAME,10,0,1)
            screw(g,80,300,74,GOLD,4.)
            pipe(g,(88,310,45),(102,355,27),5,ALLOY,1.4)
            pipe(g,(105,352,21),(87,384,30),8,FRAME,1)
            # 胸上方越过肩根的两道快拆扣。
            with g.at(point(70,148,44),rot=(0,20,0)):
                g.box((0,0,0),(68,39,38),ENAMEL,6,3,1)
            block(g,67,148,80,31,51,16,FRAME,6,2)
            block(g,67,155,90,27,26,7,EDGE,3,1.7)
            block(g,67,155,94,19,19,5,GOLD,3,1)
            block(g,67,152,97,15,6,5,FRAME,1,.6)
            screw(g,67,136,88,ALLOY,2.75)
            with mirror(g,1,True):
                cooler(g)
                piston(g,(87,289,65),(42,383,85),7)
                pipe(g,(111,295,43),(83,352,41),7,FRAME,1)
    # 整盾下衬没有拟人的胸部起伏。前缘随上、下折线形成纵向截面，左右在中心脊对接。
    block(g,0,205,58,225,86,51,FRAME,18,6)
    half=[(0,169,102),(50,169,101),(107,160,82),(134,204,81),(126,230,85),
          (79,265,94),(39,280,97),(9,304,99)]
    plate(g,[(-y,h,d) for y,h,d in half[:0:-1]]+half,-11,FRAME,37,4,ALLOY)
    for s in (-1,1):
        with mirror(g,s):
            plate(g,[(0,174,111),(48,173,109),(105,163,91),(128,209,98),(119,214,103),
                     (0,215,130)],0,ENAMEL,30,3)
            plate(g,[(0,215,131),(120,214,103),(105,233,103),(72,249,108),(41,256,110),
                     (11,284,111),(0,285,112)],0,ENAMEL,21,2.7)
            plate(g,[(0,285,114),(10,284,114),(40,251,113),(75,245,111),(127,216,106),
                     (121,237,103),(80,264,108),(43,275,109),(9,303,107),(0,303,107)],
                  0,EDGE,18,2.8)
            # 两个贯穿观感的散热槽，压铸边框、深槽和四层挡板各成独立结构。
            plate(g,[(38,186),(49,177),(103,168),(124,204),(118,214),(47,214),(38,207)],
                  122,ALLOY,20,2,EDGE,slope=(-.225,.23))
            plate(g,[(44,189),(52,181),(101,174),(117,203),(112,209),(48,209),(44,205)],
                  125,SHADOW,8,1.5,FRAME,slope=(-.225,.23))
            for i in range(4):
                h=188+i*5.95
                y=108+i*3
                d=130.4+(h-197)*.23
                pipe(g,(43,h+1,d+2),(y,h-5,d-(y-48)*.225+1),1.39,ALLOY,0,5,smooth=False)
            for y,h,d in [(113,230,109),(73,242,112),(30,185,115),(44,211,127)]:
                screw(g,y,h,d,GOLD if h!=230 else FRAME,1.94)
            # 背架脊梁周边的肩胛与腰箍。
            with mirror(g,1,True):
                plate(g,[(5,113,60),(64,122,53),(106,151,71),(124,165,63),
                         (108,185,68),(33,168,94),(0,148,87)],0,ALLOY,20,3,EDGE)
                block(g,17,225,92,11,148,25,FRAME,4,1.8)
    plate(g,[(-51,153),(-30,160),(30,160),(51,153),(42,173),(28,178),(-28,178),(-42,173)],109,EDGE,25,2.3)
    # 横向锁槽接通两侧快拆座，中线基准嵌入整片护甲。
    block(g,0,170,102,175,12,11,FRAME,3,2)
    block(g,0,168,108,99,11,8,EDGE,2,1.5)
    block(g,0,168,112,44,8,6,ALLOY,2,.8)
    for s in (-1,1):
        with mirror(g,s):
            cap(g,19,169,116,1.75,3,FRAME,6)
            pipe(g,(16,220,126.5),(35,220,122.7),1.4,FRAME,n=5)
            pipe(g,(40,220,121.8),(51,220,119.55),1.37,FRAME,n=5)
            pipe(g,(22,262,113.85),(34,252,112.5),1.31,GOLD,n=5)
            for y,h in [(53,180),(38,202),(105,176)]:
                screw(g,y,h,123,GOLD,1.75)
    pipe(g,(0,175,112),(0,215,130),1.72,FRAME,n=6)
    pipe(g,(0,251,122),(0,284,111),1.4,FRAME,n=6)
    block(g,0,236,126,16,49,16,JOINT,6,1.5)
    block(g,0,236,135,10,41,5,ENAMEL,4,.8)
    block(g,0,236,138,6.7,35,2,COLD,2,.45)
    with mirror(g,1,True):
        block(g,0,155,95,22,98,20,ALLOY,8,3)
        block(g,0,137,106,12,53,3,EDGE,2,.6)
        for i in range(5):
            h=196+i*34
            block(g,0,h,87-i*3,32+i,34,29,FRAME,7,2)
            block(g,0,h-5,101-i*3,21,21,4,ALLOY,4,1)
            screw(g,0,h-6,104-i*3,FRAME,2.6)


def hips(g):
    shell(g,JOINT,[(366,0,0,82,56),(404,0,-2,118,77),(452,0,1,123,74),
                  (489,0,-2,82,58),(502,0,-2,43,39)],False,16)
    shell(g,FRAME,[(371,0,0,108,74),(378,0,0,122,82),(405,0,1,126,81),(413,0,1,113,73)],False,16,.55)
    block(g,0,394,84,125,26,16,ALLOY,5,2)
    block(g,0,395,95,53,28,11,FRAME,5,2)
    block(g,0,394,102,43,23,6,EDGE,5,1.8)
    plate(g,[(-32,410),(32,410),(30,446),(19,486),(10,503),(-10,503),(-19,486),(-30,446)],
          82,FRAME,28,5,SHADOW,slope=(0,-.245))
    block(g,0,447,85,26,58,14,FRAME,6,3)
    with mirror(g,1,True):
        block(g,0,390,77,167,32,13,ALLOY,6,2)
        block(g,0,394,88,68,56,18,FRAME,8,3)
        block(g,0,378,98,44,24,11,EDGE,4,1)
        for s in (-1,1):
            with mirror(g,s):
                plate(g,[(13,421),(63,401),(89,407),(118,476),(71,525),(30,503)],
                      115,ENAMEL,28,4,ALLOY,slope=(-.29,-.15))
                plate(g,[(29,485),(53,509),(43,523),(23,507)],106,EDGE,11,1.6)
                screw(g,67,504,104)
                screw(g,86,420,109)
    for s in (-1,1):
        with mirror(g,s):
            # 腰侧接线盒和机械闭锁舌。
            block(g,102,391,38,37,29,64,ALLOY,6,2)
            block(g,80,397,74,55,53,47,FRAME,8,3)
            block(g,80,387,94,48,30,17,ALLOY,6,2)
            block(g,80,400,104,18,33,7,GOLD,3,1.3)
            block(g,80,393,109,14,8,4,FRAME,2,.8)
            block(g,80,394,111.5,10,2,1.8,GOLD,.5,0)
            for y in (64,96):
                screw(g,y,385,103,FRAME,2.5)
            # 前裙板和外髋板铰接在腰带下，折线与大腿护甲错开。
            plate(g,[(34,422),(81,415),(105,499),(66,541),(45,531),(29,468)],
                  108,ENAMEL,22,3.6,ALLOY,slope=(-.23,.09))
            plate(g,[(36,449),(42,457),(71,534),(60,541),(50,535),(28,467)],
                  118,EDGE,9,1.7,slope=(-.15,.1))
            plate(g,[(96,419),(116,409),(151,478),(124,492),(112,482)],
                  65,ENAMEL,68,4,ALLOY,slope=(-.41,.08))
            plate(g,[(119,412),(125,414),(155,480),(154,506),(143,479)],
                  64,EDGE,61,1.5,slope=(-.46,.08))
            for y,h,d in [(48,427,113),(76,424,106),(61,525,121),(94,497,106),(129,473,65)]:
                screw(g,y,h,d,GOLD,2.45)

def pauldron(g):
    # 上盖与下挡板是两片独立压弯的弧甲，侧边均有金属封口，内侧留出抬臂间隙。
    cap(g,147,176,0,61,57,JOINT,16,1,3)
    joint(g,153,173,0,45,55)
    lower=[(94,121,1,40),(114,134,0,56),(147,154,0,68),(193,178,0,70),
           (213,208,0,60),(223,234,0,47)]
    lower=[(y,h,d,u-8) for y,h,d,u in lower]
    arc_strip(g,lower,FRAME,23)
    arc_strip(g,[(y,h-3,d,u+3) for y,h,d,u in lower],ENAMEL,12)
    upper=[(87,112,0,40),(106,88,0,51),(132,94,0,65),(161,108,0,73),
           (187,129,0,77),(213,152,0,71),(226,176,0,58),(224,187,0,53)]
    upper=[(y,h,d,u-9) for y,h,d,u in upper]
    arc_strip(g,[(y,h+8,d,u-1) for y,h,d,u in upper],JOINT,22)
    arc_strip(g,upper,ENAMEL,14,[ALLOY,ENAMEL,ENAMEL,ENAMEL,ENAMEL,EDGE,ALLOY],ALLOY)
    for side in (1,-1):
        with mirror(g,1,side<0):
            plate(g,[(96,113,52),(111,99,58),(140,101,68),(177,124,77),
                     (216,161,71),(223,181,59),(195,164,69),(160,144,73),(124,128,65)],2,ENAMEL,20,3.1)
            plate(g,[(108,118,49),(135,127,59),(164,145,64),(182,156,64),(203,171,58),
                     (206,194,61),(146,181,66),(112,160,60)],0,FRAME,23,2.5)
            plate(g,[(133,153,72),(151,165,79),(197,186,80),(213,200,75),(221,225,64),
                     (189,205,74),(155,192,78),(145,183,75),(131,162,72)],1,EDGE,21,2.8)
            plate(g,[(169,127,80),(184,120,78),(209,143,76),(226,173,63),
                     (227,187,56),(209,170,73),(188,163,82)],4,EDGE,13,2.5)
            plate(g,[(95,114),(104,93),(114,89),(132,94),(124,120)],62,ALLOY,18,1.8,EDGE,slope=(.56,.1))
            plate(g,[(114,135),(139,140),(157,157),(139,165),(116,151)],
                  71,ALLOY,14,2,FRAME,slope=(.22,.01))
            for y,h,d in [(117,111,65),(128,136,69),(147,170,76),(158,182,79),(190,139,81),(207,202,68)]:
                screw(g,y,h,d,GOLD if y in (117,128,207) else FRAME,2.3)
            for i in range(3):
                y,h=197+5*i,153+2.8*i
                pipe(g,(y,h,79.99-i*1.6),(y+1.6,h-3,79.99-i*1.6),1,GOLD,0,5)
    for a,b in [((128,93,53),(131,93,-53)),((162,108.3,62),(162,108.3,-62)),((188,130,65),(188,130,-65))]:
        pipe(g,a,b,1.2,ALLOY,0,6)


def hand(g):
    # 腕部为可拆式快接。四指均包含指根、两节指套、指尖与独立指节轴。
    shell(g,JOINT,[(423,215,28,25,26),(451,217,41,25,35),
                   (480,221,48,24,44),(499,218,52,22,39)],True,12,.66)
    shell(g,ENAMEL,[(433,231,35,16,26),(442,232,41,18,35),(479,234,52,17,43),
                    (490,231,55,16,35)],False,10)
    plate(g,[(228,435),(242,444),(251,480),(238,500),(218,480)],91,ALLOY,17,2.3,EDGE,slope=(-.33,.31))
    plate(g,[(227,448),(235,445),(243,475),(236,486),(224,475)],96,ENAMEL,9,1.6)
    for j in range(4):
        d=84-j*20
        h=(483,486,488,486)[j]
        dy=(0,2,4,7)[j]
        cap(g,227,h,d,10,18,ALLOY,8,1,1)
        cap(g,238,h,d,5,4,FRAME,8,1)
        screw(g,241,h,d,GOLD,2.5,1)
        a=(223,h,d)
        b=(216+dy,h+22-j*1.3,d+3)
        c=(203+dy,h+35-j*1.9,d+7)
        e=(185+dy,h+42-j*2,d+7)
        for start,finish in [(a,b),(b,c),(c,e)]:
            pipe(g,start,finish,8.7-j*.39,FRAME,1.75,8,smooth=False)
            pipe(g,Vector(start).lerp(Vector(finish),.14),Vector(start).lerp(Vector(finish),.29),8.9-j*.39,ALLOY,0,8)
            cap(g,*finish,7.7-j*.45,15-j*.8,JOINT,8,0,1)
        pipe(g,c,e,7.5-j*.36,FRAME,1.4,8,end=5.6,smooth=False)
    pipe(g,(209,449,60),(187,459,86),13,JOINT,1,10)
    pipe(g,(190,456,84),(178,478,93),10.2,ALLOY,1.8,8,smooth=False)
    cap(g,180,476,93,9,18,FRAME,10,0,1.3)
    pipe(g,(179,477,93),(174,494,101),9.1,FRAME,1.7,8,end=7.4,smooth=False)
    cap(g,188,459,91,7.5,10,FRAME,8,0,1.5)
    screw(g,188,459,97,EDGE,2.7)


def arm(g):
    pauldron(g)
    shell(g,JOINT,[(184,148,0,51,51),(210,153,-3,56,53),(281,178,-5,44,43),(302,181,-6,33,36)],True)
    shell(g,ENAMEL,[(202,149,-7,47,44),(228,156,-5,53,51),(272,173,-4,47,48),(287,179,-4,41,36)],False,12,.67)
    for s in (-1,1):
        with mirror(g,1,s<0):
            plate(g,[(128,222),(153,219),(179,264),(168,288),(137,279),(126,247)],
                  56,ENAMEL,32,3,FRAME,slope=(.09,-.03))
            plate(g,[(162,213),(185,229),(198,263),(188,275),(169,255)],
                  54,ALLOY,32,2,EDGE,slope=(-.09,.02))
            screw(g,146,268,51)
            screw(g,181,251,50,FRAME)
    joint(g,178,302,-6,33,79)
    cap(g,184,303,24,27,12,FRAME,12,0,2.4)
    pipe(g,(178,298,6),(196,354,23),27,FRAME,2,12,end=34)
    piston(g,(146,276,26),(167,352,23),5.1)
    shell(g,FRAME,[(302,209,-6,28,34),(326,195,0,49,54),(357,196,7,50,53),
                   (399,212,22,39,45),(426,214,28,33,36)])
    shell(g,ENAMEL,[(308,222,1,18,32),(327,221,4,33,47),(382,221,17,34,48),
                    (412,217,27,35,43),(422,215,29,31,38)],False,12,.62)
    for s in (-1,1):
        with mirror(g,1,s<0):
            shift=0 if s==1 else -48
            plate(g,[(191,311,-12),(216,280,-24),(234,305,-12),(232,390,6),(214,412,12),
                     (198,400,8),(199,367,2)],80+shift,ENAMEL,40,3.1,ALLOY)
            plate(g,[(217,281,-26),(226,286,-25),(244,313,-21),(251,367,-16),
                     (255,414,1),(235,403,8),(224,379,10),(232,328,-1)],83+shift,EDGE,41,2.8)
            plate(g,[(145,336),(182,317),(197,334),(193,359),(159,371),(148,355)],60+shift*.6,ENAMEL,25,2.3)
            plate(g,[(201,304),(214,284),(218,306),(208,318)],71+shift,ALLOY,21,1.8,EDGE)
            for y,h,d in [(201,338,72),(206,393,80),(238,331,68),(244,398,78)]:
                screw(g,y,h,d+shift,FRAME,2.2)
    # 尺骨侧检修口带通风百叶，保持侧面轮廓清楚。
    block(g,246,362,9,15,64,48,ALLOY,6,2,1)
    block(g,254,361,9,5,48,34,SHADOW,4,.9,1)
    for i in range(6):
        block(g,257,343+i*7,9,3,3,29,FRAME,1,0,1)
    piston(g,(177,364,37),(201,414,43),5.4)
    for h,r,t,m in [(409,41,11,ALLOY),(416,39,9,JOINT),(423,42,8,EDGE),(431,38,11,FRAME)]:
        cap(g,215,h,29,r,t,m,14,2,1)
    hand(g)

def shoe(g):
    # 多层靴底上翘，脚掌有铰接装甲和易磨耗的分段底块。
    def footprint(h, central, front, heel, w, cut):
        corners=[(w-cut,front),(-w+cut,front),(-w,front-cut),(-w,46),
                 (-w+11,-3),(-w+9,heel+11),(-w+22,heel),(w-21,heel),
                 (w-9,heel+12),(w-12,3),(w,58),(w,front-cut)]
        return [point(central+y,h,d) for y,d in corners]
    g.lathe([footprint(*q) for q in [(954,136,127,-73,63,17),(950,136,132,-77,68,17),
              (936,136,132,-77,68,17),(925,136,123,-75,61,19)]],[JOINT,SHADOW,FRAME])
    for j in range(5):
        block(g,136+(j-2)*20,944,135 if j==2 else 129,17,19,14,JOINT,2,1.4)
    for s in (-1,1):
        for d in (91,64,37,-8,-35,-55):
            block(g,136+s*(65 if d>0 else 55),944,d,11,18,21,FRAME,2,1.7,1)
    shell(g,FRAME,[(823,128,4,39,46),(862,129,6,44,58),(893,133,23,57,88),(931,136,23,65,101)],False,12,.61)
    for i in range(3):
        d=121-i*33
        z=919-i*26
        arc_strip(g,[(134,z+9,d,56-i*4),(134,z-8,d-2,57-i*4),
                     (134,z-19,d-15,53-i*4),(134,z-25,d-39,46-i*4)],EDGE if not i else ENAMEL,
                  13,lip=ALLOY if i==1 else None)
        block(g,134,z+3,d,38,11,5,ALLOY if not i else FRAME,3,1.3)
    block(g,135,931,129,44,18,14,FRAME,5,2.5)
    block(g,135,933,136,33,12,6,SHADOW,3,1.4)
    block(g,135,859,67,37,11,23,ALLOY,2,.4)
    for j in range(4):
        pipe(g,(123+j*6,862,79),(127+j*6,856,79),1.4,GOLD,n=5)
    for s in (-1,1):
        y=136+50*s
        with g.at(point(y,909,38),rot=(0,0,-s*4)):
            g.cut((0,0,0),126,40,18,ENAMEL,9,1,2)
            g.cut((-8,s*9,-6),128,16,5,EDGE,5,1,1)
            for x in (-29,28):
                g.cyl((x,s*13,-5),3,4,FRAME,1,6)
    block(g,135,896,-61,92,65,28,ENAMEL,11,3)
    block(g,135,911,-77,73,42,12,ALLOY,6,2)
    block(g,135,916,-85,42,28,7,FRAME,5,1.6)
    joint(g,145,851,-5,25,80)


def leg(g):
    # 股甲外置导轨、防撞裙边与转轴。骨架宽度让穿戴者的膝盖能通过。
    shell(g,FRAME,[(410,68,0,56,50),(435,75,-2,71,69),(498,78,-6,73,75),
                   (555,86,0,67,66),(607,91,-2,51,49)],True,12,.77)
    shell(g,ENAMEL,[(434,77,1,48,56),(464,77,0,67,74),(525,84,-3,69,73),
                    (556,88,-1,63,68),(591,92,-2,53,61),(609,92,0,40,49)],False,12,.7)
    for s in (-1,1):
        with mirror(g,1,s<0):
            plate(g,[(29,487),(64,461),(111,481),(127,535),(115,584),
                     (102,583),(94,561),(54,567),(49,585),(35,562)],78,ENAMEL,35,4,FRAME,slope=(.09,-.14))
            plate(g,[(125,468),(149,488),(160,551),(140,589),(123,564)],
                  56,FRAME,39,3,slope=(-.48,-.08))
            block(g,127,533,66,20,105,23,ALLOY,3,1.8)
            block(g,127,536,78,13,75,3,FRAME,2,.5)
            for j in range(6):
                y,h=125,510+6*j
                pipe(g,(y,h,80.48),(y+4,h+6,80.48),1.36,GOLD,n=5)
            for h in (498,562):
                screw(g,127,h,80,EDGE,2.38)
            screw(g,49,552,73,GOLD)
    block(g,146,525,0,13,83,68,FRAME,9,2.8,1)
    block(g,155,523,0,11,53,54,ALLOY,6,1.6,1)
    for j in range(4):
        block(g,161,502+11*j,0,5,6,37,JOINT,2,.6,1)
    shell(g,JOINT,[(550,89,0,46,49),(584,91,5,43,57),(621,94,3,51,60),(667,98,-2,51,52)])
    joint(g,97,627,-1,42,94)
    for j in range(4):
        block(g,90,567+j*10,57,41,8.2,27,FRAME,3,1.2)
    # 膝甲与侧轴分离，外层有替换式银色碰撞板。
    plate(g,[(40,602),(67,580),(107,581),(130,608),(137,637),(116,669),(88,686),
             (55,668),(43,642)],84,FRAME,65,5,ALLOY)
    plate(g,[(49,603),(68,585),(108,581),(130,610),(125,647),(106,675),(71,676),(53,650)],
          93,EDGE,24,5,ALLOY,slope=(.01,-.065))
    plate(g,[(62,614),(101,608),(113,625),(104,648),(95,660),(71,654),(61,633)],
          100,ALLOY,13,4,FRAME)
    for y,h,d in [(64,603,96),(100,592,97),(119,617,97),(71,620,101),(99,617,101),(75,649,101),(96,646,101),(87,669,93)]:
        screw(g,y,h,d,FRAME,2.65)
    # 胫部主梁、前散热条、后导风槽和两侧避震缸。
    shell(g,FRAME,[(636,101,0,44,54),(671,107,-6,57,66),(702,112,-9,66,74),
                    (744,115,-14,57,64),(807,124,-5,47,56),(868,129,5,44,46)],False,12,.71)
    shell(g,ENAMEL,[(644,100,-6,42,43),(657,103,-12,65,69),(690,109,-14,73,75),
                    (710,112,-16,73,73),(750,119,-18,61,58),(756,119,-17,48,56)],False,12,.63)
    for s in (-1,1):
        with mirror(g,1,s<0):
            back=13 if s<0 else 0
            plate(g,[(53,675),(75,667),(96,686),(122,681),(151,646),(169,663),
                     (153,724),(149,795),(136,835),(95,836),(73,811),(74,743)],
                  80+back,ENAMEL,37,4,ALLOY,slope=(.04,-.08))
            plate(g,[(89,699),(119,697),(138,801),(104,811)],89+back,SHADOW,21,2.6,ALLOY,slope=(.09,-.09))
            for j in range(12 if s>0 else 9):
                f=j/(11 if s>0 else 8)
                d=92+back-9*f
                pipe(g,(95+12*f,710+88*f,d),(115+18*f,708+88*f,d+2),2 if s>0 else 3.3,FRAME if s>0 else ALLOY,0,6,smooth=False)
            plate(g,[(151,653),(159,641),(178,674),(184,706),(172,743),(165,704),(149,694)],
                  49+back,ALLOY,51,3,EDGE,slope=(-.55,-.14))
            plate(g,[(42,674),(56,665),(77,694),(75,721),(57,713),(41,700)],
                  51+back,ENAMEL,45,3,ALLOY,slope=(.33,.07))
            piston(g,(164,701,26+back),(183,822,33+back),7.6)
            piston(g,(60,713,35+back),(77,818,40+back),6)
            # 防尘裙保护脚踝，不封住足背弯折线。
            plate(g,[(75,792),(98,804),(145,800),(161,782),(184,811),(198,867),
                     (175,856),(153,838),(108,844),(83,869),(75,842)],
                  74+back,ENAMEL,34,3,ALLOY,slope=(.01,.06))
            plate(g,[(154,796),(168,780),(195,836),(199,873),(181,857),(157,832)],
                  67+back,EDGE,45,3,slope=(-.44,.12))
            plate(g,[(77,784),(93,802),(93,835),(73,860),(67,846)],
                  63+back,EDGE,43,2.3,slope=(.6,.11))
            for y,h,d in [(60,682,51),(149,676,87),(77,714,83),(140,708,89),
                          (115,817,76),(144,815,76),(172,830,73)]:
                screw(g,y,h,d+back,GOLD,2.1)
    block(g,112,693,92,39,9,5,ALLOY,1.8,.6)
    for j in range(3):
        pipe(g,(101+j*6,696,95.57),(106+j*6,691,95.57),1.55,GOLD,n=5)
    shoe(g)



def side_details(g):
    # 侧面观察最容易看出悬空的前后甲板，两侧均用纵梁和检修盖连接。
    with g.at(rot=(0,0,-90)):
        # 肩峰、外肘与前臂。肩甲侧面向外折二次，肩部徽记与检修位编号一致。
        plate(g,[(-57,157,198),(-42,143,201),(27,137,196),(55,155,206),
                 (56,184,221),(47,195,225),(-44,194,225),(-57,182,220)],0,ENAMEL,17,3)
        plate(g,[(-59,175),(-49,184),(44,184),(56,174),(59,193),
                 (35,201),(-42,201),(-62,193)],228,EDGE,15,2.2,ALLOY)
        block(g,-10,175,225,53,20,8,FRAME,3.5,1.2)
        for x in (-24,-15,-6,3):
            pipe(g,(x-2,179,230),(x+3,170,230),2,GOLD,n=6)
        for x in (-50,50):
            screw(g,x,188,230,FRAME,2.6)
        plate(g,[(-58,205),(-34,192),(38,192),(56,207),(47,226),(-30,238),(-51,228)],
              218,FRAME,32,3.2,ALLOY,slope=(0,.17))
        plate(g,[(-33,209),(-12,201),(43,201),(35,225),(-21,232)],224,ENAMEL,18,2)
        for i in range(3):
            block(g,7,209+i*5,225,43-i*4,2.5,4,JOINT,.8,0)
        plate(g,[(-29,240),(33,231),(42,255),(23,285),(-18,285),(-28,272)],214,ENAMEL,24,2.6)
        for k in (-15,15):
            screw(g,k,264,216,ALLOY,2.8)
        plate(g,[(-52,324),(-21,298),(25,303),(39,324),(29,391),
                 (-2,415),(-54,401),(-65,355)],251,ENAMEL,47,3.5,ALLOY)
        block(g,-11,361,255,43,66,8,ALLOY,5,1.4)
        block(g,-11,361,260,35,57,6,SHADOW,4,1.4)
        for i in range(7):
            pipe(g,(-24,340+7*i,264),(1,340+7*i,264),1.58,ALLOY,n=5)
        for x,h in [(-42,327),(21,329),(-38,390),(14,383),(-11,319)]:
            screw(g,x,h,252,GOLD,2.7)
        # 髋部接板包住大腿关节和裙板底座。
        plate(g,[(-60,429),(-26,408),(37,410),(71,441),(67,480),
                 (45,504),(-24,494),(-63,476)],144,FRAME,51,4,slope=(.04,.28))
        plate(g,[(-52,434),(-25,412),(35,415),(61,451),(42,485),(-27,487),(-48,466)],
              154,ENAMEL,25,3.6,slope=(.04,.24))
        for x in (-22,22):
            screw(g,x,465,162,ALLOY,3.6)
        plate(g,[(-37,498),(32,489),(54,511),(39,557),(10,596),(-20,585),(-34,551)],
              161,ENAMEL,36,4,slope=(.02,-.11))
        for i in range(4):
            block(g,1,511+i*11,162,35,6,10,FRAME,2,.9)
        screw(g,1,568,161,EDGE,3.5)
        # 膝侧双联轴座与小腿纵向油路。
        plate(g,[(-36,561),(-6,572),(26,564),(22,595),(14,610),(-25,609)],145,ALLOY,23,2)
        for i in (0,1):
            pipe(g,(5+7*i,660,153),(13+7*i,745,166),3.8,JOINT,1)
        plate(g,[(-44,654),(44,647),(65,661),(66,689),(53,715),
                 (19,707),(-42,715),(-58,681)],182,ENAMEL,29,4,ALLOY)
        plate(g,[(-42,654),(-14,649),(17,649),(60,656),(47,674),(-38,678)],
              188,ALLOY,22,2.5,EDGE)
        plate(g,[(-54,687),(-13,699),(58,687),(51,717),(30,732),(-31,726)],
              189,FRAME,19,2.5,ALLOY)
        for x,h in ((-31,668),(30,664),(-32,705),(37,701)):
            screw(g,x,h,190,FRAME,2.6)
        piston(g,(5,711,174),(3,828,181),9.1)
        plate(g,[(-49,795),(-23,814),(19,815),(47,796),(61,819),(63,849),
                 (20,871),(-38,868),(-70,843)],191,ENAMEL,25,3.6)
        joint(g,-3,844,188,23,12,0)
        plate(g,[(-95,899),(-57,876),(-39,875),(13,891),(58,882),
                 (71,902),(66,926),(-91,926)],199,ENAMEL,27,3.9,ALLOY)
        plate(g,[(-106,918),(-64,907),(20,907),(68,914),(65,927),(-94,929)],
              202,EDGE,19,2)
        for x in (-69,47):
            screw(g,x,918,204,FRAME,3.)
        # 热交换箱侧面的散热垫与金属防撞框。
        plate(g,[(84,158),(116,151),(140,169),(139,277),(113,295),(76,273)],
              116,ENAMEL,26,4,ALLOY)
        block(g,110,208,118,34,84,8,FRAME,4,1.5)
        for i in range(8):
            block(g,110,177+9*i,123,28,3,4,ALLOY,1,.5)
        for h in (162,256):
            screw(g,108,h,118,GOLD,3)


def collar(g):
    # 遮住头盔下的锁止支架。三层喉甲与两道隔震圈分别连接胸盾、背架和盔底。
    shell(g,JOINT,[(103,0,-4,37,47),(120,0,-2,45,52),(145,0,4,56,60),(169,0,1,71,64)])
    shell(g,ENAMEL,[(116,0,-5,57,55),(123,0,-3,59,58),(144,0,2,69,64),(161,0,4,80,66)],False,16,.79)
    for s in (-1,1):
        with mirror(g,s):
            plate(g,[(0,140,61),(19,138,61),(45,119,53),(66,132,59),(57,165,85),
                     (24,162,92),(0,163,93)],0,ENAMEL,22,3,ALLOY)
            plate(g,[(0,151,80),(20,149,79),(37,139,67),(40,144,74),(24,158,93),(0,159,94)],
                  0,FRAME,11,1.5)
            with mirror(g,1,True):
                plate(g,[(0,27,42),(17,29,39),(34,36,34),(36,66,38),(25,95,44),(0,112,52)],
                      0,ENAMEL,15,3,ALLOY)
                plate(g,[(0,53,56),(18,50,51),(38,56,41),(37,77,39),(23,74,51),(0,71,57)],
                      0,FRAME,14,2)
                block(g,16,82,50,22,8,9,JOINT,2,1)
                screw(g,28,65,51,ALLOY)
    with mirror(g,1,True):
        block(g,0,50,56,31,11,6,ALLOY,2,1)
        block(g,0,49,60,22,6,4,SHADOW,1.5,.55)


def rear_details(g):
    # 髋梁下方两条防磨片与小腿内、外侧互相错开，侧视时不露出悬空边缘。
    with mirror(g,1,True):
        plate(g,[(17,419),(68,399),(111,414),(133,473),(114,511),(61,535),(26,490)],
              93,FRAME,47,5,ALLOY,slope=(-.31,-.21))
        plate(g,[(22,451),(39,435),(52,497),(71,511),(53,536),(35,521)],
              124,EDGE,20,2.4,ALLOY,slope=(-.17,-.17))
        plate(g,[(74,514),(122,469),(128,521),(112,569),(55,572),(47,535)],
              84,ENAMEL,31,3,slope=(.1,-.12))
        for x,h,d in [(38,456,134),(48,511,119),(86,487,114),(99,551,86)]:
            screw(g,x,h,d,GOLD,2.35)
        block(g,87,585,55,61,54,32,JOINT,7,2.5)
        for i in range(4):
            block(g,87,563+12*i,71,46,7,13,ALLOY,2,1)
        block(g,100,620,51,60,39,19,FRAME,7,1.8)
        block(g,100,625,62,44,20,7,ALLOY,3,1.6)
        # 手臂背板分片包裹关节周边。
        plate(g,[(168,319),(199,312),(234,328),(236,384),(214,408),(187,385)],
              48,FRAME,42,3,ALLOY,slope=(.08,-.20))
        plate(g,[(167,322),(203,315),(227,333),(218,373),(186,381)],
              53,ENAMEL,17,3,ALLOY,slope=(.08,-.20))
        for y,h,d in [(181,333,57),(208,365,54)]:
            screw(g,y,h,d,GOLD,2.8)


def rig(g):
    with g.at(scale=(UNIT,)*3):
        torso(g)
        hips(g)
        helmet(g)
        collar(g)
        for s in (-1,1):
            with mirror(g,s):
                arm(g)
                leg(g)
                side_details(g)
                rear_details(g)
    seat_fasteners(g)


def service_glove(g):
    # 同款拆卸手甲陈列在侧方的检修台。
    with g.at(scale=(UNIT,)*3):
        with g.at(-point(215,429,32)):
            cap(g,215,429,32,39,14,ALLOY,14,2,2)
            hand(g)
    seat_fasteners(g)
