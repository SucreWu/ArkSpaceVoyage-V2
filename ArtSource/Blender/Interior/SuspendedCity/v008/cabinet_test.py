"""仅在独立的装配副本中改变柜内三盏货架灯的相对强度或向指定光源做诊断。"""
from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
rack=('Bread','Case_Lamp_1','Case_Lamp_2')
def adjust(s,key,factor):
    factor=float(factor)
    names=rack if key=='Shelf'else (key,)
    changes={}
    for name in names:
        light=s.objects[name]
        assert light.type=='LIGHT' and 0<=factor<=1 and len([o for o in s.objects if o.data==light.data])==1
        base=light.data.energy
        light.data.energy=base*factor
        changes[name]=[base,light.data.energy]
    return dict(控制量=key,倍率=factor,调整前后=changes)
def build(file,tag,choice):
    src=Path(bpy.data.filepath)
    s=bpy.context.scene
    target=SRC/(file+'.blend')
    assert bpy.app.background and src==SRC/'SC_Glazing.blend'and sha(src)==read(EV/'pane.json')['装配']and not target.exists()
    test=read(EV/(choice+'.json'))
    assert test['来源']==sha(src)and s.frame_current==52
    matrix={k:[list(v)for v in s.objects['Cam_'+k].matrix_world]for k in 'GHBD'}
    around={o.name:o.data.energy for o in s.objects if o.type=='LIGHT'}
    changes=adjust(s,test['改动']['控制量'],test['改动']['倍率'])
    assert changes==test['改动']and changes['控制量']in ('Shelf','Bread')
    for name,(old,now)in changes['调整前后'].items():
        assert around[name]==old
        around[name]=now
    s.name='D07_Service'
    part='陈列架三盏灯的同一强度倍率' if changes['控制量']=='Shelf' else '陈列柜上层面光的强度'
    s['note']='第 52 帧的首级试装。柜罩采用薄板材质。只调'+part+'，原场景曝光、光心和站位未变。'
    s.render.filepath='//SC_Service.png'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False,use_scripts=False)
    q=bpy.context.scene
    assert {o.name:o.data.energy for o in q.objects if o.type=='LIGHT'}==around
    assert all(matrix[k]==[list(v)for v in q.objects['Cam_'+k].matrix_world]for k in matrix)
    assert q.view_settings.exposure==test['曝光']and q.cycles.samples==8 and q.frame_current==52 and q.camera.name=='Cam_G'
    data=dict(装配=sha(target),输入=sha(src),试拍=sha(EV/(choice+'.json')),控制=changes,光照曝光=q.view_settings.exposure,说明=q['note'],源灯表=sha(EV/'Kit/lights.json'))
    rec(EV/(tag+'.json'),data)
    print('另存柜内灯组',data,flush=True)
if __name__=='__main__':build(*sys.argv[sys.argv.index('--')+1:])