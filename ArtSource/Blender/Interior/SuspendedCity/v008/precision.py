"""重开轮帘失败版和最终件。核实逐角切线、原始通道、图像内嵌与材质槽顺序。"""
import bpy,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from roundtrip import array
from decode import *
def roller(name):
    path=SRC/(name+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    o=bpy.data.objects['Roller_L0']
    me=o.data
    me.calc_tangents(uvmap=me.uv_layers[0].name)
    t=array(me.loops,'tangent',3)
    raw=array(me.attributes['RawTangent'].data,'vector',3)
    pos=array(me.vertices,'co',3)[array(me.loops,'vertex_index',1,np.int32).ravel()]
    narrow=np.flatnonzero(np.linalg.norm(t,axis=1)<.995)
    tri=np.unique(narrow//3)
    edges=[]
    for index in tri:
        pts=pos[index*3:index*3+3].astype(np.float64)
        ext=np.linalg.norm(pts-np.roll(pts,1,axis=0),axis=1)
        edges.append(dict(三角面索引=int(index),最短边米=float(ext.min()),最长边米=float(ext.max()),长短比=float(ext.max()/ext.min())))
    angle=float(np.degrees(np.arccos(np.clip((t*raw).sum(1),-1,1))).max())
    return dict(文件=path.name,摘要=sha(path),角点=len(t),重算切线不足长角点数=len(narrow),所涉面=edges,最大角差=angle,原始切线最小长度=float(np.min(np.linalg.norm(raw,axis=1))))
def audit():
    assert bpy.app.background and not bpy.data.filepath
    old=roller('SC_TrialC')
    now=roller('SC_Exchange')
    assert now['重算切线不足长角点数']==0 and old['重算切线不足长角点数']>0
    images=[i for i in bpy.data.images if i.source=='FILE' and i.type=='IMAGE']
    missing=[i.name for i in images if not i.packed_file]
    details=[]
    files={}
    for o in bpy.context.scene.objects:
        if o.type!='MESH':continue
        source=o.get('source')
        if not source or source in files:continue
        files[source]=o
        doc,primitive,tex=read_glb(BIN/source)
        me=o.data
        order=[s.name.split('.')[0]for s in me.materials]
        assert order==[s['name']for s in doc['materials']]
        attrs={k:np.concatenate([d[k][ix.ravel()] for d,ix in primitive])for k in ['TANGENT','COLOR_0']}
        tan=array(me.attributes['RawTangent'].data,'vector',3)
        sign=array(me.attributes['RawSign'].data,'value',1)
        rgba=array(me.attributes['RawRGBA'].data,'color',4)
        dif=float(np.max(np.abs(np.hstack((tan,sign))-attrs['TANGENT'])))
        mis=float(np.max(np.abs(rgba-attrs['COLOR_0'])))
        item=dict(文件=source,材质槽=order,导入器名称=list(me.materials.keys()),保留切线及手性误差=dif,保留颜色误差=mis)
        if o.get('group')=='Wave':
            raw=np.hstack([array(me.attributes[k].data,'value',1)for k in ['Drift','Edge','Foam','Preserve']])
            delta=float(np.max(np.abs(raw-rgba)))
            assert delta==0
            item['水面独立通道误差']=delta
        assert max(dif,mis)==0
        details.append(item)
    assert len(files)==61
    native=read(EV/'SC_Exchange.json')['结果']
    for row in native:
        assert row['位置误差米']==0 and max(row['导入UV误差'].values())==0
        assert row['重算手性相反角点数']==0 and row['重算零切线数']==0
    gaps={tag:max(row[tag]for row in native)for tag in ['重算切线最大角差','原生颜色最大误差','导入法线分量最大误差']}
    summary=dict(说明='原始切线与导入器重算切线分列。检查原始 GLB 按索引展开的逐角颜色、切线、手性与回读后保留的原始属性。仅在比对槽名时去除 Blender 自动生成的编号后缀，槽次序仍逐项校验。',失败卷帘=old,当前卷帘=now,当前原生差异=gaps,文件图像数量=len(images),无内嵌数据的文件图像=missing,逐件=details)
    rec(EV/'precision.json',summary)
    print('卷帘切线不足长角点数',old['重算切线不足长角点数'],now['重算切线不足长角点数'],'原始通道',len(details),'张图',len(images),'未打包',missing[:10],'原生差异',gaps,flush=True)
if __name__=='__main__':audit()