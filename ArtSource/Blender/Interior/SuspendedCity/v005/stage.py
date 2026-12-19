"""先锁定光心与基准。展台仅用作材质和装配观察背景。"""
from form import *

def init():
    S.name='D07_Breakfast'
    S.unit_settings.system='METRIC'
    S.unit_settings.scale_length=1
    palette()
    group('00_Station')
    def camera(label,eye):
        d=bpy.data.cameras.new(label)
        d.sensor_fit='HORIZONTAL'
        d.sensor_width=36
        d.clip_start=.02
        d.clip_end=480
        d.display_size=.2
        d.passepartout_alpha=1
        o=obj('Cam_'+label,d)
        o.location=eye
        return o
    for row in CFG['对照机位']+CFG['补看机位']:
        o=camera(row['id'],row['eye'])
        o.data.lens=18/math.tan(radians(44))
        o.rotation_euler=(radians(90+row['pitch']),0,-radians(row['yaw']))
        o['foot']=row['foot']
        o['fixed']=True
    def look(name,eye,to,lens=50,ortho=0):
        o=camera(name,eye)
        o.rotation_euler=(Vector(to)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
        o.data.lens=lens
        if ortho:
            o.data.type='ORTHO'
            o.data.ortho_scale=ortho
        return o
    look('Front',(0,16,2.08),(-16,16,2.08),ortho=8.3)
    look('Side',(-15.9,31,2.08),(-15.9,16,2.08),ortho=8.3)
    look('Hero',(-3.15,22.68,4.05),(-15.76,16.08,1.99),47)
    look('Table',(-10.36,16.16,1.83),(-14.15,16,1.43),29)
    look('Rear',(-22,25.6,4.25),(-16.2,16.2,1.98),35)
    look('Inside',(-15.1,14.52,1.57),(-17.52,18.6,1.55),23)
    look('Shelf',(-12.56,15.59,1.76),(-14.32,14.76,1.35),41)
    look('Brew',(-12.74,16.81,1.69),(-14.29,17.52,1.336),54)
    look('Arm',(-12.06,16.91,1.94),(-13.48,18.34,2.525),32)
    look('Split',(-3.7,25.2,9.0),(-15.55,16,3.03),ortho=12.7)
    look('Door',(-15.75,22.61,1.64),(-17.57,18.75,1.29),32)
    look('Roof',(-10.5,21.2,9.3),(-15.8,16,2.35),36)
    look('Tray',(-16.09,15.2,1.6),(-14.3,14.7,1.36),40)
    S.camera=bpy.data.objects['Cam_Hero']
    group('01_Studio')
    # 无贴图的连续棚拍扫弧，消去展台与无穷远交界。
    cyclo=[]
    for k in range(18):
        a=pi*min(k,16)/32
        r=19+9*sin(a)
        z=25 if k==17 else -.004+9*(1-cos(a))
        cyclo.append([(-16+r*cos(tau*j/96),16+r*sin(tau*j/96),z) for j in range(96)])
    verts=[v for ring0 in cyclo for v in ring0]
    fs=[tuple(range(96))]
    for i in range(17):
        for j in range(96):
            a=96*i+j
            c=96*i+(j+1)%96
            fs.append((a,a+96,c+96,c))
    mesh('Studio_Ground',verts,fs,'floor',0,True)
    def area(label,at,to,watts,sz,color,w=0):
        d=bpy.data.lights.new(label,'AREA')
        d.energy=watts
        d.color=color
        d.size=sz
        if w:
            d.shape='RECTANGLE'
            d.size_y=w
        o=obj(label,d)
        o.location=at
        o.rotation_euler=(Vector(to)-Vector(at)).to_track_quat('-Z','Y').to_euler()
    area('Studio_Key',(-10,10,8),(-15,16,1),1450,5.5,(1,.862,.693))
    area('Studio_Fill',(-9,20.5,4.7),(-14,16,1.4),560,4,(.787,.902,1))
    area('Studio_Edge',(-19,22,7),(-16,15,2.5),1510,4.1,(1,.796,.61))
    area('Studio_Roof',(-16,13.6,9),(-15,16,2),680,3.5,(.709,.887,1))
    area('Studio_Service',(-16.5,16,2.9),(-18.6,16,1.32),127,3.8,(1,.65,.382),.42)
    area('Studio_Window',(-13.35,16,2.79),(-14.5,16,1.21),65,4.05,(1,.727,.464),.16)
    S.world=bpy.data.worlds.new('Softbox')
    S.world.color=(.43,.49,.54)
    S.render.engine='CYCLES'
    S.cycles.samples=12
    S.cycles.max_bounces=10
    S.cycles.transmission_bounces=8
    S.cycles.diffuse_bounces=2
    S.cycles.glossy_bounces=3
    S.cycles.use_denoising=True
    S.render.resolution_x=1920
    S.render.resolution_y=1080
    S.render.resolution_percentage=100
    S.render.image_settings.file_format='PNG'
    S.view_settings.view_transform='AgX'
    S.view_settings.look='AgX - Medium High Contrast'
    S.render.fps=24
    S.frame_start=1
    S.frame_end=193
    S.render.threads_mode='FIXED'
    S.render.threads=18
    S.render.filepath='//SC_View.png'
    for sc in bpy.data.screens:
        for a in sc.areas:
            if a.type=='VIEW_3D':
                v=a.spaces.active
                v.shading.type='SOLID'
                v.shading.light='STUDIO'
                v.shading.studio_light='paint.sl'
                v.shading.color_type='MATERIAL'
                v.shading.show_cavity=True
                v.shading.cavity_type='BOTH'
                v.shading.show_object_outline=False
                v.clip_end=400
                v.clip_start=.02
                v.overlay.show_overlays=False
                v.region_3d.view_perspective='CAMERA'
                v.region_3d.view_camera_zoom=11
                v.camera=S.camera
                v.show_gizmo=False
