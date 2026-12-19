"""连续两次启动母港验证快门、存档和相框。两次共用 ARK_PHOTO_OUT 下的独立用户目录。"""
import builtins
import json
import os
import sys
import struct
import time
import traceback
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent / "CityHome"))
from city_steps import approach_home, walk_to


OUT = Path(os.environ["ARK_PHOTO_OUT"]).resolve()
SAVED = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())).resolve()
ALBUM = SAVED / "StarStele/Archive.json"
IMAGES = SAVED / "Screenshots"
FIRST = OUT / "first.json"
RESTART = FIRST.exists()
RESULT = {"checks": []}
world = pc = pawn = None


def ready(name):
    global world, pc, pawn
    world = ue.find_object(None, f"/Game/Voyage/Maps/{name}.{name}")
    if world:
        pc = ue.GameplayStatics.get_player_controller(world, 0)
        pawn = ue.GameplayStatics.get_player_pawn(world, 0)
        return pc and pawn
    return False


def wait_for(test, label, duration=45):
    end = time.monotonic() + duration
    while not test():
        if time.monotonic() >= end:
            raise RuntimeError(label)
        yield


def check(title, passed):
    if not passed:
        raise AssertionError(title)
    RESULT["checks"].append(title)
    ue.log("照片验收通过 " + title)


def album():
    return json.loads(ALBUM.read_text(encoding="utf-8-sig"))


def selected():
    for settings in (SAVED / "Config").glob("*/GameUserSettings.ini"):
        for line in settings.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("DisplayPhoto="):
                return line.partition("=")[2].strip('"')
    return None


def capture(previous_count):
    pawn.capture_shutter_photo()
    yield from wait_for(lambda: ALBUM.exists() and len(album()["photos"]) == previous_count + 1,
                        "快门没有新增星碑记录", 10)
    photo = album()["photos"][0]
    image = IMAGES / photo["image"]
    if not image.is_file() or image.stat().st_size < 1000:
        raise RuntimeError(f"快门缺图 {image}")
    with image.open("rb") as stream:
        header = stream.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError(f"快门文件不是完整 PNG {image}")
    RESULT["source_size"] = struct.unpack(">II", header[16:24])


def frame_textures():
    # 从三张相框实际绑定的动态材质读取尺寸，排除默认白图和前一次操作的残留。
    textures = {}
    for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor):
        for mesh in actor.get_components_by_class(ue.ProceduralMeshComponent):
            # 城内三个显示面与衬板共用一个组件，逐个材料槽核对。
            for slot in range(mesh.get_num_materials()):
                mat = mesh.get_material(slot)
                if not isinstance(mat, ue.MaterialInstanceDynamic):
                    continue
                texture = mat.get_texture_parameter_value("Image")
                if not isinstance(texture, ue.Texture2D):
                    continue
                x = getattr(texture, "blueprint_get_size_x", None) or texture.get_size_x
                y = getattr(texture, "blueprint_get_size_y", None) or texture.get_size_y
                if (x(), y()) == (960, 540):
                    textures[texture.get_path_name()] = (x(), y())
    return textures


def frame_shot(label):
    rotation = pawn.get_actor_rotation()
    pawn.add_orbit_or_look_input(-90 - rotation.yaw, -rotation.pitch)
    until = time.monotonic() + 1
    yield from wait_for(lambda: time.monotonic() >= until, "等待相框提交超时")
    try:
        yield from wait_for(lambda: len(frame_textures()) == 3, "三张相框没有完成异步缩图", 12)
        RESULT["frames"] = frame_textures()
        check("三个相框分别绑定 960×540 缩图", len(RESULT["frames"]) == 3)
    except (AttributeError, TypeError) as exc:
        RESULT.setdefault("skipped", []).append(f"当前引擎未导出相框纹理查询接口，需实拍核对。{exc}")
    path = OUT / f"{label}.png"
    ue.SystemLibrary.execute_console_command(world, f'Shot filename="{path.as_posix()}"', pc)
    yield from wait_for(lambda: any(OUT.glob(label + "*.png")), "缺少相框实拍")


