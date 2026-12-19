"""按原画幅并排和实速编排。全幅原图与同位置局部同时出现，原速片不裁边。"""
from reel_layout import *
from PIL import Image
import subprocess as sub
def picture(row,place,preview=None):
    n=row['章节']
    film=row['方式']=='原速' and preview is None
    count=row['秒']*24 if film else 1
    plate=place/('Plate%02d.png'%n)
    cmd=['ffmpeg','-loglevel','error','-nostdin','-n','-hide_banner','-filter_complex_threads','2']
    if film:cmd+=['-loop','1','-framerate','24']
    cmd+=['-threads','1','-i',str(plate)]
    files=[EV.parent/name for name in row['图源']]
    if row['方式']=='原速' and not film:
        files=[Path(str(files[0])%preview)]
    for f in files:
        if film:cmd+=['-framerate','24','-start_number','1']
        else:
            with Image.open(f)as im:assert im.width*9==im.height*16 and im.format=='PNG'
        cmd+=['-threads','2','-i',str(f)]
    operations=['[0:v]format=rgb24[base]']
    if row['方式']=='对照':
        x,y,w=row['局部']
        areas=[]
        for i,v in enumerate(files):
            with Image.open(v)as im:
                a=round(im.width*w)
                h=round(a*200/896)
                dx=round(x*im.width-a*.5)
                dy=round(y*im.height-h*.5)
                assert 0<=dx<=im.width-a and 0<=dy<=im.height-h
            areas.append([dx,dy,a,h])
            operations.extend([f'[{i+1}:v]format=rgb24,split=2[img{i}][crop{i}]',f'[img{i}]scale=896:504:flags=lanczos,setsar=1[full{i}]',
                f'[crop{i}]crop={a}:{h}:{dx}:{dy},scale=896:200:flags=lanczos,setsar=1[zoom{i}]'])
        row['局部像素框']=areas
        last='base'
        for j,(name,left,top)in enumerate([('full0',48,166),('full1',976,166),('zoom0',48,686),('zoom1',976,686)]):
            operations.append(f'[{last}][{name}]overlay={left}:{top}:format=rgb:shortest=1[step{j}]')
            last='step'+str(j)
    else:
        operations.extend(['[1:v]format=rgb24,scale=1600:900:flags=lanczos,setsar=1[scene]','[base][scene]overlay=48:84:format=rgb:shortest=1[hero]'])
        last='hero'
    if preview is None:
        operations.append(f'[{last}]scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p[frame]')
    else:
        operations.append(f'[{last}]format=rgb24[frame]')
    cmd+=['-filter_complex',';'.join(operations),'-map','[frame]','-frames:v',str(count),'-threads','1']
    if preview is None:return cmd+['-f','rawvideo','pipe:1']
    return cmd+[str(place/('Check%02d.png'%n))]
if __name__=='__main__':
    folder=Path(sys.argv[1])
    folder.mkdir(exist_ok=True)
    rows=cuts()
    if 'plates'in sys.argv:plates(folder,rows)
    for row in rows:
        if sys.argv[2].isdigit()or ','in sys.argv[2]:
            if row['章节'] not in [int(i)for i in sys.argv[2].split(',')]:continue
        k=52
        if row.get('片名')=='Palm':k=1
        target=folder/('Check%02d.png'%row['章节'])
        if not target.exists():sub.run(picture(row,folder,preview=k),check=True)
        print('核对章节',row['章节'],row['题目'],flush=True)
