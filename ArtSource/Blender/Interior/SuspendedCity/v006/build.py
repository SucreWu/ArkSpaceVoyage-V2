"""仅用于空白后台进程，接收独立文件名与样板类型。"""
import bpy,sys
from pathlib import Path
if not bpy.app.background or bpy.data.filepath:raise RuntimeError('仅可在独立空白后台进程中运行')
bpy.ops.wm.read_factory_settings(use_empty=True)
sys.path.insert(0,str(Path(__file__).resolve().parent))
from atelier import *
name,kind,*flags=sys.argv[sys.argv.index('--')+1:]
target=DIR/(name+'.blend')
if target.exists():raise FileExistsError(target)
studio('D07_'+kind)
if kind=='Tree':
    import arbor
    arbor.cameras()
    arbor.studio_tree()
    arbor.build('detail' in flags)
    save(target,'TreeHero',52)
else:
    if kind=='Guard':
        import landing
        landing.cameras()
        landing.studio_rail()
        landing.build('detail' in flags,True)
        save(target,'RailShop',52)
    else:
        if kind=='Home':
            import residence
            residence.cameras()
            residence.lighting()
            residence.walls('straight' not in flags)
            if 'detail' in flags:residence.details('straight' not in flags)
            residence.move_doors()
            save(target,'Bay',52)
        else:
            kiosk()
            import gesture,block
            gesture.cameras()
            gesture.baggage()
            if kind=='Act':
                import actors
                actors.fabrics()
                for who in gesture.ORIGIN:actors.build(who,'high' in flags)
            else:
                for who in gesture.ORIGIN:block.build(who,'high' in flags,'bones' in flags)
            if 'alone' in flags:
                for c in bpy.data.collections:
                    if c.name not in ['Parcel','00_Station','01_Studio','Inspection','Pose_Clerk','Pose_Guest','Skeleton','Hands_Clerk','Hands_Guest','Clothes_Clerk','Clothes_Guest','Faces_Clerk','Faces_Guest']:
                        c.hide_viewport=True
                        c.hide_render=True
            save(target,'H' if 'alone' not in flags else 'Pair',52)