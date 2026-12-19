"""由空文件回读与浏览器复测过的相同字节产生独立试装包。原件与试装版各自使用本目录的实例表。"""
from inventory import *
from kit import transfer
from html import escape
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from verify_kit import verify
from hashlib import sha256
folder=EV/'Kit'
groups={'All':'全部','Measure':'标尺','Kiosk':'早餐亭','Home':'住宅','Tree':'主树','Guard':'栏杆','Wave':'悬海'}
names={'Measure':'标尺与试片','Arbor':'主树','Pool':'树池和座椅','Cup':'杯组','Bag':'纸袋','Filter_Left':'左滤杯','Filter_Right':'右滤杯','Guard':'一跨护栏','Home_Bay':'住宅转角','Hatch_L':'左滑窗','Hatch_R':'右滑窗','Slide_A':'近门扇','Slide_B':'远门扇','Staff_Door':'员工侧门','Roller':'收卷组件','Kiosk_Frame':'亭体与柜罩','Tray_Bun':'圆包托盘','Tray_Crescent':'角包托盘','Tray_Roll':'长包托盘','Wave_Near':'近水片','Wave_Far':'远水片'}
tables_list='instances lights service_lights cameras walk anchors mount seam'.split()
def emit(rel,s):
    p=folder/rel
    if p.exists():assert p.read_text('utf8')==s,p
    else:
        with p.open('x',encoding='utf8',newline='\n')as f:f.write(s)
def render_page(assets):
    filters=''.join(f'<button type="button" data-id="{k}" aria-pressed="{str(k=="All").lower()}">{v}</button>'for k,v in groups.items())
    cards=[]
    for r in sorted(assets,key=lambda q:(list(groups).index(q['group']),q['id'])):
        links=''.join(f'<a href="{v["uri"]}">L{v["level"]}　{v["triangles"]:,}</a>'for v in r['lod'])
        cards.append(f'<article class="row" data-id="{r["group"]}"><div><b>{names[r["id"]]}　× {r["instances"]}</b><span>{r["id"]}</span></div><div class="files">{links}</div><p>{escape(r["pivotNote"])}</p></article>')
    assert len(cards)==21
    template=(SRC/'kit_index.html').read_text('utf8')
    return template.replace('@@FILTERS@@',filters).replace('@@CARDS@@','\n'.join(cards))
