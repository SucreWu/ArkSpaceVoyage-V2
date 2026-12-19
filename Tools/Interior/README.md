# 层界母舰内景

## 进舰与换乘

打开「世代舰漫游」，在母港点「进舰」直接抵达 D07 悬海城广场。左侧个人舱的相框保留切换照片功能。手机可在母港右上角的「设置」里选择 100%、110%、120%、130% 或 140% 的按钮大小，默认 120%。上下左右各保留独立的安全边距。调整后的大小随设备保存，重开游戏仍然生效。

点右上角「舱室导航」可直达机甲实验室、医疗室、健身房、作战指挥室、D08 值班室与生态室、悬海观测室。广场出发时会记录位置与视角，回程用「返回悬海城」。再次登舰仍在广场。桌面按 M 打开或关闭导航，在支路按 M 回城。导航开启时，按安卓返回键可关闭面板。

在机甲实验室点「检视机甲」，等托台滑出后左右拖动，或点左下四个预设角度。点「放大细节」后上下拖动可从面甲看到足部。按「退出检视」使设备归位。观测室可看列车穿过三面窗前的轨道，切换昼夜后返回城市仍保留相同的时段。

按步行路线时，从刚进舰时的朝向出发，认门牌和光带。

| 目的地 | 走法 | 回程 |
| --- | --- | --- |
| D08 独立生态室 | 右侧近处的绿色「D08 生态室」门，走入梯口并面向里面，点「前往生态区」。穿过战术值班室，点「开启隔离门」后直走 | 沿琥珀色光带回到值班室的客梯，点「返回悬海城」 |
| 机甲实验室 | 从树庭后方的蓝色「LAB 机甲实验室」门进入梯厢，面向里面点「前往机甲实验室」 | 退出检视后转身面向来时的门，点「穿门回城」 |
| 悬海城个人舱 | 沿广场往前走，在左侧早餐亭旁找金色「D07 个人舱」自动门。上前等门打开后走进房间 | 从同一扇门回广场 |
| 高台观景层 | 广场左侧近处的观景梯，点「升至高台」 | 到原梯点「下至街面」 |

从实体客梯去 D08 或机甲实验室，回来时站在原客梯口并面向广场，直接前进就能出来。侧看或背向梯厢时乘梯按钮隐藏，转回内侧才会重新出现。隔离门门槛有人时保持开启。电脑上用 B 进出舰、WASD 步行、拖动转向、E 操作设备。点「返回舱外」核对母港机位。

在太阳系或深空巡航途中进舰，离舰时会保留暂停的舰位，点「续飞」继续原航线。相框优先显示最近拍摄成功的照片。新增机位在星碑 JSON 中用 `photo_id`、`sequence`、`image` 关联截图，旧格式仍可读。缩略图异步等比适配 960 × 540，登舰期间保留最近五张的缓存，离舰释放。原始 PNG 不做裁剪。

## 工程资源

舰内采用运行时生成的独立场景组件。悬海城通过两处客梯分别连接 D08 和机甲实验室。最多保留两个舱段，即当前舱段和上次经过的相邻舱段。切换支路释放远端，离舰释放全部。源码在 `Source/ArkSpaceVoyage/Private` 下。舱段切换由 `ArkCameraPawnInterior.cpp` 管理，`ArkCityStage.cpp` 与 `ArkCityRoute.cpp` 负责广场、住宅和客梯，`ArkCabinAlbum.cpp` 管理相框，`ArkRoomSet.cpp` 和 `ArkRoomLayout.inl` 装配五个独立单间与 D08，`ArkAnnex.cpp` 提供 D08 行走边界，`ArkSuitStand.cpp` 负责扫描头避让、托台运动与检视相机。模型和材质制作、试生成与路线测试见 [小舱和 D08 说明](CabinRooms/README.md)。迁移工程时，连同 `Content/Voyage/Interior/CabinRooms` 和已有 `Hydroponics` 一起复制。

`M_Deck` 仅负责相框衬板和观景梯标尺，使用顶点色与亮度。舱室表面、动力甲涂层及观测室背景各自使用对应的共用材质。`M_CabinPhoto` 继续承载相片和门牌图集。

工程的 `Content` 由资源包单独管理。已有 `Content/Voyage/Interior` 时可直接使用。若需重建，先补齐基础游戏资源并编译编辑器模块。以下命令从工程根目录执行，`UE_ROOT` 指向包含 Engine 目录的 UE 5.8 安装目录。生成脚本会重写 M_Deck 和 M_CabinPhoto，手工调整过材质时先备份。

```powershell
$root = (Get-Location).Path.Replace('\', '/')
$editor = "$env:UE_ROOT/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
$project = "$root/ArkSpaceVoyage.uproject"
& $editor $project -run=pythonscript "-script=$root/Tools/Interior/build_interior.py" -EnablePlugins=PythonScriptPlugin -NullRHI -unattended -nop4 -NoSound -NoSplash -NoLiveCoding -NoAssetRegistryCache
```

