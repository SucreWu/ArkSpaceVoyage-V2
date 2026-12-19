"""把复拍中有效的单变量另存为固定片母版。只改变列车发光材质的直采开关。"""
from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from distribution import read,digest,save
from loom import S,O,M,HERE,OUT
def image_state(s):
    return dict(光照=[s.view_settings.exposure,s.view_settings.white_balance_temperature,s.cycles.seed,s.cycles.use_light_tree],物件数=len(s.objects),几何数据=len(bpy.data.meshes),动作数=len(bpy.data.actions),目标帧=s.frame_current,机位={k:[list(t)for t in s.objects['Cam_'+k].matrix_world]for k in ('A','H','Support')},材质表={m.name:[m.cycles.emission_sampling,len(m.node_tree.nodes)if m.use_nodes else 0]for m in bpy.data.materials})
def build():
    dst=HERE/'SC_RailLight.blend'
    src=HERE/'SC_Counter.blend'
    assert bpy.app.background and Path(bpy.data.filepath)==src and not (OUT/'rail_fix.json').exists()
    ref=read(OUT/'counter_eye.json')
    test=read(OUT/'RailLight.json')
    assert ref['另存']==digest(src)and ref['原始']==test['来源']==digest(HERE/'SC_Light.blend')
    diff=read(OUT/'distribution.json')
    before=image_state(S)
    for k in ['A','H']:
        v=diff[k]
        assert v['实测']['RailLight']['邻帧']['均差']<v['原片']['邻帧'][1]['均差']*.5
    for name,(prior,now)in test['改动'].items():
        assert M[name].cycles.emission_sampling==prior and now=='NONE'
        M[name].cycles.emission_sampling=now
    S.name='D07_RailLight'
    S.camera=O['Cam_A']
    S.render.filepath='//SC_RailLight_Frame.png'
    S['compare']='固定 A、H 与台面近检。只关闭列车窗、头灯、尾灯的发光直采，灯具颜色和运动不改。SC_Light 原片完整保留。'
    if not dst.exists():bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(dst),load_ui=False,use_scripts=False)
    d=bpy.context.scene
    for name,(prior,now)in test['改动'].items():before['材质表'][name][0]=now
    after=image_state(d)
    for name,field in before.items():
        if after[name]==field:continue
        if type(field)==dict:
            for key in set(after[name])|set(field):
                if field.get(key)!=after[name].get(key):print('复查',name,key,field.get(key),after[name].get(key),flush=True)
        else:print('复查',name,field,after[name],flush=True)
    print('相机',d.camera.name,flush=True)
    assert after==before and d.camera.name=='Cam_A'
    data=dict(原版=ref['原始'],输入=ref['另存'],另存=digest(dst),改动=test['改动'],说明=d['compare'],核对=before,控制复拍=digest(OUT/'distribution.json'))
    save(OUT/'rail_fix.json',data)
    print('保留灯光树及相机，另存直接采样对照',data['另存'],flush=True)
if __name__=='__main__':build()