def first_run():
    if ALBUM.exists() or ALBUM.with_suffix(".json.bak").exists() or (IMAGES.exists() and any(IMAGES.iterdir())):
        raise RuntimeError("首次走查需使用全新 -UserDir")
    bodies = list(ue.ArkGalacticBody)
    pc.warp_to_galactic_body(bodies[0])
    yield from wait_for(lambda: ready("Galactic_Cruise"), "未进入银河巡航")
    yield

    # 文件占用目录名，实际触发截图目录创建或写入失败，不依赖磁盘容量。
    if IMAGES.is_dir():
        IMAGES.rename(SAVED / "EmptyScreenshots")
    IMAGES.write_text("模拟截图目录不可用", encoding="utf-8")
    try:
        pawn.capture_shutter_photo()
        yield from wait_for(ALBUM.exists, "照片写入失败后未保存勘察进度")
        check("写图失败仍保存图鉴进度，星碑没有空照片",
              album()["galactic_visited"] == [0] and not album()["photos"])
    finally:
        IMAGES.rename(SAVED / "BlockedScreenshots.txt")

    pc.warp_to_galactic_body(bodies[1])
    yield
    pawn.capture_shutter_photo()
    pc.warp_to_galactic_body(bodies[2])
    yield
    check("快门同帧切站只记录原站进度，不把新画面配给旧机位",
          set(album()["galactic_visited"]) == {0, 1} and not album()["photos"])

    # 验收工具的 Shot 先占用截屏时，玩家快门必须拒绝且不能覆盖工具输出。
    ue.SystemLibrary.execute_console_command(world, f'Shot filename="{(OUT/"Preview.png").as_posix()}"', pc)
    pawn.capture_shutter_photo()
    yield from wait_for(lambda: any(OUT.glob("Preview*.png")), "预览截图被玩家快门覆盖")
    check("预览截图未混入星碑", not album()["photos"] and 2 not in album()["galactic_visited"])
    pawn.capture_shutter_photo()
    ue.SystemLibrary.execute_console_command(world, f'Shot filename="{(OUT/"Override.png").as_posix()}"', pc)
    yield from wait_for(lambda: any(OUT.glob("Override*.png")), "同帧预览截图没有完成")
    check("预览覆盖未完成的快门时只留取证进度", not album()["photos"] and 2 in album()["galactic_visited"])

    # UE 输入中断和安卓后台都调用 SuspendForInterruption。这里只测共享中断路径。
    before_interrupt = album()["last_sequence"]
    try:
        interrupt = ue.WidgetLibrary.set_input_mode_game_only
        interrupt(pc, True)
    except (AttributeError, TypeError) as exc:
        RESULT.setdefault("skipped", []).append(f"当前引擎未导出输入中断接口。{exc}")
    else:
        for _ in range(10):
            pawn.capture_shutter_photo()
            interrupt(pc, True)
            yield
        interrupted = album()
        check("连续十次输入中断后不产生错图和空记录",
              interrupted["last_sequence"] == before_interrupt + 10 and not interrupted["photos"]
              and not list(IMAGES.glob("*.png")))

    # 先预热一次 PNG 压缩，再在同一秒内连续按两次快门。
    yield from capture(0)
    for _ in range(3):
        pc.warp_to_galactic_body(bodies[0])
        yield
        yield from wait_for(lambda: time.time() % 1 < 0.25, "无法对齐秒钟")
        n = len(album()["photos"])
        yield from capture(n)
        pc.warp_to_galactic_body(bodies[1])
        yield
        yield from capture(n + 1)
        items = album()["photos"]
        if items[0]["time"] == items[1]["time"]:
            break
    check("同秒连拍有不同编号和连续序号",
          items[0]["time"] == items[1]["time"] and items[0]["photo_id"] != items[1]["photo_id"]
          and items[0]["sequence"] == items[1]["sequence"] + 1 and [r["body"] for r in items[:2]] == [1, 0])
    check("相框倒序与星碑机位逐张对应", sorted((p.name for p in IMAGES.glob("ArkPhoto_*.png")),
          reverse=True) == [r["image"] for r in items])

    # 使用目录占住临时存档名，检查旧档未被截断，也没有孤立的相框文件。
    pc.warp_to_galactic_body(bodies[2])
    yield
    stage = ALBUM.with_suffix(".json.tmp")
    stage.mkdir()
    before = ALBUM.read_bytes()
    try:
        pawn.capture_shutter_photo()
        for _ in range(5):
            yield
        check("存档失败保留旧档与相框", ALBUM.read_bytes() == before
              and len(list(IMAGES.glob("*.png"))) == len(items))
    finally:
        stage.rename(stage.with_name("BlockedArchive"))
    yield from capture(len(items))
    records = album()["photos"]
    check("写入恢复后快门可用且失败序号没有替换成功照片",
          records[0]["sequence"] == items[0]["sequence"] + 2 and records[1:] == items)
    pc.toggle_boarding()
    yield
    check("进舰先到悬海城", pawn.is_aboard() and "悬海城" in pawn.deck_name())
    yield from approach_home(pawn, lambda x, y: walk_to(pawn, x, y))
    check("走进广场个人舱查看相框", "个人舱" in pawn.deck_name())
    pawn.use_cabin()
    yield
    check("相框选择写入设置", selected() == records[1]["image"])
    yield from frame_shot("相框重启前")
    pc.toggle_boarding()

    # 在隔离目录模拟换名中断及混合版本存档。保留真实原件供复核，下一进程须恢复。
    fixture = album()
    old = fixture["photos"][-1]
    legacy = "ArkPhoto_20260101_012345_" + old.pop("photo_id") + ".png"
    old.pop("sequence")
    (IMAGES / old.pop("image")).rename(IMAGES / legacy)
    old["label"] = "旧版机位"
    latest = records[0]["image"]
    (IMAGES / latest).rename(IMAGES / ("Pending_" + latest))
    ALBUM.rename(OUT / "original.json")
    ALBUM.with_suffix(".json.bak").rename(OUT / "previous.json")
    ALBUM.with_suffix(".json.bak").write_text(json.dumps(fixture, ensure_ascii=False), encoding="utf-8")
    RESULT["fixture"] = fixture


