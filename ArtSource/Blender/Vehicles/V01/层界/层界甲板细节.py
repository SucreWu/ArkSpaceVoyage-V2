"""生成层界的米制甲板设施、银灰陶瓷装甲贴图和标准 glTF 材质。"""

from pathlib import Path
import math


HERE = Path(__file__).resolve().parent
TEXTURES = HERE / "Textures"
SIZE = 2048
REPEAT_METRES = 640.0
MAP_NAMES = ("T_LS_Armor_BaseColor", "T_LS_Armor_Normal", "T_LS_Armor_ORM")


def metal_finish():
    """离线按米制取样金属母图，返回大板色调、局部轧纹、冷暖差和紧固件微高差。"""
    import numpy as np
    from PIL import Image, ImageFilter

    with Image.open(HERE/"工艺底纹"/"钛合金面板.png") as source:
        image = source.convert("RGB")
    luminance = image.convert("L")
    medium = np.asarray(luminance.filter(ImageFilter.GaussianBlur(2.4)), dtype=np.float32)
    original = np.asarray(luminance, dtype=np.float32)
    centered = medium - np.median(medium)
    rgb = np.asarray(image, dtype=np.float32)
    tint = rgb[:,:,0] - rgb[:,:,2]
    detail = np.stack((centered, tint-np.median(tint), original-medium), axis=2)

    # 全幅底色只保留成片的冶炼、轧制色差，去除所有会被整舰比例放大的舱盖和扣件。
    soft = luminance.filter(ImageFilter.GaussianBlur(19)).resize((SIZE,SIZE),Image.Resampling.BICUBIC)
    macro = np.asarray(soft,dtype=np.float32)
    macro -= np.median(macro)

    # 局部原图覆盖 154～213 米，跨越多个维护区。各区取自母图不同方向和位置，
    # 在交界的短距离内羽化，色差和内嵌扣件不会按固定间距沿全舰复制。
    coordinates = (np.arange(SIZE,dtype=np.float32)+.5)/SIZE*REPEAT_METRES-REPEAT_METRES*.5
    finish = np.zeros((SIZE,SIZE,3),dtype=np.float32)
    weights = np.zeros((SIZE,SIZE),dtype=np.float32)
    random = np.random.default_rng(882613)
    for row, mid_y in enumerate((-284,-99,87,268)):
        for col, mid_x in enumerate((-282,-104,86,271)):
            x0 = mid_x + (row%2)*13 + random.uniform(-13,13)
            y0 = mid_y + (col%2)*10 + random.uniform(-14,14)
            ix = np.flatnonzero(np.abs(coordinates-x0)<162)
            iy = np.flatnonzero(np.abs(coordinates-y0)<162)
            sy,sx = slice(iy[0],iy[-1]+1),slice(ix[0],ix[-1]+1)
            x,y = np.meshgrid(coordinates[sx]-x0,coordinates[sy]-y0)
            w = np.exp(-(x*x+y*y)/2400)
            a = np.deg2rad(random.uniform(-78,87))
            scale = image.width/random.uniform(154,213)
            # 反射采样平滑越过母版边缘，并避免人为拼接两侧不同的裁切板。
            def reflect(values, size):
                remainder=np.mod(values,2*(size-1))
                return np.minimum(remainder,2*(size-1)-remainder)
            u = reflect(random.uniform(.30,.70)*image.width+(x*np.cos(a)+y*np.sin(a))*scale,image.width)
            v = reflect(random.uniform(.30,.70)*image.height+(-x*np.sin(a)+y*np.cos(a))*scale,image.height)
            u0,v0 = u.astype(np.int32),v.astype(np.int32)
            u1,v1 = np.minimum(u0+1,image.width-1),np.minimum(v0+1,image.height-1)
            fu,fv = (u-u0).astype(np.float32)[:,:,None],(v-v0).astype(np.float32)[:,:,None]
            upper = detail[v0,u0]*(1-fu)+detail[v0,u1]*fu
            lower = detail[v1,u0]*(1-fu)+detail[v1,u1]*fu
            finish[sy,sx] += (upper*(1-fv)+lower*fv)*w[:,:,None]
            weights[sy,sx] += w
    finish /= weights[:,:,None]
    return macro,finish[:,:,0],finish[:,:,1],finish[:,:,2]


