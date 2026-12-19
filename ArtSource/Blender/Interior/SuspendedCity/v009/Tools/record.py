"""对照正式工程请求值、独立工程选择和实际移动预览日志。输出留证，保持输入只读。"""
from pathlib import Path
import csv, json, re, sys, hashlib, math, itertools, struct
from collections import Counter

prj=Path(__file__).resolve().parents[1]
repo=Path(sys.argv[1]).resolve()
home=repo/'Saved/Cabin/SuspendedCity'
run=home/'v009'
work=run/'5A'
asset=repo/'ArtSource/Blender/Interior/SuspendedCity'
derived=repo/'ArtSource/Derived/Interior/SuspendedCity'
plan=repo/'docs/art/母舰内部/悬海城/新版'
inp=prj/'Input'
kit=inp/'Kit'
logs=prj/'Logs'
raw=work/'Tables'
raw.mkdir(exist_ok=True)
survey=prj/'Content/Survey'

def txt(path):
    return path.read_text(encoding='utf-8-sig',errors='replace')
def read(path):
    return json.loads(txt(path))
def save(name,value):
    (raw/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def digest(path):
    with path.open('rb') as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
        return h.hexdigest()
def table(name,headers,rows):
    with (raw/name).open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f)
        out.writerow(headers)
        out.writerows(rows)
def numbers(seq):
    return ' / '.join(f'{v:.3f}'.rstrip('0').rstrip('.') for v in seq)

layout=read(survey/'layout.json')
mapping=read(inp/'assembly.json')
index=read(inp/'kit_index.json')
rb=read(inp/'ue_load.json')
materials=read(survey/'slots.json')
views=read(survey/'views.json')
actions=read(survey/'actions.json')['actions']
fixed=txt(logs/'Fixed.log')
check=txt(logs/'Check.log')
logshots=['Fixed','Wide','Street','Upper','Sky']
cfg={}
targets={}
base=read(kit/'instances.json')
paths=[derived/'v008/SC_D07_Kit.zip',asset/'v007/SC_Light.blend',asset/'v008/SC_Service.blend',home/'v007/arrival.json',home/'v007/recall.json',
       repo/'ArkSpaceVoyage.uproject',repo/'Config/DefaultEngine.ini',repo/'Source/ArkSpaceVoyage/Private/ArkSpaceVoyage.cpp',
       repo/'Source/ArkSpaceVoyage/Private/ArkSurveySubsystem.cpp',repo/'Source/ArkSpaceVoyage/Private/ArkCameraPawnInterior.cpp']
paths+=sorted(plan.glob('0[1-5]-*'))
files={path.relative_to(repo).as_posix():{'sha256':digest(path),'bytes':path.stat().st_size} for path in paths}
assert files[paths[0].relative_to(repo).as_posix()]['sha256']=='100018f559d6bbf1770c07a38dbe3b4273ab753ce8e022e43ec801434529b8d3'
assert digest(paths[1])==read(kit/'anchors.json')['source']
save('inputs.json',files)
models=list((kit/'Meshes').rglob('*.glb'))
assert len(models)==61 and sum(f.stat().st_size for f in models)==28956000
def config(f):
    data={}
    for k,v in re.findall(r'^(r\.[^=\s]+)=(.*)$',txt(f),re.M):
        data[k]=float({'True':'1','False':'0'}.get(v.strip(),v.strip()))
    return data
def settings(path):
    return {k:float(v) for k,v in re.findall(r'Set(?:Int|Float)CVarByCode\(TEXT\("([^"]+)"\), ([-.\d]+)f?\)',txt(path))}
expected=config(paths[6])
origin={k:'DefaultEngine.ini' for k in expected}
expected.update(settings(paths[7]))
origin.update({k:'ArkSpaceVoyage.cpp' for k in settings(paths[7])})
local=config(prj/'Config/DefaultEngine.ini')
local.update(settings(prj/'Source/D07Slice/D07Slice.cpp'))
for key in ['r.ScreenPercentage','r.SecondaryScreenPercentage.GameViewport']:
    assert key in txt(prj/'Source/D07Slice/D07Walk.cpp') and key in txt(paths[8])
    origin[key]='ArkSurveySubsystem.cpp / Native100 基准'
    expected[key]=local[key]=100.
for tag in logshots:
    log=txt(logs/(tag+'.log'))
    assert '已装配 48 个组件，蒙皮角色 2 人，动态材质 9 份' in log
    assert not re.search(r'LogD07: Error:|Fatal error|D07[/\\]Materials[/\\].{1,130}: Failed to compile Material',log)
    assert '特性级别 ES3_1' in log and '移动路径=1' in log
    cfg[tag]={k:float(v) for k,v in re.findall(r'图形配置 ([^=\s]+)=([-\d.]+)',log)}
    res=re.search(r'实?独立样段 v009 视口 (\d+)×(\d+)',log)
    rt=re.search(r'渲染目标 移动预览 RHI=(\w+) 移动路径=(\d) 宽=(\d+) 高=(\d+) 采样=(\d+) 格式=(\w+)',log)
    assert res and rt
    targets[tag]=dict(viewport=list(map(int,res.groups())),rhi=rt[1],path=rt[2],internal=[int(rt[3]),int(rt[4])],samples=int(rt[5]),format=rt[6])
    assert targets[tag]['viewport']==targets[tag]['internal'] and targets[tag]['samples']==4
    assert len(cfg[tag])==27 and all(expected[k]==local[k]==cfg[tag][k] for k in cfg[tag])
