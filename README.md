# 世代舰漫游 · ArkSpaceVoyage V2

**驾驶月舰，探索 36 个天文观测站。** 沿 12 条深空航线飞过土星环、猎户座大星云和遥远的河外星系。随时停船拍照，回到舰内的悬海城，把旅途中的照片挂进自己的房间。

**[下载 Android 1.0.20 · 795.58 MiB](https://github.com/SucreWu/ArkSpaceVoyage-V2/releases/download/v1.0.20/ArkSpaceVoyage-1.0.20-Android-arm64.apk)**　·　**[下载 UE 5.8 完整工程](https://github.com/SucreWu/ArkSpaceVoyage-V2/releases/download/v1.0.20/ArkSpaceVoyage-1.0.20-UE5.8.zip)**　·　[版本说明](https://github.com/SucreWu/ArkSpaceVoyage-V2/releases/tag/v1.0.20)　·　[SHA-256 校验值](https://github.com/SucreWu/ArkSpaceVoyage-V2/releases/download/v1.0.20/SHA256SUMS.txt)

[登舰路线](#走进悬海城)　·　[安装与操作](#开始漫游)　·　[36 站观测手册](#36-站观测手册)　·　[编译源码](#编译源码)

![月舰驶向仙女座星系的旋臂，明亮的星系核在右前方](docs/screenshots/andromeda.webp)

*仙女座星系 M31 · 穿越旋臂*

## 走进悬海城

在母港点 **进舰**，落脚点就是 D07 悬海城广场。向左走到早餐亭，旁边的金色自动门通往个人舱。点相框旁的「更换照片」，就能把刚拍的星空留在舱里。

| 悬海城广场 · 从树庭走向客梯 | 机甲实验室 · 检视人形重甲「潮卫」 |
| :---: | :---: |
| ![悬海城广场的树庭和上方的海面，右上角有舱室导航按钮](docs/screenshots/suspended-city.webp) | ![检修托台伸出后从斜前方观察潮卫的叠层肩甲和机械关节](docs/screenshots/tide-armor.webp) |
| **D08 生态室 · 穿过两排水培架** | **悬海观测室 · 切换星夜** |
| ![水培架尽头的舷窗外是蓝色行星](docs/screenshots/ecology.webp) | ![悬海观测室的三面窗外亮起城市灯火](docs/screenshots/observatory.webp) |

从右上角的 **舱室导航** 选择目的地。点「返回悬海城」回到出发位置，点「返回舱外」继续飞行。

- **机甲实验室**　点「检视机甲」让托台滑出。左右拖动转向，或切换左下角的四个视角。点「放大细节」后上下拖动，能从面甲看到护足。「潮卫」目前供近距离检视，暂不支持穿戴和战斗。
- **值班室与生态室**　选择 D08，在值班室靠近隔离门，点「开启隔离门」。沿水培架走到舷窗，再循琥珀色光带回到客梯。
- **悬海观测室**　从窗前看列车驶过，切换昼夜后回广场，城市会保留你刚选的时段。
- **医疗室、健身房和作战指挥室**　进入房间后用右下角按钮操作扫描拱、跑带或战术球。

以上四张图取自 1.0.20 的 UE 5.8 移动预览。详见[舰内步行路线与操作](Tools/Interior/README.md)。

## 带着问题去飞

核心玩法只有几步。选一站，飞近，观察，拍照。试着在全景里找到猎户座大星云最亮的区域，再飞向梯形四星，看看星光如何照亮周围的气体。换到涡状星系，从主星系的旋臂一路追到伴星系。拍完以后，打开下方对应的 NASA 观测图，比较照片里的结构和游戏中的视角。

| 土星 · 掠过环面 | 涡状星系 · 飞向伴星系 |
| :---: | :---: |
| ![月舰沿土星环飞行](docs/screenshots/saturn.webp) | ![涡状星系主盘与左上方的伴星系](docs/screenshots/whirlpool.webp) |
| **猎户座大星云 · 飞向梯形四星** | **蟹状星云 · 穿行星云丝束** |
| ![月舰飞向猎户座大星云中心的年轻恒星](docs/screenshots/orion.webp) | ![蟹状星云内部的蓝色气体与丝状结构](docs/screenshots/crab.webp) |
| **鹰状星云 · 创生之柱** | **人马座 A* · 黑洞与吸积流** |
| ![从创生之柱旁飞过](docs/screenshots/pillars.webp) | ![游戏对银河系中心黑洞与发光物质的模拟](docs/screenshots/black-hole.webp) |

以上均为 PC 上 UE 5.8 运行游戏时的实拍，隐藏了操作界面。[天文影像与数据署名](CREDITS.md)

## 开始漫游

**手机安装**　只需下载 APK，全部游戏数据已内置。1.0.20 是 ARM64、ASTC 的 Android 开发包，使用测试签名。更新前请备份存档，直接打开 APK 选择更新。如果系统提示签名冲突，请保留原安装和数据。

**适配圆角屏**　在母港右上角的「设置」中调节按钮大小。可选 100%、110%、120%、130%、140%，默认 120%。按钮会避开屏幕四角，设置在本机保存。

**第一次穿越**　进入河外星系，选中仙女座并关闭面板，点「穿越旋臂」。推动摇杆可接管驾驶，松手悬停，点「续飞」回到航线。不同天体的按钮名称随路线变化。拍照后可从相册回到当时的位置。

**打开完整工程**　把 UE 工程包解压到空目录，进入 `ArkSpaceVoyage.uproject` 所在目录，[编译编辑器模块](#编译源码)后打开工程。包内含同版源码和 1,794 个资源文件，包括 10 张地图、15 份星表、舰内场景布局和三张初始明信片。运行已有场景无需安装 Blender。

**只有源码时**　GitHub 的 Code → Download ZIP、自动生成的 Source code 和 `git clone` 均不含 `Content/Voyage`。在新克隆的工程里运行下方下载脚本即可补齐。已有完整工程包时，也可以执行 `./Tools/GetGameContent.ps1 -Archive ../ArkSpaceVoyage-1.0.20-UE5.8.zip` 离线提取。脚本先核对 SHA-256，遇到已有资源目录时会停止，保护本地修改。

## 36 站观测手册

每站都附有一条 NASA 观测或研究链接。先看模型，再对照原图，试着找出同一个环缝、尘带或恒星团。下表按游戏中的三个航区排列，可展开查阅。

**如何理解写实**　模型以观测影像、地形测绘和星表为依据。望远镜记录的波段有些超出了人眼所见，图像制作时会[把这些信号映射成可见颜色](https://science.nasa.gov/mission/webb/science-overview/science-explainers/how-are-webbs-full-color-images-made/)。游戏还为平面影像补出了纵深，并调整了距离、时间和舰体比例，便于飞行观察。黑洞附近的光流等效果含艺术推演。这里适合认识天体结构，不能用来测量真实距离、速度或推断肉眼所见的颜色。

链接供观测对照。实际制作所用的 NASA、ESA、ESO、ALMA 等机构及研究者的资料、加工方式和许可见[完整署名](CREDITS.md)。

<details>
<summary><strong>太阳系 · 16 站</strong></summary>

| 观测站 | NASA 观测参考 | 看图时试一试 |
| --- | --- | --- |
| S01 太阳 | [太阳动力学天文台 AIA](https://svs.gsfc.nasa.gov/5286) | 在画面右下方找耀斑，哪里最先变亮？ |
| S02 水星 | [信使号增强色影像](https://science.nasa.gov/photojournal/colors-of-the-innermost-planet-view-1/) | 顺着浅色射纹往回找，能定位撞击坑吗？ |
| S03 金星 | [水手 10 号云层影像](https://science.nasa.gov/photojournal/venus-from-mariner-10/) | 对比两幅图，哪些云带在增强对比度后才显眼？ |
| S04 地球 | [Terra 卫星 MODIS](https://science.nasa.gov/earth/earth-observatory/the-blue-marble-true-color-global-imagery-at-1km-resolution/) | 对照有云和无云的地球，找出红海的轮廓。 |
| S05 月球 | [月球勘测轨道器广角相机](https://science.nasa.gov/photojournal/nearside-spectacular/) | 暗色月海和明亮高地，哪里能数出更多撞击坑？ |
| S06 火星 | [海盗号轨道器全球拼图](https://science.nasa.gov/photojournal/global-color-views-of-mars/) | 从北极冰盖向赤道看，寻找横贯地表的水手峡谷。 |
| S07 木星 | [哈勃望远镜 2019 年影像](https://science.nasa.gov/asset/hubble/jupiter-2019/) | 沿着大红斑两侧的云带，看它们如何弯曲。 |
| S08 木卫一 | [伽利略号 SSI 真彩色影像](https://science.nasa.gov/resource/global-image-of-io-true-color/) | 找一处深色火山口，看看周围的颜色如何变化。 |
| S09 木卫二 | [伽利略号冰面拼图](https://science.nasa.gov/image-detail/pia19048-europa-stunning-surface/) | 沿一条暗色裂带追踪，数数它与几条裂带相交。 |
| S10 土星 | [卡西尼号自然色全景](https://science.nasa.gov/photojournal/the-greatest-saturn-portrait-yet/) | 找出环缝和落在土星上的环影，它们有何不同？ |
| S11 天王星 | [哈勃望远镜北极影像](https://science.nasa.gov/asset/hubble/uranus-2/) | 从明亮的北极区向低纬看，颜色怎样变化？ |
| S12 海王星 | [旅行者 2 号整盘影像](https://science.nasa.gov/resource/neptune-full-disk-view/) | 找到大暗斑，看看亮白云团分布在哪一侧。 |
| S13 海卫一 | [旅行者 2 号彩色拼图](https://science.nasa.gov/resource/global-color-mosaic-of-triton/) | 南极冰盖上的深色条纹，方向是否一致？ |
| S14 土卫二 | [卡西尼号南极拼图](https://www.jpl.nasa.gov/images/pia11112-great-southern-land/) | 你能在南极找出四道近乎平行的虎纹裂缝吗？ |
| S15 土卫六 | [卡西尼号窄角相机](https://www.jpl.nasa.gov/images/pia21890-a-last-look-at-titan/) | 对比自然色和增强色影像，哪张能看清地表？ |
| S16 冥王星 | [新视野号 LORRI 与 Ralph](https://science.nasa.gov/resource/pluto-in-true-color/) | 找到明亮的心形区域，比较两半的颜色和纹理。 |

</details>

<details>
<summary><strong>银河系 · 12 站</strong></summary>

| 观测站 | NASA 观测参考 | 看图时试一试 |
| --- | --- | --- |
| G01 比邻星系统 | [哈勃 WFPC2 成像](https://science.nasa.gov/asset/hubble/proxima-centauri/) | 比邻星在照片里很亮，为什么肉眼却看不见它？ |
| G02 天狼双星 | [哈勃双星影像](https://science.nasa.gov/asset/hubble/the-dog-star-sirius-and-its-tiny-companion/) | 在天狼星 A 左下方找找暗得多的白矮星 B。 |
| G03 昴星团 M45 | [哈勃 IC 349 近景](https://science.nasa.gov/missions/hubble/ghostly-reflections-in-the-pleiades/) | 左下角的蓝色尘丝反射了哪颗恒星的光？ |
| G04 猎户座大星云 M42 | [哈勃红外观测](https://science.nasa.gov/mission/hubble/science/explore-the-night-sky/hubble-messier-catalog/messier-42/) | 找出星云中心排列成梯形的四颗亮星。 |
| G05 蟹状星云 M1 | [韦布近红外与中红外合成图](https://science.nasa.gov/asset/webb/crab-nebula-nircam-and-miri-image/) | 沿白色波纹向内找，中心的亮点就是脉冲星。 |
| G06 环状星云 M57 | [韦布 MIRI 中红外观测](https://science.nasa.gov/asset/webb/ring-nebula-miri-image/) | 放大主环外缘，你能数出几道同心弧？ |
| G07 武仙座球状星团 M13 | [哈勃星团核心影像](https://science.nasa.gov/mission/hubble/science/explore-the-night-sky/hubble-messier-catalog/messier-13/) | 从星团边缘移向中心，星点间距怎样变化？ |
| G08 创生之柱和鹰状星云 M16 | [韦布 NIRCam 近红外观测](https://science.nasa.gov/asset/webb/pillars-of-creation-nircam-image/) | 在尘柱边缘找找呈红色光球状的新生恒星。 |
| G09 马头星云 B33 | [韦布 NIRCam 近红外观测](https://science.nasa.gov/asset/webb/horsehead-nebula-nircam-image/) | 找找“马鬃”上方代表氢气的红色细丝。 |
| G10 船底座 η 人像星云 | [哈勃双瓣星云影像](https://science.nasa.gov/asset/hubble/the-doomed-star-eta-carinae/) | 两瓣之间透出的光，和两瓣本身的颜色有何不同？ |
| G11 金牛座 HL | [ALMA 毫米波观测](https://science.nasa.gov/image-article/apod-2014-november-10-the-protoplanetary-disk-of-hl-tauri-from-alma/) | 从盘心往外看，相邻暗环的间距一样吗？ |
| G12 人马座 A* | [钱德拉、哈勃与 EHT 联合观测](https://www.nasa.gov/image-article/sagittarius-nasa-telescopes-support-event-horizon-telescope-studying-milky-ways-black-hole/) | 比较主图和亮环小图，哪张横跨约七光年？ |

</details>

<details>
<summary><strong>河外星系与深场 · 8 站</strong></summary>

| 观测站 | NASA 观测参考 | 看图时试一试 |
| --- | --- | --- |
| X01 仙女座星系 M31 | [哈勃全景拼图](https://science.nasa.gov/asset/hubble/hubble-m31-phatphast-mosaic/) | 从明亮的星系中心向外看，蓝色星团在哪里更密集？ |
| X02 涡状星系 M51 与伴星系 | [哈勃双星系合影](https://science.nasa.gov/image-detail/hubble_the_whirlpool_galaxy_and_companion_galaxy_m51_apr_2005/) | 沿两条旋臂向外追踪，哪一条指向伴星系？ |
| X03 针状星系 NGC 4565 | [哈勃侧视特写](https://science.nasa.gov/missions/hubble/hubble-sees-the-needle-galaxy-edge-on-and-up-close/) | 侧看星盘，找出遮住背景星光的暗色尘带。 |
| X04 雪茄星系 M82 | [韦布与哈勃合成图](https://science.nasa.gov/asset/webb/m82-cigar-galaxy-webb-hubble/) | 从星盘上下两侧找出沙漏形外流，观察它的颜色变化。 |
| X05 大麦哲伦云与蜘蛛星云 | [韦布近红外特写](https://science.nasa.gov/asset/webb/tarantula-nebula-nircam-image/) | 在蜘蛛星云的空腔里，能找到一簇蓝色的年轻恒星吗？ |
| X06 触须星系 | [地面全景与哈勃特写](https://science.nasa.gov/mission/hubble/science/explore-the-night-sky/hubble-caldwell-catalog/caldwell-60-61/) | 在全景里追踪两条潮汐尾，再到特写里找出两个星系核。 |
| X07 半人马座 A | [多波段对照图](https://science.nasa.gov/asset/webb/centaurus-a-in-different-wavelengths-hubble-spitzer-chandra-vla/) | 从可见光切换到哪两个波段，喷流最容易辨认？ |
| X09 SMACS 0723 引力透镜星系团 | [韦布近红外深场](https://science.nasa.gov/asset/webb/webbs-first-deep-field-nircam-image/) | 找出中心亮星系两侧被引力透镜拉成弧形的背景星系。 |

</details>

## 编译源码

在 Windows 上准备 Unreal Engine 5.8、Visual Studio 2022 的 C++ 工具链、Windows SDK、.NET Framework SDK 4.6 或更高版本，以及 PowerShell 7。开发时使用 UE 5.8.4。编译 C++ 模块不需要安装 Blender 或 Python 第三方包。

```powershell
git clone --branch v1.0.20 https://github.com/SucreWu/ArkSpaceVoyage-V2.git
Set-Location ArkSpaceVoyage-V2
./Tools/GetGameContent.ps1
./Tools/BuildEditor.ps1
```

脚本按 `-EngineRoot`、`UE_ROOT`、Windows 注册表的顺序定位引擎，根目录下应有 `Engine` 子目录。也可以从其他工作目录调用脚本。例如，引擎和仓库放在同一父目录时，在仓库根目录执行下列命令。

```powershell
$env:UE_ROOT = (Resolve-Path '../UE_5.8').Path
./Tools/BuildEditor.ps1 -EngineRoot $env:UE_ROOT
```

首次编译如在 `SwarmInterface` 报找不到 `NetFxSDK`，请检查 Visual Studio 安装器中的 .NET Framework SDK 组件。引擎自带的 .NET SDK 不能替代它。已有 UE AutoSDK 的环境也可以将 `UE_SDKS_ROOT` 指向包含 `HostWin64` 的 SDK 根目录。本项目在独立目录验证时使用了 .NET Framework SDK 4.6.2。

成功后可在 `Binaries/Win64` 找到 `UnrealEditor-ArkSpaceVoyage.dll`。启动地图是 `/Game/Voyage/Maps/E04_Mooring`，对应工程内的 `Content/Voyage/Maps/E04_Mooring.umap`。UE 虚拟路径以 `/Game/` 开头，移动项目时无需改写。

## 阅读代码

| 入口 | 主要职责 |
| --- | --- |
| [ArkCameraPawn.cpp](Source/ArkSpaceVoyage/Private/ArkCameraPawn.cpp) | 观测站切换、自由驾驶、环绕相机和照片复拍 |
| [ArkCameraPawnTour.cpp](Source/ArkSpaceVoyage/Private/ArkCameraPawnTour.cpp) | 舰体路线、镜头目标、自动航行、暂停和接回航线 |
| [ArkCameraPawnStars.cpp](Source/ArkSpaceVoyage/Private/ArkCameraPawnStars.cpp) | 星点数据、局部体积与全景过渡 |
| [ArkSurveySubsystem.cpp](Source/ArkSpaceVoyage/Private/ArkSurveySubsystem.cpp) | 勘察任务、发现记录与相册 |
| [SArkVoyageHUDWidget.cpp](Source/ArkSpaceVoyage/Private/SArkVoyageHUDWidget.cpp) | Slate 界面、航线入口与触控反馈 |
| [ArkHudLayout.h](Source/ArkSpaceVoyage/Private/ArkHudLayout.h) | 圆角屏安全边距、按钮缩放与点击区域 |
| [ArkCameraPawnInterior.cpp](Source/ArkSpaceVoyage/Private/ArkCameraPawnInterior.cpp) | 进舰、步行、舱段切换和原位返回 |
| [ArkCityStage.cpp](Source/ArkSpaceVoyage/Private/ArkCityStage.cpp) · [ArkCrewPose.cpp](Source/ArkSpaceVoyage/Private/ArkCrewPose.cpp) | 悬海城装配、门牌和早餐亭双人动作 |
| [ArkRoomSet.cpp](Source/ArkSpaceVoyage/Private/ArkRoomSet.cpp) · [ArkSuitStand.cpp](Source/ArkSpaceVoyage/Private/ArkSuitStand.cpp) | 舱室布局、设备交互和机甲检视 |
| [Tools](Tools) | 地图构建、资产导入、Android 打包及游戏内回归检查 |
| [ArtSource](ArtSource) | Blender 建模、资产导出及纹理处理脚本 |

## 运行资源与工具

下表路径均相对包含 `ArkSpaceVoyage.uproject` 的目录。第一项由工程包提供，其余仅在重新制作资产时按需准备。请只使用已取得授权的资源。

| 路径 | 用途 |
| --- | --- |
| `Content/Voyage/` | 游戏运行所需的 UE 资产，包括 [打包配置](Config/DefaultGame.ini) 中的 10 张地图、依赖的网格、材质、贴图和 `StellarCatalog/*.stars` |
| `核心资产/天体/`、`核心资产/宇宙空间场景/` | 重建天体和星空所需的 Blender、GLB 与 VDB 输入 |
| `ArtSource/Blender/`、`ArtSource/Derived/` | 模型母版、纹理及中间产物，与同目录的公开脚本配合使用 |
| `docs/art/` | 部分烘焙脚本引用的分批观测图 |

Git 只收录制作脚本和代码，UE 运行资产随完整工程包提供。Blender 模型母版、交换模型和中间制作文件均保留在本地。[舱室制作说明](Tools/Interior/CabinRooms/README.md)与[早餐亭动作说明](Tools/Interior/CityCrew/README.md)中的重建步骤需要另备原件。导入或重建关卡会写入本地资源，建议在副本中运行。

- 引用 `bpy` 的脚本在 Blender 内运行。体积烘焙还会用到 OpenVDB 和 NumPy。
- 引用 `unreal` 的脚本在 UE 编辑器的 PythonScriptPlugin 中运行。部分网格复验还需 Geometry Script。
- 离线数据处理和截图分析使用系统 Python 3.11，可按需安装 NumPy、SciPy 和 Pillow。
- 实拍脚本的输出目录由当前 UE 工程或独立用户目录决定。深空复验脚本支持将 `ARK_VIS_DIR` 设为相对工程根目录的路径。运行涉及存档的测试应使用独立的 `-UserDir`。

## Android 打包

补齐运行资源后，准备与引擎匹配的 Android SDK、NDK 和 JDK，设置 `UE_ROOT`、`ANDROID_HOME`、`NDK_ROOT` 和 `JAVA_HOME`。下例生成 ARM64、ASTC 的 Development 测试包。

```powershell
./Tools/M0/BuildAndroid.ps1 `
    -EngineRoot $env:UE_ROOT `
    -AndroidSdk $env:ANDROID_HOME `
    -AndroidNdk $env:NDK_ROOT `
    -JavaHome $env:JAVA_HOME `
    -ArchiveDir 'Saved/Packages/Android'
```

相对归档目录从工程根目录解析。脚本会先检查待打包地图，打包后再读取 APK 中的原生库、地图、材质与星表。只有源码时，缺少地图的提示属于预期行为。

## 许可证

仓库代码采用 [Apache License 2.0](LICENSE)。UE 工程包中的模型、贴图、星表和观测资料有各自的使用条件，详见[素材与数据署名](CREDITS.md)。Unreal Engine 和外部工具适用各自的许可条款。
