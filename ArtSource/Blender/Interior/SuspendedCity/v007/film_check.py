"""将编码视频逐帧解码，按 BT.709 与同序输入对照。统计行走时袋心首次遮挡，保留逐帧记录。"""
from pathlib import Path
import json,subprocess,hashlib,re
import numpy as np
from itertools import groupby
src=Path(__file__).resolve().parent
ev=src.parents[4]/'Saved/Cabin/SuspendedCity'/src.name
def read(f):return json.loads((ev/(f+'.json')).read_text('utf8'))
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def check(label,n):
    data=read(label)
    assert data['逐帧摘要通过']==data['原图摘要种类']==n
    assert data['成片摘要']==sha(ev/(label+'.mp4'))
    assert data['输入']['母版摘要']==sha(src/data['输入']['来源'])
    assert data['时间戳最大偏差秒']<.000001
    assert data['实际播放']['ended'] and abs(data['实际播放']['duration']-n/24)<.00001
    file=label+'_ssim.txt'
    if not (ev/file).is_file():
        args=['ffmpeg','-hide_banner','-nostdin','-v','error','-threads','2','-framerate','24','-start_number','1','-i',label+'/%04d.png','-threads','2','-i',label+'.mp4','-filter_complex_threads','2','-filter_complex','[0:v]scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,settb=AVTB,setpts=N/(24*TB)[ref];[1:v]settb=AVTB,setpts=N/(24*TB)[decoded];[decoded][ref]ssim=stats_file='+file+':shortest=1[check]','-map','[check]','-frames:v',str(n),'-f','null','-']
        subprocess.run(args,cwd=ev,check=True)
    raw=(ev/file).read_text('utf8').splitlines()
    assert len(raw)==n
    scores=[]
    for i,row in enumerate(raw,1):
        assert row.startswith('n:'+str(i)+' ')
        s=float(re.search('All:([0-9.]+)',row).group(1))
        scores.append(s)
    assert min(scores)>0
    last=read('final_play')['视频'][label]
    assert last['成片摘要']==data['成片摘要'] and last['初检报告']==sha(ev/(label+'.json'))
    q=last['复播']
    extra=read('first_play')['视频'][label]
    direct=extra['实播']
    assert extra['文件摘要']==data['成片摘要'] and extra['原始帧数']==n
    assert extra['播放页']==sha(ev/'Offline'/(label+'.html'))
    assert direct['ended']and abs(direct['mediaTime']-n/24)<1.e-5 and direct['initial']['position']==0
    assert q['ended']and abs(q['duration']-n/24)<1.e-5
    print(label,'播放秒',q['mediaTime'],'解码',q['decodedFrames'],'丢帧',q['droppedFrames'],'逐帧最低与均值',min(scores),np.mean(scores),flush=True)
    return dict(时长秒=n/24,母版摘要=data['输入']['母版摘要'],成片摘要=data['成片摘要'],原图数量=n,原图摘要种类=data['原图摘要种类'],播放至末尾=q['ended'],播放秒=q['mediaTime'],初检丢帧=last["初检丢帧"],浏览器报告总帧=q['decodedFrames'],浏览器报告丢帧=q['droppedFrames'],无跳转播放总帧=direct['total'],无跳转丢帧=direct['dropped'],时间戳最大偏差秒=data['时间戳最大偏差秒'],逐帧SSIM均值=round(float(np.mean(scores)),6),最低SSIM=min(scores),最低对应帧=int(np.argmin(scores))+1,相邻亮度变化最高帧=data['差值最高的五帧'][0][0],逐帧记录=file,记录摘要=sha(ev/file))
