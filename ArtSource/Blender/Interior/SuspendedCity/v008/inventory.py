"""按 GLB 内嵌资源核算试件，区分磁盘、展开估算和整帧实测。仅在检查齐全后封存索引。"""
from decode import *
def ref(p,base=ROOT):
    return dict(uri=p.relative_to(base).as_posix(),bytes=p.stat().st_size,sha256=sha(p))
def fixed(p,d):
    if p.exists():
        if read(p)!=d:raise ValueError('本版本的记录已不同，不能覆盖 '+p.name)
    else:rec(p,d)
def png_info(p,base=BIN):
    b=p.read_bytes()
    assert b[:8]==bytes.fromhex('89504e470d0a1a0a')and b[12:16]==b'IHDR'
    w,h,bits,kind=struct.unpack_from('>IIBB',b,16)
    assert bits in (8,16)and kind in (2,6)
    def size(i):
        x=max(1,w>>i)
        y=max(1,h>>i)
        n=4*x*y
        while x>1 or y>1:
            x=max(x//2,1);y=max(y//2,1)
            n+=4*x*y
        return n
    k=p.stem.split('_')[-1]
    return dict(**ref(p,base),width=w,height=h,pngBits=bits,colorspace='sRGB' if k in ['C','RGBA'] else 'Linear',role={'C':'基础色','RGBA':'叶片裁切，透明度按线性使用','ORM':'遮蔽、粗糙度、金属度','N':'切线空间法线，正绿向上'}[k],rgbaMipBytes=[size(i)for i in (0,1,2)])
def scope(entries,images):
    allrefs=[images[t['file']]for m in entries for t in m['textures']]
    unique=list({k['sha256']:k for k in allrefs}.values())
    def byte_sum(items,level):
        return sum(t['rgbaMipBytes'][level]for t in items)
    return dict(原型文件数=len(entries),实例数=sum(len(m['instances'])for m in entries),文件三角面=sum(m['triangles']for m in entries),按实例三角面=sum(m['triangles']*len(m['instances'])for m in entries),按实例材质槽=sum(len(m['materials'])*len(m['instances'])for m in entries),文件字节=sum(m['bytes']for m in entries),纹理内嵌次数=len(allrefs),内嵌纹理字节=sum(k['bytes']for k in allrefs),纹理摘要种类=len(unique),纹理未合并展开字节=byte_sum(allrefs,0),纹理同摘要合并展开字节=byte_sum(unique,0),合并后缩一级估算字节=byte_sum(unique,1),合并后缩两级估算字节=byte_sum(unique,2))
def tables(base=BIN,kit=False):
    ins=read(base/'instances.json')
    assert len(ins['models'])==21 and len(ins['instances'])==26
    assert len({m['id']for m in ins['instances']})==26
    images={p.name:png_info(p,base)for p in sorted((base/'Textures').glob('*.png'))}
    items=[]
    assets=[]
    for model in ins['models']:
        key=model['id']
        count=sum(1 for o in ins['instances']if o['model']==key)
        levels=[]
        for row in model['lod']:
            p=base/row['uri']
            j=p.with_suffix('.json')
            m=read(j)
            assert row['sha256']==m['sha256']==sha(p)
            assert row['triangles']==m['triangles'] and row['slots']==m['materials'] and m['key']==key
            assert row['level']==m['lod'] and count==len(m['instances']) and m['bytes']==p.stat().st_size
            doc,prims,imgs=read_glb(p)
            assert [t['name']for t in doc['materials']]==m['materials']
            assert sum(len(f)for a,f in prims)==m['triangles']
            assert [(Path(d['file']).stem,d['sha256'])for d in m['textures']]==imgs
            assert all(images[q['file']]['sha256']==q['sha256']for q in m['textures'])
            assert len(m['materials'])<=2 and m['origin']==model['sourceOrigin']
            items.append(m)
            levels.append(dict(**row,bytes=m['bytes'],details=ref(j,base),textures=[images[t['file']]['uri']for t in m['textures']],uv=m['charts']))
        assets.append(dict(id=key,source='Gauge' if key=='Measure' else 'D07',group='Measure'if key=='Measure'else model['category'],scale=1,pivotXYZ=model['sourceOrigin'],pivotNote=model['pivot'],movement=model['motion'],instances=count,collision=model['collision'],lod=levels))
    assert len(items)==len(list((base/'Meshes').rglob('*.glb')))==61
    assert set(images)=={t['file'] for m in items for t in m['textures']}
    hashes={m['sha256']for m in items}
    for n,k in ([('kit_channels','逐件'),('SC_Kit','结果')]if kit else [('channels','逐件'),('SC_Exchange','结果')]):
        assert hashes=={r['摘要']for r in read(EV/(n+'.json'))[k]}
    assert hashes==set(read(EV/('kit_web.json'if kit else 'Web.json'))['校验散列'])
    allsets=[]
    for lod in (0,1,2):
        selected=[m for m in items if m['lod']==lod and m['key']!='Measure']
        assert len(selected)==20
        group={g:scope([m for m in selected if m['group']==g],images)for g in ('Kiosk','Tree','Guard','Home','Wave')}
        allsets.append(dict(级别=lod,全部=scope(selected,images),分组=group))
    result=dict(计算口径='按文件和实例分别计数。同级只装一套，不计标尺。汇总列是整个文件库，含标尺和全部级别，不能用作同时出图预算。材质槽乘实例未扣除剔除、批次合并，也未叠加额外通道。',估算限制='只估图像本身，按 RGBA8 未压缩全级缩略纹理逐层求和。未合并按每份 GLB 一次计，合并按字节相同的 SHA256 共用。缩级是假设从低分辨率开始加载，不代表文件已缩图，不含采样器、渲染目标、其他场景、缓存或驱动开销。不是设备常驻、显存或整帧帧耗。',汇总=scope(items,images),各级=allsets,独立图像数量=len(images),独立图像字节=sum(i['bytes']for i in images.values()),目录约定='同一张纹理既嵌入 GLB 又单列在 Textures 下。GLB 可独立打开。单列文件供检查、重用和材质转换。')
    fixed(EV/('kit_footprint.json'if kit else 'footprint.json'),result)
    print('整库',result['汇总'])
    for r in allsets:print('单级',r['级别'],r['全部'])
    return assets,list(images.values())
def inventory():
    assets,images=tables()
    if 'lock'not in sys.argv:return
    def rel(paths):return [ref(p)for p in paths]
    for m in assets:
        m['license']='provenance.scope'
        m['status']='原样回读。几何和桌面观察另见检查记录，美术、UE 和真机待验。'
    files=['instances','cameras','walk','lights','service_lights','mount','join','anchors']
    checks=('survey foundation SC_Check SC_Exchange channels seam validator surface_check walk_check articulation Web footprint context no_glass surface_study surface_extra adapt '
            'mcp_exchange mcp_surface mcp_mount mcp_joined framing_check bench mip angle precision contrast Steps lod_street lod_mask mount Mounted depth_order bed_check mount_contrast sill '
            'join join_check RimGap gap_pixels Ridge Ridge_compare texture_report leaf_alpha mcp_kit mcp_fit mcp_glazing SC_Kit Kit kit_channels kit_seam validateKit kit_web kit_movement kit_footprint fit_kit Ward Fitted pane Glazed facescan optic_check kit_release kit_test kit_bench tour tour_test reel reel_play reel_levels service ServiceViews ServiceRead RaysG DimTrial OffTrial BreadTrial SoftTrial cabinet_score mcp_service mcp_window Deliveries MixCheck MixMask MixTrays MixCups MixCompare bag_overlap '
            'Crust Matte CheckCrust CheckMatte ReadCrust ReadMatte ShelfTrial ShelfMask ShelfProbe shelf StudyRead mcp_shelf Display ShelfScore ShelfRelease ShelfVerify DeckTest DeckTrace deck_read deck_page deck_test').split()
    def get(key):return json.loads((EV/(key+'.json')).read_text('utf-8-sig'))
    for key in checks:assert (EV/(key+'.json')).is_file(),key
    assert len(set(checks))==len(checks)
    assert get('survey')['SHA256']==sha(PREV)
    assert get('validator')['数量']==61 and get('validator')['错误']==get('validator')['警告']==0
    assert get('SC_Exchange')['开始网格数']==0 and get('SC_Exchange')['导入件数']==61
    assert get('channels')['合计']['UV1内部相交对数']==get('channels')['合计']['共位重复面数']==0
    assert get('articulation')['相交位置']==get('walk_check')['无支撑']==0
    for key in ('Exchange','Surface','Mount','Joined','Kit','Fit','Glazing','Service'):
        assert get('mcp_'+key.lower())['摘要']==sha(SRC/('SC_'+key+'.blend'))
    assert get('surface_check')['组合最大缝隙米']==[[0,0,0]]*3 and get('seam')['比较次数']==264384
    assert get('surface_check')['摘要']==get('mcp_surface')['摘要']
    assert get('join_check')['接点']==sha(BIN/'anchors.json')and len(read(BIN/'anchors.json')['hostVertexIds'])==410
    assert get('join_check')['增量表']==sha(BIN/'join.json')and get('join_check')['最大值米'][3]==0
    assert get('join_check')['装配']==get('mcp_joined')['摘要']==get('Ridge')['拼接']
    assert get('mount')['装配']==get('mcp_mount')['摘要']==get('Ridge')['装配']
    assert sha(BIN/'mount.json')==get('mount')['开槽数据']
    assert get('gap_pixels')['对照'][1]['橙色背景像素']==0 and get('mount_contrast')['交叠复算']['新合计']<1.e-8
    assert len(get('Steps')['画面'])==len(get('lod_street')['试验'])==16
    assert len(get('Ridge')['画面'])==27 and get('Ridge_compare')['来源']==sha(EV/'Ridge.json')
    assert len(get('Mounted'))==4
    assert get('Web')['页面摘要']==get('bench')['页面']==sha(EV/'viewer.html')
    assert get('Web')['库摘要']==get('bench')['库']==get('mip')['库']==sha(EV/'library.js')
    assert get('mip')['页面']==sha(EV/'study.html') and not get('Web')['错误']and not get('mip')['页面异常']
    assert len(get('mip')['画面'])==52 and len(get('bench')['分组'])==6
    assert get('texture_report')['ok']and get('leaf_alpha')['ok']and len(get('texture_report')['assets'])==113
    assert sha(BIN/'Textures/T_SC_Leaf_RGBA.png')==sha(EV/'SC_Sprigs.png')
    kit=EV/'Kit'
    assert get('SC_Kit')['导入件数']==61 and get('SC_Kit')['开始网格数']==0
    assert get('validateKit')['数量']==61 and get('validateKit')['错误']==get('validateKit')['警告']==0
    assert get('kit_channels')['合计']['UV1内部相交对数']==get('kit_channels')['合计']['共位重复面数']==0
    assert get('kit_seam')['比较次数']==264384 and get('kit_movement')['相交位置']==0
    assert get('Kit')['改写']==7 and get('Kit')['当前表']==sha(kit/'instances.json')
    assert get('fit_kit')['装配']==get('mcp_fit')['摘要']==get('pane')['输入']
    assert get('mcp_glazing')['摘要']==get('pane')['装配']==get('service')['输入']
    assert get('mount')['脚本']==sha(EV/'Build/mount.py')
    assert 'D07_Service' in get('mcp_window')['回读']['Cam_G']and 'camera Cam_G' in get('mcp_window')['回读']['Cam_G']
    assert get('mcp_window')['摘要']==get('mcp_service')['摘要']==get('service')['装配']==get('ServiceRead')['记录']['v008/SC_Service']['摘要']
    assert get('service')['源灯表']==sha(kit/'lights.json')
    assert sha(BIN/'service_lights.json')==sha(kit/'service_lights.json')
    assert read(kit/'service_lights.json')['source']==get('mcp_service')['摘要']
    assert get('service')['控制']==get('SoftTrial')['改动']==get('cabinet_score')['灯光控制']
    assert get('cabinet_score')['托盘分区']==sha(EV/'MixMask.json')
    assert len(get('ServiceViews'))==4
    for row in get('ServiceViews'):
        key=EV/'Service'/row['镜头']
        assert read(key.with_suffix('.json'))==row and sha(key.with_suffix('.png'))==row['摘要']
    for trial in ('RaysG','DimTrial','OffTrial','SoftTrial','BreadTrial'):
        assert get(trial)['来源']==get('mcp_glazing')['摘要']
        for file,h in get(trial)['图像'].items():assert sha(EV/trial/file)==h
    assert get('mcp_kit')['摘要']==get('fit_kit')['重组']==get('Ward')['回读']
    assert len(get('Fitted'))==len(get('Glazed'))==len(get('optic_check')['机位'])==4
    assert get('optic_check')['材质']==sha(EV/'pane.json')
    assert get('kit_web')['页面摘要']==sha(kit/'viewer.html')and get('kit_web')['库摘要']==sha(kit/'library.js')
    bundle=ref(BIN/'SC_D07_Kit.zip',BIN)
    assert get('kit_release')['交付']==bundle and get('kit_test')['归档摘要']==bundle['sha256']
    assert get('kit_release')['清单']==sha(kit/'manifest.json')
    assert len(get('kit_bench')['分组'])==6 and get('kit_bench')['页面']==sha(kit/'viewer.html')and get('kit_bench')['库']==sha(kit/'library.js')
    assert get('tour')['归档']==get('tour_test')['归档']==sha(EV/'SC_D07_Review.zip')and get('tour')['工程页面']==sha(EV/'tour.html')
    for kind in ('未注明','明确BT709'):
        example=get('reel_levels')[kind]
        assert example['摘要']==sha(EV/'Levels709'/example['文件'])
    movie=get('reel')
    assert not movie['小样']and movie['复核']['总帧数']==2160 and len(movie['章节'])==17
    assert get('reel_play')['片源']==movie['SHA256']==sha(EV/'SC_D07_Reel.mp4')
    assert get('reel_play')['实际播放']['ended'] and len(get('reel_play')['章节到达秒'])==17
    assert movie['亮度样本']==sha(EV/'Reel/Luma.npz')
    for name,digest in movie['排版和封装'].items():assert digest==sha(SRC/name)
    for item in movie['章节']:assert item['版面摘要']==sha(EV/'Reel'/('Plate%02d.png'%item['章节']))
    for key,r in get('Deliveries')['记录'].items():
        assert sha(ROOT/r['文件'])==r['摘要'] and not r['反向交换件']
        assert not any(r['资源'][k]for k in ('未找到路径','外部图像','外链库'))
        if r['交换件']:assert r['可见交换件']==24
    assert get('MixCheck')['来源']==sha(kit/'instances.json')
    assert get('MixCheck')['方案']['Mixed']['合计三角面']==19916
    assert get('MixMask')['成本']==get('MixCompare')['成本']==sha(EV/'MixCheck.json')
    assert get('bag_overlap')['实走']==sha(EV.parent/'v007/BagWalk.json')
    assert get('bag_overlap')['分区']==sha(EV/'framing_check.json')
    assert get('bag_overlap')['几何像素对照']['Source']['轮廓差']==0
    assert get('MixCompare')['分区']==sha(EV/'MixMask.json')
    for k in ('MixTrays','MixCups'):
        recipe=get(k)
        assert recipe['校验']==sha(EV/'MixCheck.json')and recipe['使用母版']==get('mcp_kit')['摘要']
        assert get('MixCheck')['方案'][recipe['方案']]['非支撑相交位置']==0
        assert set(recipe['镜头'])==set('BGDH'if k=='MixTrays'else'DH')
        for shot,v in recipe['图像'].items():assert v==sha(EV/k/shot)
    for candidate in ('Crust','Matte'):
        init=get(candidate)
        fmt=get('Check'+candidate)
        reload=get('Read'+candidate)
        assert fmt['数量']==2 and fmt['错误']==fmt['警告']==0
        assert reload['输入报告']==sha(EV/(candidate+'.json')) and reload['格式校验']==sha(EV/('Check'+candidate+'.json'))
        assert reload['文件']==sha(SRC/('SC_'+candidate+'.blend'))
        assert reload['动作']['检查位置']==11153 and reload['动作']['相交位置']==0
        parts={p['摘要']for p in init['逐件']}
        assert len(parts)==2 and parts=={v['摘要']for v in reload['检查'].values()}
        assert parts=={sha(f)for f in (EV/candidate).rglob('*.glb')}
    assert get('ShelfMask')['几何相同'] and get('ShelfMask')['原分区']==sha(EV/'MixMask.json')
    assert get('ShelfTrial')['来源']==get('service')['装配']
    for f,r in get('ShelfTrial')['图像'].items():assert r['摘要']==sha(EV/'ShelfTrial'/f)
    for key,r in get('StudyRead')['记录'].items():
        assert sha(ROOT/r['文件'])==r['摘要'] and not r['反向交换件']
        assert not any(r['资源'][k]for k in ('未找到路径','外部图像','外链库'))
        assert r['可见交换件']==(24 if key.endswith('SC_Shelf')else 4)
    alt=get('shelf')['装配']
    assert alt==get('mcp_shelf')['摘要']==get('ShelfVerify')['受验文件']==get('ShelfRelease')['装配']
    assert get('ShelfVerify')['发行记录']==sha(EV/'ShelfRelease.json')
    assert get('ShelfVerify')['按归档核对数']==24 and get('ShelfVerify')['亭组三角面']==19988
    assert get('ShelfScore')['实拍']==sha(EV/'Display.json')and get('ShelfScore')['备选']=='Matte'
    assert get('ShelfProbe')['局部试验']==sha(EV/'ShelfTrial.json')==get('ShelfScore')['局部试验']
    assert len(get('Display'))==4
    for row in get('Display'):
        assert row['输入']==alt and sha(EV/'Display'/(row['镜头']+'.png'))==row['摘要']
    assert get('ShelfRelease')['归档']==ref(BIN/'SC_D07_Shelf.zip',BIN)
    assert get('ShelfRelease')['基准']==bundle and get('ShelfRelease')['清单']==sha(BIN/'Shelf/manifest.json')
    assert all(ref(BIN/'Shelf'/r['uri'],BIN/'Shelf')==r for r in read(BIN/'Shelf/manifest.json')['files'])
    high=get('deck_read')
    assert high['几何']==sha(EV/'DeckTrace.json')and high['小样']==sha(EV/'DeckTest.json')
    assert high['逐帧复查数']==288 and high['第52帧独立检查']['折回类别差']==0
    assert get('DeckTrace')['来源']==sha(SRC.parent/'v007/SC_Recall.blend')
    for test in ('DeckTrace','DeckTest'):
        proof=get(test)
        for key,digest in proof['核对'].items():
            p=EV.parent/'v007'/key if key.endswith('.json')else SRC/key
            assert digest==sha(p)
        for row in proof['逐帧']:
            stem=str(row['帧']).zfill(4)
            assert row['画面摘要']==sha(EV/test/(stem+'.png'))
            if '宽屏独立摘要'in row:assert row['宽屏独立摘要']==sha(EV/test/(stem+'w.png'))
    assert get('deck_test')['工程页面']==get('deck_page')['工程页面']==sha(EV/'deck.html')
    assert not get('deck_test')['错误'] and get('deck_test')['复查次数']>=150
    for uri,digest in get('deck_test')['截图'].items():assert sha(EV/uri)==digest
    assert get('deck_page')['几何复核']==sha(EV/'deck_read.json')
    if 'preflight'in sys.argv:return
    data=dict(version=SRC.name,stage=5,project='ArkSpaceVoyage-V2',area='D07',created='2026-12-15',format='glTF 2.0 binary',units='m',sourceAxes='Blender +X 右、+Y 沿街、+Z 上。模型的几何已减去枢轴偏移。按实例表先绕 Z 转动，再平移。',localToGltf='(x, z, -y)',candidateStreetCm='(100y, 100x, 100z)，尚未在 UE 试导。只在约定边界换轴一次。',provenance=dict(author='本工程悬海城制作，Codex 协作',date='2026-12-14 至 2026-12-15',scope='依用户提供的设计与同项目上一步独立母版制作，供本项目使用、修改、派生和评审。参考图没有用作纹理。无外购模型、第三方角色、图像或游戏资产。',Gauge='本版校准几何、渐变凸点和纯色通道。',D07='本项目 v005 早餐亭，v006 交接、门窗、主树与护栏，v007 受光和 W2 母面，v008 原创简化几何、叶簇裁切纹理、法线和遮罩。角色只出现在街景对拍。',sources=rel([SRC.parent/'v005/SC_Kiosk.blend',SRC.parent/'v006/SC_D07_Close.blend',SRC.parent/'v006/input.json',PREV,SRC/'SC_Sprigs.blend'])),runtime='各级择一，交互前切回首级。标尺两实例不随街景显示。未导出整条街、人物、列车和电梯控制器。',uv0='普通体块按主轴投影每 8 米平铺一张 2048 微法线，投影方向基准 256 像素每米。标尺、双面叶片与水体使用独立参数域。法线沿 +V 为正绿，导入目标必须先验证。',uv1='基础色与 ORM 分岛图集。间距按 2048 时 16 像素等比例缩放。按组件代表面近距射线估算 AO，未逐纹素烘焙。水体参数域连续，双面叶片另用 UV0 裁切。',water='单层双面，COLOR_0 线性浮点依次为位移、薄沿、泡沫、备用。GLB 仅为第 52 帧，使用附表与同一世界相位才有动态。回读保留原始精度属性，见 SC_Surface.blend。接到指定的半米间距母面时另用 join.json、anchors.json 和 SC_Joined.blend。',leaf='双面，透明裁切阈值 0.48。玻璃另槽，回读补光效果仅在适配母版及对拍中。',tables=[ref(BIN/(n+'.json'),BIN)for n in files],models=assets,textures=images,kit=dict(交付=bundle,说明='独立试装版。包内有修正后的 7 份 GLB 和其余 54 份相同文件，配套实例表与使用说明，不要重复执行原样版接边处理。',首页=ref(kit/'review.html'),清单=ref(kit/'manifest.json'),复核=ref(EV/'kit_test.json')),shelf=dict(交付=get('ShelfRelease')['归档'],说明='同一组的两个中级替代原型。独立解压，近看仍用完整首级。',清单=ref(BIN/'Shelf/manifest.json',BIN),复查=ref(EV/'ShelfVerify.json')),review=dict(checks=rel([EV/(n+'.json')for n in checks]),blend=rel([SRC/(n+'.blend')for n in ['SC_Check','SC_Exchange','SC_Surface','SC_Mount','SC_Joined','SC_Kit','SC_Fit','SC_Glazing','SC_Service','SC_Sprigs','SC_Shelf','SC_Crust','SC_Matte']]),guide=rel([EV/'review.html',EV/'tour.html',EV/'deck.html',EV/'SC_D07_Review.zip',EV/'SC_D07_Reel.mp4',EV/'Reel/Chapters.txt',EV/'Reel/Luma.npz',SRC/'README.md']),desktop=rel([EV/'viewer.html',EV/'study.html',EV/'library.js',kit/'viewer.html',kit/'library.js']),sources=rel([EV/'Build/mount.py']+sorted(SRC.glob('*.py'))+sorted(SRC.glob('*.js'))+sorted(SRC.glob('*.cjs'))+sorted(SRC.glob('*.html'))+sorted(SRC.glob('*_Input/*.npz'))),images=rel(sorted(p for d in ('Ready','Rebuilt','Mounted','Steps','SC_Check','RimGap','Ridge','Timing','Web','Mip','ReadyDetail','ReadyWide','Levels','Coat','Backlit','DepthOrder','LodMasks','Framing_Check','Ward','Glazed','Fitted','Service','RaysG','DimTrial','OffTrial','SoftTrial','BreadTrial','Kit/KitWeb','Kit/Timing','MixMask','MixTrays','MixCups','Display','ShelfTrial','ShelfMask','DeckTest','DeckTrace','DeckVerify','Reel','KitOpen','KitOpen2','TourVerify')for p in (EV/d).glob('*.png'))),status=dict(交换='空文件回读与校准已核对，保留切线与原生颜色精度差。',美术='局部材质差异、宽屏裁幅与远级取舍见评审页，待审。',UE移动预览='待验',安卓真机='待验')))
    fixed(BIN/'manifest.json',data)
    print('已验证本版清单',len(assets),'项',len(images),'张')
if __name__=='__main__':inventory()
