"""在原游戏上读取 Slate 最终绘制区域，依次点击真实的设置按钮，再从保存的档位重启。"""
import json
import os
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, os.environ["ROOM_KIT"])
import check_rooms as game


width = int(os.environ["HUD_WIDTH"])
height = int(os.environ["HUD_HEIGHT"])
resume = os.getenv("HUD_RESUME") == "1"
file = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())) / "ArkHudProbe.json"
game.result.update({"模式": "重启" if resume else "界面", "尺寸": [width, height], "快照": {}})


def survey(tap=""):
    game.cmd("ark.HudProbe " + tap)
    data = json.loads(file.read_text(encoding="utf-8-sig"))
    if tap and not data["已命中"]:
        raise RuntimeError("未命中控件 " + tap + "  " + str([row["文字"] for row in data["控件"]]))
    return data["控件"]


def tap(label):
    survey(label)
    yield from game.rest(.29)


def safe(row):
    x, y = row["左"], row["顶"]
    dx, dy = height * .075 - 1.5, height * .045 - 1.5
    return x >= dx and y >= dy and x + row["宽"] <= width - dx and y + row["高"] <= height - dy


def snapshot(tag):
    yield from game.shot(tag)
    rows = survey()
    game.result["快照"][tag] = rows
    game.save()
    return rows


def control(rows, label):
    return next(r for r in rows if r["按钮"] and r["文字"] == label)


def validate(rows, label):
    buttons = [r for r in rows if r["按钮"]]
    issues = [r["文字"] for r in buttons if not safe(r)]
    for i, a in enumerate(buttons):
        for b in buttons[i + 1:]:
            x, y = max(a["左"], b["左"]), max(a["顶"], b["顶"])
            dx = min(a["左"] + a["宽"], b["左"] + b["宽"]) - x
            dy = min(a["顶"] + a["高"], b["顶"] + b["高"]) - y
            if min(dx, dy) > 1.5:
                issues.append(a["文字"] + "叠在" + b["文字"])
    game.check(label + "点击区在安全线内且无重叠 " + str(issues), bool(buttons) and not issues)


def run():
    yield from game.wait(game.ready, "游戏加载")
    yield from game.rest(1.)
    rows = yield from snapshot("Port")
    validate(rows, "母港")
    origin = control(rows, "★ 星图")
    base = control(rows, "母港")["宽"]
    yield from tap("设置")
    start = yield from snapshot("Settings")
    percent = 140 if resume else 120
    game.check("重启保留大档" if resume else "新设备默认档", any(f"当前 {percent}%" in r["文字"] for r in start))
    if resume:
        return
    last = 0
    for p in (100, 110, 120, 130, 140):
        yield from tap(str(p) + "%")
        rows = yield from snapshot("Size" + str(p))
        game.check(f"设置当前值 {p}%", any(f"当前 {p}%" in r["文字"] for r in rows))
        for option in (100, 110, 120, 130, 140):
            game.check(f"{p}% 下 {option}% 可操作", safe(control(rows, str(option) + "%")))
        star = control(rows, "★ 星图")
        game.check(f"{p}% 换档保留留白", max(abs(star[k] - origin[k]) for k in ("左", "顶")) < 1.5)
        # 星号与中文提示可能改变排字宽度。用固定宽的母港按钮核查缩放数值，独立核查星图热区逐档加大。
        factor = control(rows, "母港")["宽"] / base
        game.check(f"{p}% 点击区域同步变化", star["宽"] > last and abs(factor - p / 120.) < .003)
        validate(rows, f"{p}% 设置")
        last = star["宽"]
    yield from tap("设置")
    rows = yield from snapshot("Big")
    validate(rows, "最大档母港")
    yield from tap("★ 星图")
    yield from snapshot("Map")
    yield from tap("★ 星图")
    yield from tap("进舰")
    yield from game.wait(lambda: game.pawn.is_aboard(), "悬海城")
    yield from game.rest(.6)
    rows = yield from snapshot("City")
    validate(rows, "悬海城")
    yield from tap("舱室导航")
    rows = yield from snapshot("Guide")
    for name in ("值班室与生态室", "机甲实验室", "医疗室", "健身房", "作战指挥室", "悬海观测室", "关闭"):
        game.check("导航按钮可达 " + name, safe(control(rows, name)))
    yield from tap("机甲实验室")
    yield from game.wait(lambda: "机甲实验室" in game.pawn.deck_name(), "机甲实验室")
    yield from game.rest(.8)
    yield from tap("检视机甲")
    yield from game.rest(2.2)
    rows = yield from snapshot("Suit")
    validate(rows, "检视")
    yield from tap("放大细节")
    yield from tap("背面")
    yield from game.rest(1.8)
    rows = yield from snapshot("Coolers")
    validate(rows, "放大")
    yield from tap("退出检视")
    yield from game.rest(2.4)
    yield from tap("返回舱外")
    yield from game.rest(.6)
    game.check("离舰返回母港", not game.pawn.is_aboard())


game.start(run())
