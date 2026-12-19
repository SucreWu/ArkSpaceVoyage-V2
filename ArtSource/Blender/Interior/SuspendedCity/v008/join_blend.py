"""在动态回读副本应用两片水的装配增量。主浪原始接缝、其他资产、动画和原文件不变。"""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from join import *
from adapt import move_wave,array
def joined_mesh(name,a,f,mat):
    mesh=bpy.data.meshes.new(name+'_Joined')
    mesh.from_pydata(a['POSITION'].tolist(),[],f.tolist())
    mesh.update()
    mesh.materials.append(mat)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    k=array(mesh.loops,'vertex_index',1,np.int32).ravel()
    assert np.array_equal(k,f.ravel())
    mesh.normals_split_custom_set_from_vertices(a['NORMAL'].tolist())
    for i in range(2):
        u=mesh.uv_layers.new(name=['UVMap','UVMap.001'][i])
        u.data.foreach_set('uv',a['TEXCOORD_'+str(i)][k].ravel())
    mesh.uv_layers.active_index=0
    for tag,kind,group,data in [('RawTangent','FLOAT_VECTOR','vector',a['TANGENT'][:,:3]),('RawSign','FLOAT','value',a['TANGENT'][:,3]),('RawRGBA','FLOAT_COLOR','color',a['COLOR_0'])]:
        m=mesh.attributes.new(tag,kind,'CORNER')
        m.data.foreach_set(group,data[k].ravel())
    for i,key in enumerate(('Drift','Edge','Foam','Preserve')):
        ch=mesh.attributes.new(key,'FLOAT','CORNER')
        ch.data.foreach_set('value',a['COLOR_0'][k,i].ravel())
    mesh.update()
    return mesh
def save(name):
    source=SRC/'SC_Surface.blend'
    output=SRC/(name+'.blend')
    assert bpy.app.background and Path(bpy.data.filepath)==source and not output.exists()
    assert sha(source)==read(EV/'adapt.json')['输出']and sha(BIN/'join.json')==read(EV/'join.json')['方案摘要']
    s=bpy.context.scene
    s.frame_set(52)
    coeffs=read(EV/'seam.json')['插值系数']
    patch=read(BIN/'join.json')
    for key,row in patch['tiles'].items():
        obj=bpy.data.objects[key]
        assert obj['source']==row['uri']and obj.active_material.name=='SC_Tide'
        assert len(obj.data.polygons)==row['sourceTriangles']
        a,f,sets=joined(row)
        obj.data=joined_mesh(obj.name,a,f,obj.active_material)
        obj['assembly']='join.json'
        move_wave(obj,coeffs)
        obj.visible_shadow=False
        obj.hide_render=obj['lod']!=0
        obj.hide_set(obj.hide_render)
    s.name='D07_WaveJoin'
    s.camera=bpy.data.objects['Cam_Joint']
    s.render.filepath='//'+name+'.png'
    s['note']='两片 W2 水体侧边按 join.json 接成 0.5 米采样。默认均用 L0，近远片可独立换级。沿用 1–288 帧与共同时间基准。'
    s.frame_set(52)
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    print('已另存',output,sha(output),flush=True)
if __name__=='__main__':save(sys.argv[sys.argv.index('--')+1])
