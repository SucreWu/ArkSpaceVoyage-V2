"""按两份独立归档中的表反查场景里每个可见的交换件。只读母版，输出另一份核对表。"""
from pathlib import Path,PurePosixPath
import bpy,sys
from mathutils import Matrix
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
from roundtrip import array
from decode import read_glb
def check_object(o,row,p):
    assert o['instance']==row['id'] and o['piece']==row['model'] and o['lod']==row['lod']
    assert o.visible_get() and not o.hide_render and o.matrix_world.to_3x3().determinant()>0
    receipt=read(p.with_suffix('.json'))
    assert o['modelHash']==sha(p)==receipt['sha256']==row['sha256']
    matrix=Matrix.Translation(row['translation'])@Matrix.Rotation(radians(row['angleZ']),4,'Z')
    gap=float(np.max(np.abs(np.asarray(matrix)-np.asarray(o.matrix_world))))
    assert gap<.00001,(o.name,gap)
    _,parts,_=read_glb(p)
    m=o.data
    ind=array(m.loops,'vertex_index',1,np.int32).ravel()
    def field(key):return np.concatenate([v[key][t.ravel()]for v,t in parts])
    assert np.array_equal(array(m.vertices,'co',3)[ind],field('POSITION'))
    assert all(np.array_equal(array(m.uv_layers[j].data,'uv',2),field('TEXCOORD_'+str(j)))for j in range(2))
    assert np.array_equal(array(m.attributes['RawRGBA'].data,'color',4),field('COLOR_0'))
    assert np.array_equal(array(m.attributes['RawTangent'].data,'vector',3),field('TANGENT')[:,:3])
    assert np.array_equal(array(m.attributes['RawSign'].data,'value',1),field('TANGENT')[:,3:])
    assert len(m.polygons)==receipt['triangles']
    return dict(物件=o.name,原型=o['piece'],层级=o['lod'],来自=row['bundle'],摘要=row['sha256'],矩阵最大差=gap,实例三角面=len(m.polygons))
def run(folder):
    src=Path(bpy.data.filepath)
    assert src==SRC/'SC_Shelf.blend'and bpy.app.background
    s=bpy.context.scene
    assert s.frame_current==52 and s.camera.name=='Cam_D'
    assert not bpy.data.libraries and all(x.packed_files for x in bpy.data.images if x.source=='FILE' and x.users)
    data=read(EV/'ShelfRelease.json')
    assert sha(src)==data['装配']==read(EV/'mcp_shelf.json')['摘要']
    isolated=EV/folder
    isolated.mkdir(exist_ok=True)
    planned={}
    with ZipFile(BIN/data['基准']['uri'])as a,ZipFile(BIN/data['归档']['uri'])as b:
        assert sha(BIN/data['基准']['uri'])==data['基准']['sha256']
        assert sha(BIN/data['归档']['uri'])==data['归档']['sha256']
        assert not a.testzip()and not b.testzip()
        for key in b.namelist():
            p=PurePosixPath(key)
            assert not p.is_absolute() and '..'not in p.parts and p.is_relative_to('.')and ':' not in key
            dest=isolated/p
            assert dest.resolve().is_relative_to(isolated.resolve())
            dest.parent.mkdir(exist_ok=True,parents=True)
            if not dest.exists():
                with dest.open('xb')as h:h.write(b.read(key))
            assert dest.read_bytes()==b.read(key)
        assert {f.relative_to(isolated).as_posix()for f in isolated.rglob('*')if f.is_file()}==set(b.namelist())
        assert sha(isolated/'manifest.json')==data['清单']
        for ref in read(isolated/'manifest.json')['files']:
            assert sha(isolated/ref['uri'])==ref['sha256']and (isolated/ref['uri']).stat().st_size==ref['bytes']
        origin=json.loads(a.read('instances.json'))
        base={m['id']:m['lod'][0]for m in origin['models']}
        for row in origin['instances']:
            if row['sourceCollection'] in ('Kiosk','Measure') or not row['included']:continue
            level=base[row['model']]
            planned[row['id']]=dict(**row,bundle='Kit',lod=0,uri=level['uri'],sha256=level['sha256'])
        for row in read(isolated/'instances.json')['instances']:
            assert row['id']not in planned
            planned[row['id']]=row
        assert len(planned)==24,planned.keys()
        active={o['instance']:o for o in s.objects if o.get('source')and o.get('piece')and not o.hide_render}
        assert set(active)==set(planned)and len(active)==24
        result={}
        for key,row in planned.items():
            bundle=row['bundle']
            basefile=EV/'Kit' if bundle=='Kit'else isolated
            path=basefile/row['uri']
            z=a if bundle=='Kit'else b
            for q in (path,path.with_suffix('.json')):
                assert z.read(q.relative_to(basefile).as_posix())==q.read_bytes()
            result[key]=check_object(active[key],row,path)
    assert sum(q['来自']=='Shelf' for q in result.values())==4
    counts=Counter(q['层级']for q in result.values())
    assert counts=={0:16,1:8}
    count=sum(r['实例三角面']for r in result.values())
    kiosk=sum(result[k]['实例三角面']for k,row in planned.items()if row['sourceCollection']=='Kiosk')
    assert count==87670 and kiosk==19988
    final=dict(发行记录=sha(EV/'ShelfRelease.json'),受验文件=sha(src),独立解压数=data['文件数'],按归档核对数=len(result),首级实例=counts[0],中级实例=counts[1],可见实例三角面=count,亭组三角面=kiosk,实例=result,说明='用两个压缩包中各自的实例与文件核对备选场景的第 52 帧。逐三角角点核对位置、两套 UV、保留的原始顶点色、切线与正负号。检查实例变换、原型引用来源和级别。只核对试件，人物、街道与灯光沿用受光母版。StudyRead 为复用首级审计程序的原始报告，其中可见首级面数一项在本组实指所有可见级别合计，按实际级别以本表为准。')
    dest=EV/'ShelfVerify.json'
    if dest.exists():assert read(dest)==final
    else:rec(dest,final)
    print('按两包数据核对',len(result),'个实例，亭体',kiosk,'个三角面，整组',count,flush=True)
if __name__=='__main__':run(sys.argv[-1])
