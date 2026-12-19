"""另存台面高度的动作近检，相机外的场景保持原样。对照原 H 和备用观察点。"""
from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loom import *
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(k):return json.loads((OUT/(k+'.json')).read_text('utf8'))
def build():
    master=HERE/'SC_Light.blend'
    target=HERE/'SC_Counter.blend'
    assert bpy.app.background and Path(bpy.data.filepath)==master and not target.exists()
    selected=read('SupportTrial')
    alt=read('SupportTrialB')
    assert selected['母版']==alt['母版']==sha(master)and selected['目标']==alt['目标']
    h=O['Cam_H']
    count=len(S.objects)
    matrix=[list(t)for t in h.matrix_world]
    added=cam('Support',selected['光心'],selected['目标'],h.data.lens)
    added['role']='inspection'
    added['用途']='台面上方 35 毫米，俯仰随目标固定。只作袋底近检，不是玩家机位。'
    S.camera=added
    S.name='D07_Palm'
    S.render.filepath='//SC_Counter_Frame.png'
    S.frame_set(52)
    assert abs(added.data.angle_x-radians(88))<.00001
    local=[list(t)for t in added.matrix_world]
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type!='VIEW_3D':continue
            sp=area.spaces.active
            sp.overlay.show_overlays=False
            sp.region_3d.view_perspective='CAMERA'
            sp.region_3d.view_camera_zoom=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False,use_scripts=False)
    s=bpy.context.scene
    assert len(s.objects)==count+1 and s.camera.name=='Cam_Support'and s.frame_current==52
    assert [list(t)for t in s.objects['Cam_H'].matrix_world]==matrix
    assert [list(t)for t in s.camera.matrix_world]==local
    q=dict(说明='H 斜看只能看到一部分托手。改用台面高度的定点观察，手、人物站位、握持和照明均不改。右移 0.24 米会切掉顾客部分头顶。选左侧观察点保留手指和人物朝向。',原始=sha(master),另存=sha(target),光心=selected['光心'],目标=selected['目标'],矩阵=local,水平视场=88,原始H=matrix,候选摘要=[sha(OUT/(t+'.json'))for t in ['SupportTrial','SupportTrialB']])
    with (OUT/'counter_eye.json').open('x',encoding='utf8')as f:json.dump(q,f,ensure_ascii=False,indent=2)
    print('另存近检相机',q['光心'],flush=True)
if __name__=='__main__':build()