def restart():
    prior = json.loads(FIRST.read_text(encoding="utf-8"))
    if not prior.get("passed") or ALBUM.exists():
        raise RuntimeError("重启试验需要首次走查成功后保留的隔离目录")
    fixture = prior["fixture"]
    items = fixture["photos"]
    check("星碑从备份恢复并补齐中断的相框图片", (IMAGES / items[0]["image"]).is_file())
    pc.toggle_boarding()
    yield
    check("重启后仍从悬海城进入", "悬海城" in pawn.deck_name())
    yield from approach_home(pawn, lambda x, y: walk_to(pawn, x, y))
    check("重启后保留相框选择", pawn.is_aboard() and selected() == items[1]["image"])
    yield from frame_shot("相框重启后")
    pawn.use_cabin()
    yield
    check("换图从上次选择继续", selected() == items[2]["image"])
    pc.toggle_boarding()
    yield from capture(len(items))
    saved = album()
    check("新拍照片延续序号，旧版机位与新版照片均可读",
          saved["photos"][0]["sequence"] == items[0]["sequence"] + 1 and saved["photos"][1:] == items)
    check("失败拍摄的取证进度也跨重启保留", set(saved["galactic_visited"]) == {0, 1, 2})


def run():
    yield from wait_for(lambda: ready("E04_Mooring"), "母港未加载")
    if SAVED != OUT / "User" / "Saved":
        raise RuntimeError("需指定 ARK_PHOTO_OUT 下的 User 子目录为独立 -UserDir")
    yield from (restart() if RESTART else first_run())


def tick(_):
    try:
        next(steps)
        return
    except StopIteration:
        RESULT["passed"] = True
    except Exception:
        RESULT["passed"] = False
        RESULT["error"] = traceback.format_exc()
        ue.log_error(RESULT["error"])
    target = OUT / "restart.json" if RESTART else FIRST
    target.write_text(json.dumps(RESULT, ensure_ascii=False, indent=2), encoding="utf-8")
    ue.unregister_slate_post_tick_callback(builtins.ark_photos_test)
    if world:
        ue.SystemLibrary.execute_console_command(world, "quit", pc)


steps = run()
builtins.ark_photos_test = ue.register_slate_post_tick_callback(tick)