在 `Content/Voyage/Interior/Postcards` 中放入三张横向 PNG 航行截图。样段按下表使用 `Saved/LayerClearPort/PreviewFix` 的截图。没有原始截图时也可以使用游戏内重新拍摄的照片。

| 打包文件 | 样段来源 |
| --- | --- |
| Card0.png | 03_土星环前00000.png |
| Card1.png | 01_母港默认00000.png |
| Card2.png | 02_母港舰尾近景00000.png |

## 走查

在上述 PowerShell 会话中运行。每次使用新目录存放截图和结果，预览配置与玩家设置分开。首次编译着色器后需要查看截图，确认镜片和光帆有颜色。

```powershell
$work = "$root/Saved/Cabin"
$env:ARK_CABIN_OUT = "$work/Run-$(Get-Date -Format yyyyMMdd-HHmmss)"
New-Item -Path $env:ARK_CABIN_OUT -ItemType Directory -Force | Out-Null
$entry = "-ExecCmds=py import runpy; runpy.run_path('$root/Tools/Interior/verify_interior.py')"
& $editor $project /Game/Voyage/Maps/E04_Mooring -game -RenderOffScreen -ForceRes -ResX=1280 -ResY=720 -NoSound -NoSplash -unattended -NoLiveCoding -Seconds=200 -EnablePlugins=PythonScriptPlugin -featureleveles31 -UseFixedTimeStep -FPS=24 "-UserDir=$work/PreviewUser/" "-abslog=$env:ARK_CABIN_OUT/run.log" $entry
Get-Content "$env:ARK_CABIN_OUT/result.json" -Encoding UTF8
```

脚本在 Windows UE 移动预览中调用游戏的移动和交互接口。固定步长用于复现行走路线。安卓包可用 `Tools/M0/verify_android_package.py` 读回资源，触控和帧率需在设备上另测。

## 对照走查

每次运行前使用空的输出目录。按需要仅设置对应的环境变量为 `1`，下轮移除。长路线把命令中的 `-Seconds=200` 改成 `-Seconds=500`。

| 参数或环境变量 | 用途 |
| --- | --- |
| 默认 | 广场、个人舱、观景梯、机甲检视与返回舱外 |
| `-ArkRouteStats` | 开发版记录帧间隔、游戏线程、渲染线程、GPU 和常驻内存，GPU 没有硬件计时时报告留空 |
| `ARK_CABIN_EXTRA` | 追加巡行、生态支线、隔离门防夹、全屏与星图切换 |
| `ARK_CABIN_CRUISE` | 追加母港手动推进中登舰、S05、S10、G04、G05 巡航进出舰、舰位恢复、续飞及抵达，检查月球与土星同帧撤回观察机出航 |
| `ARK_CABIN_FILM` | 与扩展走查一起录制 24 帧步长连续画面，录制过程不参与性能比较 |
| `ARK_CABIN_STRESS` | 单独运行 20 次客梯往返、10 次托台中途归位和连续换图。frames.json 保存各阶段的实际回调间隔 |

照片验收使用 `verify_photos.py`，设置 `ARK_PHOTO_OUT` 为新的独立目录，将 `-UserDir` 设为其下的 `User/`。同一目录连续运行两个进程，第一轮生成失败现场及混合版本测试存档，第二轮核对恢复结果。禁止使用玩家目录。切站基准运行方法见 `Tools/M3/verify_star_switch.py` 文件头。路线和界面自动化测试分别为 `Ark.Interior.CityHome` 和 `Ark.Hud.SafeArea`。

从工程根目录用 PowerShell 7 走查，以下脚本均不连接设备。每次使用新的批次号。新舱结果在 `Saved/Hud/v019_Hud`，原客梯回归沿用 `Saved/Cabin/SuspendedCity/v016_CityHome/Tests` 的记录位置。

```powershell
$tag = Get-Date -Format yyyyMMdd_HHmmss
& ./Tools/Interior/CabinRooms/run_ue.ps1 -Tag "Rooms_$tag" -Script check_rooms.py
& ./Tools/Interior/Refit/regression.ps1 -Mode hud -Tag "Auto_$tag"
& ./Tools/Interior/Refit/preview.ps1 -Mode ports -Tag "Ports_$tag"
& ./Tools/Interior/Refit/preview.ps1 -Mode mixed -Fps 12 -Width 1600 -Tag "Mixed_$tag"
& ./Tools/Interior/Refit/preview.ps1 -Mode orbit -Tag "Orbit_$tag"
& ./Tools/Interior/Refit/regression.ps1 -Mode photos -Tag "Photos_$tag"
```

