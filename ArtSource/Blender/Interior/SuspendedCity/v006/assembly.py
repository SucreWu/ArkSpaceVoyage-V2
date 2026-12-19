"""在只读副本上渲染真实笼线、装配展开和材质试片。"""
import bpy,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from atelier import *
from landing import D,N,L,loc
mode=sys.argv[-1]
C=bpy.data.collections
O=bpy.data.objects
S.frame_set(52)
S.render.resolution_x=1600
S.render.resolution_y=900
S.render.resolution_percentage=100
S.cycles.samples=7
S.render.threads=12
M.update({m.name[3:]:m for m in bpy.data.materials if m.name.startswith('SC_')})
def show(name,cam):
    file=OUT/'Assembly'/(name+'.png')
    file.parent.mkdir(exist_ok=True)
    if file.exists():raise FileExistsError(file)
    S.camera=O['Cam_'+cam]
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
def wire(targets,rad,minimum):
    bench()
    group('Lines')
    d=bpy.data.curves.new('Edges','CURVE')
    d.dimensions='3D'
    d.bevel_depth=rad
    d.bevel_resolution=0
    d.materials.append(M.get('ink',M['graphite']))
    obj('Cage',d)
    for name in targets:
        for o in C[name].objects:
            if o.type!='MESH' or len(o.data.edges)>4600:continue
            if o.name.startswith(('Tree_Spray','Basin_Fern','Tree_Twig','Home_Herbs')):continue
            points=[o.matrix_world@v.co for v in o.data.vertices]
            for j,e in enumerate(o.data.edges):
                a,b=(points[i] for i in e.vertices)
                if (b-a).length<minimum:continue
                line=d.splines.new('POLY')
                line.points.add(1)
                line.points[0].co=(*a,1)
                line.points[1].co=(*b,1)
    for o in S.objects:
        if o.type=='MESH' and o.material_slots and o.name!='Studio_Ground':
            for slot in o.material_slots:slot.material=M['clay']
def shift(cluster,delta):
    for o in C[cluster].objects:
        if not o.parent:o.delta_location=delta
if mode=='home':
    wire([c.name for c in C if c.name.startswith('Home_')],.008,.045)
    show('WireHome','Bay')
    show('WireJ','J')
elif mode=='splitHome':
    bench()
    for key,delta in {'Home_Deck':(0,0,2.65),'Home_Upper':(0,0,6.85),'Home_Brace':(0,0,3.61),'Home_Threshold':(1.1,0,0),'Home_Leaf_A':(4.6,0,0),'Home_Leaf_B':(2.74,0,0),'Home_Canopy':(3.32,0,2.31),
        'Home_Balcony':(0,0,3.44),'Home_Glass_Corner':(2.7,1.27,0),'Home_Glass_Street':(2.12,0,0),'Home_Glass_Return':(0,3.21,0),
        'Home_Glass_Upper':(0,0,6.55),'Home_Planter':(0,0,3.67),'Home_Return':(0,0,2.22),'Home_Drain':(0,1.39,0)}.items():shift(key,delta)
    for ob in C['Home_Inner'].objects:
        if min(v.co.z for v in ob.data.vertices)>4.49:ob.delta_location.z=6.89
    O['Cam_SplitHome'].data.ortho_scale=39.1
    O['Cam_SplitHome'].location.z-=.79
    show('OpenHome','SplitHome')
elif mode=='rail':
    wire(['Guard_Grip','Guard_Panels','Guard_Bearers','Guard_Foundation'],.001,.004)
    show('WireRail','Grip')
    show('WireBase','Heel')
elif mode=='splitRail':
    bench()
    shift('Guard_Grip',Z*1.02)
    shift('Guard_Panels',Z*.45)
    shift('Guard_Foundation',Z*.29)
    shift('Guard_Bearers',N*.328)
    for o in C['Guard_Panels'].objects:
        if not o.name.startswith('Guard_Pane'):o.delta_location+=Z*(.216 if 'Bite' not in o.name else -.086)
    M['laminate'].diffuse_color=(.36,.64,.66,1)
    for o in C['Guard_Panels'].objects:
        if o.name.startswith('Guard_Pane'):o.delta_location+=D*(int(o.name[-2:])-2.5)*.135
    O['Cam_SplitRail'].data.ortho_scale=10.6
    show('OpenRail','SplitRail')
elif mode=='actor':
    wire(['Hands_Clerk','Hands_Guest','Parcel','Clothes_Guest','Clothes_Clerk'],.00077,.0063)
    show('WireHand','Hands')
    show('WireTop','Pinch')
elif mode=='outfit':
    bench()
    for c in C:
        if not c.name.startswith(('Hands','Clothes','Faces','Parcel','01_Studio')):c.hide_render=True
    for o in list(C['Clothes_Guest'].objects):
        if o.name.startswith(tuple('Guest_'+part for part in ['Pack','Lid','Gusset','Patch','Webbing','Hook','Badge'])):o.delta_location.x=.319
        if o.name.startswith(('Guest_Harness','Guest_Loop')):o.delta_location.x=.16
    for o in C['Clothes_Clerk'].objects:
        if o.name.startswith(('Clerk_Apron','Clerk_Buckle')):o.delta_location.y=-.43
    look('ExplodeCloth',(-11.23,11.31,2.4),(-14.022,16.14,.921),ortho=3.928)
    show('FitCloth','ExplodeCloth')
elif mode=='wood':
    bench()
    C['Arbor_Profiles'].hide_render=False
    C['Arbor'].hide_render=True
    C['Foliage'].hide_render=True
    wire(['Arbor_Profiles','Basin'],.006,.035)
    show('WireBranch','Branch')
    show('WireSeat','TreeBase')
elif mode=='splitTree':
    bench()
    for o in C['Arbor'].objects:o.delta_location.z=1.47 if o.name.startswith('Tree_Twig') else .962
    shift('Foliage',Z*2.29)
    for o in C['Basin'].objects:
        if 'Handle' in o.name or 'Wood' in o.name:o.delta_location.z=.814
        elif 'Seat' in o.name:o.delta_location.z=.475
        elif 'Beam' in o.name:o.delta_location.z=.214
        elif 'Fern' in o.name:o.delta_location.z=.437
    O['Cam_TreeFace'].data.ortho_scale=29
    O['Cam_TreeFace'].location.z+=1.12
    show('SplitTree','TreeFace')
    O['Cam_TreeBase'].location.z+=.44
    show('SplitBasin','TreeBase')
elif mode=='material':
    for col in C:
        if col.name!='01_Studio':col.hide_render=True
    group('MaterialTray')
    for i,m in enumerate(['porcelain','graphite','steel','brass','sage','drain','oak','glass']):
        x=-15.3 if i<4 else -16.26
        y=14.64+i%4*.904
        soft('Coupon',x-.404,x+.404,y-.384,y+.384,.011,.084,.087,m,.027)
        ball('Study',(x,y,.37),(.29,.29,.29),m,48)
        rod('Join',(x-.32,y-.316,.125),(x-.32,y+.316,.125),.041,m,32,.002)
    look('Coupon',(-11.01,16,4.145),(-15.748,16,.254),47)
    group('TrialLights')
    light('StudyKey',(-12.9,13.2,5.415),(-15.68,16,.21),336,3.6,(1,.887,.696))
    light('StudyFill',(-17.7,19.85,4.07),(-15.822,16,.25),458,3,(.65,.87,1))
    show('WarmKey','Coupon')
    O['StudyKey'].hide_render=True
    show('CoolFill','Coupon')