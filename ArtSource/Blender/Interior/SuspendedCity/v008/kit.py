"""装配包只包含原来的 21 个原型。将水片边行与柜罩角点改动写入 GLB，自包含交付，不影响初次回读目录。"""
from join import *
from glazing import cabinet,compare_corners,write_glb
def transfer(p,q):
    q.parent.mkdir(parents=True,exist_ok=True)
    if q.exists():assert sha(p)==sha(q),q
    else:
        with q.open('xb') as f:f.write(p.read_bytes())
def compile_one(path,folder,patch):
    meta=read(path.with_suffix('.json'))
    lod=meta['lod']
    src=BIN/meta['uri']
    dst=folder/meta['uri']
    assert sha(src)==meta['sha256']and path==src
    log=dict(原型=meta['key'],级别=lod,原件=meta['sha256'],相对路径=meta['uri'],原三角面=meta['triangles'])
    if meta['key']=='Kiosk_Frame':
        obj,log['柜罩法线']=cabinet(path,meta)
        mode='仅陈列柜三块玻璃的法线与重正交化的切线，保留原索引三角面顺序和各角点位置。'
    elif meta['group']=='Wave' and lod!=1:
        row=patch[meta['key']+'_L'+str(lod)]
        a,f,seq=joined(row)
        obj={'W2':(a,f)}
        meta['parts'][0][2]=len(f)
        meta['vertices']=len(a['POSITION'])
        meta['triangles']=len(f)
        meta['defects'][0][1]=306
        meta['bounds']=limits(a['POSITION'])
        xyz=a['POSITION'][f].astype(float)
        meta['surface']=round(0.5*float(np.linalg.norm(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]),axis=1).sum()),5)
        mode='两侧行距与原母面的 0.5 米相合，最外一格已按 join.json 处理，不重复应用。'
    else:
        transfer(path,dst)
        transfer(path.with_suffix('.json'),dst.with_suffix('.json'))
        log.update(修改='原样',现件=sha(dst),现三角面=meta['triangles'])
        return log
    dst.parent.mkdir(parents=True,exist_ok=True)
    textures=[folder/'Textures'/q['file']for q in meta['textures']]
    before=meta['sha256']
    meta['basis']=dict(原件摘要=before,处理=mode)
    if dst.exists():
        saved=read(dst.with_suffix('.json'))
        assert sha(dst)==saved['sha256']and saved['basis']==meta['basis']
        meta=saved
    else:
        write_glb(dst,meta,obj,[(p,p.read_bytes())for p in textures])
        rec(dst.with_suffix('.json'),meta)
    if meta['key']=='Kiosk_Frame':
        log['重写后两槽角点差']=compare_corners(src,dst)
    else:
        doc,actual,_=read_glb(dst)
        assert len(actual)==1
        other,indices=actual[0]
        assert np.array_equal(indices,f)and all(np.array_equal(a[k],other[k])for k in a)
        log['装配后三角面与表逐项一致']=True
    log.update(修改=mode,现件=sha(dst),现三角面=meta['triangles'])
    return log
def compile_kit(tag):
    folder=EV/tag
    folder.mkdir(exist_ok=True)
    patch=read(BIN/'join.json')['tiles']
    for path in sorted((BIN/'Textures').glob('*.png')):transfer(path,folder/'Textures'/path.name)
    for k in ('lights','walk','cameras'):transfer(BIN/(k+'.json'),folder/(k+'.json'))
    source=read(BIN/'instances.json')
    records=[compile_one(p,folder,patch)for p in sorted((BIN/'Meshes').rglob('*.glb'))]
    assert len(records)==61 and sum(r['原件']!=r['现件']for r in records)==7
    for proto in source['models']:
        for item in proto['lod']:
            path=folder/item['uri']
            m=read(path.with_suffix('.json'))
            assert m['materials']==item['slots']and m['origin']==proto['sourceOrigin']
            assert m['sha256']==sha(path)
            item.update(bounds=m['bounds'],triangles=m['triangles'],sha256=m['sha256'])
    source['build']='Kit'
    source['policy']+=' 两侧边行、玻璃法线已写入 GLB。装配不再重复处理。两片水与半米间距的相邻接点按 anchors.json 使用同一局部原点。'
    fixed(folder/'instances.json',source)
    bed=read(BIN/'mount.json')
    for item in bed['输入']:item['sha256']=sha(folder/item['uri'])
    bed['处理']='亭体位置与底板几何不变，本包已修正柜罩法线。'
    fixed(folder/'mount.json',bed)
    anchor=read(BIN/'anchors.json')
    anchor['bakedPatch']=anchor.pop('patch')
    anchor['purpose']='对应关系已在包中应用。不需再运行接边增量表。仅与样板规定的半米采样相邻面相接。'
    fixed(folder/'anchors.json',anchor)
    info=dict(用途='交付试装候选。同一试件组的原样回读版仍在派生目录 Meshes。以包内实例表为准。',件数=len(records),改写=7,每档原型数=[sum(v['级别']==i for v in records)for i in range(3)],校验=[sha(SRC/f)for f in ['kit.py','glazing.py','join.py','exchange.py']],源表=sha(BIN/'instances.json'),当前表=sha(folder/'instances.json'),清单=records)
    fixed(EV/(tag+'.json'),info)
    print('原型文件',len(records),'变化',[(r['原型'],r['级别'],r['现三角面'])for r in records if r['原件']!=r['现件']],flush=True)
if __name__=='__main__':compile_kit(sys.argv[1])
