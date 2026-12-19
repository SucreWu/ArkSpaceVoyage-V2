# 悬海城单间与 D08

本目录随 ArkSpaceVoyage-V2 主工程使用。游戏中由母港进舱，点右上角「舱室导航」。桌面键盘可用 M 键。导航有六个目的地，D08 的值班室和生态室由隔离门连通。机甲、医疗、健身和指挥舱右下角可控制主设备，悬海观测室可切换广场昼夜。走到前方舱门，或在入口转身，可以穿门回城。右上角「返回悬海城」随时可用。「返回舱外」会直接退出舰内。

## 潮卫检视

从导航点「机甲实验室」，或在树庭后方走进蓝色 LAB 客梯。点「检视机甲」后扫描头先避让，托台伸出。左下角切四个角度，左右滑动控制转向。点「放大细节」后上下滑动能从头盔看到护足。退出检视时先对正再收回托台，返回原来站位并恢复扫描状态。检视中可以中途取消，离开房间后再进入时托台已归位。站在入口朝来时的门转身也可回城。

「潮卫」采用层叠肩甲、整块胸盾、百叶进气口、腰侧斜撑、分节护腰、背面双散热器和小腿活塞。鞋底到盔顶 209.3 厘米。机甲本体为 58,886 个三角形、一个材质槽，托台和扫描头独立运动。真实几何与检修屏正交投影共用同一组顶点。模型用于近距离观察，不包含穿戴或战斗动作。

## 资产

发布版完整工程自带 UE 运行资源。以下 Blender 路径和原件目录仅用于说明制作过程，源码仓库及发行附件均不包含 Blender 母版。只运行游戏或查看 UE 关卡时无需重建。

- 在 `ArtSource/Blender/Interior/v019_Tide/SuspendedRooms.blend` 切换场景。四间设备舱、悬海观测室和一条连续的 D08 空间分别有自己的入口相机，眼高 1.62 米。装配零件库中的物体默认隐藏。眼前的装配实例共用网格。
- 四间新舱宽 6.4 米、深 5.4 米，净高约 3.1 米。机甲本体从鞋底到盔顶约 2.09 米。扫描环、扫描拱、跑带和战术球是分开的可动部件。D08 是保留原路程的连通区域。
- `Mesh/` 的运行模型由 `装配.json` 列举。UE 引用 24 个 Static Mesh、6 个材质与 9 张贴图。公用壳体 SM_CR_Shell 和主材质 M_CR_Finish 只各保存一份。主体网格 UV0 用于图集，UV1 用于遮蔽和灯板可见度，UV2 用于指示灯与屏幕。请勿自动生成光照 UV 覆盖它们。
- `Coating/model.arm` 和 `PlanterPaint/model.arm` 为两份 ArmorPaint 源文件。前者使用全色格绘制副本，后者使用盆栽绘制副本。游戏读各自 export 目录的 Base、Normal、ORM。主图集 UE 上限 1024，盆栽上限 512。
- `Plant37/scene.blend` 是 Infinigen 的 plant_pot_small_rand，种子 37。盆栽在导出阶段从 28176 个三角形简化到 2196 个。D08 的叶菜继续引用原工程 Hydroponics 的 3 种生长期和每种 3 级细节，按架布置，共 180 株。两张值班台和六架水培也做成层级实例。
- `T_SuspendedSea.png` 和 `T_OrbitalDawn.png` 是内置图像生成工具制作的窗外远景，贴在弧形背景网格上。房间、机甲、门、值班台和器械均为实体网格。屏幕内容为图集，设备启停控制的是模型运动。未加入角色穿戴、诊疗或战斗系统。

## 舱内照明

1.0.19 保留窗外远景，去掉室内投射水纹以及依赖时间变化的地板亮纹。共用材质 M_CR_Finish 使用顶灯、接触阴影、金属反射和设备自发光。M_CR_Sea 显示舷窗与天窗背景。M_CR_Armor 利用共用的底色、法线、ORM 和局部遮蔽模拟烤漆与拉丝金属的灯板反射。M_CR_Bay 复用海面和星空两张图，列车独立移动。昼夜标量 Cycle 从广场继承，清晨为 1，星夜为 0，途中进舱会继续过渡。指挥室的 Night 标记控制推演照明，轨道行星保持原景。门灯、屏幕和水培工作灯可以独立辨识。

## 复查现有成果

在主工程根目录打开 PowerShell 7。根据安装位置设置 UE_ROOT。每个 Tag 使用新的英文数字名称，旧记录会保留。

```powershell
$env:UE_ROOT = 'D:\Epic Games\UE_5.8'
$kit = '.\Tools\Interior\CabinRooms'
& "$kit\source.ps1" -Mode Verify
& "$kit\run_ue.ps1" -Tag LocalProof01 -Script proof.py
& "$kit\run_ue.ps1" -Tag LocalTrip01 -Script check_rooms.py
```

`proof.py` 使用仅编辑器启用的独立测试相机检查 27 个机位。`check_rooms.py` 由原游戏母港进舱，只通过公开的行走、转向和交互接口实测。默认 16∶9。设环境变量 ROOM_VERIFY 为 wide 并传入 -Width 1600 -Height 720 可复查宽屏，设为 stress 可检查换乘中途离舰、快速折返和个人舱回程。设为 stand 可检查四个角度、伸缩与中途取消。设为 cycle 可检查昼夜、返回方向提示、个人舱四壁以及设备暂停时的定机位画面。工作目录为 `Saved/Hud/v019_Hud/<Tag>`，完成后检查「完成.json」中的「通过」和逐项记录。

