"""以独立深度投影与光线相交法交叉复核固定 G。不会把 v008 的首级试件误记成实走片。"""
from elements import *
from PIL import Image
from inventory import fixed
def run():
    moving=EV.parent/'v007'
    real=read(moving/'BagWalk.json')
    assert sha(moving/'BagWalk.json')==read(moving/'bag_report.json')['复核依据']
    still=read(EV/'framing_check.json')
    geo=real['复核']['G']
    assert geo['机位']=='G' and geo['帧']==52
    cam=read(moving/'arrival.json')['实测'][51]['世界矩阵']
    diff=float(np.max(abs(np.array(cam)-np.array(SURVEY['相机']['Cam_G']['矩阵']))))
    assert diff<.00001
    classes=np.zeros((1080,1920),np.uint8)
    for y,r in geo['行段']:
        for a,b,label in r:classes[y,a:b]=label
    frames={}
    for case in ['Source','Exchange']:
        path=EV/'Framing_Check'/(case+'_G.png')
        assert sha(path)==still[case]['G']['文件摘要']
        region=np.asarray(Image.open(path))
        assert region.shape==classes.shape
        seen=region==13
        vis=classes==1
        v=int(seen.sum())
        assert v==still[case]['G']['项目']['纸袋']['可见像素']
        report=dict(参考图=sha(path),类别可见=v,实走复核=int(vis.sum()),仅实走=int((vis&(~seen)).sum()),仅参考=int((seen&(~vis)).sum()),共区=int((seen&vis).sum()),轮廓差=int((seen^vis).sum()))
        if case=='Source':
            assert geo['单独入画']==still[case]['G']['项目']['纸袋']['单独入画像素']
            assert all(report['类别可见']==report[n]for n in ('实走复核','共区'))
            assert int(np.sum((classes==4)&(region==16)))==int((classes==4).sum())
        frames[case]=report
        print(case,report['实走复核'],report['类别可见'],report['轮廓差'],flush=True)
    data=dict(实走=sha(moving/'BagWalk.json'),分区=sha(EV/'framing_check.json'),单独入画=geo['单独入画'],相机矩阵最大差=diff,几何像素对照=frames,说明='第 52 帧，G。按 1920 × 1080 的像素中心比较。用实走相机的 BVH 命中复查固定相机光栅结果，Source 为同源精模，Exchange 是首轮试件。实走视频另为 1280 × 720。只核对遮挡及几何，不代表折射或目视辨识。')
    fixed(EV/'bag_overlap.json',data)
if __name__=='__main__':run()