def generate_textures():
    """按舰体米制坐标绘制装甲岛、短维修道及集中在接口周围的磨耗。"""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    base = Image.new("RGB", (SIZE, SIZE), (165, 168, 172))
    height = Image.new("L", (SIZE, SIZE), 126)
    packed = Image.new("RGB", (SIZE, SIZE), (252, 117, 113))
    drawers = [ImageDraw.Draw(im) for im in (base, height, packed)]
    px = SIZE / REPEAT_METRES

    def pixels(points):
        return [(round(SIZE * .5 + x * px), round(SIZE * .5 - y * px)) for x, y in points]

    def fill(points, values):
        vertices = pixels(points)
        for draw, value in zip(drawers, values):
            draw.polygon(vertices, fill=value)

    def line(points, width, values):
        vertices = pixels(points)
        for draw, value in zip(drawers, values):
            draw.line(vertices, fill=value, width=max(1, round(width * px)), joint="curve")

    # 岛的分区服从承力构件走向。大块陶瓷表层本身无黑边，只有指定交界处压一道短缝。
    islands = [
        ((160, 165, 170), 106, 126, [(-281,57),(-202,116),(-66,149),(-109,107),(-176,71),(-251,37)]),
        ((172, 173, 173), 132, 96, [(-146,194),(-16,196),(27,142),(1,118),(-103,108),(-65,149)]),
        ((157, 160, 164), 109, 137, [(21,192),(116,191),(181,154),(177,126),(107,111),(66,146)]),
        ((170, 172, 174), 122, 111, [(-221,65),(-118,74),(-56,56),(-74,26),(-170,-2),(-218,7)]),
        ((159, 164, 167), 104, 135, [(-233,-31),(-175,1),(-62,22),(-36,5),(-71,-25),(-199,-59)]),
        ((172, 173, 173), 128, 99, [(-161,-121),(-107,-45),(-37,-27),(3,-40),(-56,-126),(-99,-158)]),
        ((160, 162, 166), 110, 127, [(-181,-181),(-108,-157),(-24,-145),(1,-157),(-11,-195),(-106,-207)]),
        ((169, 172, 175), 126, 106, [(38,-21),(117,-37),(138,-79),(99,-122),(68,-126),(28,-78)]),
        ((158, 163, 168), 104, 141, [(146,-19),(193,-11),(263,-40),(269,-71),(231,-96),(184,-85)]),
        ((170, 170, 169), 129, 104, [(112,-125),(153,-94),(216,-99),(191,-148),(159,-170),(119,-162)]),
        ((150, 155, 161), 98, 149, [(-132,51),(-95,62),(-70,57),(-82,48),(-128,35),(-139,38)]),
        ((174, 175, 173), 139, 89, [(-129,-31),(-94,-18),(-75,-18),(-65,-28),(-92,-43),(-124,-45)]),
        ((155, 158, 163), 98, 143, [(-32,-29),(-18,-24),(16,-28),(34,-43),(20,-51),(-8,-45)]),
        ((173, 174, 171), 140, 92, [(18,-61),(40,-44),(70,-45),(81,-53),(50,-70),(27,-73)]),
        ((149, 155, 161), 103, 141, [(66,-88),(93,-99),(84,-121),(67,-128),(57,-120)]),
        ((160, 158, 155), 127, 110, [(-239,79),(-211,107),(-178,119),(-185,106),(-221,84)]),
        ((154, 160, 166), 100, 143, [(-86,157),(-64,173),(-25,174),(-36,160),(-70,148)]),
        ((175, 175, 171), 139, 93, [(122,128),(149,133),(183,128),(192,120),(153,121),(134,116)]),
    ]
    for rgb, rough, metal, polygon in islands:
        fill(polygon, (rgb, 128, (251, rough, metal)))

    # 只在承力板断口画止裂槽，局部错台及分叉体现互锁方向，避免生成贯穿全舰的格线。
    joint = ((138, 144, 150), 115, (232, 134, 142))
    lip = ((176, 178, 179), 135, (250, 95, 158))
    joints = [
        [(-250,38),(-178,70),(-165,74),(-156,84)],
        [(-110,107),(-79,139),(-69,141)],
        [(24,189),(68,146),(92,130),(102,119)],
        [(-215,7),(-171,-1),(-113,17)],
        [(-190,-56),(-70,-26),(-58,-8)],
        [(-155,-122),(-113,-61),(-107,-46),(-88,-39)],
        [(-108,-158),(-64,-152),(-52,-154)],
        [(29,-79),(51,-104),(67,-125),(78,-121)],
        [(147,-20),(188,-12),(201,-16)],
        [(212,-99),(177,-96),(160,-90)],
    ]
    for seam in joints:
        line(seam, .58, joint)
        a, b = seam[:2]
        line([(a[0]+.5,a[1]-.55), (a[0]*.3+b[0]*.7+.5,a[1]*.3+b[1]*.7-.55)], .31, lip)

    def local(cx, cy, angle):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        return lambda points: [(cx+a*c-b*s,cy+a*s+b*c) for a,b in points]

    def cover(transform, a, b, length, width, shade):
        q, r = length / 2, width / 2
        chamfer = min(1.6, width*.28)
        profile = [(-q+chamfer,-r),(q,-r),(q,r-chamfer),(q-chamfer,r),(-q,r),(-q,-r+chamfer)]
        fill(transform([(a+x,b+y) for x,y in profile]), ((shade-3,shade,shade+2), 131, (246,101,151)))
        line(transform([(a-q,b+r-.4),(a+q-chamfer,b+r-.4),(a+q-.2,b+r-chamfer)]), .55, joint)
        for dx in (-q*.62, q*.62):
            line(transform([(a+dx-.45,b+r-1.35),(a+dx+.45,b+r-1.35)]), .44, ((111,117,123),110,(215,105,169)))

    def service_edge(points, slots, shade):
        # 维修盖的接缝只走易拆的两边。槽中保留切削唇、深色扭锁和紧邻扳手位的短磨痕。
        tr = local(*points)
        for a, b, length, width, step in slots:
            q, r = length*.5, width*.5
            outer = [(a-q,b-r+.8),(a-q+1.3,b-r),(a+q-2,b-r),
                     (a+q,b-r+1.4),(a+q,b+r-.8),(a+q-1.4,b+r),(a-q,b+r)]
            fill(tr(outer), ((shade-2,shade,shade+3),120,(240,102,143)))
            groove=tr(outer[:4])
            line(groove,1.0,((102,110,118),93,(208,150,163)))
            line(tr([(a-q+2,b-r+.65),(a+q-2.4,b-r+.65)]),.42,((180,182,178),146,(247,82,182)))
            line(tr(outer[4:]),.52,((126,132,136),111,(226,121,149)))
            for v in (-q+2.1, q*.12, q-2.3):
                for offset in (0,.94):
                    p=tr([(a+v+offset,b-r+1.35)])[0]
                    x,y=pixels([p])[0]
                    for draw,value in zip(drawers,((80,88,95),94,(205,120,166))):
                        draw.ellipse((x-1,y-1,x+1,y+1),fill=value)
                line(tr([(a+v-.45,b-r+1.95),(a+v+1.12,b-r+1.95)]),.30,lip)
            if step:
                # 少数盖板设有可抽出的滤芯或三根不等长的引流刻线。
                end=a+q-1.6
                for n in range(step):
                    line(tr([(end-1.3*n,b-r+1.8),(end-1.3*n-.75,b+r-.9)]),
                         .58,((109,117,124),108,(226,142,156)))

    # 装配工艺集中在有实物可维修的位置。点位来自合模后设备足印和凹槽的相邻实面。
    for origin, slots, shade in (
        ((136,129,15), [(-7,1,11,4.4,3),(4,1.8,7.2,3.9,0)],148),
        ((176,123,-13), [(-4,0,13,4.1,0),(7,1,5.5,3.0,0)],155),
        ((82,68,73), [(-6,.6,9.0,3.8,0),(6,0,9.3,4.6,3)],143),
        ((238,34,77), [(0,.7,13.2,4.8,0),(11.5,0,5.6,3.5,0)],154),
        ((-149,126,22), [(-12,0,12.8,4.9,4),(1,1.5,9.5,5.3,0),(10,2.2,4.4,3.7,0)],145),
        ((-189,85,36), [(-10,0,14,5.6,3),(3,1.7,8,4.2,0)],151),
        ((-63,137,61), [(-7,0,9.5,4.1,0),(4,1.1,8.1,3.4,4)],153),
        ((-98,-41,-19), [(-6,0,12.1,4.8,0),(9,1,9.8,4.1,3)],145),
        ((19,-73,5), [(-12,0,13.8,4.1,0),(0,1.1,6,3.3,3),(7.7,1.4,5.6,3.4,0)],144),
        ((51,-102,-20), [(-7,-.6,10.6,4.5,0),(5,1.3,8.2,3.8,4)],150),
        ((-164,32,14), [(0,0,13.1,4.5,3),(12,.9,6.8,3.4,0)],150),
    ):
        service_edge(origin,slots,shade)

    # 每条维修道服务一组实物，不围舷、不绕甲板一圈。三段检修桥使用不同长度和断距。
    service_runs = [
        (-146,105,24, [(-34,-11),(-6,17),(24,33)]),
        (113,113,29, [(-19,-3),(3,21)]),
        (66,-132,-18, [(-22,0),(7,28)]),
        (-140,-62,66, [(-18,4),(11,22)]),
    ]
    for i, (cx,cy,angle,segments) in enumerate(service_runs):
        tr = local(cx,cy,angle)
        for j, (a,b) in enumerate(segments):
            w = 1.15 if j == 0 else .76
            fill(tr([(a,-w),(b-1,-w),(b,0),(b,w),(a+1,w),(a,0)]),
                 ((134,139,143), 111, (228,130,153)))
            line(tr([(a+1,w+.3),(b-2,w+.3)]), .38, lip)
            cover(tr, (a+b)*.5, -4.1 if j%2==0 else 4.2, min(b-a-2.5,14), 4.7, 154+i*2)
            if j == 0:
                for tick in range(3):
                    line(tr([(a+1.2+tick*1.15,-w-1.15),(a+2+tick*1.15,-w-3.0)]),
                         .48, ((169,154,127),124,(246,123,133)))

    # 直立舷壁采图集最底部的独立带。按舱口留下短压边，上甲板大板不会投影到立面。
    for x0, y, angle, lengths in [(-242,-258,0,(23,13)),(-62,-264,1.5,(13,8,21)),(137,-254,0,(16,33))]:
        tr = local(x0,y,angle)
        for j, length in enumerate(lengths):
            cover(tr, j*28, 0, length, 4, 152)

    noise = np.random.default_rng(413680)
    grain = noise.normal(0, .42, (SIZE,SIZE,1)).astype(np.float32)
    macro, rolled, tint, fittings = metal_finish()
    metal = np.asarray(packed).copy()
    # 已绘制的深槽和机械锁维持原有深度与颜色。平甲上的工艺以粗糙度为主，微法线只取短波。
    finish_weight = np.clip((metal[:,:,0].astype(np.float32)-198)/53,.10,1)
    tone = np.clip(macro*.87+rolled*1.85+fittings*.72,-26,22)*finish_weight
    warmth = np.clip(tint*.70,-5,5)*finish_weight
    colors = np.asarray(base,dtype=np.float32)+grain+tone[:,:,None]
    colors[:,:,0] += warmth
    colors[:,:,2] -= warmth*.8
    rough = np.clip(-macro*1.0-rolled*2.45-fittings*.9,-37,39)*finish_weight
    metal[:,:,1] = np.rint(np.clip(metal[:,:,1]+rough+grain[:,:,0]*1.8,0,255))
    h = np.asarray(height.filter(ImageFilter.GaussianBlur(.65)), dtype=np.float32)/255
    h += np.clip(rolled*.13+fittings*.62,-11,7)*finish_weight/255
    gx = (np.roll(h,-1,axis=1)-np.roll(h,1,axis=1))*1.55
    gy = (np.roll(h,-1,axis=0)-np.roll(h,1,axis=0))*1.55
    norm = np.stack((-gx,gy,np.ones_like(gx)),axis=2)
    norm /= np.linalg.norm(norm,axis=2,keepdims=True)
    TEXTURES.mkdir(parents=True,exist_ok=True)
    for name, data in zip(MAP_NAMES,(colors,(norm*.5+.5)*255,metal)):
        Image.fromarray(np.rint(np.clip(data,0,255)).astype(np.uint8)).save(TEXTURES/(name+".png"), compress_level=6)