## 手机按钮大小与安全区

母港「设置」有 100%、110%、120%、130%、140% 五档。默认 120%，保存在本机游戏设置的 [ArkVoyage.HUD] ButtonPercent。左右至少各留短边的 7.5%，上下至少各留 4.5%。当运行时安全区更大时，在安全线内再留短边的 1.2%。点击热区随色块变化。极窄窗口按可用宽高限制基础比例，五档仍能区分。

以下测试在带 -ArkHudTest 参数的编辑器游戏进程中读取 Slate 绘制后的控件范围并调用真实按钮，只操作测试目录。后一轮用前一轮的设置验证重新启动。

```powershell
& "$kit\run_ue.ps1" -Tag Phone01 -Script check_hud.py -Width 2608 -Height 1200
& "$kit\run_ue.ps1" -Tag Resume01 -Script check_hud.py -Width 2608 -Height 1200 -ResumeHud Phone01
```

## 从造型代码重建

造型在 `cabin.py`、`mecha.py`、`tide.py`、`vista.py`、`clinic.py`、`fitness.py`、`command.py`、`annex.py`，单位米。先在独立目录试生成，源工程中已有的手工修改会保留。试生成使用已经导出的贴图和原有水培源文件。Blender 版本为 4.5.16。

```powershell
& "$kit\source.ps1" -Mode Generate -Destination 'D:\UE5-Projects\RoomReview01'
```

比对新输出后，按需将 Mesh、SuspendedRooms.blend、检修甲结构.json、检修台投影.json、T_RoomSignals.png、装配.json 和 ArkRoomLayout.inl 应用到工作副本。装配表在 `Source/ArkSpaceVoyage/Private`。修改装配后重新编译编辑器模块，再导入和复查。下面的导入会更新本工程 `Content/Voyage/Interior/CabinRooms` 的资源。

```powershell
& "$kit\run_ue.ps1" -Tag LocalImport01 -Script import_rooms.py -Import
```

`rig_check.py` 先用原始几何检查连接关系、扫描间隙和转台运动，再由 `finish.py` 更新屏幕。仅修改设备模型时沿用现有材质即可。若新增运动部件，同步调整 `layout.py` 的运动件集合、`ArkRoomSet.cpp` 的控制逻辑和阻挡范围。

## 重出人形机甲四视图

在项目根目录运行以下命令。脚本从当前 Blender 源文件读取 `SM_CR_Rig`，正交渲染四个实例，以厘米标出高度。使用新的输出子目录保留之前的照片。

```powershell
$env:ROOM_ART = "$PWD\ArtSource\Blender\Interior\v019_Tide"
$env:ROOM_SAVE = "$PWD\Saved\Hud\v019_Hud"
$env:ROOM_SHEET = 'MechaReview01'
New-Item -ItemType Directory -Force -Path $env:ROOM_SAVE | Out-Null
& 'D:\Blender\blender.exe' -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$kit\mecha_sheet.py"
```

在同一环境执行 `armor_detail.py` 可重出装甲近景。执行 `cutaway.py` 可看四个单间与 D08 的正交剖视图。脚本在 Blender 内存中使用舱壳、架顶副本，原模型保持完整。输出子目录由 ROOM_CUT 指定。

```powershell
$env:ROOM_CUT = 'CutReview01'
& 'D:\Blender\blender.exe' -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$kit\cutaway.py"
```

## 独立检修转台

下列命令从同一份装配文件中取出 `SM_CR_Rig` 与 `SM_CR_Turntable`，生成附带灯光、底座和内嵌贴图的单场景 Blender 文件。场景中按空格可看 8 秒转台。时间轴第 1、37、85、133、181 帧依次对应斜前、侧面、背面、另一侧和正面。底座与摄影棚只用于展示。检查脚本重开两个文件，比对主装甲和托台的网格、面索引、UV 和材质，并在 192 帧上检查相机取景。

```powershell
$env:ROOM_STUDIO = '1'
$env:ROOM_SHEET = 'StudioReview01'
$env:ROOM_SHEET_WIDTH = '960'
$env:ROOM_SHEET_SAMPLES = '16'
& 'D:\Blender\blender.exe' -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$kit\armor_detail.py"
$env:ROOM_STUDIO_FILE = "$env:ROOM_SAVE\$env:ROOM_SHEET\潮卫-检修转台.blend"
$env:ROOM_SPIN = 'SpinReview01'
& 'D:\Blender\blender.exe' -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$kit\verify_studio.py"
Remove-Item Env:ROOM_STUDIO
```

需要渲染整圈时，在执行 `verify_studio.py` 前设置 `ROOM_MOVIE=1`，以每秒 24 帧导出 PNG 序列。更换 ROOM_SPIN 可保留已有结果。

## 安卓

沿用原应用 com.arkspacevoyage.v2。先完成编辑器编译，按[主工程说明](../../../README.md#android-打包)做完整 ARM64 ASTC 构建。版本名 1.0.20，开发包。安装前备份原存档、核对签名并正常退出游戏。保留原安装和游戏数据。

`verify_ship.py` 从 APK 内取出容器核查原生程序、资源依赖和签名。参数为当前和上一版包含「构建.json」的构建目录。环境变量 UE_ROOT、JAVA_HOME、ROOM_ANDROID、ROOM_ART 分别指向引擎、JDK、含 aapt.exe 的 Android build-tools 和本版美术原件目录。复核脚本不操作设备。
