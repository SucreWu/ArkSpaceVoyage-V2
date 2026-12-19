"""复拍两个机位，区分固定帧间差、采样对光斑的影响和不同光源的贡献。"""
from film import *
def measure(a,b):
    diff=np.abs(a-b)
    return dict(均差=round(float(diff.mean()),5),超过八=int((diff>8).sum()),超过十八=int((diff>18).sum()),上半=round(float(diff[:len(diff)//2].mean()),5),下半=round(float(diff[len(diff)//2:].mean()),5))
def image(p):return np.array(Image.open(p).convert('L'),dtype=np.int16)
def compare(key,label):
    ref=read(ev/(label+'.json'))
    results={}
    main=ev/label
    base=[image(main/('%04d.png'%i))for i in range(61,65)]
    initial=dict(邻帧=[measure(a,b)for a,b in zip(base,base[1:])],中位=ref['相邻均差分位'][1])
    assert initial['邻帧'][1]['均差']==ref['差值'][61][1] and ref['差值'][61][0]==63
    for test in ['RailLight','SeaLight']:
        path=ev/(test+'.json')
        data=read(path)
        assert data['来源']==ref['输入']['母版摘要']and data['灯光树']
        shots=[]
        for row in data['帧']:
            if row['镜头']!=key:continue
            file=ev/row['文件']
            assert row['帧']==62+len(shots)and row['原始图']==digest(main/('%04d.png'%row['帧']))and digest(file)==row['摘要']
            shots.append(image(file))
        assert len(shots)==2
        results[test]=dict(报告=digest(path),改动=data['改动'],邻帧=measure(*shots),对原片同帧=[measure(a,b)for a,b in zip(base[1:3],shots)])
    print(key,'初始',[q['均差']for q in initial['邻帧']],[(k,r['邻帧']['均差'],r['对原片同帧'][0]['均差'])for k,r in results.items()])
    return dict(原片=initial,实测=results)
if __name__=='__main__':
    data=dict(方法='同一母版、相机、时刻、采样数和灯光树。列车材质、海体材质各自关闭自发光直采。两处亮度分别取显示灰度逐像素绝对差。原片三项为 61 至 62、62 至 63、63 至 64。复拍只对 62 至 63。光源改变后对同帧原片的差异另列，不能混用。',A=compare('A','Ascent'),H=compare('H','HandOver'))
    with (ev/'distribution.json').open('x',encoding='utf8')as f:json.dump(data,f,ensure_ascii=False,indent=2)
