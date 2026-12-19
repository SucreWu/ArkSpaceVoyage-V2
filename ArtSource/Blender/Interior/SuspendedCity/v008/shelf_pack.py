"""把中级托盘候选按独立目录归档，检查所有替代实例，避免覆盖试装包原件。"""
from inventory import png_info,ref,fixed
from decode import read_glb
from elements import *
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from pathlib import PurePosixPath
kit=EV/'Kit'
src=EV/'Matte'
base=BIN/'SC_D07_Kit.zip'
archive=BIN/'SC_D07_Shelf.zip'
def mapping():
    shelf=read(EV/'shelf.json')
    assert shelf['装配']==sha(SRC/'SC_Shelf.blend')==read(EV/'mcp_shelf.json')['摘要']
    catalog=read(kit/'instances.json')
    selected=read(EV/'ReadMatte.json')
    assert sha(base)==read(EV/'kit_release.json')['交付']['sha256']
    assert shelf['选用']=='Matte'and shelf['回读']==sha(EV/'ReadMatte.json')
    assert shelf['明细']['原始包']==sha(kit/'instances.json')==selected['原试装']
    assert selected['动作']['相交位置']==0 and selected['动作']['检查位置']==11153
    models={item['id']:item for item in catalog['models']}
    rows=[]
    images={}
    used={}
    for entry in catalog['instances']:
        if entry['sourceCollection']!='Kiosk':continue
        key=entry['id']
        target=shelf['明细']['实例'][key]
        old=models[entry['model']]['lod'][target['层级']]
        candidate=key in selected['实例']
        folder=src if candidate else kit
        path=folder/old['uri']
        info=read(path.with_suffix('.json'))
        sha0=sha(path)
        assert info['sha256']==sha0==target['摘要'] and info['triangles']==target['三角面']
        assert len(info['materials'])==target['材质槽']
        assert info['origin']==models[entry['model']]['sourceOrigin'] and info['lod']==target['层级']
        assert info['key']==entry['model'] and (candidate==(sha0!=old['sha256']))
        assert any(v['id']==key and v['angleZ']==entry['angleZ']and v['translation']==entry['translation'] for v in info['instances'])
        doc,geometry,tex=read_glb(path)
        assert [t['name']for t in doc['materials']]==info['materials']
        assert sum(len(f)for a,f in geometry)==info['triangles']
        assert [(Path(v['file']).stem,v['sha256'])for v in info['textures']]==tex
        if candidate:
            probe=selected['检查'][entry['model']]
            assert probe['摘要']==sha0 and probe['位置误差米']==0
            assert probe['重算手性相反角点数']==probe['重算零切线数']==0
        used[sha0]=path.stat().st_size
        for t in info['textures']:
            picture=png_info(folder/'Textures'/t['file'],folder)
            assert t['sha256']==picture['sha256']
            images[t['sha256']]=picture['rgbaMipBytes'][0]
        rows.append(dict(**entry,bundle='Shelf'if candidate else 'Kit',uri=old['uri'],lod=info['lod'],sha256=sha0,refSha256=old['sha256'],triangles=info['triangles'],slots=len(info['materials'])))
    assert len(rows)==16 and sum(q['bundle']=='Shelf'for q in rows)==4
    assert sum(q['lod']for q in rows)==8
    costs=dict(三角面=sum(q['triangles']for q in rows),材质槽=sum(q['slots']for q in rows),原型文件数=len(used),文件字节=sum(used.values()),纹理内容数=len(images),RGBA8含缩略估算字节=sum(images.values()))
    assert costs['三角面']==19988 and costs['材质槽']==19
    data=dict(project='ArkSpaceVoyage-V2',area='D07',version='v008',stage=5,build='Shelf',base=ref(base,BIN),coordinate=catalog['coordinate'],conversion=catalog['conversion'],scope='16 个亭组实例的中距离摆放候选。bundle 先选资源目录，再按 uri 取文件。只装这份表指定的层级，不叠加放置。其余街区实例沿用 Kit 首级。',cost=costs,instances=rows)
    return data
