"""仅另加检查相机，沿已有折点实走 B 到家门，或从 A 沿高台走向 F。同一套表演和天光按原始时间轴播放。"""
from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import *
from math import degrees,dist
from bpy_extras.object_utils import world_to_camera_view
source=HERE/'SC_Light.blend'
assert bpy.app.background and Path(bpy.data.filepath)==source
audit=json.loads((OUT/'audit.json').read_text('utf8'))
assert hashlib.sha256(source.read_bytes()).hexdigest()==audit['摘要']
target,base,*options=sys.argv[sys.argv.index('--')+1:]
assert options in ([],['Upper'])
upper=bool(options)
dest=HERE/(target+'.blend')
record=OUT/(base+'.json')
if dest.exists()or record.exists():raise FileExistsError('只写新路径')
cams={r['id']:r for r in CFG['对照机位']+CFG['补看机位']}
def foot(key):
    if not isinstance(key,str):return key
    return cams[key]['foot']if key in cams else CFG['候选锚点'][key]
route=list(map(foot,CFG['候选路线']['近景复核'][:8]))
assert route[0]==cams['B']['foot']and route[-1]==cams['J']['foot']
# 每段用半个余弦加速与减速，拐角处停稳。加速段长度以帧为单位。
legs=[(1,51,9),(52,100,10),(100,133,9),(133,154,8),(155,176,8),(176,207,8),(207,280,10)]
keys={1:'B',26:'BG',51:'G',52:'G',76:'GD',100:'D',154:'H',155:'H',280:'J',288:'J'}
if upper:
    path=CFG['候选路线']['主线闭环']
    offset=path.index('A')
    assert path[offset+1]=='F'
    route=[foot(k)for k in path[offset:offset+2]]
    assert route[0]==foot('A1') and route[1]==foot('F1')
    legs=[(104,166,15)]
    keys={1:'A',9:'A',49:'A1',52:'A1',62:'A1',102:'A',104:'A',166:'F',173:'F',225:'F1',235:'F1',285:'F',288:'F'}
length=[dist(a,b)for a,b in zip(route,route[1:])]
peaks=[d*24/(end-begin-ramp)for d,(begin,end,ramp)in zip(length,legs)]
assert max(peaks)<=3.65
def amount(frame,begin,end,ramp):
    q=max(0,min(end-begin,frame-begin))
    v=end-begin-ramp
    def partial(n):return .5*(n-ramp/pi*sin(pi*n/ramp))/v
    if q<=ramp:return partial(q)
    if q>=end-begin-ramp:return 1-partial(end-begin-q)
    return (q-ramp*.5)/v
def locate(frame):
    pt=list(map(float,route[0]))
    for a,b,interval in zip(route,route[1:],legs):
        t=amount(frame,*interval)
        for axis in range(3):pt[axis]+=(b[axis]-a[axis])*t
    return pt
def facing(frame):
    def pair(k):return [cams[k][tag]for tag in ('yaw','pitch')]
    knots=[(1,pair('B')),(51,pair('G')),(52,pair('G')),(100,pair('D')),(154,pair('H')),(155,pair('H')),(192,[-67,1]),(280,pair('J')),(288,pair('J'))]
    if upper:knots=[(n,pair(k))for n,k in keys.items()]
    for (i,u),(j,v) in zip(knots,knots[1:]):
        if i<=frame<=j:
            r=(frame-i)/(j-i)
            t=r*r*(3-2*r)
            return [a+(b-a)*t for a,b in zip(u,v)]
    raise ValueError(frame)
initial_objects=len(O)
cam=bpy.data.objects.new('Cam_Route',O['Cam_B'].data.copy())
S.collection.objects.link(cam)
cam.data.name='Lens_Route'
cam.rotation_mode='XYZ'
cam['scope']=('沿上层 A 到 F 复看。' if upper else '沿近景折线复走。')+'仅为辅助镜头，固定 A 和 H 另存。'
for frame in range(1,289):
    a,b=facing(frame)
    cam.location=V(locate(frame))+V((0,0,1.62))
    cam.rotation_euler=(radians(90+b),0,-radians(a))
    for prop in ('location','rotation_euler'):cam.keyframe_insert(data_path=prop,frame=frame)