def notes():
    return """# D07 悬海城 · 错台长街　v008 试装版

本包供《世代舰漫游》工程内修改、派生与评审。依据用户提供的设计和本项目 v005 至 v007 独立母版制作。没有第三方模型和贴图，没有把概念画面贴到几何上。

## 打开

完整解压到新目录，先打开 [review.html](review.html)。在 [viewer.html](viewer.html) 里拖动旋转、滚轮缩放，用“复位镜头”恢复原角度。离线库保留试装版 61 份 GLB 的全部字节，支持 WebGL 2 和 DecompressionStream 的桌面浏览器可本地查看。无法运行三维页时，先看 Proof 原图，也可直接打开 Meshes 下的 GLB。

有 Python 3 时可在本包执行 `python verify.py` 检查清单。脚本只读取本包，不需要第三方库或联网。文件、来源及依赖索引见 [manifest.json](manifest.json)。浏览器与回读摘录见 [checks.json](checks.json)。

## 试装次序

1. 在空文件中先看 SM_SC_Measure。以 1 米立方体和 L 的 90 度转向判断方向。Blender 使用米制，X 右、Y 前、Z 上。GLB 为 (x, z, −y)。街道厘米候选 (100y, 100x, 100z) 未在 UE 试导。只在单一边界换轴。实例局部坐标先绕本地 Z 转 angleZ，再加 translation。gltfTranslation 已按 GLB 坐标给出。
2. 隐藏标尺的两处实例。按 [instances.json](instances.json) 装 20 个原型的 24 个首级实例。不要把三个级别同时铺进场景。每份 GLB 旁的同名 JSON 写明枢轴、运动、实例、材质、构件、UV 及边界。顶点色线性读取。近看、开门和拿取先用 L0。
3. 开槽只改变街面外观，依 [mount.json](mount.json) 处理 13 毫米底板与 20 毫米槽。原始街面和开槽面不可重叠绘制。[walk.json](walk.json) 给出独立的分层支撑与限制。分开梯井、轿厢和厅门，不从紧固件和玻璃推导主路通行。没有引擎碰撞或控制器。
4. 本版已经把两片水的侧沿和柜罩三块玻璃的法线、切线修正写进 GLB。请用同包的实例表，勿重复使用工程原样版的 join.json。W2 的近远两片按共原点 (−24, 80, 44.4) 与约定的半米网格相接。410 个外沿接点对应 [anchors.json](anchors.json) 中指定母面，别的宿主需要重算映射。
5. [cameras.json](cameras.json) 的 eye 是最终光心。脚底和视点分开，眼高 1.62 米只加一次。水平视场 88 度。[lights.json](lights.json) 记录 v007 第 52 帧的 Blender 灯具与曝光。还原试装复拍时，先取原条件，再将 Bread、Case_Lamp_1、Case_Lamp_2 乘以 0.085 一次。其他灯具及曝光不动。[service_lights.json](service_lights.json) 另列完整的灯具形状、本地两轴、原功率、镜面可见性和已应用倍率的 energy。用这份表还原时不要再乘一次。三盏灯均为 1.431 米 × 0.023 米的矩形。实际差异见 checks.json 的“柜内灯组”。街景、人物、其他水体和背景不在本包。B 和 H 原图含配景，仅供对照。
6. 几何回读和桌面交互已复核。美术、UE 移动预览与安卓真机待验。A 宽屏裁树，B 转向架仍受遮挡，G 要看玻璃透射，D 和 H 的手互有遮挡。角度、遮挡或像素误差不能由格式检查代签。

## 材质与动态

- 普通 UV0 使用平铺法线，按投影方向每 8 米对应 2048 像素。UV1 给基础色和 ORM。色图为 sRGB。法线和 ORM 为线性，法线绿通道向上，ORM 为环境遮蔽、粗糙度、金属度。AO 为近距代表面估算。叶片以 UV0 读取自制 RGBA，双面裁切阈值 0.48。透明通道按线性取样。
- 本包默认近检使用 L0。checks.json 的“整亭分组试验”另列三种层级的具体实例、三角面、材质槽与纹理估计。仅在六个托盘上用 L1，再在两只杯子上用 L1，可把整亭 21,524 面降到 19,916 面。材质槽和纹理估算没有随之下降。近看时回到 L0，试验没有改变默认装配。
- 每份原型自带纹理。Textures 中的同名原图用于检查，不要重复加载。首级按摘要去重的 RGBA8 全级缩略估算约为 288 MiB。半分辨率估算 72 MiB。近手小件和叶缘在目标设备仍须复拍。这里没有记录设备常驻。
- 透明部分使用独立玻璃槽。原版弧面端盖拉偏法线，试装版在原有顶点位置重算法线与切线。B/H 图使用只影响亭体玻璃槽的薄板近似。正视反光 0.071，掠射增量 0.34，角度指数 3。每个界面混入 1−√(1−F) 镜面，粗糙度 0.045。该近似没有直接嵌入 GLB。
- 水片单层双面。COLOR_0 的 RGBA 依次为位移权重、薄沿、泡沫、备用。GLB 提供第 52 帧静态几何。[wave.glsl](wave.glsl) 摘自观察台的位移函数。p 为 Blender 米制世界点，w 为红通道，uPhase 用 [seam.json](seam.json) 的“插值系数”逐项传入。按 24 帧每秒，第 1 至 288 帧单程。两个水片和母面始终共享同一帧号。目标引擎需单独处理动态法切线、材质、包围盒和遮挡。
"""
def inspect_files():
    web=read(EV/'kit_web.json')
    assert web['页面摘要']==sha(folder/'viewer.html')and web['库摘要']==sha(folder/'library.js')and not web['错误']
    assert len(web['机位截图'])==66 and len(web['交互断言'])==16 and len(web['行程起终像素变化'])==13
    load=read(EV/'SC_Kit.json')
    assert load['开始网格数']==0 and load['导入件数']==61 and len(load['结果'])==61
    validate=read(EV/'validateKit.json')
    assert validate['错误']==validate['警告']==0 and validate['数量']==61
    props=read(EV/'kit_channels.json')['合计']
    assert props['三角面']==155458 and props['UV1内部相交对数']==props['共位重复面数']==0
    movement=read(EV/'kit_movement.json')
    assert movement['合计位置']==11153 and movement['相交位置']==0
    seam=read(folder/'seam.json')
    assert sha(folder/'seam.json')==sha(EV/'kit_seam.json')and seam['比较次数']==264384 and len(seam['组合'])==9
    assert all(v['动态最大裂缝米']==v['动态法线向量差']==v['动态切线向量差']==max(v['逐通道最大差'].values())==0 for v in seam['组合'])
    assert sha(folder/'walk.json')==read(folder/'mount.json')['通行表摘要']
    agg={k:max(q[k]for q in load['结果'])for k in ['位置误差米','导入法线分量最大误差','原生颜色最大误差','重算零切线数','重算切线最大角差','重算手性相反角点数']}
    results=dict(范围='第 5 段 v008 试装候选。场景渲染与几何、桌面 WebGL 分列。未启动 UE 或安卓。',原始出处=sha(PREV),使用母版=sha(SRC/'SC_Service.blend'),薄板母版=sha(SRC/'SC_Glazing.blend'),柜内灯组=read(EV/'service.json')['控制'],试装母版=sha(SRC/'SC_Fit.blend'),独立回读=sha(SRC/'SC_Kit.blend'),回读差异最大值=agg,格式={k:validate[k]for k in ['校验器','数量','错误','警告']},几何=props,运动={k:movement[k]for k in ['范围','边界','合计位置','相交位置']},桌面={k:web[k]for k in ['浏览器','环境','视口宽与文档宽高','行程起终像素变化','错误','边界']},共边比较次数=seam['比较次数'],改写=read(EV/'Kit.json')['清单'],内存与三角面=read(EV/'kit_footprint.json'))
    combo=read(EV/'MixCheck.json')
    assert combo['来源']==sha(folder/'instances.json')and combo['方案']['Mixed']['合计三角面']==19916
    results['整亭分组试验']={tag:{k:v for k,v in plan.items()if k!='明细'}for tag,plan in combo['方案'].items()}
    assert results['柜内灯组']['倍率']==.085 and results['柜内灯组']['控制量']=='Shelf'
    assert sha(folder/'lights.json')==read(EV/'service.json')['源灯表']
    assert results['使用母版']==read(EV/'mcp_service.json')['摘要']==read(EV/'service.json')['装配']
    for k in ('Measure','Pair02','Kiosk'):
        p=folder/'KitWeb'/(k+'.png')
        assert web['机位截图'][k]['摘要']==sha(p)
        transfer(p,folder/'Proof'/p.name)
    for k in ('B','H'):
        row=next(q for q in read(EV/'ServiceViews.json')if q['镜头']==k)
        p=EV/'Service'/(k+'.png')
        assert row['摘要']==sha(p)and row['输入']==results['使用母版']
        transfer(p,folder/'Proof'/p.name)
    return results