def add_details(deck_surfaces, mats, builder):
    """在镜侧、前舷和舰桥三处平面放置成套设备，基座四周与孔边留净空。"""
    from mathutils import Vector

    # 镜侧为可抽取的标定车架，前舷为热管理歧管，舰桥尾侧为有窗的值班舱。
    # 每组穿孔与折面都以生成器的最终可用甲板校验；只有近邻有完整落脚面时才布置。
    sites = (
        ("optics",0,108,115,31,26,8,58),
        ("thermal",0,-143,106,21,34,11,51),
        ("bridge",2,34,-109,-18,29,12,49),
    )

    def placement(region, x, y, along, out, length, width, reach):
        def fits(cx,cy):
            if not region.contains_xy(cx,cy,margin=width*.47):
                return False
            # 1.8 米的采样配 1.35 米净空，即使孔边在两点中间也不会穿过底面。
            nx,ny = math.ceil(length/1.8),math.ceil(width/1.8)
            for i in range(nx+1):
                for j in range(ny+1):
                    a,b = (i/nx-.5)*length,(j/ny-.5)*width
                    if not region.contains_xy(cx+a*along.x+b*out.x,cy+a*along.y+b*out.y,margin=1.35):
                        return False
            return True
        offsets = [(dx,dy) for dx in range(-reach,reach+1,3) for dy in range(-reach,reach+1,3)
                   if dx*dx+dy*dy<=reach*reach]
        for dx,dy in [(0,0)]+sorted(offsets,key=lambda pair:pair[0]**2+pair[1]**2):
            if fits(x+dx,y+dy):
                return x+dx,y+dy
        return None

    placed = 0
    for role, level, x, y, heading, length, width, reach in sites:
        region,z = deck_surfaces[level]
        angle = math.radians(heading)
        along = Vector((math.cos(angle),math.sin(angle),0))
        out = Vector((-along.y,along.x,0))
        center = placement(region,x,y,along,out,length,width,reach)
        if center is None:
            continue
        # 最底层压边嵌入甲板最多 0.16 米；设施上沿和舷窗保留真实厚度。
        origin = Vector((*center,z-.12))
        placed += 1

        def point(a,b,h):
            return origin + along*a + out*b + Vector((0,0,h))

        def box(a,b,h,l,w,t,material):
            builder.box(point(a,b,h),along,out,l,w,t,mats[material])

        def beam(a,b,h,c,d,k,r,material,sides=6):
            builder.beam(point(a,b,h),point(c,d,k),r,mats[material],sides=sides)

        def plinth(outline,h,t,material,edge="mid"):
            lower=[point(a,b,h) for a,b in outline]
            cx,cy = (sum(v[i] for v in outline)/len(outline) for i in (0,1))
            upper=[point(cx+(a-cx)*.983,cy+(b-cy)*.94,h+t) for a,b in outline]
            builder.face(upper,mats[material])
            for i in range(len(upper)):
                j=(i+1)%len(upper)
                builder.face([lower[i],lower[j],upper[j],upper[i]],mats[edge])

        def unit(a,b,l,w,h,t,material,edge="mid"):
            dx,dy=l/2,w/2
            c=min(1.4,dy*.45)
            corners=[(-dx+c,-dy),(dx-c,-dy),(dx,-dy+c),(dx,dy-c),
                     (dx-c,dy),(-dx+c,dy),(-dx,dy-c),(-dx,-dy+c)]
            plinth([(a+p,b+q) for p,q in corners],h,t,material,edge)

        if role == "thermal":
            plinth([(-16,-3),(7,-3),(10,-1),(16,-1),(16,3),(11,5),(-7,5),(-16,2)],
                   0,.58,"mid")
            unit(-6,1,15,6,.54,.48,"dark")
            for a in (-11,-9.3,-7.6,-5.9,-4.2,-2.5,-.8):
                beam(a,-1.4,.97,a+1,3.1,1.52,.32,"edge",4)
            unit(4.0,1.8,5.4,4.7,.58,2.05,"shell")
            box(4.0,-.42,1.61,2.9,.2,.61,"dark")
            for b in (.75,3):
                beam(6.4,b,1.12,13.7,b,1.12,.39,"edge")
                beam(13.7,b,1.12,14.5,b,.64,.39,"mid")
            box(10.9,1.85,.97,.91,3.47,.66,"brass")
        elif role == "optics":
            plinth([(-12,-3.5),(1,-3.5),(3,-2.2),(11,-2.2),(12,1.5),(10,3.6),(-8,3.6),(-12,1.5)],
                   0,.42,"mid")
            unit(-4.3,.0,12.6,5.2,.4,.37,"dark")
            for b in (-2.5,2.5):
                box(-2.9,b,.84,15.2,.33,.40,"edge")
            # 十字传动座、遮光筒和封板只属于镜侧标定机构。
            unit(-5.1,-.12,5.4,3.0,.76,.88,"shell")
            beam(-5.4,-1.16,1.62,-3.1,.91,3.25,.51,"mid")
            beam(-4.5,-.36,3.10,-.38,2.19,3.10,.72,"edge",8)
            beam(-.38,2.19,3.10,-.17,2.33,3.10,.61,"glass",8)
            unit(6.6,.92,4.5,3.5,.41,.93,"light")
            box(6.6,-.73,.97,2,.14,.32,"dark")
            box(-10.55,-2.47,.96,1.1,.29,.21,"lamp")
        else:
            plinth([(-13,-4.5),(1,-4.5),(4,-2.6),(13,-2.6),(14,2.6),(12,4.2),(-10,4.2),(-13,2)],
                   0,.52,"mid")
            unit(-5.5,-.55,13,7.1,.49,2.37,"shell")
            box(-5.3,-3.93,1.76,9.1,.24,.96,"dark")
            for a,tone in ((-8.6,"glass"),(-6.2,"lamp"),(-3.9,"glass"),(-1.8,"glass")):
                box(a,-4.1,1.8,1.52,.15,.47,tone)
            box(-5.2,-3.95,2.37,10.3,.83,.29,"edge")
            unit(3.2,.3,4.0,3.6,.51,1.05,"dark")
            unit(8.4,.7,6.6,4.1,.51,.5,"light")
            beam(8.7,1,.91,8.4,1,4.8,.22,"edge")
            beam(7.1,1,4.12,9.9,1,4.12,.16,"edge")
            box(8.4,1,4.86,.63,.46,.24,"lamp")
    return placed



