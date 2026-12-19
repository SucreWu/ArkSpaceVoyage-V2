"""逐个遮挡物保留原始像素段。避免把衣袖并入背包，或把顾客上身都算在手上。"""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import parcel
from parcel import read,sha,SRC,EV
import json,time
def run(tag):
    path=SRC/'SC_Arrival.blend'
    prior=read(EV/'BagWalk.json')
    roles=parcel.role
    plan=read(EV/'arrival.json')
    assert bpy.app.background and Path(bpy.data.filepath)==path and sha(path)==prior['来源']==plan['摘要']
    assert prior['脚本']==sha(SRC/'parcel.py')and prior['实走']==sha(EV/'arrival.json')
    assert not (EV/(tag+'.json')).exists()
    scene=bpy.context.scene
    ids={o.name:j for j,o in enumerate(scene.objects,start=2)}
    names={q:{'物体':o.name,'旧类':roles(o,o.users_collection[0].name),'集合':o.users_collection[0].name}for o in scene.objects for q in [ids[o.name]]}
    # 同一个投影函数，只把输出类别提高到物件级别。两次检查必须与前一版逐像素一致。
    def object_id(obj,g):return ids[obj.name]
    def recover(data):
        old=[]
        for y,runs in data['行段']:
            line=[]
            for a,b,k in runs:
                t=1 if k==1 else names[k]['旧类']
                if line and line[-1][1]==a and line[-1][2]==t:line[-1][1]=b
                else:line.append([a,b,t])
            old.append([y,line])
        return old
    used=set()
    def check(frame,w,ref):
        raw=parcel.hit_frame(scene,frame,w,True)
        for k,v in raw.items():
            arr=recover(raw)if k=='行段'else [list(pair)for pair in v]if k=='遮挡物'else v
            assert arr==ref[k],(frame['帧'],k)
        for y,line in raw['行段']:
            used.update(i for a,b,i in line if i>1)
        return raw
    records=[]
    extra={}
    tic=time.perf_counter()
    parcel.role=object_id
    try:
        for frame,base in zip(plan['实测'],prior['逐帧']):
            n=frame['帧']
            result=check(frame,1280,base)
            records.append(result)
            if n==52:extra['G']=check(frame,1920,prior['复核']['G'])
            if n%24==0 or n in [52,100,112,154]:print('逐物分类与首轮遮挡一致',n,len(used),round(time.perf_counter()-tic,2),flush=True)
    finally:parcel.role=roles
    assert len(records)==288
    doc=dict(来源=sha(path),脚本=sha(Path(__file__)),逐像素依据=sha(SRC/'parcel.py'),旧版分类=sha(EV/'BagWalk.json'),对应物件={k:names[k]for k in sorted(used)},逐帧=records,复核=extra,说明='1 代表实际可见纸袋，其他编号和场景物件对应。其余输入、机位、包围盒筛选与射线判据均沿用原测量。每个像素在折回旧有类别后与原结果逐行相等。')
    with (EV/(tag+'.json')).open('x',encoding='utf8')as f:json.dump(doc,f,ensure_ascii=False,separators=(',',':'))
if __name__=='__main__':run(sys.argv[-1])
