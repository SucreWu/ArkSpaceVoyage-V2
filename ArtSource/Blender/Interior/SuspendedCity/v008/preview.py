"""只渲染空文件回读的试件。灯光和灰背景是查看条件，不带入 GLB。"""
from pathlib import Path
import bpy,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from elements import *
def shot():
    S=bpy.context.scene
    out,px,spp,levels,*cameras=sys.argv[sys.argv.index('--')+1:]
    p=EV/out
    p.mkdir(exist_ok=True)
    S.render.threads=int(os.getenv('SC_TEST_THREADS','3'))
    S.render.resolution_x=int(px)
    S.render.resolution_y=int(px)*9//16
    S.cycles.samples=int(spp)
    S.cycles.max_bounces=5
    S.cycles.diffuse_bounces=2
    S.cycles.glossy_bounces=2
    S.cycles.transparent_max_bounces=9
    S.render.image_settings.file_format='PNG'
    if out=='AlphaOnly':
        count=0
        for mat in bpy.data.materials:
            if not mat.use_nodes or '_Glass' not in mat.name:continue
            for n in mat.node_tree.nodes:
                if n.type!='MATH':continue
                for u in n.inputs:
                    if not u.is_linked and abs(u.default_value-.205)<.00001:
                        u.default_value=.071
                        count+=1
        assert count>0
        print('仅调整玻璃混合系数',count,flush=True)
    set_map={'Kiosk':'Kiosk D G H CounterCheck BrewCheck Roof Hands Service HJ','Home':'Home J J1 Gasket Jamb WalkIn WalkOut HomeTurn HomeBack Sill GateHead Pocket','Guard':'Guard Grip Socket Heel RailFace RailCut Fix','Tree':'Tree Seat Seat.001 Bench Branch Leaves TreeBase TreeHero','Wave':'Joint Lip W2'}
    for lev in levels.split(','):
        for cam in cameras:
            path=p/(cam+'_L'+lev+'.png')
            if path.exists():raise FileExistsError(path)
            group=next((k for k,v in set_map.items() if cam in v.split()),'All')
            for o in S.objects:
                if o.type=='MESH':
                    lod=int(lev[-1] if o['piece']=='Wave_Far' else lev[0])
                    o.hide_render=o['lod']!=lod or o['group']=='标尺' or group not in ['All',o['group']]
            S.camera=bpy.data.objects['Cam_'+cam]
            S.render.filepath=str(path)
            bpy.ops.render.render(write_still=True)
            print('已渲染',path.name,flush=True)
if __name__=='__main__':shot()
