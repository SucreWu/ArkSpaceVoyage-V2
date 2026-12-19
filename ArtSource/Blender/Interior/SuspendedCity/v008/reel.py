"""封装有章节的 90 秒单片。字幕在图框外，原片单程 24 帧每秒，逐帧留取编码前亮度样本。"""
from reel_frame import *
from fractions import Fraction
WIDTH,HEIGHT=1920,1080
SIZE=WIDTH*HEIGHT*3//2
movie='SC_D07_Reel.mp4'
def sequence(file,count):
    rows=[json.loads(s)for s in file.read_text('utf8').splitlines() if s.strip()][:count]
    assert [r['帧']for r in rows]==list(range(1,count+1))
    for r in rows:
        f=file.parent/('%04d.png'%r['帧'])
        assert f.stat().st_size==r['字节']and sha(f)==r['SHA256']
    return [r['SHA256']for r in rows]
def cut_info(plan,work,trial):
    meta=[';FFMETADATA1','title=悬海城 · 从街口到高台','artist=世代舰漫游 D07']
    for row in plan:
        n=row['章节']
        if trial:
            row.update(秒=1,开始秒=n-1,起帧=(n-1)*24+1,止帧=n*24)
        if row['方式']=='原速':
            source=EV.parent/'v007'/row['片名']
            trace=source/'timings.jsonl'
            row['输入图像摘要']=sequence(trace,row['秒']*24)
            if not trial:
                origin=read(EV.parent/'v007'/(row['片名']+'.json'))
                assert origin['逐帧摘要通过']==row['秒']*24 and origin['输入']['帧率']==24
                assert origin['实际播放']['ended']and origin['成片摘要']==sha(source.with_suffix('.mp4'))
                row['原速片摘要']=origin['成片摘要']
                row['原始耗时表摘要']=sha(trace)
        else:row['输入图像摘要']=[sha(EV.parent/s)for s in row['图源']]
        row['版面摘要']=sha(work/('Plate%02d.png'%n))
        meta.extend(['[CHAPTER]','TIMEBASE=1/24','START='+str(row['起帧']-1),'END='+str(row['止帧']),'title='+row['题目']])
    with (work/'Chapters.txt').open('x',encoding='utf8',newline='\n')as f:f.write('\n'.join(meta)+'\n')
def pixel_probe(raw):
    assert len(raw)==SIZE
    return np.frombuffer(raw,dtype=np.uint8,count=WIDTH*HEIGHT).reshape(HEIGHT,WIDTH)[3::8,3::8].copy()
