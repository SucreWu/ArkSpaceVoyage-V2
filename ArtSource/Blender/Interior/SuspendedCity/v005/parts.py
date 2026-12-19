"""仅在内存中拆解、叠加真实原笼线框与拍摄装配近照。母版不回写。"""
import bpy,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from form import *
mode=sys.argv[-1]
dst=OUT/'Parts'
dst.mkdir(exist_ok=True)
M.update({m.name[3:]:m for m in bpy.data.materials if m.name.startswith('SC_')})
S.frame_set(1)
S.render.resolution_x=1440
S.render.resolution_y=810
S.render.resolution_percentage=100
S.cycles.samples=7
def show(cam,name):
    file=dst/(name+'.png')
    if file.exists():raise FileExistsError(file)
    S.camera=bpy.data.objects['Cam_'+cam]
    S.render.filepath=str(file)
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)
    print('完成',name,flush=True)
def bench():
    S.render.engine='BLENDER_WORKBENCH'
    sh=S.display.shading
    sh.type='SOLID'
    sh.light='STUDIO'
    sh.studio_light='paint.sl'
    sh.color_type='MATERIAL'
    sh.show_cavity=True
    sh.cavity_type='BOTH'
    sh.show_object_outline=False
    S.display.render_aa='8'
def hide(condition):
    for o in list(S.objects):
        if o.type in ('MESH','CURVE') and condition(o): o.hide_render=True
def ortho(key,eye,target,span):
    group('View')
    ob=obj('Cam_'+key,bpy.data.cameras.new('Sample_'+key))
    ob.location=eye
    ob.data.type='ORTHO'
    ob.data.ortho_scale=span
    ob.data.clip_start=.005
    ob.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
    return ob
if mode=='split':
    # 指定部件分离方向，子件继承其父物件的偏移。
    offsets={'Arms':(1.26,0,1.02),'Canopy':(.7,0,2.58),'Shutter':(.58,0,1.42),
        'Roof':(-.65,0,2.0),'Piers':(0,0,0),'Counter':(1.8,0,-.01),
        'Brew':(1.95,.66,.65),'Parcel':(1.78,.36,.2),'Display':(1.88,-.46,.62),
        'Door':(0,1.03,.025),'Service':(-.32,0,.35)}
    for key,offset in offsets.items():
        for o in bpy.data.collections[key].objects:
            if not o.parent:o.delta_location=offset
    S.render.resolution_x=1520
    S.render.resolution_y=1140
    ob=bpy.data.objects['Cam_Split']
    ob.data.ortho_scale=11.35
    show('Split','Split')
elif mode=='wire':
    bench()
    # 逐条提取修改器前的控制边。小于屏幕有效线宽的食品、内部机构不再加线。
    group('Wire')
    for key in ['Carcass','Piers','Door','Roof','Arms','Canopy','Counter','Display','Brew','Parcel']:
        draw=bpy.data.curves.new('Wire_'+key,'CURVE')
        draw.dimensions='3D'
        draw.bevel_resolution=0
        draw.bevel_depth=.0020 if key in ['Display','Brew','Parcel'] else .0033
        draw.materials.append(M['ink'])
        obj('Wire_'+key,draw)
        for o in bpy.data.collections[key].objects:
            if o.type!='MESH' or len(o.data.edges)>510:continue
            verts=[o.matrix_world@v.co for v in o.data.vertices]
            for e in o.data.edges:
                i,j=e.vertices
                if (verts[i]-verts[j]).length<.018:continue
                line=draw.splines.new('POLY')
                line.points.add(1)
                line.points[0].co=(*verts[i],1)
                line.points[1].co=(*verts[j],1)
    for o in list(S.objects):
        if o.type=='MESH' and o.name!='Studio_Ground':o.material_slots[0].material=M['clay']
    show('Hero','Wire')
    show('Arm','WireArm')
elif mode in ('spool','before'):
    bench()
    if mode=='spool':
        hide(lambda o:not o.name.startswith(('Roll_Slat','Roll_Bar','Roll_Seal','Roll_Back','Roll_Cap','Roll_Access','Roll_Seat','Roll_Shaft','Roll_Drum','Roll_Anchor','Roll_Shoulder','Canopy_Main','Canopy_Soffit')))
    else:hide(lambda o:o.name not in ('Header','Roll','Canopy'))
    ortho('Cut',(-13.907,12.6,2.819),(-13.907,16,2.819),.88)
    if mode=='before':show('Cut','Prev')
    else:
        for o in bpy.data.collections['Shutter'].objects:
            if o.name.startswith('Roll_Slat'):o.material_slots[0].material=M['brass']
        for f in [1,49,97]:
            S.frame_set(f)
            show('Cut','Drum'+str(f))
elif mode in ('latch','jam'):
    bench()
    S.frame_set(24)
    hide(lambda o:not o.name.startswith(('Door_Seal','Door_Pull','Door_Grip','Door_Inset','Door_Leaf','Door_Jamb')))
    ob=ortho('Jam',(-17.32,18.768,1.25),(-17.32,18.768,0),.248)
    show('Jam','Interference' if mode=='jam' else 'Fixed')
elif mode=='plate':
    hide(lambda o: not o.name.startswith('Studio_'))
    group('Swatches')
    for i,m in enumerate(['porcelain','graphite','brass','sage','steel','glass']):
        y=14.5+.6*i
        soft('Sample',-15.34,-14.71,y-.255,y+.255,.0,.145,.082,m,.014)
        ball('Sample_Arc',(-15,y,.145),(.21,.21,.21),m,n=48)
    c=ortho('Finish',(-9.00,16,4.10),(-15,16,.151),3.94)
    S.render.resolution_y=372
    show('Finish','Plate')
elif mode=='withdraw':
    o=bpy.data.objects['Case_Hatch_L']
    o.location.y+=o['open_y']
    t=bpy.data.objects['Case_Tray_L2']
    t.location.x+=t['withdraw_x']
    t.location.z+=.003
    show('Tray','Pull')
elif mode=='close':
    show('Door','Entry')
    S.frame_set(49)
    show('Front','Half')
elif mode=='wiremass':
    bench()
    sh=S.display.shading
    sh.light='FLAT'
    sh.color_type='SINGLE'
    sh.single_color=(.025,.04,.043)
    hide(lambda o:o.name.startswith('Studio'))
    show('Hero','Silhouette')
