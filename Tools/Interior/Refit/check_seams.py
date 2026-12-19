"""核对 1920×1080 安卓原图上架体深浅交错的窄条纹。只测接缝特征，不更改图片。"""
from pathlib import Path
import argparse
import json
import hashlib
import numpy as np
from PIL import Image

def detect(path):
    with Image.open(path) as image:
        if image.size!=(1920,1080):
            raise ValueError("必须使用安卓 1920×1080 原图")
        a=np.asarray(image,dtype=np.int16)[:,:,:3]
    r,g,b=a[:,:,0],a[:,:,1],a[:,:,2]
    # 限定蓝灰立柱与浅紫托板，排除绿叶、灯带、橙色接头和触控界面。
    valid=(b>=r-8)&(b<=r+46)&(np.abs(r-g)<23)&(r>=10)&(r<=212)
    valid[:193,:530]=False
    valid[:130,1550:]=False
    valid[790:,:310]=False
    valid[885:,1560:]=False
    changes=(r[:,1:]>105)!=(r[:,:-1]>105)
    edge=changes & (np.abs(r[:,1:]-r[:,:-1])>40) & valid[:,1:] & valid[:,:-1]
    def sliding(x,n):
        c=np.cumsum(x,dtype=np.int32,axis=1)
        return c[:,n:]-c[:,:-n]
    local=sliding(edge,24)
    pattern=(local>=7)&(sliding((r<54)&valid,24)[:,:-1]>=3)&(sliding((r>142)&valid,24)[:,:-1]>=3)
    # 至少连续五行中有三行超过阈值，过滤孤立细节。
    stable=sliding(pattern.T,5).T>=3
    y,x=np.nonzero(stable)
    return {"图片":path.name,"SHA256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "重叠检测窗":len(x),"涉及行数":len(np.unique(y)),"每24像素最大交替数":int(local.max()),
            "边界像素":[int(x.min()+12),int(y.min()+3),int(x.max()+12),int(y.max()+3)] if len(x)>0 else []}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders",nargs="+",type=Path)
    parser.add_argument("--partial",action="store_true")
    args=parser.parse_args()
    for folder in args.folders:
        results={}
        for key in ("Rack","Cell","Garden","Side","Feed","Outlet","Heart","Reverse","Approach"):
            p=folder/(key+".png")
            if not p.is_file() and args.partial:continue
            results[key]=detect(p)
        print(folder.name,[(k,v["重叠检测窗"],v["涉及行数"]) for k,v in results.items()])
        if not args.partial:
            pack={"范围":"排除 HUD，局部蓝灰面与浅紫面在 24 像素内至少 7 次高反差交替，连续五行中至少三行命中。重叠检测窗仅用于复核条纹变化，非独立缺陷数。","机位":results}
            (folder/"接缝扫描.json").write_text(json.dumps(pack,ensure_ascii=False,indent=2),encoding="utf-8")
