"""只读核对五份母版、影片、控制组和证据之间的来源。清单已存在时只核对。"""
from pathlib import Path
import json,hashlib
SRC=Path(__file__).resolve().parent
ROOT=SRC.parents[4]
EV=ROOT/'Saved/Cabin/SuspendedCity'/SRC.name
BIN=ROOT/'ArtSource/Derived/Interior/SuspendedCity'/SRC.name
def sha(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file,'sha256').hexdigest() if hasattr(hashlib,'file_digest')else hashlib.sha256(file.read()).hexdigest()
def ref(path):
    return dict(路径=path.relative_to(ROOT).as_posix(),字节=path.stat().st_size,SHA256=sha(path))
def read(f):return json.loads((EV/(f+'.json')).read_text('utf8'))
def trace():
    inputs=[SRC.parent/'v006/SC_D07_Close.blend',SRC.parent/'v006/input.json']
    blends=[ref(SRC/(name+'.blend'))for name in ['SC_Light','SC_Arrival','SC_Recall','SC_Counter','SC_RailLight']]
    base,follow,deck,counter,fix=[i['SHA256']for i in blends]
    assert read('audit')['摘要']==read('arrival')['输入']==read('mcp_light')['摘要']==base
    assert read('arrival')['摘要']==read('mcp_arrival')['摘要']==follow
    assert 'Cam_Route' in read('mcp_arrival')['回读']
    assert read('recall')['摘要']==read('mcp_recall')['摘要']==deck
    assert read('recall')['输入']==base and read('pitch')['原始摘要']==sha(EV/'recall.json')
    assert read('sampling')['母版']==base
    assert read('luma')['来源']==read('rim')['源']==base
    assert read('counter_eye')['另存']==read('mcp_counter')['摘要']==counter
    assert read('counter_eye')['原始']==read('Support')['母版']==base
    assert read('rail_fix')['输入']==counter and read('rail_fix')['另存']==read('mcp_rail')['摘要']==fix
    assert read('rail_fix')['控制复拍']==sha(EV/'distribution.json')
    checks='audit arrival mcp_light mcp_arrival mcp_recall recall pitch sampling stability luma rim Ascent HandOver WalkIn LookBack Palm TrackA TrackH rail_fix mcp_rail Channels RailLight SeaLight distribution track_delta Support SupportTrial SupportTrialB counter_eye mcp_counter final_play first_play film_check render_cost restart turn_back RaySources ArcOff arc_review BagWalk ParcelTrial bag_report BagObjects BagLayers bag_roles walk_turn rail_repeat sample_result RailFirst RailCold SeaFirst RawFirst'.split()
    for name,code in read('sample_result')['来源'].items():assert sha(EV/(name+'.json'))==code
    for title in ('RailFirst','RailCold','SeaFirst','RawFirst','RailLight','SeaLight'):
        record=read(title)
        assert record.get('母版',record.get('来源'))==base
        for t in record['帧']:assert t['摘要']==sha(EV/t['文件'])
    assert all(r['最大值']==0 for k in ('RailFirst_TrackH','RailCold_TrackH','RawFirst_HandOver')for r in read('sample_result')['对照']['H']['同帧灰度差'][k])
    assert read('walk_turn')['输入']==sha(EV/'WalkIn.json') and read('walk_turn')['路线']==sha(EV/'arrival.json')
    assert read('bag_report')['复核依据']==sha(EV/'BagWalk.json')
    assert read('bag_report')['独立小样']==sha(EV/'ParcelTrial.json')
    assert read('BagWalk')['实走']==sha(EV/'arrival.json')and read('BagWalk')['来源']==follow
    assert read('BagWalk')['脚本']==sha(SRC/'parcel.py')
    assert len(read('bag_report')['逐帧'])==288 and read('bag_report')['整袋被挡']['帧数']==29
    records=read('bag_roles')
    assert records['投影记录']==sha(EV/'BagLayers.json')
    assert read('BagLayers')['物体记录']==records['逐物体记录']==sha(EV/'BagObjects.json')
    assert read('BagObjects')['脚本']==sha(SRC/'parcel_layers.py')and records['初测说明']==sha(EV/'bag_report.json')
    assert len(records['逐帧'])==288 and records['整袋被挡']==read('bag_report')['整袋被挡']
    assert records['逐帧'][153]['类别计数']==[2503,0,16,0,0,3519,0,0]
    assert read('arc_review')['来源']==read('RaySources')['来源']==read('ArcOff')['来源']==base
    assert read('arc_review')['分组报告']==sha(EV/'RaySources.json')
    assert list(read('ArcOff')['改动'])==['Way_High']
    for series in ('RaySources','ArcOff'):
        for f,hash0 in read(series)['图像'].items():assert sha(EV/series/f)==hash0
    stills={}
    for row in read('luma')['对照']:
        for name,digest in zip([row['基准'],row['变化']],row['摘要']):
            if name not in stills:stills[name]=ref(EV/name)
            assert digest==stills[name]['SHA256']
    assert {i['变化'].split('/')[0]for i in read('luma')['对照']}=={'OffContact','OffDry','OffAir','OffHuman','OffShaft','OffWindow','OffPlainSea','OffOpaque','OnlyGlow','OffKey','OffPalette','OffGlass','Empty','Locked'}
    for key in ('Fixed','Detail','Wide','Moving','Clear','Tight','TightWide','Sampling','Support','SupportTrial','SupportTrialB','Channels','RailLight','SeaLight','RailFirst','RailCold','SeaFirst','RawFirst','ArcOff','RaySources','Single','EdgeCheck'):
        for pic in sorted((EV/key).glob('*.png')):stills[pic.relative_to(EV).as_posix()]=ref(pic)
    assert all('Fixed/'+k+'.png' in stills for k in 'ABCGDEHFJ')
    assert all('Wide/'+k+'.png' in stills for k in 'ABG')
    assert read('first_play')['脚本']==sha(SRC/'first_play.py')
    restart=read('restart')
    assert restart['脚本']==sha(SRC/'restart.py') and restart['渲染脚本']==sha(SRC/'track.py')
    assert restart['序列参数']==sha(EV/'LookBack/sequence.json') and restart['复拍参数']==sha(EV/'EdgeCheck/sequence.json')
    assert restart['复拍时间记录']==sha(EV/'EdgeCheck/timings.jsonl')
    for row in restart['同帧']:
        frame='%04d.png'%row['帧']
        assert row['不同像素']==0 and row['原序列']==sha(EV/'LookBack'/frame) and row['跨断点独立复拍']==sha(EV/'EdgeCheck'/frame)
    assert read('render_cost')['脚本']==sha(SRC/'render_cost.py')and read('render_cost')['渲染环境']['母版']==deck
    assert read('turn_back')['脚本']==sha(SRC/'turn_back.py')and read('turn_back')['影片']==sha(EV/'LookBack.json')
    films={}
    for key,n,digest in [('Ascent',288,base),('HandOver',144,base),('WalkIn',288,follow),('LookBack',288,deck),('Palm',144,fix),('TrackA',288,fix),('TrackH',144,fix)]:
        entry=read('film_check')['视频'][key]
        assert read('render_cost')['视频'][key]['记录摘要']==sha(EV/key/'timings.jsonl')
        assert entry['母版摘要']==digest and entry['播放至末尾'] and entry['原图摘要种类']==n
        assert entry['成片摘要']==sha(EV/(key+'.mp4')) and entry['记录摘要']==sha(EV/entry['逐帧记录'])
        assert len(list((EV/key).glob('????.png')))==n
        films[key]=[ref(EV/p)for p in [key+'.mp4','Offline/'+key+'.html',key+'/sequence.json',key+'/timings.jsonl',entry['逐帧记录']]]
    data=dict(版本=SRC.name,阶段=4,日期='2026-12-15',制作='本项目悬海城环境美术，Codex 协作。Windows、Blender 4.5.16 LTS、Cycles CPU、FFmpeg 和 Chrome。',来源和授权='依据用户提供的设计图与同工程前一版资产完成。项目内原创造型、材质、光照、动作与镜头，供本工程修改、派生和评审。无第三方模型。参考图未用作贴图。',单位='米',轴向='+X 右，+Y 前，+Z 上',输入=[ref(p)for p in inputs],文件=blends,记录=[ref(EV/(n+'.json'))for n in checks],脚本=[ref(p)for p in sorted(SRC.iterdir())if p.suffix in ('.py','.js')],影片=films,对照和原图=list(stills.values()),时间轴='固定 A 和两次实走从第 1 至 288 帧，固定 H 和台面近检从第 1 至 144 帧。24 帧每秒。实走相机高度来自脚底加一次眼高。',几何='母版、逐帧求值、播放与开关已复核。运动边界不代表控制器实测。',美术='保留遮挡和裁幅问题，见本版评审。待验。',UE移动预览='待验',真机='待验')
    p=BIN/'manifest.json'
    if p.exists():assert json.loads(p.read_text('utf8'))==data,'只读复核未通过，不覆盖已封存记录。'
    else:
        with p.open('x',encoding='utf8')as f:json.dump(data,f,ensure_ascii=False,indent=2)
    print('已核对五份母版、七条片与',len(stills),'张原图')
if __name__=='__main__':trace()