def source_doc(rows):
    costs=rows['cost']
    return f"""# 悬海城 D07　中距离陈列候选

第 5 段 · v008 · 独立对照件。归档内只有两份中级 GLB，各自内嵌贴图，可以单独打开。完整早餐亭使用同版本的 SC_D07_Kit.zip。这里不含整街、角色、灯光或运行时切换逻辑。

## 选择文件

1. 把两个压缩包分别解到空目录 Kit 和 Shelf。两套资源有同名文件，保持分开。原来的 Kit 观察台始终显示原版。
2. 需要试装中距离组合时，用 Shelf 下 instances.json 的 16 行替代原表中的亭组。每一行先看 bundle 再取 uri。四个实例只用 Shelf 的两种新盘，另两只角包盘和两只杯用 Kit 的原中级，亭架、卷帘、门和纸袋等均保留首级。
3. 进入近看或交互时仍建议用 Kit 完整首级。把手、杯口和角包边缘在斜看时仍有棱角。工程里的 SC_Shelf.blend 已按同一张表装好，固定第 52 帧。SC_Service.blend 为首级对照。

| 摆放对象 | 来源 | 级别 |
| --- | --- | --- |
| L2、L3、R3 | Shelf 的 Tray_Bun | 1 |
| R2 | Shelf 的 Tray_Roll | 1 |
| L1、R1 | Kit 的 Tray_Crescent | 1 |
| Cup_L、Cup_R | Kit 的 Cup | 1 |
| 其余 8 个亭组实例 | Kit | 0 |

## 检查范围

整亭按实例为 {costs['三角面']:,} 个三角面、{costs['材质槽']} 个材质槽。按纹理内容去重，RGBA8 加缩略级约 {costs['RGBA8含缩略估算字节']/1048576:.1f} MiB。这个估算不包含运行时、着色、加载峰值和其他场景。单件动作沿原行程检查 11,153 个位置，未发现支撑以外的面相交，未检验全部同时运动。

原中级圆包的三道截面使中部形成一道尖角。使用四道轮廓，沿截面切向估算法线。每个包多 6 个三角面，十二只共多 72 面。外包围、落点、抽盘方向和枢轴保持。几何、实拍及格式记录见 checks.json。两个原型和纹理均为本项目原创，供本工程修改及派生。保留本次来源和回读记录。美术待审，UE 移动预览、安卓真机待验。
"""
def release():
    rows=mapping()
    report=read(EV/'ShelfScore.json')
    assert report['备选']=='Matte' and report['实拍']==sha(EV/'Display.json')
    checked=read(EV/'CheckMatte.json')
    assert checked['数量']==2 and checked['错误']==checked['警告']==0
    comparison=read(EV/'ShelfMask.json')
    stats=read(EV/'ReadMatte.json')
    folder=BIN/'Shelf'
    folder.mkdir(exist_ok=True)
    inputs=sorted(f for f in src.rglob('*')if f.is_file())
    assert len(inputs)==9
    for p in inputs:
        target=folder/p.relative_to(src)
        target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists():
            with target.open('xb')as stream:stream.write(p.read_bytes())
        assert sha(target)==sha(p)
    fixed(folder/'instances.json',rows)
    check=dict(格式=checked,回读=stats['检查'],行程=stats['动作'],表面与轮廓=read(EV/'Matte.json'),投影统计={k:{a:r[a]for a in ('旧中级','新中级','变化减少比例')}for k,r in comparison['镜头'].items()},原幅实拍=report['实测'],口径=report['说明'])
    fixed(folder/'checks.json',check)
    helpfile=folder/'README.md'
    if not helpfile.exists():
        with helpfile.open('x',encoding='utf8',newline='\n')as stream:stream.write(source_doc(rows))
    assert helpfile.read_text('utf8')==source_doc(rows)
    pieces=sorted([folder/f.relative_to(src)for f in inputs]+[folder/n for n in ('README.md','checks.json','instances.json')])
    info=dict(project=rows['project'],area='D07',stage=5,version='v008',build='Shelf',date='2026-12-15',author='本项目悬海城 D07 环境美术，Codex 协作',use='由同项目试装原型另行派生，供本项目修改、派生和评审。独立备选，未覆盖 Kit。',source=rows['base'],units='m',files=[ref(q,folder)for q in pieces],evidence={p.name:sha(p)for p in (SRC/'SC_Matte.blend',SRC/'SC_Shelf.blend',EV/'mcp_shelf.json',EV/'ShelfScore.json')},status=dict(几何与交换='已在空场景回读两种网格并复查装配。',美术='待验',UE移动预览='待验',安卓真机='待验'))
    fixed(folder/'manifest.json',info)
    pieces.insert(0,folder/'manifest.json')
    assert set(pieces)=={p for p in folder.rglob('*')if p.is_file()}
    index={p.relative_to(folder).as_posix():p for p in pieces}
    if not archive.exists():
        with ZipFile(archive,'x')as z:
            for name,p in index.items():
                z.writestr(ZipInfo(name,(2026,12,15,0,0,0)),p.read_bytes(),compress_type=ZIP_DEFLATED,compresslevel=5)
    with ZipFile(archive)as local,ZipFile(base)as old:
        assert local.testzip()is None and list(index)==local.namelist()
        for name,p in index.items():
            assert not PurePosixPath(name).is_absolute()and '..'not in PurePosixPath(name).parts
            assert hashlib.sha256(local.read(name)).hexdigest()==sha(p)
        table=json.loads(local.read('instances.json'))
        for q in table['instances']:
            chosen=local if q['bundle']=='Shelf'else old
            assert hashlib.sha256(chosen.read(q['uri'])).hexdigest()==q['sha256']
    stamp=dict(归档=ref(archive,BIN),基准=ref(base,BIN),文件数=len(pieces),原型数=2,改动实例=4,从两份归档重取实例数=len(table['instances']),摘要一致=True,装配=sha(SRC/'SC_Shelf.blend'),清单=sha(folder/'manifest.json'),实拍=sha(EV/'ShelfScore.json'),整亭=rows['cost'])
    fixed(EV/'ShelfRelease.json',stamp)
    print('独立备选包',stamp['归档'],stamp['整亭'],flush=True)
if __name__=='__main__':
    if 'check'in sys.argv:print('陈列组合',mapping()['cost'],flush=True)
    else:release()