linear(cam)
for i,k in keys.items():S.timeline_markers.new('Path_'+k+'_'+str(i),frame=i)
S.camera=cam
S.render.resolution_x=1280
S.render.resolution_y=720
S.render.resolution_percentage=100
S.frame_set(52)
S.render.filepath='//SC_Upper_Frame.png' if upper else '//SC_Walk_Frame.png'
bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
# 回读另存的母版，以逐帧取样的相机位置与袋体首面为准。
bpy.ops.wm.open_mainfile(filepath=str(dest),load_ui=False,use_scripts=False)
s=bpy.context.scene
obj=bpy.data.objects
cam=obj['Cam_Route']
assert s.camera==cam and len(obj)==initial_objects+1
dg=bpy.context.evaluated_depsgraph_get()
def ray(point):
    pos=cam.location.copy()
    direction=(point-pos).normalized()
    for _ in range(35):
        d=(point-pos).length-.0001
        if d<0:return '直达'
        hit,at,_,idx,o,_=s.ray_cast(dg,pos,direction,distance=d)
        if not hit:return '直达'
        if o.visible_camera and not o.hide_render and not any(c.hide_render for c in o.users_collection):
            if not o.name.startswith(('Guard_Pane_','Case_Glass','Hull_Glass','Shaft_Main')):return o.name
        pos=at+direction*.00028
    return '交点过多'
rows=[];previous=None
for frame in range(1,289):
    s.frame_set(frame)
    m=cam.matrix_world
    key=keys.get(frame)
    assert abs(cam.data.angle_x-radians(88))<1.e-5 and not cam.data.dof.use_dof
    delta=max(abs(m[y][x]-obj['Cam_'+key].matrix_world[y][x])for y in range(4)for x in range(4))if key else 0
    assert delta<1.e-5,(key,delta)
    pos=m.translation.copy()
    gap=(pos-(V(locate(frame))+V((0,0,1.62)))).length
    speed=0 if previous is None else (pos-previous).length*24
    assert speed<=3.6501 and gap<.00001
    previous=pos
    v=V((-14.18,16.24,1.15))+obj['Bag_Body'].location
    expected=V((-14.18,16.24,1.15))+V(audit['逐帧'][frame-1]['袋体位移'])
    assert (v-expected).length<.00002
    projected=world_to_camera_view(s,cam,v)
    ok=bool(projected.z>0 and 0<=projected.x<=1 and 0<=projected.y<=1)
    rows.append(dict(帧=frame,机位=key,脚底=locate(frame),方位及仰角=facing(frame),实际光心=list(pos),世界矩阵=[list(r)for r in m],速度米每秒=speed,匹配最大分量误差=delta,袋心入画=ok,袋心首面=ray(v)if ok else '画外',袋心屏幕比例=[float(projected.x),1.-float(projected.y)]if ok else None))
    if upper:
        refs={'出餐点':V((-14.18,16.24,1.23)),'树冠内点':V((12,25,10.2)),'第二车窗':V((55.165,84.77+audit['逐帧'][frame-1]['列车位移米'],29.41))}
        items={}
        for tag,point in refs.items():
            loc=world_to_camera_view(s,cam,point)
            inside=bool(loc.z>0 and 0<=loc.x<=1 and 0<=loc.y<=1)
            items[tag]={'入画':inside,'屏幕比例':[float(loc.x),1.-float(loc.y)]if inside else None,'首面':ray(point)if inside else '画外'}
        rows[-1]['地标取样']=items
    if frame%48==0:print('已复核行进机位',frame,flush=True)
data=dict(输入=audit['摘要'],源文件=source.name,复走母版=dest.name,摘要=hashlib.sha256(dest.read_bytes()).hexdigest(),折点=route,每段起止帧与加减速帧=legs,水平米=sum(length),连续速度上限=max(peaks),逐帧最高速度=max(k['速度米每秒']for k in rows),说明='在副本上仅增加路径相机和时间标记。从 B 起走，在第 52 帧到 G，共同承重。按近景复核的七段折线走到 J。光心为脚底加 1.62 米，水平视场 88°。角度做平滑转动。袋心首面只反映一个点，不等价于整袋或手的可见性。未参与门禁与游戏碰撞。',实测=rows)
if upper:
    data['说明']='在同一高台补看。固定 A 原位低头到 A1，抬头再沿原折线走到 F，转向 F1 后回到 F。第 52 帧到 A1，F1 取袋动作已结束，出餐点与当时实际袋心分列。地标只测一个空间点。眼高只叠加一次，所有固定机位均保留。'
    assert all(r['脚底'][2]==18 for r in rows)
    assert all(abs(r['实际光心'][2]-19.62)<1e-5 for r in rows)
    assert abs(sum(r['速度米每秒']/24 for r in rows)-sum(length))<.0001
    print('高台核对',[(r['机位'],r['帧'],r['袋心首面'],r['地标取样']['出餐点']['首面'])for r in rows if r['机位']],flush=True)
with record.open('x',encoding='utf8')as f:json.dump(data,f,ensure_ascii=False,indent=2)
print('路径复核完成',data['水平米'],data['逐帧最高速度'],flush=True)