"""把 Blender 装配清单转换成运行时只读表，使机位、杯位和独立预览读取相同的原点。"""
import os
import json
from pathlib import Path

root=Path(os.environ["ROOM_SRC"])
dest=root/"Source"/"ArkSpaceVoyage"/"Private"
spec=json.loads((Path(os.environ["ROOM_ART"])/"装配.json").read_text(encoding="utf8"))
parts=["// 从装配清单导出，偏移单位为米。公用资产在每个房间只引用一次。"]
vedges={"Turntable","Rig","GateL","GateR","Scanner","Halo","Globe","Belt","Tram"}
for room,group in spec["舱室"].items():
    names=set()
    for key,offset in group:
        if key in names and key not in ("Desk","Rack"):
            raise ValueError("意外重复件 "+key)
        names.add(key)
        material=spec["网格"][key]["材质"]=="Finish"
        flag=lambda v:"true" if v else "false"
        parts.append('    {EDeck::%s, TEXT("%s"), %s, %s, %s, %s, %s},'%(room,key,*offset,flag(material),flag(key in vedges)))
(dest/"ArkRoomLayout.inl").write_text("\n".join(parts)+"\n",encoding="utf8")
# 以每个架内的植物序号计算位置。用独立算式核对生成清单，避免运行期维护 180 行坐标。
for k,(name,pt,yaw,scale) in enumerate(spec["作物"]):
    rack=k//30
    tier=k//10%3
    side=1 if k//5%2 else -1
    age=0 if tier==2 else 1 if (k%5+rack+side)%3 and tier==1 else (2 if (k%5+rack)%3 else 1) if tier==0 else 2
    wanted=[2.5+3.25*(rack//2)+.48*(k%5-2),(-2.38 if rack%2==0 else 2.38)+side*.22,.733+tier*.84]
    diff=max(abs(x-y) for x,y in zip(pt,wanted))
    if diff>.0001 or yaw!=(k*137+rack*23)%360 or name!=("Sprout","Leaf","Heart")[age] or abs(scale-(.90+.045*((k+3)%6)+.09*(age==0)))>.00001:
        raise ValueError(f"第 {k+1} 株的布置不符")
print("装配清单已更新，逐株核对通过")