def compile_files():
    assets,images=tables(folder,True)
    assert len(images)==113
    for i,n in enumerate([89206,46762,21820]):
        assert read(EV/'kit_footprint.json')['各级'][i]['全部']['按实例三角面']==n
    page=render_page(assets)
    if 'preview'in sys.argv:
        print('清单模板已核对',len(page),len(assets),len(images))
        return None
    checks=inspect_files()
    transfer(BIN/'service_lights.json',folder/'service_lights.json')
    lighting=read(folder/'service_lights.json')
    assert lighting['baseline']==sha(folder/'lights.json') and lighting['source']==checks['使用母版']
    assert len(lighting['luminaires'])==40 and lighting['matrixError']<.00001
    assert lighting['control']==checks['柜内灯组']
    fixed(folder/'checks.json',checks)
    shader=(SRC/'shader.js').read_text('utf8')
    start=shader.index('vec3 swell(')
    water=shader[start:shader.index('void main()',start)]
    emit('wave.glsl','// Blender 世界米制与原始红通道权重，沿用同一组 24 帧相位。\nuniform vec4 uPhase;\n'+water)
    transfer(SRC/'verify_kit.py',folder/'verify.py')
    emit('README.md',notes())
    emit('review.html',page)
    items=[folder/(n+'.json')for n in tables_list]+[folder/name for name in ['checks.json','README.md','review.html','library.js','viewer.html','wave.glsl','verify.py']]
    items.extend(p for key in ('Meshes','Textures','Proof')for p in (folder/key).rglob('*')if p.suffix in {'.glb','.json','.png'})
    assert len(items)==15+61*2+113+5
    items.sort(key=lambda p:p.relative_to(folder).as_posix())
    assert len(set(items))==len(items)and all(p.relative_to(folder).as_posix().isascii()for p in items)
    raw=read(folder/'instances.json')
    provenance=dict(author='悬海城 D07 原创，Codex 协作',scope='用户提供的设计与同项目母版，供本工程使用、修改、派生和评审。没有第三方模型或贴图。',Gauge='本版原创方向与通道标尺。',D07='v005 早餐亭、v006 近景组合、v007 W2 连续母面与光照，v008 简化几何、树叶裁切和贴图。',hashes={p.name:sha(p)for p in [SRC.parent/'v005/SC_Kiosk.blend',SRC.parent/'v006/SC_D07_Close.blend',PREV,SRC/'SC_Sprigs.blend']})
    for m in assets:
        m['license']='provenance.scope'
        m['status']='已核对空文件回读与桌面离线加载。美术、UE 与真机待验。'
    obj=dict(project='ArkSpaceVoyage-V2',area='D07',version='v008',build='Kit',stage=5,date='2026-12-15',format='glTF 2.0 binary',units='m',axes=raw['coordinate'],axisRule=raw['conversion'],notes=raw['policy'],provenance=provenance,models=assets,textures=images,tables=[n+'.json'for n in tables_list],files=[ref(p,folder)for p in items],status=dict(格式='61 份 GLB 完成校验与回读。',美术='待验',UE移动预览='待验',真机='待验'))
    fixed(folder/'manifest.json',obj)
    assert verify(folder)==len(items)
    return [folder/'manifest.json']+items
def pack(items):
    archive=BIN/'SC_D07_Kit.zip'
    files={p.relative_to(folder).as_posix():p for p in items}
    if not archive.exists():
        with ZipFile(archive,'x')as z:
            for name,p in files.items():
                info=ZipInfo(name,(2026,12,15,0,0,0))
                z.writestr(info,p.read_bytes(),compress_type=ZIP_DEFLATED,compresslevel=5)
    with ZipFile(archive)as z:
        assert z.testzip()is None and z.namelist()==list(files)
        for name,p in files.items():assert sha256(z.read(name)).hexdigest()==sha(p)
    result=dict(交付=ref(archive,BIN),件数=len(files),清单=sha(folder/'manifest.json'),试装说明=sha(folder/'review.html'),回读=sha(EV/'SC_Kit.json'),离线=sha(EV/'kit_web.json'),首级实例三角面=89206,检查='逐项核对归档解压结果、文件长度、SHA256、GLB 头及离线库原始字节。')
    fixed(EV/'kit_release.json',result)
    print('已核对试装包',result['交付'],result['件数'],flush=True)
if __name__=='__main__':
    items=compile_files()
    if items and 'pack'in sys.argv:pack(items)