def main():
    clips={k:check(k,n)for k,n in [('Ascent',288),('HandOver',144),('WalkIn',288),('LookBack',288),('Palm',144),('TrackA',288),('TrackH',144)]}
    path=read('arrival')
    fixed=read('audit')
    assert fixed['摘要']==path['输入']==clips['Ascent']['母版摘要']==clips['HandOver']['母版摘要']
    assert path['摘要']==clips['WalkIn']['母版摘要']
    assert read('WalkIn')['输入']['路径摘要']==sha(ev/'arrival.json')
    deck=read('recall')
    angles=read('pitch')
    assert deck['输入']==fixed['摘要'] and deck['摘要']==clips['LookBack']['母版摘要']
    assert read('LookBack')['输入']['路径摘要']==angles['原始摘要']==sha(ev/'recall.json')
    assert angles['标准三点都入画的帧']==[35,36,75,76] and not angles['宽屏三点都入画的帧']
    assert all(r['匹配最大分量误差']<1e-5 for r in deck['实测'])
    assert all(r['袋心首面']=='Bag_Body'for r in deck['实测']if r['机位']in ['A1','F1'])
    prev=read('counter_eye')
    fixed_lights=read('rail_fix')
    assert prev['原始']==fixed_lights['原版']==fixed['摘要'] and prev['另存']==fixed_lights['输入']
    assert fixed_lights['另存']==clips['Palm']['母版摘要']==clips['TrackA']['母版摘要']==clips['TrackH']['母版摘要']
    assert read('Palm')['输入']['机位']=='Support'
    above=dict(高台间距米=deck['水平米'],峰值米每秒=deck['连续速度上限'],三个点入画=angles['标准三点都入画的帧'],宽屏三个点入画=angles['宽屏三点都入画的帧'],相机复核=[(r['帧'],r['机位'],r['匹配最大分量误差'])for r in deck['实测']if r['机位']])
    frames=path['实测']
    bands=[]
    def group(q):
        name=q['袋心首面']
        if name.startswith('Guest_'):return '顾客身体或背包'
        if 'Sleeve' in name:return '顾客衣袖'
        if name.startswith('Bag_'):return '纸袋'
        return name
    for tag,vs in groupby(frames,key=group):
        block=list(vs)
        bands.append(dict(首面=tag,起帧=block[0]['帧'],止帧=block[-1]['帧']))
    expect=[('纸袋',1,100),('顾客衣袖',101,110),('顾客身体或背包',111,128),('顾客衣袖',129,184),('画外',185,288)]
    assert [(v['首面'],v['起帧'],v['止帧'])for v in bands]==expect
    travel=dict(路程米=path['水平米'],速度上限米每秒=path['连续速度上限'],相机复核=[(v['帧'],v['机位'],v['匹配最大分量误差']) for v in frames if v['机位']],袋心首面区间=bands,观察='第 1 至 100 帧先遇纸袋。第 101 至 184 帧袋心仍在画内，但有 3.50 秒被挡。先是顾客的侧袖，再是身体和背包，最后是托底侧的袖口。第 185 帧起，视线已转向门廊，袋心离开画面。',对照=[[100,'正看 D 的最后一帧直视','袋心射线先到袋子，底部仍被近臂挡住。'],[120,'经过背包后方','光心沿原折线移动，顾客背部覆盖交接处。'],[154,'原位 H 的收手状态','侧看已能找回柜台，袋心被托手侧袖子挡住。'],[207,'转角后看向入户','不把镜头回扳到柜台。家门成为下一处目标。']])
    out=dict(方法='每条片的 24 Hz 时间戳与无损输入帧摘要由 film.py 核验。FFmpeg 另按输入端原有 BT.709、YUV420P 换算路径进行 SSIM 帧对帧核对。分值只反映有损编码保真度。直开 MP4 时 Chrome 会先加载，再定位回零秒。另用空播放器首次加载同片，零秒起播，不自动播放也不跳转。解码帧数以 ffprobe 逐帧读回为准。',视频=clips,实走=travel,高台复看=above)
    with (ev/'film_check.json').open('x',encoding='utf8')as f:json.dump(out,f,ensure_ascii=False,indent=2)
if __name__=='__main__':main()