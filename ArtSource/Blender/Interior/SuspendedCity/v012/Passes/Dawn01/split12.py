"""用 v011 实际连通件分离背景与冻结层。保留道路弧缝和两侧跨界支承的原始角点。"""
from pathlib import Path
import json,hashlib
import numpy as np
from blockmesh import table,pieces,compact
def islands(f):
 # 从换轴后的坐标恢复被多个法线拆开的物理顶点。
 v,ind=np.unique(np.round(f.reshape(-1,3),4),axis=0,return_inverse=True)
 idx=ind.reshape(-1,3)
 labels=np.arange(len(v),dtype=int)
 a=idx.ravel();b=np.roll(idx,1,axis=1).ravel()
 while True:
  prev=labels.copy()
  np.minimum.at(labels,a,labels[b]);np.minimum.at(labels,b,labels[a])
  labels=labels[labels]
  if np.array_equal(labels,prev):break
 tags=np.unique(labels)
 ni=labels[idx[:,0]]
 for key in tags:
  p=v[labels==key]
  yield p.min(0),p.max(0),ni==key

def far_part(key,l,h):
    if key=='Turn':
        # 两条原地面嵌缝穿过 36 米边界，逐角保留。
        return l[1]>36.001 and h[2]>.05
    if key=='West':
        # 第一道门廊原梁止于 52 米，端墙及台底保留。门洞背板由新内缩廊遮住。
        return l[1]>53.0 or (l[1]>51.50 and l[0]>-36.8) or (50.78<l[1]<50.84 and l[2]>4.)
    if key=='East':
        # 近街三层和 42 米台缘留下，置换背后两层矮房及其朝南端面。
        return l[1]>43.25 or (l[1]>40.70 and h[1]>43.22) or (40.7<l[1]<41.99 and l[0]>30.4 and h[2]<8.3)
    raise KeyError(key)

def cut(frozen):
    keep={}; records={}
    for k in ('West','East','Turn'):
        row=frozen[k]
        assert not row['yaw'] and not any(row['pos'])
        parts=[];record=[]
        for s,v,t in pieces(row['mesh']):
            p=v[t,:3][:,:,[1,0,2]]*.01
            change=np.zeros(len(t),dtype=bool)
            for lo,hi,idx in islands(p):
                if far_part(k,lo,hi):
                    change[idx]=True
            if k=='Turn' and s=='M_CT_Metal':
                # 到两处完整接缝为止保留原件。前段两条缝在整块交界处与新铺路方向相切。
                for l,h,idx in islands(p):
                    if l[1]<36.02:
                        limit=54.0 if l[0]<0 else 50.0
                        change[idx]=p[idx,:,1].max(1)>limit
            if np.any(~change):
                arr,tr=compact(v,t[~change]); parts.append((s,arr,tr))
            if np.any(change):
                assert p[change][:,:,1].min()>36.,(k,s)
            record.append(dict(slot=s,kept=int((~change).sum()),removed=int(change.sum()),minRemovedY=round(float(p[change][:,:,1].min()),4) if change.any() else None))
        if k=='Turn':
            assert len(parts)==1 and parts[0][0]=='M_CT_Metal' and len(parts[0][2])<392
        keep[k]=parts;records[k]=record
    return keep,records