table('configuration.csv',['属性','依据','正式工程请求','样段请求','固定图实值','宽屏实值','街面片','高台片','仰看片','预览偏差','安卓实值'],
    [[k,origin[k],expected[k],local[k]]+[cfg[tag][k] for tag in logshots]+['无','待验'] for k in sorted(cfg['Fixed'])])
save('targets.json',targets)

runtime={m[0]:m[1:] for m in re.findall(r'实例 (\S+) 原型 (\S+) 坐标 X=(-?[\d.]+) Y=(-?[\d.]+) Z=(-?[\d.]+) 偏航 (-?[\d.]+) 三角面 (\d+) UV (\d+) 顶点色 (\d+) 材质槽 (\d+)',fixed)}
assert len(runtime)==46
groups={m['mesh']:m for m in mapping['mapping'].values()}
assert len(groups)==41
records=[];sums=Counter();members=Counter()
for v in layout['actors']:
    key=v['id']; name=v['mesh'];yaw=v['yaw']
    originv='v008 试装包'
    if v['group']=='Actor':
        who=next(x for x in mapping['people'] if x['name']==key)
        assert rb[key]['type']=='SkeletalMesh' and rb[key]['anim']=='AnimSequence'
        records.append([key,'v007 人物','骨骼动作','/Game/D07/People/'+name,numbers(v['pos']),yaw,who['triangles'],'未从显卡回读','2 组输入','蒙皮分区','M_CT_People','AS_'+key+'，骨骼 '+str(len(who['bones']))])
        sums['skinInput']+=who['triangles']
        continue
    row=runtime[key]
    assert row[0]==name and max(abs(float(a)-b) for a,b in zip(row[1:4],v['pos']))<.002 and abs(float(row[4])-yaw)<.01
    assert int(row[5])==rb[name]['triangles']
    src=groups[name]
    if name.startswith('SM_SC_'):
        cat='标尺' if v['group']=='Gauge' else '首级'
        item=next(q for q in base['instances'] if q['id']==key)
        assert abs(yaw+item['angleZ'])<.001 and max(abs(a-b) for a,b in zip(item['streetCm'],v['pos']))<.01
        assert digest(kit/'Meshes'/src['source'])==src['sourceSha256']
    elif name.startswith('SM_FX_'):
        originv='独立派生';cat='光、水与鱼'
    else:
        originv='v007' if v['group'] in ['Train','Car','Lift'] or key.startswith('LiftDoor_') else 'v008'
        cat='配景及动态'
    tri=sum(part['triangles'] for part in src['parts'])
    mats=[materials.get(m,m) for m in rb[name]['slots']]
    assert all((prj/'Content/D07/Materials'/(m+'.uasset')).is_file() for m in mats)
    records.append([key,originv,cat,'/Game/D07/Meshes/'+name,numbers(v['pos']),yaw,tri,int(row[5]),row[6],row[7],' / '.join(mats),'已隐藏' if cat=='标尺' else '按原型实例装配'])
    members[cat]+=1;sums[cat]+=int(row[5])
assert sums['首级']==89206 and members['首级']==24 and members['标尺']==2
table('instances.csv',['实例','出处','用途','UE 资源','枢轴 XYZ 厘米','偏航度','输入三角面','UE 首级三角面','UV 组','顶点色数','材质','备注'],records)
tex=read(inp/'texture_load.json')
seen=re.findall(r'纹理 (T_\w+) (\d+)x(\d+) 格式=(\w+) 常驻级=(\d+) 总级=(\d+) 首级=(\d+) 常驻估算字节=(\d+)',check)
assert len(seen)==len(tex)==40
rows=[]
for name,x,y,fmt,resident,mips,first,amount in seen:
    m=tex[name]
    assert m['srgb']==name.startswith('T_Base_') and m['flip']==name.startswith('T_Normal_')
    use=[s for s,p in mapping['materials'].items() if name in (p.get(k,{}).get('name') for k in ('Base','Normal','ORM'))]
    rows.append([name,x,y,fmt,m['srgb'],m['flip'],mips,resident,first,amount,' / '.join(use) or '波场和聚光'])
table('textures.csv',['纹理','宽','高','PC ES3.1 格式','sRGB','翻转绿通道','总级','常驻级','常驻首级','常驻字节估算','来源槽'],sorted(rows))
for kind,pair in mapping['materials'].items():
    if pair['kind']=='Body': assert [pair[x]['uv'] for x in ('Base','ORM','Normal')]==[1,1,0]
    if pair['kind']=='Foliage': assert pair['double'] and pair['cutoff']==.48 and pair['Base']['uv']==0