其中 `ports` 核对门牌、朝向、隔离门与两个梯厅的返回点。`mixed` 在去 D08 和机甲实验室 时各做一次换乘中途离舰，再连续完成七次往返，核对切换支路后的开门状态、扫描暂停状态、场景复用和远端释放。`orbit` 包含观景梯、个人舱选片与机甲检视。可额外设置上面的巡航或压力环境变量。

## 悬海城门牌

三处门楣和三块梯厢内牌共用一个网格节、同一份自发光材质实例和一张 1024 × 1024 不透明贴图。板材与门扇的碰撞分开，标牌本身没有碰撞。门楣位置按现有网格确定，住宅一块固定在早餐亭旁的雨棚前沿。代码位于 `ArkCityStage.cpp` 的 `AddDirections`。色彩及字体来源见 `CityHome/asset-manifest.json`。

仓库忽略 `Content` 和部分 `ArtSource`。迁移工作区时要带上 `Content/Voyage/Interior/SuspendedCity/Signs/T_CityWayfinding.uasset`。已有资产无须重复导入。首次补齐时在工程根目录执行以下命令。排版脚本需要 Pillow，导入器会更新同名图集，手工修改过时先备份，使用上面的引擎路径。

```powershell
python -B -X utf8 ./Tools/Interior/CityHome/city_labels.py
& $editor $project -run=pythonscript "-script=$root/Tools/Interior/CityHome/import_labels.py" -EnablePlugins=PythonScriptPlugin -NullRHI -unattended -nop4 -NoSound -NoSplash -NoLiveCoding
```

## 安卓原包与入口核验

当前 Android 包名为 `com.arkspacevoyage.v2`，版本名为 `1.0.20`。从母港及支持进舰的巡航调用同一个入口。`Config/DefaultDeviceProfiles.ini` 只针对模拟器实测的 Adreno 640、固定驱动字符串、硬件占位值且 Vulkan 可用的组合选择 Vulkan 设备配置，保留其他设备的通用匹配、原生分辨率和 4 倍抗锯齿。普通图标启动不带渲染后端和选城参数。

首次打包请按照[主工程打包步骤](../../README.md#android-打包)准备 SDK 和同版 UE 资源。工程包包含 `SuspendedCity/Crew`、编辑器动作源 `People` 和运行用的 `Plan/Scene.json`。在工程根目录执行 `python -B -X utf8 Tools/Interior/CityCrew/update_plan.py .` 可只读核对早餐亭角色与动作来源。[动作和客梯复核说明](CityCrew/README.md)列出了检查方法。

下面是制作端的跨版本比对流程，需要已有的 1.0.19 构建记录、舱室装配原件和自备开发环境。编译编辑器模块后，分别设置 `ROOM_JOBS`（构建根目录）、`ROOM_PREVIOUS`（含上一版构建记录的目录）、`ROOM_ANDROID`（含 aapt 和 apksigner 的 build-tools 目录）、`ROOM_ART`（含装配清单的原件目录）、`ANDROID_PLAYER`（含 SDK 和 NDK 的目录）、`JAVA_HOME`（JDK 21）和 `UE_SDKS_ROOT`。这些命令不连接设备。

```powershell
$tag = "Rooms_$(Get-Date -Format yyyyMMdd_HHmmss)"
& ./Tools/Interior/Refit/build_android.ps1 -Work $env:ROOM_JOBS -Tag $tag -Engine $env:UE_ROOT `
    -Player $env:ANDROID_PLAYER -Java $env:JAVA_HOME -HostSDK $env:UE_SDKS_ROOT
python -B -X utf8 ./Tools/Interior/CabinRooms/verify_ship.py "$env:ROOM_JOBS\$tag" $env:ROOM_PREVIOUS
```

## 安卓安装与采样

先对设备的游戏档案做逐文件备份与校验。保留存档升级时直接打开 APK 选择更新，或使用 `adb -s 设备序列号 install -r ArkSpaceVoyage-arm64.apk`。先核对包名、签名和版本。若安装失败，保留旧包和设备数据，先查失败原因。**避免运行 UE 自动生成的 Install_ArkSpaceVoyage-arm64.bat**，该脚本会先卸载旧包并清理游戏目录。干净安装用未装过该游戏的独立测试设备。首次进入游戏后核对星碑机位、相框选图、取证进度和图鉴，再重新启动核对一次。

以下是专用测试设备的开发采样步骤，普通入口验收需通过原图标正常启动。对已安装的开发包使用 `measure_route.py --serial 设备序列号 --backend Vulkan --seconds 1200`。此操作会重新启动游戏，先完成当前拍摄。OpenGL ES 3.2 使用 `--backend OpenGL`。固定分辨率和画质，前 15 分钟热机，随后按相同路线手动走查。分别保留两个后端的原始日志、启动记录与报告。断开设备后可用 `measure_route.py --log 原始日志路径` 复算。移动预览中的固定模拟步长、编辑器占用和桌面 GPU 数据不能直接用于安卓帧预算判定。
