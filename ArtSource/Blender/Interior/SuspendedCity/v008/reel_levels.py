"""保留装片试验中未标示输入色域所致的二次矩阵转换。比较同一画面的编码前后亮度。"""
from reel import *
def compare():
    folder=EV/'Levels709'
    folder.mkdir(exist_ok=False)
    rows=[cuts()[5]]
    plates(folder,rows)
    row=rows[0]
    raw=sub.check_output(picture(row,folder))
    assert len(raw)==SIZE
    target=pixel_probe(raw)
    report=dict(文件输入=row['图源'],实际FFmpeg=sub.check_output(['ffmpeg','-version']).decode('utf8').splitlines()[0],送入亮度摘要=hashlib.sha256(target.tobytes()).hexdigest(),口径='同一帧的 32,400 个亮度样本，只切换对输入管道电视范围和 BT.709 的说明。H.264 固定质量 15，输出标志相同。')
    flag=['-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709']
    for title,name,opts in [('未注明','First',[]),('明确BT709','Fixed',flag)]:
        path=folder/(name+'.mp4')
        cmd=['ffmpeg','-hide_banner','-loglevel','error','-n','-f','rawvideo','-framerate','24','-s','1920x1080','-pix_fmt','yuv420p',*opts,'-i','pipe:0','-c:v','libx264','-threads','3','-crf','15',*flag,str(path)]
        sub.run(cmd,input=raw,check=True)
        test=sub.check_output(['ffmpeg','-hide_banner','-loglevel','error','-i',str(path),'-pix_fmt','yuv420p','-threads','1','-f','rawvideo','pipe:1'])
        actual=pixel_probe(test)
        diff=actual.astype(np.int16)-target
        values=[]
        for y in (96,182):
            q=actual[target==y]
            values.append(dict(编码前=y,样本数=int(q.size),编码后中位数=float(np.median(q))))
        report[title]=dict(文件=path.name,摘要=sha(path),亮度绝对差均值=float(np.abs(diff).mean()),亮度样本=values)
        print(title,report[title],flush=True)
    assert report['明确BT709']['亮度绝对差均值']<report['未注明']['亮度绝对差均值']
    rec(EV/'reel_levels.json',report)
if __name__=='__main__':compare()
