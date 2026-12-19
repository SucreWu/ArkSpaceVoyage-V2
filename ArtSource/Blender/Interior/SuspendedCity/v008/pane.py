"""只改试装件玻璃的光学响应。保留真实厚度、两个板面、折角、内侧滑板和全部灯光。"""
import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
sys.path.append(str(SRC.parent/'v007'))
from loom import Graph
def clear():
    # 薄玻璃按射入角混合镜面和无偏移透射。两面相乘后，正视反光约为 0.071。
    m=bpy.data.materials.new('SC_KioskSheet')
    m.use_nodes=True
    m.diffuse_color=(.41,.61,.67,.071)
    m['用途']='固定 G 通过柜罩弧面和端板看店员。使用薄板近似，非实体折射。'
    g=Graph(m)
    o=g.n('NewGeometry',label='实际入射与法线方向')
    dot=g.n('VectorMath',o.outputs['Incoming'],o.outputs['Normal'],operation='DOT_PRODUCT').outputs['Value']
    edge=g.mth('SUBTRACT',1.,g.mth('ABSOLUTE',dot),clamp=True)
    amount=g.add(g.factor('F0',.071,'正视反光'),g.mul(g.factor('Grazing',.34,'掠射增量'),g.mth('POWER',edge,3.)))
    each=g.mth('SUBTRACT',1.,g.mth('SQRT',g.mth('SUBTRACT',1.,amount)))
    clear=g.n('BsdfTransparent',(.987,.996,.998,1),label='清玻璃，两面各计一次')
    shiny=g.n('BsdfAnisotropic',label='保留掠射反光')
    shiny.inputs['Color'].default_value=(.91,.973,1.,1.)
    shiny.inputs['Roughness'].default_value=.045
    g.finish(g.mixs(each,clear.outputs[0],shiny.outputs[0]))
    g.arrange()
    return m
def build(name,tag):
    s=bpy.context.scene
    output=SRC/(name+'.blend')
    assert bpy.app.background and Path(bpy.data.filepath)==SRC/'SC_Fit.blend'and sha(Path(bpy.data.filepath))==read(EV/'fit_kit.json')['装配']
    assert not output.exists()and s.frame_current==52 and s.render.resolution_x==1920
    m=clear()
    targets={}
    for o in s.objects:
        if o.get('group')!='Kiosk'or o.hide_render:continue
        for j,slot in enumerate(o.data.materials):
            if slot.name!='SC_glass':continue
            targets[o.name]=[j,len(o.data.polygons)]
            o.data.materials[j]=m
    print('柜罩变化',targets,flush=True)
    assert set(targets)=={'Kiosk_Frame_L0','Hatch_L_L0','Hatch_R_L0'}
    s.name='D07_Glazing'
    s.render.filepath='//SC_Glazing.png'
    s['note']='第 52 帧独立试装。原有玻璃厚度和反射仍在。柜体、两个背后滑板的玻璃槽使用角度混合薄板近似，主框玻璃槽中的豆仓和搁板同受影响。其他材质不变。'
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(output),load_ui=False,use_scripts=False)
    q=bpy.context.scene
    assert q.frame_current==52 and q.camera.name=='Cam_G'
    assert all(q.objects[key].data.materials[i].name=='SC_KioskSheet'and len(q.objects[key].data.polygons)==v for key,(i,v)in targets.items())
    assert all(q.objects[key].data.materials[i].node_tree.nodes.get('F0')for key,(i,v)in targets.items())
    rec(EV/(tag+'.json'),dict(装配=sha(output),输入=sha(SRC/'SC_Fit.blend'),脚本=sha(Path(__file__)),变更=targets,曝光=q.view_settings.exposure,采样=q.cycles.samples,说明=q['note'],算法='每个可见界面使用 1−√(1−F)。F=0.071+0.34×(1−|N·V|)³，镜面粗糙度 0.045。使用独立材质，不调整全局渲染参数。真实折射及厚度吸收未模拟。'))
if __name__=='__main__':build(*sys.argv[sys.argv.index('--')+1:])
