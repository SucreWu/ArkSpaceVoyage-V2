"""将 UE 等步长原始连续帧压制成无音轨走查。逐个核对图像、移动和视角，保存完整测量表。"""
from pathlib import Path
import argparse
import csv
import hashlib
import io
import json
import math
import statistics as st
import subprocess as sp
from PIL import Image
import numpy as np

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("批次",type=Path)
parser.add_argument("视频",type=Path)
args=parser.parse_args()
here,target=args.批次,args.视频
if target.exists():
    raise FileExistsError("请给走查视频使用新文件名")
info=json.loads((here/"取证.json").read_text("utf8"))
frames=info["帧"]
rate=info["步长"]
assert info["通过"] and info["模式"]=="motion"
assert rate==24 and len(frames)==sum(s["帧数"] for s in info["片段"])
files=sorted(here.glob("v*_*.png"))
assert len(files)==len(frames)
tags={k:d["名称"] for d in info["片段"] for k in range(d["开始帧"],d["开始帧"]+d["帧数"])}
target.parent.mkdir(exist_ok=True,parents=True)
command=["ffmpeg","-y","-hide_banner","-loglevel","error","-f","image2pipe","-framerate",str(rate),"-vcodec","png",
         "-threads","2","-i","pipe:0","-an","-vf","scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
         "-c:v","libx264","-pix_fmt","yuv420p","-crf","15","-threads","3","-preset","medium","-color_primaries","bt709",
         "-color_trc","bt709","-colorspace","bt709","-movflags","+faststart",str(target)]
prev=None
scores=[]
dark=[]
move=[]
turn=[]
rows=[]
with sp.Popen(command,stdin=sp.PIPE) as job:
    for k,file in enumerate(files):
        assert file.name.startswith(f"v{k:05d}_")
        raw=file.read_bytes()
        assert raw.startswith(bytes.fromhex("89504e470d0a1a0a"))
        with Image.open(io.BytesIO(raw)) as image:
            assert image.size==(1280,720)
            grid=np.asarray(image,dtype="int16")[::5,::5,:3]
        black=float((grid.max(axis=-1)<4).mean())
        delta=float(np.abs(grid-prev).mean()) if prev is not None else 0.
        n,x,y,d,p=frames[k]
        j,a,b,c,l=frames[max(0,k-1)]
        assert n==k
        gap=math.hypot(a-x,b-y)
        da=abs(math.remainder(d-c,360))
        move.append(gap*rate)
        turn.append(da)
        dark.append(black)
        scores.append(delta)
        rows.append([k,tags[k],x,y,d,p,round(gap*rate,4),round(da,4),round(black,6),round(delta,4),file.name,hashlib.sha256(raw).hexdigest()])
        prev=grid
        job.stdin.write(raw)
    job.stdin.close()
    if job.wait()!=0:
        raise RuntimeError("视频压制失败")
probe=sp.run(["ffprobe","-v","error","-count_frames","-select_streams","v:0","-show_entries",
              "stream=codec_name,nb_read_frames,width,height,pix_fmt,avg_frame_rate,duration","-of","json",str(target)],
             stdout=sp.PIPE,check=True)
entry=json.loads(probe.stdout)["streams"][0]
assert int(entry["nb_read_frames"])==len(files)
assert entry["avg_frame_rate"]=="24/1" and entry["codec_name"]=="h264" and entry["pix_fmt"]=="yuv420p"
with (here/"画面检查.csv").open("w",encoding="utf-8-sig",newline="") as f:
    out=csv.writer(f)
    out.writerow(["帧","片段","X米","Y米","偏航度","俯仰度","速度米每秒","转角度","近黑占比","相邻帧平均通道差","源文件","SHA256"])
    out.writerows(rows)
summary={"样板":info["样板"],"来源":"UE 移动前向预览，真实游戏摇杆与转向，固定 24 帧步长，连续原始取帧，无插帧或调速，不计入性能。",
         "视频":target.name,"字节":target.stat().st_size,"SHA256":hashlib.sha256(target.read_bytes()).hexdigest(),
         "原始帧":len(frames),"回读":entry,"峰值速度米每秒":round(max(move),4),"单帧最大偏航度":round(max(turn),3),
         "近黑最高占比":round(max(dark),4),"相邻帧差最大值":round(max(scores),4),
         "峰值帧":sorted(range(len(frames)),key=scores.__getitem__,reverse=True)[:10],"片段":info["片段"]}
(here/"视频检查.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print({k:v for k,v in summary.items() if k!="片段"})
assert max(move)<=3.68 and max(turn)<4. and max(dark)<.85

