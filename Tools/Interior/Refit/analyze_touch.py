"""从本次安卓游戏进程取证。画面巡查与无截图计时分开，整段和固定机位分别呈现。"""
from pathlib import Path
import json
import re
import hashlib
import sys
import argparse
import statistics as st
import csv
import subprocess as sp
import math

def need(value,hint):
    if not value:
        raise ValueError(hint)


def details(seq):
    if not seq:
        return None
    t=sorted(f[0] for f in seq)
    total=sum(t)
    percentile=lambda v:v[math.ceil(len(v)*.95)-1]
    long=sum(v>50 for v in t)
    return {"帧数":len(t),"秒":round(total/1000,3),"平均帧率":round(len(t)*1000/total,2),
            "中位毫秒":round(st.median(t),2),"P95毫秒":percentile(t),"最大毫秒":t[-1],
            "大于50毫秒":long,"每分钟大于50毫秒":round(long*60000/total,3),"大于500毫秒":sum(v>500 for v in t),
            "主线程P95毫秒":percentile(sorted(f[1] for f in seq)),"渲染线程P95毫秒":percentile(sorted(f[2] for f in seq)),
            "GPU有效读数":sum(f[3]>0 for f in seq),"组末峰值MiB":max(f[4] for f in seq)}


def evaluate(folder):
    meta=json.loads((folder/"现场.json").read_text("utf8"))
    need(meta["完成"] and meta["已退出本次游戏"],"采样中断或游戏尚未退出")
    log=(folder/"run.log").read_text("utf8",errors="replace")
    requested=meta["请求"]
    platform="OPENGL_ES3_1_ANDROID" if requested=="OpenGL" else "VULKAN_ES3_1_ANDROID"
    if requested!="Auto":
        need(platform in meta["实测后端"],"后端与指定项不符")
    for k,v in [("MSAACount","4"),("Mobile.AntiAliasing","3"),("Mobile.ShadingPath","0"),("MobileHDR","1")]:
        need(f'r.{k} = "{v}"' in meta["渲染参数"],"缺少移动渲染设置 "+k)
    need(not re.search(r"(?i)Fatal error|Assertion failed|精修走查失败|水培件校验失败|保留同格原水培|Ensure condition failed|Failed to compile Material .*Hydro",log),"有未排除的运行或着色异常")
    stats=re.compile(r"^\s*([0-9.]+).*?水培统计 样板=(\d) 坐标=([\d./-]+) 朝向=([\d./-]+) 绘制=(\d+) 图元=(\d+)",re.MULTILINE)
    rows=stats.findall(log)
    active=meta.get("样板开关")
    poses=meta.get("机位",{})
    pictures=meta.get("图像",{})
    if poses:
        need(len(poses)>=8 and all(int(v[1])==active for v in rows) and rows,"样板状态与读数不符")
        need(bool(active)==("水培样板就绪" in log),"装配信息不符")
    for name,item in pictures.items():
        item["文件哈希"]=hashlib.sha256((folder/(name+".png")).read_bytes()).hexdigest()
    if meta["路径"]=="hall":
        expected="Mother Home Hall Turn Door Watch Isolation Tray Passage Back OldStreet Street StreetBack Again".split()
        need([r["机位"] for r in meta["默认路线停靠"]]==expected,"原街计时缺停靠")
        need(rows and all(int(v[1])==active for v in rows),"原街计时未取得正确的样板开关")
        need(bool(active)==("水培样板就绪" in log) and not meta["映射错误"],"原街计时未装配或出现映射错误")
    perf=meta["路径"] in ("loops","meters","hall")
    if perf:
        need(not pictures,"纯计时批次出现了截图")
        sp.run([sys.executable,str(Path(__file__).with_name("frame_cause.py")),str(folder)],stdout=sp.DEVNULL,check=True)
    frames=[]
    analysis={}
    if perf:
        analysis=json.loads((folder/"帧时归因.json").read_text("utf8"))
        with (folder/"帧间隔.csv").open(encoding="utf-8-sig",newline="") as stream:
            for row in csv.DictReader(stream):
                frames.append((float(row["安卓秒"]),row["场景"],tuple(float(row[k]) for k in ("间隔","主线程","渲染线程","GPU","内存"))))
    timing={}
    for name,lens in poses.items():
        a,b=lens["开始"],lens["结束"]
        arr=[r for r in rows if a<=float(r[0])<=b]
        need(len(arr)>=2,f"{name} 稳态读数不足")
        expected=lens["实际"]
        for r in arr:
            x,y,_=map(float,r[2].split('/'))
            yaw,pitch=map(float,r[3].split('/'))
            need(math.dist([x,y],expected[:2])<.013 and abs(math.remainder(yaw-expected[2],360))<.17 and abs(pitch-expected[3])<.17,"机位未停稳 "+name)
        d=st.median(int(r[4]) for r in arr)
        t=st.median(int(r[5]) for r in arr)
        timing[name]={"目标":lens["目标"],"实际":lens["实际"],"采样":len(arr),"绘制":d if d else None,"图元":t if t else None,
                      "段内帧时":details([f for at,scene,f in frames if a<=at<=b and scene=="D08独立生态室"])}
    pack={"平台":meta["平台"],"后端":meta["实测后端"],"SHA256":meta["包哈希"],"采样类型":meta["路径"],"含截图":bool(pictures),
          "渲染参数":meta["渲染参数"],"开关":active,"机位":timing,"图像":pictures,"映射告警":meta["映射错误"],
          "参数":meta["仅本次启动参数"],"装配记录":re.findall(r"水培异步请求至装配前 ([\d.]+) 毫秒，主线程装配 ([\d.]+)",log),
          "场内":details([f for at,scene,f in frames if scene=="D08独立生态室"]),"整段":analysis.get("整段"),
          "场景":analysis.get("按阶段"),"说明":"从循环登舰或首个登舰动作起到离舰完成为整段。模拟器结果仅作诊断，实机需要另行核对并签收。"}
    (folder/"设备读数.json").write_text(json.dumps(pack,ensure_ascii=False,indent=2),encoding="utf8")
    print(folder.name,pack["后端"],"机位",len(timing),"映射",pack["映射告警"],"D08",pack["场内"],"全线",pack["整段"])
    return pack


parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("folder",type=Path)
parser.add_argument("--base",type=Path)
args=parser.parse_args()
new=evaluate(args.folder)
if args.base:
    old=evaluate(args.base)
    for name in ["平台","后端","SHA256","采样类型","渲染参数"]:
        need(old[name]==new[name],"对照组参数不同 "+name)
    need(old["开关"]==0 and new["开关"]==1,"对照组开关不匹配")
    changes=[]
    need(set(old["机位"])==set(new["机位"]),"未取得全部机位")
    for name,b in new["机位"].items():
        a=old["机位"][name]
        d=math.dist(a["实际"][:2],b["实际"][:2])
        angle=abs(math.remainder(a["实际"][2]-b["实际"][2],360))
        dp=abs(a["实际"][3]-b["实际"][3])
        need(d<.175 and angle<2.5 and dp<2.5,"对照姿态误差过大 "+name)
        r={"机位":name,"位置差厘米":round(100*d,2),"偏航差度":round(angle,3),"俯仰差度":round(dp,3)}
        for label,row in [("原",a),("新",b)]:
            r[label+"绘制"]=row["绘制"]
            r[label+"图元"]=row["图元"]
            m=row["段内帧时"] or {}
            for item in ("中位毫秒","P95毫秒","帧数","平均帧率","大于500毫秒"):
                r[label+item]=m.get(item)
        changes.append(r)
    with (args.folder/"设备对照.csv").open("w",encoding="utf-8-sig",newline="") as s:
        w=csv.DictWriter(s,fieldnames=list(changes[0]))
        w.writeheader()
        w.writerows(changes)
    print("同包同机对照",len(changes),"机位，最大误差厘米",max(r["位置差厘米"] for r in changes))