def encode(plan,work,dest):
    count=plan[-1]['止帧']
    sample=np.empty((count,HEIGHT//8,WIDTH//8),np.uint8)
    path=work/'Chapters.txt'
    cmd=['ffmpeg','-hide_banner','-loglevel','error','-n','-nostdin','-f','rawvideo','-framerate','24','-s','1920x1080','-pix_fmt','yuv420p','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-i','pipe:0',
        '-f','ffmetadata','-i',str(path),'-map','0:v','-map_metadata','1','-map_chapters','1','-an',
        '-c:v','libx264','-threads','5','-preset','fast','-crf','15','-profile:v','high','-level:v','4.1','-g','48',
        '-force_key_frames',','.join(str(row['开始秒'])for row in plan),'-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(dest)]
    with sub.Popen(cmd,stdin=sub.PIPE)as enc:
        for row in plan:
            print('编码',row['章节'],row['题目'],row['起帧'],row['止帧'],flush=True)
            with sub.Popen(picture(row,work),stdout=sub.PIPE)as reader:
                for j in range(row['起帧']-1,row['止帧']):
                    if j==row['起帧']-1 or row['方式']=='原速':
                        raw=reader.stdout.read(SIZE)
                        sample[j]=pixel_probe(raw)
                    else:sample[j]=sample[j-1]
                    assert enc.stdin.write(raw)==SIZE
                assert not reader.stdout.read(1) and reader.wait()==0
        enc.stdin.close()
        assert enc.wait()==0
    data=work/'Luma.npz'
    assert not data.exists()
    np.savez_compressed(data,y=sample)
    return sample
def analyse(plan,source,sample):
    probe=json.loads(sub.check_output(['ffprobe','-hide_banner','-loglevel','error','-show_streams','-show_chapters','-of','json',str(source)]))
    assert not any(item['codec_type']=='audio'for item in probe['streams'])
    stream=next(k for k in probe['streams']if k['codec_type']=='video')
    count=plan[-1]['止帧']
    assert stream['width']==WIDTH and stream['height']==HEIGHT and stream['codec_name']=='h264'
    assert stream['color_space']==stream['color_primaries']==stream['color_transfer']=='bt709' and stream['color_range']=='tv' and stream['pix_fmt']=='yuv420p'
    assert int(stream['nb_frames'])==count and float(stream['duration'])*24==count
    assert Fraction(stream['avg_frame_rate'])==Fraction(stream['r_frame_rate'])==24
    assert len(probe['chapters'])==len(plan)
    times=json.loads(sub.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp,key_frame','-of','json',str(source)]))['frames']
    assert len(times)==count and all(k['best_effort_timestamp']*Fraction(stream['time_base'])==Fraction(j,24)for j,k in enumerate(times))
    for row,k in zip(plan,probe['chapters']):
        assert k['tags']['title']==row['题目'] and times[row['起帧']-1]['key_frame']==1
        assert float(k['start_time'])==row['开始秒']and float(k['end_time'])==row['开始秒']+row['秒']
    frames=[]
    decoder=['ffmpeg','-nostdin','-loglevel','error','-threads','4','-i',str(source),'-map','0:v:0','-threads','1','-pix_fmt','yuv420p','-f','rawvideo','pipe:1']
    with sub.Popen(decoder,stdout=sub.PIPE)as rd:
        for expected in sample:
            raw=rd.stdout.read(SIZE)
            result=pixel_probe(raw)
            frames.append(float(np.abs(result.astype(np.int16)-expected).mean()))
        assert not rd.stdout.read(1)and rd.wait()==0
    print('全部解码时间戳及章节正确。总帧数',count,'全片平均差',round(float(np.mean(frames)),4),'最高帧均差',round(max(frames),4),flush=True)
    assert max(frames)<2 and np.mean(frames)<1
    return dict(视频流=stream,总帧数=count,章节名和边界=True,时间戳逐帧正确=True,每帧采样个数=sample.shape[1]*sample.shape[2],同位置逐帧平均亮度差=[round(v,6)for v in frames])
def create(work,trial):
    assert work.parent.is_dir() and not work.exists()
    dest=(work if trial else EV)/movie
    assert not dest.exists()
    work.mkdir()
    plan=cuts()
    plates(work,plan)
    cut_info(plan,work,trial)
    sample=encode(plan,work,dest)
    report=dict(文件=dest.name,SHA256=sha(dest),字节=dest.stat().st_size,小样=trial,章节=plan,
        范围='前六组跨段对照的下栏为局部放大。单幅和原速片均保留完整 16∶9，按比例缩放。所有题注置于画外。五条原速片共 1,152 张连续原始 PNG。静帧和章节标识只用于评审。无插帧、调色或音轨。UE 移动预览、安卓真机均待验。'if not trial else '短时分章试验。每章只取首秒，不能当作实走证据。',
        校验说明='按顺序复核原始 PNG 摘要与编码帧数。全部解码后，检查 24 帧每秒的时间戳、首帧关键帧和章节。逐帧在横、纵方向各每八像素取一个电视范围亮度样本，与送入编码器的帧比较。',排版和封装={s:sha(SRC/s)for s in ('reel.py','reel_layout.py','reel_frame.py','reel.html','tour_build.py')},亮度样本=sha(work/'Luma.npz'))
    rec(work/'Source.json',report)
    report['复核']=analyse(plan,dest,sample)
    rec(work/'Result.json',report)
    if not trial:rec(EV/'reel.json',report)
if __name__=='__main__':
    if len(sys.argv)>1:create(Path(sys.argv[1]),True)
    else:create(EV/'Reel',False)
