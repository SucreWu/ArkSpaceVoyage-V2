"""复核固定视口、扶手、同一纸袋与主树。透明栏板单独统计，保留防跌面。"""
import sys,bpy,json,math,hashlib
from mathutils import Vector as V
from bpy_extras.object_utils import world_to_camera_view
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from atelier import *
from landing import A,F,D,N,L
file=Path(bpy.data.filepath).resolve()
dest=ROOT/'Saved/Cabin/SuspendedCity'/file.parent.name/sys.argv[sys.argv.index('--')+1]
if dest.exists():raise FileExistsError(dest)
S.frame_set(52)
O=bpy.data.objects;C=bpy.data.collections
dg=bpy.context.evaluated_depsgraph_get()
def closest(eye,target):
    a=V(eye);b=V(target)
    u=(b-a).normalized()
    thru=[]
    for k in range(32):
        hit,p,n,idx,o,m=S.ray_cast(dg,a,u,distance=(b-a).length-.0002)
        if not hit:return '直达',thru
        if not o.hide_render and not any(g.hide_render for g in o.users_collection):
            if o.name.startswith('Guard_Pane_'):
                if o.name not in thru:thru.append(o.name)
            else:return o.name,thru
        a=p+u*.00043
        if (b-a).dot(u)<.00021:return '直达',thru
    return '复查',thru
def coords(o):
    ev=o.evaluated_get(dg)
    return [ev.matrix_world@v.co for v in ev.data.vertices]
h=coords(O['Guard_Hand'])
gl=coords(O['Guard_Cap'])
seat=[p for o in C['Basin'].objects if o.name.startswith('Basin_Seat')for p in coords(o)]
top=max((max(coords(o),key=lambda p:p.z)for o in C['Foliage'].objects),key=lambda p:p.z)
bag=V((-14.18,16.24,1.23))
tray=coords(O['Bag_Body'])
measurements=dict(顶点=list(top),树池座最西=min(v.x for v in seat),最高座面=max(v.z for v in seat),手握面外径=max(v.z for v in h)-min(v.z for v in h),扶手中轴=(max(v.z for v in h)+min(v.z for v in h))*.5-18,
    扶手下至压条=min(v.z for v in h)-max(v.z for v in gl),栏边长度=L,玻璃数=sum(o.name.startswith('Guard_Pane_') for o in C['Guard_Panels'].objects),
    防跌代理=sum(o.name.startswith('Guard_Clear') and o.get('role')=='solid' for o in C['Lookout'].objects),袋底=min(p.z for p in tray),袋顶=max(v.z for v in coords(O['Bag_Lip'])))
def projected(cam,p):
    row=world_to_camera_view(S,cam,p)
    return [round(row.x*1920,2),round((1-row.y)*1080,2),bool(row.z>0 and 0<=row.x<=1 and 0<=row.y<=1),bool(row.z>0 and 0<=row.x<=1 and 108<=row.y*1080<=972)]
data={}
for row in CFG['对照机位']+CFG['补看机位']:
    k=row['id'];cam=O['Cam_'+k]
    yaw,pitch=map(radians,[row['yaw'],row['pitch']])
    target=V((sin(yaw)*cos(pitch),cos(yaw)*cos(pitch),sin(pitch)))
    assert (cam.location-V(row['eye'])).length<.0001 and abs(cam.data.angle-radians(88))<.00001 and (target-cam.matrix_world.to_3x3()@(-Z)).length<.00002
    record={}
    for key,p in [('袋心',bag),('树梢',top),('轨道下缘',V((56.5,84,28.32))),('薄沿',V(O['Ocean_W2']['薄沿L'])),('内凹',V(O['Ocean_W2']['内凹P']))]:
        record[key]=dict(画面=projected(cam,p),首面=closest(cam.location,p))
    data[k]=record
route=[closest(V((-25+.1*k,4+k/30,19.62)),bag) for k in range(61)]
labels=Counter(x[0] for x in route)
details={k:Counter(closest(O['Cam_'+k].location,(-14.12,15.55+.125*j,1.05+.1*i))[0]for i in range(16)for j in range(12)) for k in ('A1','F1')}
out=dict(母版=file.name,摘要=hashlib.sha256(file.read_bytes()).hexdigest(),几何=measurements,帧=52,全机位=data,沿栏袋心=labels,沿栏穿玻璃样点=sum(bool(x[1]) for x in route),沿栏各点=route,取餐区各192点=details,
    说明='像素列依次为 X、Y、16 比 9 画内、保持 88 度水平视角的 20 比 9 画内。视线只越过透明高台玻璃和非渲染代理，玻璃穿越单独列。未穿过柜体玻璃、人物或实心扶手，不按画面通过计。')
with dest.open('x',encoding='utf8')as f:json.dump(out,f,ensure_ascii=False,indent=2)
print(measurements,labels)
print([(k,v['袋心']['首面'],v['袋心']['画面'])for k,v in data.items()if k in ['A','A1','F1','B','G','D','H','R']])
print('入口车底',data['B']['轨道下缘'],'高台树顶',data['A']['树梢'])