"""复查 C 的两道暖色反光，按分光结果选择复拍项。各通道保留显示变换，不能直接相加。"""
from film import *
def img(file,hash_check=None):
    if hash_check:assert hash_check==digest(file)
    with Image.open(file)as f:
        assert f.size==(1024,576)
        return np.asarray(f.convert('RGB'),np.float32)
def score(image,mask):
    arr=image[mask]
    warm=arr[:,0]-arr[:,2]
    return dict(红均值=round(float(arr[:,0].mean()),3),红蓝均差=round(float(warm.mean()),3),暖点=int((warm>8).sum()),强暖点=int((warm>28).sum()),高位红=round(float(np.percentile(arr[:,0],95)),3))
def run(group,mode,*shots):
    meta=read(ev/(group+'.json'))
    paths=ev/group
    layers=read(ev/'Channels.json')
    assert meta['来源']==layers['来源']==digest(src/'SC_Light.blend')
    assert len(meta['图像'])==len(meta['通道'])+1
    def channel(k):
        key='C_'+k+'_0052.png'
        return img(ev/'Channels'/key,layers['检查'][0]['原始通道'][key])
    direct=channel('GlossDir')
    original=channel('Image')
    x,y=np.meshgrid(np.arange(1024),np.arange(576))
    zone=(x>=431)&(x<612)&(y>=325)&(y<427)
    arc=zone & (original[:,:,0]-original[:,:,2]>-13)&(original[:,:,0]>15)
    gloss=zone&(direct[:,:,0]>32)&(direct[:,:,0]-direct[:,:,2]>12)
    print('暖色区',arc.sum(),'直接镜面取样',gloss.sum(),flush=True)
    assert arc.sum()and gloss.sum()
    rankings=[]
    for label,name in meta['通道'].items():
        n='Combined_'+label+'_0052.png'
        rgb=img(paths/n,meta['图像'][n])
        rankings.append(dict(灯具=name,图像=group+'/'+n,原弧区=score(rgb,arc),直接镜面取样=score(rgb,gloss)))
    rankings.sort(key=lambda a:-a['直接镜面取样']['红均值'])
    print('分组排序',[(a['灯具'],a['直接镜面取样']['红均值'],a['原弧区']['红均值'])for a in rankings[:6]],flush=True)
    checks={}
    def compare(path):
        scene=img(path)
        delta=np.abs(scene-original)
        checks[path.relative_to(ev).as_posix()]=dict(摘要=digest(path),原弧区=score(scene,arc),弧内颜色平均变化=round(float(delta[arc].mean()),4),弧外颜色平均变化=round(float(delta[~zone].mean()),4))
    compare(ev/'Single/C.png')
    for name in shots:
        q=read(ev/(name+'.json'))
        assert q['来源']==meta['来源']and q['改动']
        p=ev/name/'C.png'
        assert digest(p)==q['图像']['C.png']
        compare(p)
    print('单项开关',checks,flush=True)
    if mode=='finish':
        result=dict(来源=meta['来源'],说明='对 1024 × 576 原图中 x 431–611、y 325–426 的局部测量。取 R−B 大于 −13 且 R 大于 15 的暖色候选，镜面直接通道另取 R 大于 32 且 R−B 大于 12 的样本。排序用来定位候选灯，归因看单独关镜面响应后的复拍。各通道均有显示变换和采样差异。',原图=score(original,arc),发光=score(channel('Emit'),arc),直接反光=score(direct,arc),颜色候选像素=int(arc.sum()),直接反光候选像素=int(gloss.sum()),直接镜面候选排序=rankings,单项复核=checks,分组报告=digest(ev/(group+'.json')))
        with (ev/'arc_review.json').open('x',encoding='utf8')as f:json.dump(result,f,ensure_ascii=False,indent=2)
if __name__=='__main__':run(*sys.argv[1:])