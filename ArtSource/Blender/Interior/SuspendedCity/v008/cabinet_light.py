"""只对原 G 的柜台区域分灯复拍，识别薄板近似引入的陈列亮度变化。"""
from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
sys.path.append(str(SRC.parent/'v007'))
import sunspot
sunspot.OUT=EV
S=bpy.context.scene
O=bpy.data.objects
def focus(view):
    q=S.render
    cam=O['Cam_'+view]
    assert np.max(abs(np.asarray(cam.matrix_world)-np.asarray(SURVEY['相机'][cam.name]['矩阵'])))<1.e-5
    assert S.frame_current==52 and S.cycles.samples==8 and (q.resolution_x,q.resolution_y)==(1920,1080)
    S.camera=cam
    x,y,w,h={'G':(0,564,480,288),'H':(310,258,512,336)}[view]
    q.use_border=q.use_crop_to_border=True
    q.border_min_x=(x+.05)/1920
    q.border_max_x=(x+w+.05)/1920
    q.border_min_y=(1080-y-h+.05)/1080
    q.border_max_y=(1080-y+.05)/1080
    q.threads_mode='FIXED'
    q.threads=4
    return [x,y,w,h]
def run(mode,name,*args):
    path=Path(bpy.data.filepath)
    assert bpy.app.background and path==SRC/'SC_Glazing.blend' and sha(path)==read(EV/'pane.json')['装配']
    assert not(EV/name).exists()and not(EV/(name+'.json')).exists()
    data=dict(来源=sha(path),帧=52,曝光=S.view_settings.exposure,种子=S.cycles.seed,说明='原幅内等尺度的局部复拍。相机、全幅大小、帧号、曝光与站位不变。分光图经显示变换，只用于定位，不能按颜色直接相加。',画幅={},改动={})
    if mode=='lights':
        data['画幅']['G']=focus('G')
        lights=['Bread','Case_Lamp_1','Case_Lamp_2','Main','Shop_Fill','Shop_Till','Shop_Cook','Slot_Kraft','Door_Courtesy','Kiosk_Rim','Reveal','South','Street_Fill']
        data['通道']=sunspot.channels(lights,name)
        data['功率']={k:O[k].data.energy for k in lights}
        bpy.ops.render.render()
    elif mode=='adjust':
        from cabinet_test import adjust
        (EV/name).mkdir()
        data['改动']=adjust(S,*args)
        for k in ('G','H'):
            data['画幅'][k]=focus(k)
            S.render.filepath=str(EV/name/(k+'.png'))
            bpy.ops.render.render(write_still=True)
    else:raise KeyError(mode)
    data['图像']={p.name:sha(p)for p in sorted((EV/name).glob('*.png'))}
    print('输出通道',len(data['图像']),flush=True)
    assert len(data['图像'])==(14 if mode=='lights'else 2)
    rec(EV/(name+'.json'),data)
if __name__=='__main__':run(*sys.argv[sys.argv.index('--')+1:])