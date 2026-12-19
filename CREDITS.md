# ArkSpaceVoyage V2 · 天体与舰内素材署名

本页列出 36 个观测站与星空背景的影像、测绘数据、三维资料和科学参考。游戏通过裁切、重投影、调色、分层、星位采样、三维重建和移动端烘焙呈现这些天体。部分距离、光照、纵深和运动为艺术推演，画面不适合用于科学测量。

## 素材与许可

- [项目](https://github.com/SucreWu/ArkSpaceVoyage-V2)的 Apache License 2.0 适用于代码。观测照片、科学数据、模型和其他美术资源各有权利归属。本页保留原始贡献者及其使用条件，不代表任何机构或个人为游戏背书。
- 游戏运行资源使用网格、贴图、材质和星点数据。G05、G11 的原始 FITS 文件、上游分析程序及 G03、E02 的完整 Hipparcos 星表均未作为独立文件随运行资源提供。原件请从下列发布页取得，转载或再加工时遵循对应资料的条款。
- 标注 [CC BY 4.0] 的照片或数据，可按该许可共享和改编。使用时请保留完整署名、来源和许可链接，标出改动。[ESA/Hubble 使用说明]、[ESA/Webb 使用说明](https://esawebb.org/copyright/)与 [ESO 使用说明](https://www.eso.org/public/copyright/)要求让使用者清楚看到对应署名。图片许可不涵盖同一机构的全部数据、代码、论文和标志。
- NASA 自有资料及合作方提供的影像分别遵循其来源条款。请参阅 [NASA 媒体使用指引]、[NASA SVS 使用说明]、[SDO 数据使用与署名]、[JPL 影像使用规则](https://www.jpl.nasa.gov/jpl-image-use-policy/)和 [STScI 内容使用规则](https://www.stsci.edu/copyright)。JPL 资料未另列图注时，署名为 Courtesy NASA/JPL-Caltech. 使用机构标志或将第三方作品用于商业宣传须另行遵守相关限制。

## 悬海城与舰内舱室

- 悬海城门牌使用 Droid Sans Fallback 和 Roboto Bold 栅格化。舱室标牌使用微软雅黑栅格化。工程包未附这些字体的源文件。详情见[门牌图集记录](Tools/Interior/CityHome/asset-manifest.json)和[舱室资产清单](Tools/Interior/CabinRooms/asset-manifest.json)。
- 小型盆栽由 Princeton University 的 [Infinigen](https://github.com/princeton-vl/infinigen) 生成，使用 `plant_pot_small_rand` 和种子 37，导出时为移动端简化网格。随项目附 [Infinigen 的 BSD 3-Clause 许可原文](Tools/Interior/CabinRooms/Infinigen-LICENSE.txt)。
- 个人舱初始相框使用本项目内拍摄的土星环、母港与舰尾画面。工程包提供 UE 使用的模型、材质和动画，未附 Blender 模型母版。

## 太阳系 · 16 站

| 编号 | 天体 | 资料、署名与改动 | 发布页与数据 |
| --- | --- | --- | --- |
| S01 | 太阳 | Courtesy of NASA/SDO and the AIA, EVE, and HMI science teams. 2024 年 5 月 10 日的光球连续谱、171 Å 与 304 Å 观测用于分层及伪色表现。 | [波段](https://sdo.gsfc.nasa.gov/data/channels.php) · [活动区](https://svs.gsfc.nasa.gov/5286) · [署名规则](https://sdo.gsfc.nasa.gov/data/rules.php) · [光球](https://sdo.gsfc.nasa.gov/assets/img/browse/2024/05/10/20240510_120000_4096_HMIIC.jpg) · [171Å](https://sdo.gsfc.nasa.gov/assets/img/browse/2024/05/10/20240510_115546_4096_0171.jpg) · [304Å](https://sdo.gsfc.nasa.gov/assets/img/browse/2024/05/10/20240510_115830_4096_0304.jpg) |
| S02 | 水星 | NASA / Johns Hopkins University Applied Physics Laboratory / Carnegie Institution of Washington，PIA11364 另含 Arizona State University。USGS Astrogeology、MESSENGER 团队、NASA Solar System Treks。重采样测绘底图、高程与增强色彩。 | [增强色图](https://science.nasa.gov/photojournal/enhanced-color-mercury-map/) · [全球图](https://science.nasa.gov/photojournal/colors-of-the-innermost-planet-view-1/) · [高程](https://astrogeology.usgs.gov/search/map/mercury_messenger_global_dem_665m) · [Trek](https://trek.nasa.gov/tiles/apidoc/trekAPI.html?body=mercury) · [盆地](https://science.nasa.gov/photojournal/a-detailed-look-at-raditladi-basin/) · [射纹](https://science.nasa.gov/photojournal/exploring-the-rays-of-debussy/) · [断崖](https://science.nasa.gov/photojournal/the-cliffs-of-raditladi/) |
| S03 | 金星 | 水手 10 号影像 NASA/JPL-Caltech，Kevin M. Gill 重制 PIA23791 Figure B。默认云纹经球面反投影并补绘。紫外云图 © ISAS/JAXA、Akatsuki UVI 团队、DARTS。L3b 重投影由 Murakami、Ogohara、Takagi、Kashimura、Yamada、Kouyama、Horinouchi、Imamura 等人制作。晓号数据按 CC BY 4.0 注明来源，经光度归一化和局部体积重建。 | [水手10号](https://science.nasa.gov/photojournal/venus-from-mariner-10/) · [L2b](https://darts.isas.jaxa.jp/en/datasets/darts:vco-00003/) · [L3b](https://darts.isas.jaxa.jp/en/datasets/darts:vco-00016/) · [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/) · [金星快车](https://www.esa.int/articles/about-us/directorates/science/venus-express/new-details-on-venusian-clouds-revealed) |
| S04 | 地球 | NASA Earth Observatory、Reto Stöckli / NASA GSFC、Terra/MODIS、NASA GIBS、[Natural Earth 公有领域地图](https://www.naturalearthdata.com/about/terms-of-use/)（Tom Patterson、Nathaniel Vaughn Kelso 等）。使用 Blue Marble 地表与云盖、安德罗斯和伊恩风暴拼图、陆地多边形，提取海岸并重建云层。 | [地表](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-map/) · [云盖](https://science.nasa.gov/earth/earth-observatory/the-blue-marble-true-color-global-imagery-at-1km-resolution/) · [伊恩](https://science.nasa.gov/earth/earth-observatory/hurricane-ian-enters-the-gulf-of-mexico-150406/) · [GIBS](https://nasa-gibs.github.io/gibs-api-docs/access-basics/) · [海陆边界](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-land/) |
| S05 | 月球 | NASA SVS CGI Moon Kit、NASA / GSFC / Arizona State University、LOLA 与 SELENE/Kaguya、USGS、NASA Moon Trek。重采样月面及哥白尼坑地形。近景采用 NASA Astromaterials 3D 实物网格与照片，出处及资助信息见表后。 | [月球图集](https://svs.gsfc.nasa.gov/4720/) · [近侧拼图](https://science.nasa.gov/photojournal/nearside-spectacular/) · [高程](https://pgda.gsfc.nasa.gov/products/54) · [月面](https://trek.nasa.gov/tiles/Moon/EQ/LRO_WAC_Mosaic_Global_303ppd_v02/1.0.0/WMTSCapabilities.xml) · [12019,0](https://ares.jsc.nasa.gov/astromaterials3d/sample-details.htm?sample=12019-0) · [14316,0](https://ares.jsc.nasa.gov/astromaterials3d/sample-details.htm?sample=14316-0) · [样本署名](https://ares.jsc.nasa.gov/astromaterials3d/faqs.htm) |
| S06 | 火星 | NASA Mars Trek、USGS Astrogeology、Viking MDIM 2.1、MOLA MEGDR、HiRISE。全球拼图调色，峡谷使用立体测高与正射影像配准，岩石近景参考 Mastcam 等观测。 | [Trek](https://trek.nasa.gov/tiles/apidoc/trekAPI.html?body=mars) · [全球图](https://astrogeology.usgs.gov/search/map/mars_viking_colorized_global_mosaic_232m) · [颜色](https://science.nasa.gov/photojournal/global-color-views-of-mars/) · [高程](https://pds-geosciences.wustl.edu/missions/mgs/megdr.html) · [HiRISE](https://www.uahirise.org/dtm/PSP_001918_1735) · [USGS](https://stac.astrogeology.usgs.gov/docs/data/mars/hirise_dtms/) · [砂岩](https://science.nasa.gov/photojournal/farewell-to-murray-buttes-image-4/) · [岩石](https://science.nasa.gov/resource/close-up-of-brushed-area-on-martian-rock-target-ekwir_1/) |
| S07 | 木星 | Hubble OPAL 全球图由 NASA、ESA、A. Simon（NASA Goddard Space Flight Center）、M. H. Wong（University of California, Berkeley）提供。JunoCam 数据来自 NASA/JPL-Caltech/SwRI/MSSS。2019 年 PIA23606 由 Kevin M. Gill 处理，NASA 图注标注 © CC BY，未注明版本。游戏进行了分层、遮罩、曲面取样和配光。2017 年 Björn Jónsson 处理的 PIA21775 仅供比色。 | [全球图](https://science.nasa.gov/asset/hubble/jupiter-global-map-2019/) · [整盘](https://science.nasa.gov/asset/hubble/jupiter-2019/) · [2019增强色](https://science.nasa.gov/photojournal/the-great-red-spot/) · [2017自然色](https://science.nasa.gov/resource/jupiters-great-red-spot-in-true-color/) |
| S08 | 木卫一 | USGS Galileo SSI 与 Voyager 融合拼图、NASA Galileo、JPL NAIF。重采样全球底色并根据普罗米修斯火山观测推演羽流和地形。 | [拼图](https://astrogeology.usgs.gov/search/map/io_galileo_ssi_voyager_color_merged_global_mosaic_1km) · [全球图](https://science.nasa.gov/resource/global-image-of-io-true-color/) · [参数](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/pck00011.tpc) · [火山](https://science.nasa.gov/photojournal/close-up-of-prometheus-io-color/) · [羽流](https://science.nasa.gov/image-article/apod-2007-february-11-io-the-prometheus-plume/) |
| S09 | 木卫二 | USGS Galileo SSI 与 Voyager 拼图、NASA、JPL NAIF。为灰度底图赋色，重建冰脊，局部地形采用 Rhadamanthys 立体测高。 | [拼图](https://astrogeology.usgs.gov/search/map/europa_voyager_galileo_ssi_global_mosaic_500m) · [颜色](https://science.nasa.gov/image-detail/pia19048-europa-stunning-surface/) · [参数](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/pck00011.tpc) · [冰脊](https://science.nasa.gov/missions/spacecraft/europas-crisscrossed-ridges-and-fractures/) · [测高](https://stac.astrogeology.usgs.gov/docs/data/jupiter/europa/europa_controlled_usgs_dtms/) |
| S10 | 土星 | NASA/JPL/Space Science Institute。Cassini 自然色作品 PIA06193 及环系资料用于外观与结构对照，环缝、冰粒及空间厚度为三维建模。 | [土星全景](https://science.nasa.gov/photojournal/the-greatest-saturn-portrait-yet/) · [环系](https://science.nasa.gov/mission/cassini/science/rings/) |
| S11 | 天王星 | Hubble WFC3 由 NASA、ESA、Amy Simon、Michael Wong 提供，Alyssa Pagan 处理。Webb NIRCam 由 NASA、ESA、CSA、STScI 提供。可见光参考 Voyager 2 及 Irwin 等人研究，环系参数来自 PDS。 | [哈勃](https://science.nasa.gov/asset/hubble/uranus-2/) · [韦布](https://esawebb.org/images/weic2332a/) · [旅行者](https://science.nasa.gov/resource/uranus-as-seen-by-nasas-voyager-2/) · [颜色](https://doi.org/10.1093/mnras/stad3761) · [环系](https://pds-rings.seti.org/uranus/uranus_rings_table.html) |
| S12 | 海王星 | NASA/JPL，Voyager 2 的 PIA01492、PIA02210 和大暗斑影像，另参考 Irwin 等人的可见光研究。重建云带和风暴。 | [整盘](https://science.nasa.gov/resource/neptune-full-disk-view/) · [增强色](https://science.nasa.gov/photojournal/neptune-3/) · [暗涡](https://science.nasa.gov/photojournal/neptune-dark-feature/) · [颜色](https://doi.org/10.1093/mnras/stad3761) |
| S13 | 海卫一 | NASA Voyager 2。重采样 PIA18668 测绘图，参考 PIA00317 调色，补绘北部缺测区。 | [测绘](https://science.nasa.gov/resource/map-of-triton/) · [色图](https://science.nasa.gov/resource/global-color-mosaic-of-triton/) · [网纹地貌](https://science.nasa.gov/resource/triton-high-resolution-view-of-northern-hemisphere/) · [南极](https://science.nasa.gov/photojournal/triton-false-color-of-cantaloupe-terrain/) |
| S14 | 土卫二 | NASA Cassini，南极图 PIA11112 署名 NASA/JPL/Space Science Institute。PIA18435 多色地图经调色、南极条带定位和表面细节重建。 | [地图](https://science.nasa.gov/photojournal/color-maps-of-enceladus-2014/) · [南极](https://www.jpl.nasa.gov/images/pia11112-great-southern-land/) · [羽流](https://science.nasa.gov/photojournal/bursting-at-the-seams-the-geyser-basin-of-enceladus/) |
| S15 | 土卫六 | NASA Cassini，PIA17031 雷达图署名 NASA/JPL-Caltech/ASI/Cornell。根据可见光影像重建霾层，从雷达拼图提取丽姬亚海轮廓。 | [可见光](https://www.jpl.nasa.gov/images/pia21890-a-last-look-at-titan/) · [暗侧](https://www.jpl.nasa.gov/images/pia17180-the-halo/) · [雷达](https://www.jpl.nasa.gov/images/pia17031-vast-ligeia-mare-in-false-color/) · [水道](https://science.nasa.gov/resource/titans-nile-like-river-valley/) |
| S16 | 冥王星 | NASA New Horizons、USGS。近摄条带 PIA20213 署名 NASA/JHUAPL/SwRI。重采样 MVIC 全球图、补绘缺测区，裁切 LORRI/MVIC 近摄并提取高程。 | [全球图](https://science.nasa.gov/resource/pluto-global-color-map/) · [盘面](https://science.nasa.gov/resource/pluto-in-true-color/) · [蓝霾](https://science.nasa.gov/resource/blue-rays-new-horizons-high-res-farewell-to-pluto/) · [冰原](https://science.nasa.gov/resource/plutos-close-up-now-in-color/) · [多边形](https://www.jpl.nasa.gov/images/pia19714-portion-of-plutos-sputnik-planum-sputnik-plain/) · [高程](https://astrogeology.usgs.gov/search/map/pluto_new_horizons_lorri_mvic_global_dem_300m) |

S05 的 Apollo 12 样本 12019,0 与 Apollo 14 样本 14316,0 来自 [NASA Astromaterials 3D](https://ares.jsc.nasa.gov/astromaterials3d/faqs.htm)。该项目明确将所提供的数据列为公有领域，并请使用者保留出处。实物三维重建在 NASA Acquisition & Curation Office 的 Lunar Sample Laboratory Facility 完成，获 NASA Planetary Data Archiving, Restoration, and Tools Program 资助，编号 15-PDART15_2-0041。模型近景对样本进行了缩放和重新布置。12019,0 样本的实物对照照片署名 NASA/Erika Blumenfeld。

## 银河系 · 12 站

本表各站指定的 ESA/Hubble、ESA/Webb、ESO 观测照片均标注 [CC BY 4.0]。相应许可不自动延伸到另列的星表、数值数据和三维文件。

| 编号 | 天体 | 观测图署名、数据与改动 | 发布页与数据 |
| --- | --- | --- | --- |
| G01 | 比邻星系统 | ESA/Hubble & NASA。WFPC2 点像作为对照，依据耀发研究及 NASA 系外行星星表推演光球和伴星地表。 | [哈勃](https://esahubble.org/images/potw1343a/) · [耀发](https://doi.org/10.3847/2041-8213/abf14c) · [比邻星b](https://science.nasa.gov/exoplanet-catalog/proxima-centauri-b/) |
| G02 | 天狼双星 | NASA, ESA, H. Bond (STScI), and M. Barstow (University of Leicester)。WFPC2 影像用于模拟双星构图，轨道根据 Bond 等人的研究重建。 | [哈勃](https://esahubble.org/images/heic0516a/) · [轨道](https://arxiv.org/abs/1703.10625) |
| G03 | 昴星团 M45 | 广角图 ESO/S. Brunier。IC 349 近景 NASA/ESA and The Hubble Heritage Team (STScI/AURA), George Herbig and Theodore Simon (University of Hawaii)。九颗导航星采用 F. van Leeuwen（2007）Hipparcos 新归算 I/311 的星位和视差。另从广角照片采样 1,299 个背景星点并重建反射尘丝。 | [广角](https://www.eso.org/public/images/b11/) · [近景](https://esahubble.org/images/opo0036a/) · [星表](https://cdsarc.cds.unistra.fr/viz-bin/cat/I/311) |
| G04 | 猎户座大星云 M42 | NASA, ESA, M. Robberto (Space Telescope Science Institute/ESA) and the Hubble Space Telescope Orion Treasury Project Team。将 ACS 拼图分解为颜色和细节，重建发射层、暗尘及亮腔并制作背景贴图。 | [哈勃](https://esahubble.org/images/heic0601a/) · [电离结构](https://doi.org/10.1088/0004-6256/138/5/1235) · [飞越参考](https://science.nasa.gov/asset/hubble/3d-fly-through-of-the-orion-nebula/) · [SIMBAD](https://simbad.cds.unistra.fr/simbad/sim-id?Ident=%2A+tet01+Ori+D) |
| G05 | 蟹状星云 M1 | NASA, ESA, CSA, STScI, T. Temim (Princeton University)。Webb 影像用于丝束配色和细节烘焙。Thomas Martin、Danny Milisavljevic 与 Laurent Drissen 的 SITELLE 测量数据用于重建丝束空间分布，详见下文。中心形态参考 Francis J. Summers、Robert L. Hurt。 | [韦布](https://esawebb.org/images/weic2417a/) · [论文](https://arxiv.org/abs/2101.02709) · [三维数据](https://github.com/thomasorb/M1_paper/blob/master/3dmap_XYZflux.fits) · [形态参考](https://science.nasa.gov/3d-resources/crab-nebula/) |
| G06 | 环状星云 M57 | ESA/Webb, NASA, CSA, M. Barlow, N. Cox, R. Wesson。近红外图约束投影，中红外图用于对照，参考 CO 观测重建壳层。 | [近红外](https://esawebb.org/images/weic2320b/) · [中红外](https://esawebb.org/images/weic2320c/) · [壳层研究](https://arxiv.org/html/2501.12223v1) |
| G07 | 武仙座球状星团 M13 | NASA, ESA, and the Hubble Heritage Team (STScI/AURA)。从 ACS 和 WFPC2 合成图采样星点，再按统计分布重建纵深。 | [哈勃](https://esahubble.org/images/opo0840a/) |
| G08 | 创生之柱和鹰状星云 M16 | 近红外图 NASA, ESA, CSA, STScI&#59; J. DePasquale, A. Koekemoer, A. Pagan (STScI). 近中红外合成图 NASA, ESA, CSA, STScI, J. DePasquale (STScI), A. Pagan (STScI), A. M. Koekemoer (STScI)。Webb 图像用于正面配色，形态参考 NASA/STScI 四分件。另有一幅仅作广域构图参考的图片，原作者不详，不作为原图提供，也不列入上述照片许可。 | [韦布](https://esawebb.org/images/weic2216e/) · [四分件](https://science.nasa.gov/asset/webb/pillars-of-creation-model-for-3d-printing/) · [MUSE](https://academic.oup.com/mnras/article/450/1/1057/1009600) |
| G09 | 马头星云 B33 | 广角图 NASA, ESA, and the Hubble Heritage Team (AURA/STScI)。顶部图 ESA/Webb, NASA, CSA, K. Misselt (University of Arizona) and A. Abergel (IAS/University Paris-Saclay, CNRS)。分别重建广角与局部云冠。 | [哈勃](https://esahubble.org/images/heic1307a/) · [韦布](https://esawebb.org/images/weic2411a/) · [前沿研究](https://arxiv.org/abs/2404.15816) |
| G10 | 船底座 η 人像星云 | ESA/Hubble & NASA。用 ACS 合成图对齐双瓣及腰部，结合速度观测重建双层壳。 | [哈勃](https://esahubble.org/images/potw1208a/) · [NASA三维参考](https://svs.gsfc.nasa.gov/11568/) · [速度观测](https://doi.org/10.1093/mnras/stu1088) |
| G11 | 金牛座 HL | ALMA (ESO/NAOJ/NRAO)。ESO 展示图用于外观对照。利用 ALMA 2014 年长基线观测的 Band 6 连续谱参考图重投影生成盘面色图，数据编号与致谢见下文。 | [展示图](https://www.eso.org/public/images/eso1436a/) · [Band6数据](https://almascience.eso.org/almadata/sciver/HLTauBand6/) · [ALMA论文](https://doi.org/10.1088/2041-8205/808/1/L3) |
| G12 | 人马座 A* | EHT Collaboration。以 ESO 发布图和观测研究核对亮环尺度，热斑及发射流运动为视觉推演。 | [观测图](https://www.eso.org/public/images/eso2208-eht-mwa/) · [EHT研究](https://eventhorizontelescope.org/publications/first-sagittarius-event-horizon-telescope-results-i-shadow-supermassive-black-hole) · [亮环](https://doi.org/10.3847/2041-8213/ac6736) · [时变](https://eventhorizontelescope.org/publications/first-sagittarius-event-horizon-telescope-results-iv-variability-morphology-and) |

### 星表与科学数据致谢

- **G03、E02** 的星位和测光数据经法国斯特拉斯堡天文数据中心（CDS）的 VizieR 服务取得。原始星表为 ESA（1997）[The Hipparcos and Tycho Catalogues，I/239](https://cdsarc.cds.unistra.fr/viz-bin/cat/I/239) 和 F. van Leeuwen（2007）[Hipparcos, the New Reduction，I/311](https://cdsarc.cds.unistra.fr/viz-bin/cat/I/311)。此处的照片许可不适用于星表本身。
- **G05 蟹状星云**取自 [M1_paper](https://github.com/thomasorb/M1_paper) 中的 `3dmap_XYZflux.fits` 数值。项目将三维采样结果转为网格化的发射与消光分布，再结合 Webb 影像、同步辐射及自建脉冲星结构烘焙为游戏贴图。作者仓库附 [GNU GPL v3](https://github.com/thomasorb/M1_paper/blob/master/LICENSE)，仓库首页未为 FITS 文件单列其他许可。项目代码的许可不更改上游资料的权利归属。
- **G11 金牛座 HL** 使用 [ALMA 科学验证数据](https://almascience.eso.org/almadata/sciver/HLTauBand6/HLTau_Band6_Readme) `ADS/JAO.ALMA#2011.0.00015.SV`，产品为 `HLTau_B6cont_mscale_ap.image.fits`。ALMA 由代表成员国的 ESO、美国 NSF、日本 NINS 联合加拿大 NRC、台湾地区 NSTC 和 ASIAA、韩国 KASI，与智利共和国合作建设。联合 ALMA 天文台由 ESO、AUI/NRAO 和 NAOJ 运营。引用科学数据时参见 [ALMA 的发表致谢要求](https://almascience.eso.org/alma-data/publication-acknowledgement)。上表的 CC BY 4.0 标注针对 ESO 发布的展示图。

## 河外星系与深场 · 8 站

| 编号 | 天体 | 观测图署名与改动 | 发布页与数据 |
| --- | --- | --- | --- |
| X01 | 仙女座星系 M31 | NASA, ESA, B. Williams (University of Washington)。基于 heic2501a 重建星盘、尘带和旋臂。CC BY 4.0。 | [哈勃](https://esahubble.org/images/heic2501a/) · [使用说明](https://esahubble.org/copyright/) · [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/) |
| X02 | 涡状星系 M51 与伴星系 | NASA, ESA, S. Beckwith (STScI), and The Hubble Heritage Team (STScI/AURA)。Webb 影像署名 ESA/Webb, NASA & CSA, A. Adamo (Stockholm University) and the FEAST JWST team。按全景及红外影像重建旋臂与伴星系。三图均标注 CC BY 4.0。 | [哈勃](https://esahubble.org/images/heic0506a/) · [近红外](https://esawebb.org/images/potm2308b/) · [中红外](https://esawebb.org/images/potm2308c/) |
| X03 | 针状星系 NGC 4565 | ESO。根据 FORS 图像重建侧视星盘与尘带。CC BY 4.0。 | [FORS](https://www.eso.org/public/images/eso0525a/) |
| X04 | 雪茄星系 M82 | NASA, ESA, CSA, Adam Smercina (STScI, Tufts), Thomas Williams (University of Manchester)。图像处理 Alyssa Pagan (STScI)。根据 Webb 和 Hubble 合成图重建星盘与外流。原图标注 Public，具体条件参见 [STScI 使用说明](https://www.stsci.edu/copyright)。 | [合成图](https://science.nasa.gov/asset/webb/m82-cigar-galaxy-webb-hubble/) |
| X05 | 大麦哲伦云与蜘蛛星云 | 大麦哲伦云 ESO/VMC Survey。蜘蛛星云 NASA, ESA, CSA, and STScI。分别用于大尺度星系与局部星云的三维重建。两图均标注 CC BY 4.0。 | [大麦哲伦云](https://eso.org/public/images/eso1914a/) · [蜘蛛星云](https://esawebb.org/images/weic2212a/) |
| X06 | 触须星系 | 宽场照片 Robert Gendler，ESA/Hubble 发布。核心影像 ESA/Hubble & NASA。分别提取潮汐尾轮廓与双核细节，两图均标注 CC BY 4.0。 | [宽场](https://esahubble.org/images/heic0812c/) · [核心](https://esahubble.org/images/potw1345a/) |
| X07 | 半人马座 A | 三波段图 ESO/WFI (Optical)&#59; MPIfR/ESO/APEX/A.Weiss et al. (Submillimetre)&#59; NASA/CXC/CfA/R.Kraft et al. (X-ray)。光学图 ESO。按多波段资料重建尘带与喷流。两图均标注 CC BY 4.0。 | [三波段](https://www.eso.org/public/images/eso0903a/) · [光学](https://www.eso.org/public/images/eso0315a/) |
| X09 | SMACS 0723 引力透镜星系团 | NASA, ESA, CSA, STScI, Webb ERO Production Team。以 NIRCam 深场生成观测视场贴图，提取亮源与弧像重建空间层次。NIRISS 图谱仅作配准对照。原始深场图的使用条款见 [STScI 使用说明](https://www.stsci.edu/copyright)。 | [深场](https://science.nasa.gov/asset/webb/webbs-first-deep-field-nircam-image/) · [弧像光谱](https://science.nasa.gov/asset/webb/webbs-first-deep-field-niriss-emission-spectra/) |

## 星空、航区及主舰

- **E01 银河远景**采用 [Deep Star Maps 2020](https://svs.gsfc.nasa.gov/4851/)。NASA/Goddard Space Flight Center Scientific Visualization Studio. Gaia DR2: ESA/Gaia/DPAC. Visualization: Ernie Wright. 项目对银道坐标下的弥散银河和 Hipparcos/Tycho 亮星进行了暗带提取、分层、曝光调整与全景烘焙。SVS 对未另行标注的内容允许下载、使用和再分发。
- **E02 银河中景**采用 ESA（1997）[Hipparcos I/239](https://cdsarc.cds.unistra.fr/viz-bin/ReadMe/I/239?format=html)、F. van Leeuwen（2007）的 I/311 星表及 ESO/S. Brunier 的 b11 广角照片。恒星的位置、视差、星等与色指数用于投影和映色。尘区按 Miville-Deschênes 与 Lagache（2005）重处理的 [IRAS/IRIS 100 µm 巡天资料](https://irsa.ipac.caltech.edu/data/IRIS/overview.html)重投影，[IRIS 数据集 DOI 为 10.26131/IRSA94](https://doi.org/10.26131/IRSA94)。感谢由 NASA 资助、加州理工学院运营的 [NASA/IPAC Infrared Science Archive](https://irsa.ipac.caltech.edu/ack.html)。[IRSA 条款](https://irsa.ipac.caltech.edu/data_use_terms.html)对多数公开资料适用 CC0，并列明受限资料的例外。
- **太阳系航区**沿用对应天体的署名。E03 为 S10，E05 为 S02、S03，E06 为 S04–S06，E07 为 S07–S09，E08 为 S10、S11，E09 为 S12、S13，E15 为 S14–S16。
- **银河系航区**沿用上述 12 站的署名。E10 为 G01、G02，E11 为 G03、G07，E12 为 G04–G06 和 G08–G10，E13 为 G11、G12。
- **E14 银河系外环境**沿用 X01–X07 和 X09 的署名。X09 另有 [ESA/Webb 深场发布页](https://esawebb.org/images/weic2209a/)，署名 NASA, ESA, CSA, and STScI。
- **V01 层界主舰**由项目进行建模与材质制作，钛合金甲板的工艺底纹由 ImageGen 生成，经合成用于基色与粗糙度。

## 游戏引擎

[Unreal Engine 许可协议](https://www.unrealengine.com/eula/unreal)

ArkSpaceVoyage V2 uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere.

Unreal® Engine, Copyright 1998 – 2026, Epic Games, Inc. All rights reserved.

[CC BY 4.0]: https://creativecommons.org/licenses/by/4.0/
[NASA SVS 使用说明]: https://svs.gsfc.nasa.gov/help/
[NASA 媒体使用指引]: https://www.nasa.gov/nasa-brand-center/images-and-media/
[SDO 数据使用与署名]: https://sdo.gsfc.nasa.gov/data/rules.php
[ESA/Hubble 使用说明]: https://esahubble.org/copyright/