def apply_surface(objects, mats):
    """以统一米制 UV 和三张共享图建立可直接导出 glTF 的装甲材质。"""
    import bpy
    from io_scene_gltf2.blender.com.material_helpers import create_settings_group, get_gltf_node_name

    images = []
    for index, name in enumerate(MAP_NAMES):
        img = bpy.data.images.load(str(TEXTURES / (name+".png")),check_existing=True)
        img.name = name
        img.colorspace_settings.name = "sRGB" if index == 0 else "Non-Color"
        img.pack()
        images.append(img)
    group_name = get_gltf_node_name()
    settings = bpy.data.node_groups.get(group_name) or create_settings_group(group_name)
    for role, factor in (("shell",(.88,.91,.96)),("light",(1,.99,.97)),("mid",(.70,.75,.81))):
        material = mats[role]
        material.use_nodes = True
        nodes = material.node_tree.nodes
        nodes.clear()
        link = material.node_tree.links.new
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        out = nodes.new("ShaderNodeOutputMaterial")
        link(bsdf.outputs[0],out.inputs["Surface"])
        maps = []
        for i, image in enumerate(images):
            node = nodes.new("ShaderNodeTexImage")
            node.image = image
            node.location = (-820,210-i*290)
            maps.append(node)
        multiply = nodes.new("ShaderNodeMix")
        multiply.data_type = 'RGBA'
        multiply.blend_type = 'MULTIPLY'
        multiply.inputs[0].default_value = 1
        multiply.inputs[7].default_value = (*factor,1)
        link(maps[0].outputs["Color"],multiply.inputs[6])
        link(multiply.outputs[2],bsdf.inputs["Base Color"])
        normal = nodes.new("ShaderNodeNormalMap")
        normal.inputs["Strength"].default_value = .85
        link(maps[1].outputs["Color"],normal.inputs["Color"])
        link(normal.outputs["Normal"],bsdf.inputs["Normal"])
        channels = nodes.new("ShaderNodeSeparateColor")
        link(maps[2].outputs["Color"],channels.inputs["Color"])
        occlusion = nodes.new("ShaderNodeGroup")
        occlusion.node_tree = settings
        link(channels.outputs["Red"],occlusion.inputs["Occlusion"])
        link(channels.outputs["Green"],bsdf.inputs["Roughness"])
        link(channels.outputs["Blue"],bsdf.inputs["Metallic"])
    skin = {mats[k] for k in ("shell","light","mid")}
    for obj in objects:
        if obj.type != "MESH" or not any(m in skin for m in obj.data.materials):
            continue
        mesh = obj.data
        uv = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
        mesh.uv_layers.active = uv
        uv.active_render = True
        points = [obj.matrix_world @ vertex.co for vertex in mesh.vertices]
        normals = obj.matrix_world.to_3x3().inverted_safe().transposed()
        for face in mesh.polygons:
            if mesh.materials[face.material_index] not in skin:
                continue
            n = (normals @ face.normal).normalized()
            for li in face.loop_indices:
                x,y,z = points[mesh.loops[li].vertex_index]
                if abs(n.z) >= max(abs(n.x),abs(n.y)):
                    uv.data[li].uv = ((x if n.z>=0 else -x)/REPEAT_METRES+.5, y/REPEAT_METRES+.5)
                else:
                    u = (y if n.x>=0 else -y) if abs(n.x)>=abs(n.y) else (-x if n.y>=0 else x)
                    uv.data[li].uv = (u/REPEAT_METRES+.5, .096+z/(REPEAT_METRES*2.8))


if __name__ == "__main__":
    generate_textures()