# 在中间网格中校验方块八个角点和法线方向。两实例的旋转与边长另外看实际画面。
geo=(inp/'Geometry/SM_SC_Measure.d7m').read_bytes()
n,tri=struct.unpack_from('<II',geo,72)
xyz={tuple(round(z,3) for z in struct.unpack_from('<fff',geo,80+72*i)) for i in range(n)}
corners=list(itertools.product([100.,200.],[100.,200.],[0.,100.]))
assert all(c in xyz for c in corners)
faceCount=0
plate=[]
for j in range(tri):
    ids=struct.unpack_from('<III',geo,80+72*n+12*j)
    pts=[struct.unpack_from('<18f',geo,80+72*i) for i in ids]
    if all(tuple(round(x,3) for x in v[:3]) in corners for v in pts):
        for v in pts:
            assert abs(sum((x-c)*m for x,c,m in zip(v[:3],(150.,150.,50.),v[3:6]))-50.)<.02
        faceCount+=1
    for v in pts:
        if abs(v[0]-106.3)<.02 and v[3]<-.99 and v[2]>51.6:
            plate.append([round(x,3) for x in v[:12]])
assert faceCount==12 and len(plate)==6
assert all(q[3:10]==[-1.,0.,0.,0.,1.,0.,1.] for q in plate)
assert all((q[2]>90)==(q[11]<.1) for q in plate)
assert all((q[1]>270)==(q[10]>.9) for q in plate)
assert len(actions)==len(views['phase'])==288 and views['phase'][51]==[0.,0.,0.,0.]
assert views['phase']==read(kit/'seam.json')['插值系数']
def maxspeed(name):
    seq=layout[name]
    return max(math.dist(a[:3],b[:3]) for a,b in zip(seq,seq[1:]))*.24
assert max(maxspeed('ground'),maxspeed('upper'))<=3.651
assert all(actions[k]['train'][0]<actions[k-1]['train'][0] for k in range(1,288))
assert actions[0]['lift'][2]==0 and abs(actions[-1]['lift'][2]-1800)<.01
travel={key:maxspeed(key) for key in ('ground','upper')}
gauge={'cubeFaces':faceCount,'platePositionNormalTangentUV':plate,'cornersCm':corners,'viewport':'Gauge','yaw':[runtime['Ref_Base'][4],runtime['Ref_Left'][4]]}
act={'trainXcm':[actions[0]['train'][0],actions[-1]['train'][0]],'liftZcm':[0,actions[-1]['lift'][2]],'bagDeltaCm':{str(k):actions[k-1]['bag'] for k in (1,52,68,100,126,154)}}
cases={c['id']:c for c in views['views']+layout['more']}
source_views={v['id']:v for v in read(kit/'cameras.json')['views']}
camera=[]
for key in ('B','G','D','H','J','A','A1','F','F1','C','E'):
    v=cases[key];rawcam=source_views[key]
    assert max(abs(v['eye'][j]-rawcam['eye'][i]*100) for j,i in enumerate([1,0,2]))<.001
    rec=re.search(r'采集 '+key+r'(?:_280)? 光心 X=(-?[\d.]+) Y=(-?[\d.]+) Z=(-?[\d.]+) 朝向 P=(-?[\d.]+) Y=(-?[\d.]+) R=-?[\d.]+ 水平视场 ([\d.]+)',fixed)
    assert rec and max(abs(a-b) for a,b in zip(map(float,rec.groups()),[*v['eye'],v['pitch'],v['yaw'],88.]))<.002
    camera.append([key,numbers(rawcam['eye']),numbers(v['eye']),v['yaw'],v['pitch'],88.,280 if key=='J' else 52])
table('cameras.csv',['机位','源光心 XYZ 米','UE 实测光心 XYZ 厘米','偏航','俯仰','水平视场','选图帧'],camera)
report=dict(version='v009',engine=re.search(r'LogInit: Engine Version: (.*)',fixed)[1],targets=targets,
    shaderSettings=len(cfg['Fixed']),runtimeMeshes=len(runtime),triangles=sums,instances=members,texCount=len(tex),residentBytesEstimate=sum(int(r[-1]) for r in seen),
    formatCounts=Counter(r[3]for r in seen),nonzeroFirst=[r[0] for r in seen if r[-2]!='0'],basis=mapping['basis'],measure=gauge,
    connections=mapping['edge'],motion=act,topSpeed=travel,film=read(work/'film.json')['streams'][0],deformationMarginsCm=read(inp/'bounds.json') if (inp/'bounds.json').exists() else {})
for tag,n in [('Street',288),('Upper',288),('Sky',96)]:
    assert all((work/tag/f'{tag}_{i:04}.png').stat().st_size>20000 for i in range(1,n+1))
assert report['film']['nb_frames']=='672' and report['film']['duration']=='28.000000'
save('audit.json',report)
print('完成预览复核',report['engine'],sums,members,travel,report['residentBytesEstimate'])
