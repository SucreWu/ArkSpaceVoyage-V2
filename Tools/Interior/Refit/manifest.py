"""根据 Blender、UE 导入和移动预览记录生成美术源件清单，保留人工评审状态。"""
from pathlib import Path
from datetime import datetime
import json
import hashlib
import argparse
from PIL import Image

root=Path(__file__).resolve().parents[3]
names="v015_Refit02"
art=root/"ArtSource/Blender/Interior/Hydroponics"/names
work=root/"Saved/Cabin/SuspendedCity"/names/"Stage01"
content=root/"Content/Voyage/Interior/Hydroponics"
tools=Path(__file__).resolve().parent

def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))

def rel(file):
    return file.relative_to(root).as_posix()

def need(value,message):
    if not value:
        raise ValueError(message)

def sha(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--imported",default="Import04")
    parser.add_argument("--camera",default="Pair24")
    parser.add_argument("--wide",default="Pair12")
    args=parser.parse_args()
    source=read(art/"单格.json")
    clearance=read(work/"几何净空.json")
    ue=read(work/args.imported/"完成.json")
    preview=read(work/args.camera/"同机位数据.json")
    wide=read(work/args.wide/"同机位数据.json")
    need(len(source["杯位"])==10 and len(clearance["叶冠"])==9 and not clearance["相邻植株相交对"] and clearance["最近灯罩厘米"]>11,"几何检查未通过")
    need(all(r["检查"]==42 and r["同位对"]==24 and r["最大位置差毫米"]<=1 for r in (preview,wide)),"未取得两组移动预览记录")
    assets=[]
    for k,r in [(args.camera,preview),(args.wide,wide)]:
        for item in ("NewCell","NewWindow","NewSide","NewNoBloom","NewFeed","NewHeart"):
            f=item+"_00000.png"
            need(sha(work/k/f)==r["原图哈希"][f],"原图已改变 "+f)
    def add(file,role,tech,author,ref,locks):
        need(file.is_file() and file.stat().st_size>0,"缺少资产 "+str(file))
        need(all(p.is_file() for p in ref),"源文件不全")
        created=datetime.fromtimestamp(file.stat().st_mtime).astimezone().isoformat(timespec="seconds")
        assets.append({"id":file.stem,"role":role,"path":rel(file),"status":"review","sha256":sha(file),
                       "technical":tech,"visual_locks":locks,"source":{"kind":"authored","url_or_tool":author,
                         "creator":"层界项目 · Codex 制作","created_at":created,"license":"项目自制，遵循项目授权范围",
                         "attribution":"未导入外部模型或图库贴图","prompt_or_source_record":[rel(p) for p in ref]},
                       "verification":{"native_scale_reviewed":True,"in_engine_reviewed":True,
                         "technical_checks_passed":True,"approved_by":"","device_signoff":False,
                         "scope":"本地源文件、UE 导入、移动预览。实体安卓机未签收。"}})
    form=["第一架中层","根颈与杯口对齐","遮蔽与灯下净空","轮廓和法线"]
    color=["同舱环境色","灯下暖叶面","青绿叶背","局部湿痕与金属高光带"]
    sky=["行星亮弧","深色低反射压边","保留星空错层"]
    prep=tools/"build_hydro.py"
    add(art/"D08_Hydro.blend","单格装配及各级网格",{"units":"m","positions":10,"planted":9,"baked_samples":source["离线样本"],"clearance_cm":clearance["最近灯罩厘米"]},
        "Blender 4.5.16",[prep,tools/"link_atlas.py",art/"单格.json"],form)
    add(art/"Hydro.arm","可继续绘制的图集工程",{"channels":["BaseColor","Normal","Occlusion","Roughness","Metallic"],"export":"1024x1024"},
        "ArmorPaint",[tools/"bake_atlas.py",tools/"hydro_paint.c",tools/"pack_atlas.ps1",art/"HydroPlate.obj"],color)
    for key,cn in [("Sprout","定植幼苗"),("Leaf","展叶株"),("Heart","成熟叶冠"),("Tray","浅槽、灯罩和循环管路")]:
        meta=ue["网格"][key]
        levels=source["网格"][key]
        need(meta["三角面"]==[r["三角形"] for r in levels] and meta["UV"]==[2,2,2],"网格不符 "+key)
        need(all(r["材质槽"]==1 for r in levels),"材质槽数量不符")
        tech={"triangles":meta["三角面"],"uv_sets":meta["UV"],"screen_size":meta["屏占比"],
              "anchor":levels[0]["原点"],"slots":1,"collision":False,"alpha":False,
              "instances":next(x["实例"] for x in preview["样板装配"] if x["模型"]=="SM_Hydro"+key)}
        add(content/("SM_Hydro"+key+".uasset"),cn,tech,"Blender 4.5.16 / UE 5.8.4",
            [art/"Meshes"/v["文件"] for v in levels]+[tools/"import_hydro.py"],form)
    for k,role in [("BaseColor","固有色"),("Normal","切线法线 · DirectX"),("ORM","环境遮蔽、粗糙度、金属度"),("Horizon","舷窗行星与云带")]:
        horizon=k=="Horizon"
        key="T_D08Horizon" if horizon else "T_Hydro"+k
        img=art/"Unreal"/(key+".png")
        meta=ue["贴图"][k]
        with Image.open(img) as im:
            need(im.size==(1024,1024) and meta["尺寸"]==[1024,1024] and meta["sRGB"]==(k in ("BaseColor","Horizon")),"贴图检查失败 "+k)
            tech={"dimensions":"1024x1024","sRGB":meta["sRGB"],"alpha_used":False,"target":"ASTC 6x6","mips":True,"png_sha256":sha(img)}
        add(content/(key+".uasset"),role,tech,"Blender / ArmorPaint / UE 5.8.4" if not horizon else "项目程序纹理 / UE 5.8.4",
            [img,tools/("bake_horizon.py" if horizon else "pack_atlas.ps1")],sky if horizon else color)
    need("BLEND_OPAQUE" in ue["材质"]["blend_mode"] and "UNLIT" in ue["材质"]["shading_model"] and ue["材质"]["two_sided"]=="False","材质配置不符")
    add(content/"M_Hydro.uasset","单格共用受光表达式",{"opaque":True,"two_sided":False,"HISM":True,"samplers":3,"cycle":True},
        "UE 5.8.4",[tools/"hydro_light.hlsl",tools/"import_hydro.py"],color)
    add(content/"M_D08Horizon.uasset","舷窗行星独立亮度",{"opaque":True,"two_sided":False,"samplers":1},
        "UE 5.8.4",[tools/"import_hydro.py",tools/"bake_horizon.py"],sky)
    need(len(assets)==len(set(a["id"] for a in assets))==12,"条目不完整")
    need(set(x["path"] for x in assets if x["path"].endswith(".uasset"))==set(rel(p) for p in content.glob("*.uasset")),"UE 清单不一致")
    result={"schema_version":1,"art_direction_brief":rel(art/"首样美术约束.md"),"assets":assets}
    (art/"asset-manifest.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("清单 12 项，UE 资产 10 项，技术检查限本地源件与移动预览。")

if __name__=="__main__":
    main()
