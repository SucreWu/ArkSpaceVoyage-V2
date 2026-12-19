"""重新打开应用侧边表的母版。对照实际 288 帧原海面与六片形态键的边线坐标。"""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from neighbor import *
sys.path.append(str(SRC.parent/'v007'))
from water import ROWS,COLS,WIDTH
def check():
    target=SRC/'SC_Joined.blend'
    assert bpy.app.background and Path(bpy.data.filepath)==target
    s=bpy.context.scene
    assert s.frame_current==52 and s.camera.name=='Cam_Joint'
    assert sha(PREV)==SURVEY['SHA256']
    # 只在临时后台会话加载同一进度的光照母版中一件 Ocean_W2。对照后不保存。
    with bpy.data.libraries.load(str(PREV),link=False)as (src,dst):
        dst.objects=['Ocean_W2']
    original=dst.objects[0]
    s.collection.objects.link(original)
    assert original.data.shape_keys and original.data.shape_keys.animation_data
    grid=np.arange(len(ROWS)*WIDTH).reshape(len(ROWS),WIDTH)
    seg=grid[ROWS.index(-26):ROWS.index(26)+1,COLS.index(-33):COLS.index(25)+1]
    assert seg.shape==(105,102)
    ref={}; sets={}; store={}; summary={}
    patch=read(BIN/'join.json')
    for name,row in patch['tiles'].items():
        ob=bpy.data.objects[name]
        ob.hide_set(False)
        ob.hide_render=False
        a,f,ids=joined(row)
        m=ob.data
        k=array(m.loops,'vertex_index',1,np.int32).ravel()
        assert np.array_equal(k,f.ravel())
        assert np.array_equal(array(m.vertices,'co',3),a['POSITION'])
        assert len(m.uv_layers)==2 and len(m.shape_keys.key_blocks)==5
        for i in range(2):assert np.array_equal(array(m.uv_layers[i].data,'uv',2),a['TEXCOORD_'+str(i)][k])
        for tag,kind,data in [('RawTangent','vector',a['TANGENT'][:,:3]),('RawSign','value',a['TANGENT'][:,3:4]),('RawRGBA','color',a['COLOR_0'])]:
            assert np.array_equal(array(m.attributes[tag].data,kind,data.shape[1]),data[k])
        n=array(m.corner_normals,'vector',3)
        norm_diff=float(np.max(abs(a['NORMAL'][k]-n)))
        m.calc_tangents(uvmap=m.uv_layers[0].name)
        t=array(m.loops,'tangent',3)
        assert np.min(np.linalg.norm(t,axis=1))>.99
        diff=np.degrees(np.arccos(np.clip((t*a['TANGENT'][k,:3]).sum(-1),-1,1)))
        sign=array(m.loops,'bitangent_sign',1).ravel()
        assert np.array_equal(sign,a['TANGENT'][k,3])
        summary[name]=dict(面数=len(f),原始通道一致=True,顶点法线分量最大差=norm_diff,重算切线最大角差度=float(diff.max()),位置最大偏差米=0,侧线最大偏差米=0)
        m.free_tangents()
        sub=seg[:53]if 'Near'in name else seg[52:]
        ref[name]=np.concatenate([sub[:,[0,-1]].T.flatten(),seg[52],sub[0 if 'Near'in name else -1]])
        sets[name]=np.concatenate([ids['edges'].flatten(),ids['crest'],ids['otherEnd']])
        store[name]=ob
    band,bind,br,rule=neighbor(s,original,seg,WIDTH)
    dg=bpy.context.evaluated_depsgraph_get()
    assert np.array_equal(np.asarray(original.matrix_world),np.eye(4))
    samples=[]
    for frame in range(1,289):
        s.frame_set(frame)
        xyz=array(original.evaluated_get(dg).data.vertices,'co',3).astype(float)
        points={}
        matches=0
        contact=0
        q=array(band.evaluated_get(dg).data.vertices,'co',3)[br].astype(float)+np.asarray(band.location)
        for name,ob in store.items():
            mesh=ob.evaluated_get(dg).data
            v=array(mesh.vertices,'co',3)[sets[name]].astype(float)+np.asarray(ob.location)
            d=np.linalg.norm(v-xyz[ref[name]],axis=1)
            summary[name]['位置最大偏差米']=max(summary[name]['位置最大偏差米'],float(d.max()))
            summary[name]['侧线最大偏差米']=max(summary[name]['侧线最大偏差米'],float(d[:106].max()))
            points[name]=v
            mask=np.isin(ref[name],bind)
            keys=np.searchsorted(bind,ref[name][mask])
            assert np.array_equal(bind[keys],ref[name][mask])and mask.sum()==210
            contact=max(contact,float(np.max(np.linalg.norm(q[keys]-v[mask],axis=1))))
            matches=max(matches,float(d.max()))
        gap=max(float(np.max(np.linalg.norm(points[source_id('Near',j)][106:208]-points[source_id('Far',k)][106:208],axis=1)))for j in range(3)for k in range(3))
        border=max(float(np.max(np.linalg.norm(points[source_id(z,l)][:106]-points[source_id(z,1)][:106],axis=1)))for l in (0,2)for z in DIRECTIONS)
        samples.append([frame,gap,border,matches,contact])
    maxima=np.max(samples,axis=0)[1:]
    print('主缝、侧边、独立全局母面、共原点验具最大误差米',maxima,flush=True)
    print('重算切线最大角差度',max(e['重算切线最大角差度']for e in summary.values()),flush=True)
    assert maxima[0]==0 and maxima[1]==0 and maxima[3]==0
    fixed(BIN/'anchors.json',rule)
    result=dict(母版=sha(PREV),原回读=sha(SRC/'SC_Surface.blend'),装配=sha(target),增量表=sha(BIN/'join.json'),接点=sha(BIN/'anchors.json'),检具脚本=sha(SRC/'neighbor.py'),旧版独立全局偏差检查=dict(实测最大米=maxima[2],试验门槛米=.00002,低于门槛=bool(maxima[2]<.00002),日志='JoinReopen.log'),脚本=sha(SRC/'join_blend.py'),读取=sha(SRC/'join.py'),范围='六块实际求值网格，三种级别。每块每帧取两侧各 53 点及首末各 102 点，四角重复。逐帧列为帧号、九种搭配的主接缝最大间距、两侧与 L1 最大间距、所有接边相对 v007 原全局坐标的求值位置最大差、410 个相邻点切到同原点后的最大差。旧全局值保留，未达 0.02 毫米试验门槛。共锚对照从原始母面另外取一圈检具，检具不保存到工程。单位米。未在 UE 测试。',结果=summary,最大值米=maxima.tolist(),逐帧=samples)
    fixed(EV/'join_check.json',result)
if __name__=='__main__':check()
