"""按纸袋的完整一轮轨迹对齐前后两次实跑。验证手掌、拇指、食指、头部及相对纸袋的位置。"""
from pathlib import Path
import argparse
import json
import numpy as np


def read(path):
    return json.loads((path / "完成.json").read_text(encoding="utf8"))


def sample(report):
    seq = report["采样"]
    if not report["通过"] or len(seq) < 289 or report["步长"] != 24:
        raise ValueError("需要二十四帧步长的完整走查")
    times = np.array([s[0] for s in seq])
    if not np.allclose(np.diff(times), 1 / 24, atol=.00002):
        raise ValueError("记录的采样时序不连续")
    data = np.array([s[1:] for s in seq])
    if data.shape[1:] != (9,3) or not np.isfinite(data).all() or not np.allclose(data[0], data[288], atol=.001, rtol=0):
        raise ValueError("坐标缺损或角色动作循环不连续")
    return data[:288] * 10


def compare(before, after):
    old, new = read(before), read(after)
    a, b = sample(old), sample(new)
    if old["检查骨骼"] != new["检查骨骼"]:
        raise ValueError("不同的骨骼采样清单")
    names = ["纸袋"] + [obj+"."+bone for obj, group in new["检查骨骼"].items() for bone in group]
    # 只准用整段纸袋运动对齐，不按手部或动作重排采样。
    offset = min(range(288), key=lambda i: np.linalg.norm(a[:,0]-np.roll(b[:,0],i,axis=0)))
    b = np.roll(b, offset, axis=0)
    errors = np.linalg.norm(a-b, axis=2)
    relative = np.linalg.norm((a-a[:,0:1])-(b-b[:,0:1]),axis=2)
    data = {"周期帧": len(a), "纸袋对齐偏移": offset, "单位":"毫米",
            "纸袋最大偏差":float(errors[:,0].max()), "双人最大偏差":float(errors[:,1:].max()),
            "相对纸袋最大偏差":float(relative.max()),"各项目最大偏差":dict(zip(names,errors.max(axis=0).round(6).tolist()))}
    paths = new["返程轨迹"]
    if set(paths) != {"左","右"}:
        raise ValueError("返程轨迹不完整")
    data["返程核对"] = {}
    for label, items in paths.items():
        times = np.array([row[0] for row in items])
        track = np.array([row[1:] for row in items[:288]]) * 10
        if not np.allclose(np.diff(times), 1/24, atol=.00002) or len(track) != 288 or not np.isfinite(track).all():
            raise ValueError("返程后轨迹采样缺损")
        shift = min(range(288), key=lambda i: np.linalg.norm(a[:,0]-np.roll(track[:,0],i,axis=0)))
        err = np.linalg.norm(a[:,[0,2,7]]-np.roll(track,shift,axis=0),axis=2)
        data["返程核对"][label] = {"纸袋对齐偏移": shift,"纸袋最大偏差":float(err[:,0].max()),"递接双手最大偏差":float(err[:,1:].max())}
        if err[:,0].max() >= .01 or err[:,1:].max() >= .5:
            raise ValueError(label+"侧返程后递袋动作与原版不同")
    print(json.dumps(data, ensure_ascii=False, indent=2))
    if errors[:,0].max() >= .01 or errors[:,1:].max() >= .5 or relative.max() >= .5:
        raise ValueError("递袋动作或纸袋联动与原版不同")
    data["通过"] = True
    (after/"动作实跑对照.json").write_text(json.dumps(data, ensure_ascii=False, indent=2),encoding="utf8")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("before",type=Path)
    parser.add_argument("after",type=Path)
    args = parser.parse_args()
    compare(args.before,args.after)
