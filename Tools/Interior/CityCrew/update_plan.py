"""把早餐亭两条动画引用换成网格内的动作摘要，禁止改变机位、角色挂点和场景采样。"""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha1(path.read_bytes()).hexdigest()


def check_plan(root, write=False):
    city = Path(root) / "Content/Voyage/Interior/SuspendedCity"
    scene = city / "Plan/Scene.json"
    content = scene.read_bytes()
    plan = json.loads(content)
    people = {a["id"]: a for a in plan["actors"] if a["group"] == "Actor"}
    assert len(plan["actors"]) == 55 and set(people) == {"Clerk", "Guest"}
    base = "/Game/Voyage/Interior/SuspendedCity/"
    assert plan["version"] == (1 if write else 2)
    if write:
        content = content.replace(b'"version":1', b'"version":2', 1)
        plan["version"] = 2
    assets = []
    for name, actor in people.items():
        sha = digest(city / f"People/AS_{name}.uasset")
        mesh = base + f"Crew/SK_{name}.SK_{name}"
        assert actor["skin"] == base + "Materials/M_CT_People.M_CT_People"
        for prefix in ("Rig_", "SK_"):
            assets.append(city / f"Crew/{prefix}{name}.uasset")
        if write:
            clip = base + f"People/AS_{name}.AS_{name}"
            old = base + f"People/SK_{name}.SK_{name}"
            assert actor.pop("clip") == clip and actor["mesh"] == old
            content = content.replace(old.encode(), mesh.encode(), 1)
            content = content.replace(f'"clip":"{clip}"'.encode(), f'"motion":"{sha}"'.encode(), 1)
            actor.update(mesh=mesh, motion=sha)
        assert actor["mesh"] == mesh and actor["motion"] == sha and "clip" not in actor
    assert plan == json.loads(content) and b"/People/" not in content
    assert set(assets) == set((city / "Crew").glob("*.uasset"))
    total = sum(a.stat().st_size for a in assets)
    assert 0 < total <= 10 * 1024 ** 2, f"双人资产尺寸超限 {total}"
    if write:
        scene.write_bytes(content)
    return {"双人含骨架字节": total, "场景摘要": hashlib.sha256(content).hexdigest(),
            "动画源": {n: a["motion"] for n, a in people.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    print(json.dumps(check_plan(args.root, args.write), ensure_ascii=False, indent=2))
