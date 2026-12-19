"""对存盘白模逐帧取实际投影与首个相交面。屏幕原点在左上角，单位为像素。"""
import sys,bpy,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from kit import *
from bpy_extras.object_utils import world_to_camera_view
from mathutils.bvhtree import BVHTree
source=Path(bpy.data.filepath)
variant=source.stem
main=variant=='SC_D07'
dest=OUT if main else OUT/variant[3:]
dest.mkdir(exist_ok=True,parents=True)
cameras={o.name[4:]:o for o in S.objects if o.type=='CAMERA'}
def plain(p):return [round(float(q),6) for q in p]
def fingerprint(name):return hashlib.sha256(Path(name).read_bytes()).hexdigest()
facts=dict(母版=source.name,模型摘要=fingerprint(source),参数摘要=fingerprint(DIR/'input.json'),版本=bpy.app.version_string,相机={})
for k,o in cameras.items():
    x,y,z=o.rotation_euler
    r=facts['相机'][k]=dict(脚底=plain(o['foot']),光心=plain(o.location),朝向=round(-math.degrees(z),4),俯仰=round(math.degrees(x)-90,4),水平视场=round(math.degrees(o.data.angle_x),4),横滚=round(y,6),名称=o['label'])
    assert abs(r['水平视场']-88)<.001 and abs(r['横滚'])<1e-5
    assert (o.location-Vector(o['foot'])-Vector((0,0,1.62))).length<.0001
for c in CFG['对照机位']+CFG['补看机位']:
    a=facts['相机'][c['id']]
    assert max(abs(c['yaw']-a['朝向']),abs(c['pitch']-a['俯仰']),(Vector(c['eye'])-Vector(a['光心'])).length)<.001
if main:
    DATA.mkdir(exist_ok=True,parents=True)
    (DATA/'cameras.json').write_text(json.dumps(facts,ensure_ascii=False,indent=2),encoding='utf8')
def build(frame):
    S.frame_set(frame)
    bpy.context.view_layer.update()
    verts,faces,names=[],[],[]
    dg=bpy.context.evaluated_depsgraph_get()
    for obj in dg.objects:
        if obj.type!='MESH' or obj.hide_render or any(g.hide_render for g in obj.users_collection):continue
        data=obj.data
        first=len(verts)
        verts.extend(obj.matrix_world @ v.co for v in data.vertices)
        faces.extend(tuple(first+i for i in f.vertices) for f in data.polygons)
        names.extend([obj.name]*len(data.polygons))
    return BVHTree.FromPolygons(verts,faces),names
ocean=next(o for o in S.objects if o.name.startswith('Ocean_W'))
wave={'内凹P':plain(ocean['内凹P']),'W1薄沿L':plain(ocean['薄沿L'])}
sign=bpy.data.objects['Arrow_Lift']
face_y=max((sign.matrix_world @ v.co).y for v in sign.data.vertices)
crown=bpy.data.objects['Tree_Crown']
tip=plain(max((crown.matrix_world @ v.co for v in crown.data.vertices),key=lambda v:v.z))
probes=[
('主浪内凹',wave['内凹P'],'A B G'),
('主浪薄沿',wave['W1薄沿L'],'A B G'),
('近浪',[-24,11,41],'C B A'),
('树冠顶',tip,'A A1 B F G E E2'),
('车底中点',[56.5,84,28.32],'A B F G'),
('车窗',[55.17,84,29.5],'A B F G'),
('纸袋',[-14.18,16.24,1.23],'B BG G GD D H A A1 F1 R E Look1 Look2 Look3'),
('折口',[-14.165,16.24,1.357],'G D H R A1 F1'),
('台面',[-14.23,16.66,1.00],'G D H R A1 F1 Look1 Look2 Look3'),
('出餐口',[-14.12,15.63,1.76],'B G D H A A1 F F1 R E'),
('檐上沿',[-12.8,16,2.96],'A A1 F F1 R'),
('家门',[-22,20,1.62],'J J1 E E1 HJ'),
('齐平门槛',[-22,20,.001],'J J1 Inside'),
('左梯口',[-22,6,1.62],'E E1 R'),
('地面箭头',[-9,6,.01],'E R Turn'),
('檐面指示',[-12.48,face_y,3.19],'E R'),
('左后排',[-3.82,113.15,4.75],'B A'),
('右转内弧尽端',[38,80.2492,0.02],'A B'),
('D06',[25.8,30,1.56],'D06'),
('D08',[25.8,6,1.56],'D08')]
results=[]
occlusion=[]
def section(cam,point,scene,names):
    # 从相机向袋心逐层前进，不隐藏任何真实构件，额外记录确切先后关系
    pos=cam.location.copy()
    dest=Vector(point)
    way=(dest-pos).normalized()
    objects=[]
    for n in range(15):
        co,normal,i,d=scene.ray_cast(pos,way,(dest-pos).length+.001)
        if i is None:break
        objects.append(dict(物体=names[i],交点=plain(co)))
        pos=co+.003*way
    return objects
for frame in [2,410]:
    scene,names=build(frame)
    for title,p,labels in probes:
        for label in labels.split():
            if label not in cameras:continue
            cam=cameras[label]
            if (frame==410)!=(cam.location.z>10):continue
            if title=='纸袋' and label in ('A','F1','R','D','H'):
                occlusion.append(dict(机位=label,穿越=section(cam,p,scene,names)))
            vector=Vector(p)-cam.location
            point,normal,index,dist=scene.ray_cast(cam.location,vector.normalized(),vector.length+.012)
            first=names[index] if index!=None else ''
            hit=plain(point) if point!=None else []
            for width in ([1920,2400] if label in ('B','G','A') else [1920]):
                S.render.resolution_x=width
                S.render.resolution_y=1080
                co=world_to_camera_view(S,cam,Vector(p))
                within=0<=co.x<=1 and 0<=co.y<=1 and co.z>0
                pixel=[round(co.x*width,2),round((1-co.y)*1080,2)] if co.z>0 else []
                rec=dict(机位=label,宽=width,目标=title,坐标=p,画内=within,像素=pixel,首面=first or '至目标无遮挡',交点=hit,提前米=round(vector.length-dist,4) if dist!=None else 0)
                results.append(rec)
                if width==1920 and title in ('纸袋','车底中点','树冠顶','出餐口','檐上沿','主浪内凹','主浪薄沿','地面箭头','右转廊底'):
                    print(label,title,pixel,first,hit if title=='纸袋' and label in ('A','A1') else '')
(dest/'layers.json').write_text(json.dumps(occlusion,ensure_ascii=False,indent=2),encoding='utf8')
(dest/'sight.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
lines=['# 白模可见性记录','',f'{source.name} · Blender {bpy.app.version_string}。地面在第 2 帧，上层在第 410 帧。中线投向指定坐标。仅计参与渲染的求值网格，透明防跌代理不遮光。','',
'坐标原点在左上，画高 1080。画外仍列空间射线结果，不能按看见计。首面为目标自身时，提前值是外表至锚点的深度。首面为其他物件时，只说明这条线受阻，不能据此否定整个物件。','',
'| 目标 | 镜头 | 宽 | 画内 | 像素 | 首面 | 提前米 |','|---|---|---:|---|---|---|---:|']
for r in results:
    lines.append('| '+ ' | '.join(str(a) for a in (r['目标'],r['机位'],r['宽'],'是' if r['画内'] else '否',r['像素'] or '身后',r['首面'],r['提前米']))+' |')
(dest/'sight.md').write_text('\n'.join(lines)+'\n',encoding='utf8')