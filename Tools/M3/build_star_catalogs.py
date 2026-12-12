"""先用 Blender 后台执行一次导出仙女座，再用带 Pillow 和 NumPy 的 Python 导出其余星场。"""
from pathlib import Path
import json
import struct
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERO = ROOT / "ArtSource/Derived/Hero36"
DEST = ROOT / "Content/Voyage/StellarCatalog"
DEST.mkdir(exist_ok=True)


def save(code, xyz, rgb, magnitude):
    # 本地坐标按观测半径归一化，每点占 16 字节，颜色采用线性值。
    packed = np.empty(len(xyz), dtype=[("pos","<3f4"),("tint","3u1"),("light","u1")])
    packed["pos"] = xyz
    packed["tint"] = np.clip(rgb * 255, 0, 255)
    packed["light"] = np.clip(magnitude * 255, 1, 255)
    assert np.isfinite(xyz).all() and packed.dtype.itemsize == 16
    packed.tofile(DEST / (code + ".stars"))
    print("已保存星点", code, len(packed))


def m31():
    import bpy
    from mathutils import Vector
    source = next((ROOT / "核心资产/天体").glob("X01*/*.blend"))
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    objs = bpy.context.scene.objects
    corners = np.array([o.matrix_world @ Vector(c) for o in objs if o.type=="VOLUME" for c in o.bound_box])
    center = (corners.max(0)+corners.min(0))*0.5
    scale = 2.10 / np.ptp(corners,axis=0).max()
    positions, colors, sizes = [],[],[]
    for obj in objs:
        if obj.type != "MESH" or "恒星半径" not in obj.data.attributes:
            continue
        positions.extend([obj.matrix_world @ v.co for v in obj.data.vertices])
        colors.extend([a.color[:3] for a in obj.data.attributes["光度色"].data])
        sizes.extend([a.value for a in obj.data.attributes["恒星半径"].data])
    pos = (np.array(positions)-center)*scale*[-1,1,1]
    save("X01",pos,np.array(colors),np.minimum(np.array(sizes)/0.008,0.70))


def m13():
    # 每颗星的三个交叉三角形来自同一组，使用几何中心和原材质光色。
    raw = (HERO/"G07_M13.glb").read_bytes()
    length = struct.unpack_from("<I",raw,12)[0]
    doc = json.loads(raw[20:20+length])
    points, hues, sizes = [],[],[]
    for primitive in doc["meshes"][0]["primitives"]:
        acc = doc["accessors"][primitive["attributes"]["POSITION"]]
        view = doc["bufferViews"][acc["bufferView"]]
        start = 28+length+view.get("byteOffset",0)+acc.get("byteOffset",0)
        vertices = np.frombuffer(raw,"<f4",acc["count"]*3,start).reshape(-1,9,3)
        color = doc["materials"][primitive["material"]]["emissiveFactor"]
        points.append(vertices.mean(1)[:,[0,2,1]]*[1,-1,1]*2800/24000)
        hues.append(np.tile(color,(len(vertices),1)))
        sizes.append(np.ptp(vertices,axis=1).max(1))
    s=np.concatenate(sizes)
    save("G07",np.concatenate(points),np.concatenate(hues)*0.62,np.clip(s/np.percentile(s,99.8),0.16,1)**1.6)


def sample_volume(code, spec):
    # 从现有三维发光场按亮度抽取视觉星点，不作为观测星表或任务判题依据。
    from PIL import Image
    rng = np.random.default_rng(3801+int(code[1:])+(100 if code[0]=="G" else 0))
    rgb = np.asarray(Image.open(HERO/"Vol3D"/spec["atlas"]))[:,:,:3]
    rgb = rgb.reshape(8,256,8,256,3).transpose(0,2,1,3,4).reshape(64,256,256,3)[:,1:-1,1:-1]
    weight = rgb.max(3).astype(np.float32).ravel()**1.42
    count = 5600 if code[0]=="X" else 1750
    choice = rng.choice(weight.size,count,p=weight/weight.sum())
    z,y,x = np.unravel_index(choice,rgb.shape[:3])
    pos = (np.stack([x,y,z],1)+rng.uniform(-0.5,0.5,(count,3)))/[253,253,63]-0.5
    pos[:,1] *= -1
    if not spec["axis_mode"]:
        pos=pos[:,[0,2,1]]
    dims = np.array(spec["box_size_m"])
    pos *= dims/dims.max()*(2.10 if code[0]=="X" else 1.98)
    hue = np.array([[0.48,0.66,1],[0.92,0.96,1],[1,0.74,0.42]])[rng.choice(3,count,p=[0.32,0.42,0.26])]
    mag = rng.random((count,1))**5
    save(code,pos,hue*(0.08+mag*0.37),0.17+mag[:,0]*0.77)


if "bpy" in sys.modules:
    m31()
else:
    m13()
    for key, meta in json.loads((HERO/"Vol3D/vol3d_meta.json").read_text("utf-8")).items():
        # G04 与 G05 由 extract_nebula_detail.py 读取母版，不能再用体积随机采样覆写。
        if key not in {"X01", "X05", "X06", "G04", "G05"}:
            sample_volume(key,meta)
