"""第 5 段评审。初始回读、材质适配、装配修正、模型换级与设备证据分别展示。"""
from elements import *
sys.path.append(str(SRC.parent/'v006'))
from board import header,fig,grid,stats,png,sec,links,gallery,note,end,save
from curtain import curtain,pathstrip
from railplot import clearance
from optic_gallery import optics
from counter_detail import lamp_notes,mix_notes
from tray_details import shelf_notes
art='../../../../ArtSource/Blender/Interior/SuspendedCity/v008/'
pack='../../../../ArtSource/Derived/Interior/SuspendedCity/v008/'
design='../../../../docs/art/母舰内部/悬海城/新版/'
def load(n):return read(EV/(n+'.json'))
def frame(n,tag,heading,words):return [n+'.png',tag,heading,words]
def endpart():return '</section>'
def records(*pairs):return links(*[(label,doc+'.json') for doc,label in pairs])
def block(id,k,heading,words):return sec(id,str(k).zfill(2),heading,words)
def docs():
    con=load('contrast')
    table=load('footprint')
    check=load('mip')
    levels=load('lod_street')['试验']
    timing=load('kit_bench')
    depth=load('bed_check')
    precise=load('precision')
    data=load('seam')
    links_nav=[('board','失败与取舍'),('frame','同机位滑动对照'),('counter','三只手'),('fit','地板与装配'),('train','树与车'),('sea','卷浪接缝'),('test','标尺与通道'),('level','模型换级'),('texture','缩图对照'),('cost','桌面实测'),('files','依据与交付')]
    s=header(5,'v008','把试件装回同一条街','最小交换　/　技术复核',links_nav)
    s+=block('board',1,'先看白掉的玻璃，再看重叠的地板','施工方案 2.3 进入本段。保留甲案短街与 W2。上排是失败证据，下排是最值得放大的两张装配实渲。点图可看原幅。')
    s+=grid(png('Rebuilt/H','失败 01　/　原样回读 H','白斑遮住陈列层板','左侧弯玻璃像白色蒙层，灯罩也变暗。下排 H 复核柜罩法线、玻璃与灯面。人物和动作沿用 v007，推荐版另调陈列灯。',True),
            png('DepthOrder/Before_H','失败 02　/　换序诊断','柜底和街面抢同一层','橙色表示调换提交次序后归属变动的 11,314 个像素。它们集中在底板与地面的交界。此图用于定位。',True),
            png('Service/B','首看 01　/　入口 B','近店压左，右树留出车裙','柜面、叶背和灯面分开处理，底板装入齐平槽。主树仍较精模疏，车底轴仍被轨顶挡住。'),
            png('Service/H','首看 02　/　斜侧 H','左侧架板分开，右侧能看到托手','保留玻璃和实际柜底。捏口与部分托底能看见，顾客扶侧的一手在身后。不能借这个角度判断三手都清楚。'))
    s+=stats(('几何与交换','21 个原型，61 份 GLB。空文件回读、共边和安装复查已做。'),('美术待审','固定 A 认窗、B 车底、G 手势与树冠换级仍有限制。'),('UE 移动预览','待验。桌面查看器和街景对拍分别记录。'),('安卓真机','待验。未测同包设备帧耗、内存与恢复。'))
    s+=links(('试装包与清单','Kit/review.html'),('打开试装观察台','Kit/viewer.html'),('试装包 ZIP',pack+'SC_D07_Kit.zip'),('原样观察台','viewer.html'),('打开贴图试验','study.html'),('看第 4 段实走','../v007/review.html#film'),('打开柜台试装母版',art+'SC_Service.blend'),('90 秒评审片','SC_D07_Reel.mp4'),('五条原速片与阶段总览','tour.html'),('复查说明',art+'README.md'))+endpart()
    s+=block('frame',2,'同一帧，两种模型','选择 14 组视图，拖动图面或分界线。对拍保留脚位、光心、水平 88°、曝光与白平衡。20∶9 无额外转向。A1、F1 为补看。')
    s+=curtain()
    s+=note('<b>读图顺序</b>　精模取自 v007。直接回读组把 24 个首级实例放回相同灯光中，水块接回原水材质。再逐步恢复玻璃、叶背透射和灯面发光。模型换级组只换标出的资产。装配开槽另行复拍，避免把两项变化混在一起。分类图用来分析遮挡，不能替代真实渲染。')
    def delta(key,part):
        row=con['投影分组'][key]['区域'][part]
        return ' → '.join(f'{v["平均"]:.1f}'for v in row['共区亮度'])
    s+=stats(('B 树冠均亮度',delta('B','树冠')),('G 纸袋均亮度',delta('G','纸袋')),('G 三手均亮度',delta('G','手')),('A 浪沿均亮度',delta('A','薄沿')))
    s+=note('上方各列为精模、原样回读、换回玻璃、再换叶背、再恢复灯罩。只统计两种模型投影都属于同类的像素，按显示亮度 0–255。模型朝向、投影、反光与采样会影响结果。')
    s+=records(('context','原样替换'),('surface_study','三步适配'),('surface_extra','补拍 C、F、E'),('contrast','同位差值'),('framing_check','遮挡分类'))+endpart()
    s+=block('counter',3,'纸袋在柜罩外，店员的脸在两片玻璃后','固定第 52 帧，保持人物与柜台不动。先开关陈列罩，再看沿路 41 个站位。实走片同步推进了人物动作，需分开判断。')
    s+=gallery([[k+'　/　陈列罩',frame('Glass/'+k,'保留玻璃','左侧罩面有反射','采用直接回读的玻璃，保留背后的烤盘。'),frame('NoGlass/'+k,'仅撤玻璃','袋口与手的位置不变','陈列亮度变化较大，交接区没有罩面。')]for k in ['G','H']])
    s+=note('<b>G 的另一种遮挡</b>　从 G 向店员近眼看，先遇到 X −14.123、Y 15.060 的前弧，再穿过 Y 15.488 的端板。透明板不挡住袋口，仍然会使脸和后方货物叠在一起。D、H 的两眼方向没有穿过这两层。')
    s+=optics()
    s+=note('<b>H 先看层板。</b>　原样装配左侧有一条斜亮带，面包和搁板被拉到一起。分开曲面和端盖的转折，按角度重算法线与切线，弧面最大法线偏角从 36.82° 降到 3.75°，两行面包从斜亮带里分离。该步未挪动顶点、货架、人物和相机。')
    s+=note('<b>再看 G。</b>　试装包已含法线修正。最后一幅只将主框与后窗两滑板的玻璃替换成按入射角混合的薄板近似，保留两侧真实厚度与掠射反光。共享该槽的搁板和豆仓会随之变化。原始 GLB 不自带这层 Blender 材质。')
    s+=links(('G 至眼心的两次命中','facescan.json'),('法线修正记录','Kit.json'),('薄板材质','pane.json'),('四种试装的同帧读数','optic_check.json'),('试装回读母版',art+'SC_Kit.blend'))
    s+=lamp_notes()
    s+=note('<strong>两种几何检查对到同一个像素</strong>　固定 G，第 52 帧，1920 × 1080。沿实走相机逐像素发射线和从街景独立做深度投影，在精模上得到完全相同的 1,421 个纸袋像素。首轮交换件多 6 个。下面的 41 个站位都冻结动作，动态遮挡另看第 4 段。')
    s+=pathstrip()
    s+=stats(('G 走近','纸袋 1,427 像素。捏口 268、托底 204、扶侧 337。按三只手中最小的可见面积比较，G 在 41 个站位中最大，手势仍小。'),('D 正看','捏口 356、托底 0、扶侧 216。靠近手腕遮住袋底。'),('H 侧看','捏口 1,302、托底 340、扶侧 0。顾客身体遮住扶侧手。'),('中间站位','41 处里有 24 处三手均有像素。DH05–09 看不到纸袋。没有一处陈列罩处在手或袋之前。'))
    s+=gallery([['经过背包',frame('../v007/WalkIn/0100','v007 实走　/　100','D 的袋心仍可见','共同承重已过。'),frame('../v007/WalkIn/0120','v007 实走　/　120','经过顾客背后','衣袖之后是背包。101–184 帧合计 3.50 秒袋心被遮。')],['接触近检',frame('../v006/Exchange/Contact','v006 近检','捏口与扶侧','折口和扶侧的四指清楚，底沿出画。'),frame('../v007/Support/Support-52','v007 台面近检','把袋底留在画内','只为检查接触另架相机。不能替代 H 的玩家视角。')]])
    s+=records(('angle','41 个站位'),('no_glass','开关记录'),('../v007/arrival','实走首面'),('../v007/bag_roles','整袋遮挡时段'),('bag_overlap','同帧交叉检查'))+endpart()
    s+=block('fit',4,'地板装进街面，通行高度保持不变','最初地板与街面同在 Z 0 米，重叠约 28.47 平方米。没有改动原始 GLB。静态装配副本在街面外观留 20 毫米深的槽，13 毫米厚的亭内地板落在原高度，槽底每侧外放 2 毫米。')
    s+=gallery([[k+'　/　换序',frame('DepthOrder/Before_'+k,'早版诊断','这部分会随先后顺序改变分类',str(v['初始'])+' 个像素，橙色集中在柜底。'),frame('DepthOrder/After_'+k,'开槽复查','边界数值差仍可追溯',str(v['修正'])+' 个像素。保持视点和网格，只交换这两种面的先后次序。')]for v in depth['首级变化']for k in [v['镜头']]])
    s+=gallery([[k+'　/　实渲',frame('Ready/'+k,'适配后　/　开槽前','柜底与地面处在同一平面','看踢脚线下方的暗带。'),frame('Mounted/'+k,'开槽后　/　同一材质','柜底的石墨色边界连续','通行表和 24 个实例保留原位置。')]for k in ['H','G','D','B']])
    s+=note('首级 6 幅诊断合计余 5 个像素。单独以双精度射线复查，全部先命中底板，中心距离口沿约 0.004–0.025 毫米。三档底板共用同一组边点。保留单样本外扩容差的结果，未将它写成硬件消闪验收。')
    s+=gallery([['入户门槛',frame('Isolated/J_L0','早版缺项','地板断在门后','没有把必需的入户支撑面带入试件。'),frame('Repair/J_L0','修正','室内落点与门槛齐平','叠门完全收入墙袋，右侧可见窗套。')],['树池',frame('Isolated/Seat_L0','缺项','座面后方空白','丢失低层种植与树根的衔接。'),frame('Repair/Seat_L0','修正','恢复低层叶簇','围绕根部复用同一叶片遮罩。')],['开启与闭合',frame('Web/J','桌面 WebGL','两片向同侧收门','门槛通行净宽约 2.40 米。'),frame('Web/JClosed','桌面 WebGL','门叶闭合','两扇相互搭接 40 毫米。')],['出杯与托盘',frame('Web/CoffeeOut','桌面 WebGL','滤杯先解锁再后抽','左侧旋转 28°，下移 19 毫米再取出。'),frame('Web/Move5','桌面 WebGL','后门与托盘分开操作','记录组件开合顺序，员工转身另见第 3 段。')]])
    s+=stats(('行程','15 个首级实例，共查 11,153 个位置。除指定承托接触，没有检出所测三角面交叉。'),('联动边界','一次移动一个刚体。未覆盖手指、实体完全包容和采样间的穿插。整套卷帘联动见 v005。'),('分层支撑','118 段次，10,808 个脚位，97,272 个探针。抽测未失去支撑。门开且到站时放行。'),('待验','半径 0.25 米，栏边剩余约 0.131 米。其他障碍、玩家转身、动态让行与升降控制待验。'))
    s+=links(('安装口参数',pack+'mount.json'),('静态装配','mount.json'),('提交次序','depth_order.json'),('逐点核对','bed_check.json'),('受光复查','mount_contrast.json'),('首级行程','articulation.json'),('通行表',pack+'walk.json'),('支撑记录','walk_check.json'))+endpart()
    s+=block('train',5,'树梢还在，车底轴仍被轨顶挡住','宽屏对照按同宽 2400 × 1350 投影，上下各裁 135 行后统计。实际宽屏另保留 2400 × 1080 实渲。树梢按世界高度不低于 11.35 米的叶片计。')
    s+=gallery([['A 树梢',frame('Ready/A','16∶9　/　高台','扶手下方露出树冠','最高处的叶片与下部树冠分开统计。'),frame('ReadyWide/A','20∶9　/　高台','下部树冠损失明显','等宽对照 42,480 个主树像素，下端裁掉 29,295 个。树梢可见 1,470 个，其中 1,453 个在栏板后。')],['B 车底',frame('Ready/B','16∶9　/　入口','车裙与底板只露出一部分','单独投影 3,718 像素，实际可见 1,455。轨道遮住其中 1,520。转向架 715 像素里可见 172。'),frame('ReadyWide/B','20∶9　/　入口','宽屏不能抬高轨道','保持 88° 水平视场，复核树与轨顶重叠。')],['F 车厢与窗带',frame('Ready/F','固定 F','车侧受光与窗带分开','支座和车裙可一起看。车辆仍为第 4 段样板。'),frame('ReadyDetail/F1','原位 F1','柜台重新出现在下方','1920 像素宽投影中纸袋约 91 个像素，图为 1600 像素宽实渲。')]])
    s+=note('第 52 帧，从 B 到车底轴的视线在 X 22 米处通过 Y 41.336、Z 14.257 米，比平台高 0.757 米。现有轨道已挡住轴心。若再加连续 0.90 米高的实心挡片，本帧额外损失 396 个车底像素。优先检查平台边缘的连续实物，不抬轨道。')
    s+=clearance()
    deck=load('deck_read')
    assert deck['同时入画帧号']['标准']['三处可见']==[35,36,37,74,75,76]
    assert deck['同时入画帧号']['宽屏']['台面叶车']==[]
    s+=note('<strong>三处地标能在高台同时认清吗</strong>　再沿 v007 的真实高台相机逐帧检查。固定 88° 水平视场，按 1600 × 900、1600 × 720 分别投影。看三个参考点，还要看每个点所在的物体实际露出多少。')
    s+=gallery([['第 36 帧',frame('../v007/LookBack/0036','16∶9　/　实际原片','列车贴上沿，交接区贴下沿','交接台面 432、叶片 10,935、第二节窗带 304 像素。'),frame('DeckTrace/0036','几何诊断　/　同一帧','绿色是树叶，亮蓝是第二节窗带','下端暖橙是交接台面，黄色是纸袋。20∶9 下台面和列车都出画。')],['第 37 帧',frame('../v007/LookBack/0037','16∶9　/　实际原片','窗带只剩 75 个像素','参考点已出画。把能看见一点算作认清会误判。'),frame('DeckTrace/0037','几何诊断　/　同一帧','第二节窗带集中在最上端','另一次抬头时，第 74 帧的窗带只剩 5 个像素。')],['第 52 帧',frame('../v007/LookBack/0052','16∶9　/　低头 A1','隔着栏板看开口','保持同一个光心，透过采光口找回台面。列车已离开画幅。'),frame('DeckTrace/0052','几何诊断　/　同一帧','交接台面 383 像素，纸袋 68 像素','两者全部隔着栏板玻璃。独立的同源精模投影在 144 万像素上类别一致。')]])
    s+=stats(('三个点同时入画','16∶9 有 4 帧，20∶9 没有。参考点不等同于轮廓。'),('三处各露一点','台面、树叶和第二节窗带在 35–37 和 74–76 帧各有可见像素。合计 0.25 秒，分成两次。'),('放宽到整车','16∶9 再多第 38 帧，全车只剩 3 个像素。20∶9 依然没有重合。'),('怎样看街','A 看街谷、树和列车，保持原地低头到 A1 找开口。F 侧望列车，F1 再俯看交接台。固定 A 不能签收认窗。'))
    s+=links(('打开 288 帧双画幅检查','deck.html'),('实际原片','../v007/LookBack.mp4'),('逐帧可见量','DeckTrace.json'),('独立样本复核','deck_read.json'))
    s+=records(('sill','288 帧平台边缘复核'),('framing_check','原幅及宽屏位置'),('../v007/pitch','高处三点同框'))+endpart()
    s+=block('sea',6,'沿 W2 内卷线，检查跨级接缝','每片都来自同一连续母面。近片和远片各有三档。真实接缝跨过主浪，沿用同一世界相位。')
    s+=grid(png('ViewTestC/Edge','早版　/　桌面实时','内卷位置出现锯齿','多层薄沿竞争深度。金线只标记接缝。',True),png('ViewTestD/Joint','修正　/　桌面实时','先写最近深度，再混合浪沿','两片共享相位。保留内凹与不透明水腹。'))
    s+=gallery([['位置与遮罩',frame('Web/NearSeam','桌面实时　/　定位','金线标记近 0、远 2 的交界','正常显示时关闭标记。'),frame('Web/Mask','顶点数据','红、绿、蓝分别保存不同权重','位移、薄沿和泡沫独立，透明通道备用。')],['薄沿开关',frame('Web/Wave','桌面实时　/　开启','内凹的薄沿透光','水色按着色器近似。'),frame('Web/Solid','桌面实时　/　关闭','看不透明的轮廓','观察内凹是否脱离上方水腹。')],['母版复核',frame('Detail/W2','Blender　/　局部','接回母版的波面','查看内卷与主脊是否相连。'),frame('Detail/Lip','Blender　/　局部','薄沿与亮面','保留对照，未把 Blender 节点写成通用 GLB 效果。')]]+[[f'近 {i}　远 {j}',frame('Web/Pair'+str(i)+str(j),'第 52 帧　/　无标记','近片 '+str(i)+'、远片 '+str(j),'实际桌面渲染，观察同一凹口。'),frame('Web/Pair00','第 52 帧　/　双首级','近片 0、远片 0','同机位首级对照。')]for i in range(3)for j in range(3)if i+j])
    s+=stats(('共边','102 个点 × 288 帧 × 9 组，共 264,384 次对照。位置、切线、法线、双 UV 与颜色均核过。'),('实际求值','重开 SC_Surface 后六片逐帧求值，九组共边最大间隙 0 米。与解析位移最大差约 0.0055 毫米。'),('灵敏度检查',f'远片故意延迟一帧时最大差 {1000*data["一帧错位最大差米"]:.2f} 毫米。交付件使用同一相位。'),('动态包围盒',f'最大采样位移 {max(v["最大采样位移米"]for v in data["明细"]):.3f} 米。保留静态与保守动态边界。'))
    s+=note('GLB 中是第 52 帧的几何。动画依赖独立的相位表与材质解释。水块与叶片是有意开放的双面几何。单张 GLB 文件没有整条街的光照与运动。')
    path=load('join')
    checked=load('join_check')
    diagnostic=load('gap_pixels')['对照']
    assert checked['最大值米'][0]==checked['最大值米'][1]==checked['最大值米'][3]==0
    peak=max(path['初始对应偏差'],key=lambda y:y['点到邻线段最远米'])
    s+=note('<b>另一个问题在两片的侧边。</b>　横穿主浪的 102 点都对得上，却不能保证最远一级能接回周围母面。沿相邻面的取样间隔是 0.5 米。首级多一行，中级一致，远级每隔一行少一个点。下图把视野缩到 1.28 米宽，橙色只来自后方。')
    s+=grid(png('RimGap/Before','失败　/　近片 L2 · 第 196 帧','粗分段在中点露底',f'上深下浅分别为试件和相邻面。两边都用同一原点。中间橙色占 {diagnostic[0]["橙色背景像素"]:,} 像素，中心列有 {diagnostic[0]["中心列"]} 像素。',True),
            png('RimGap/After','修正　/　同位正交近检','将最外一格重新连接','只调整外侧三角形及边行采样。浅绿色面与深青色面相接，未检测到橙色。诊断色与放大倍率不代表玩家所见。'))
    s+=stats(('同位置偏差',f'对应中点最大差 {max(x["半段偏差峰值米"] for x in path["初始对应偏差"])*1000:.2f} 毫米。垂直到相邻线段的最大差 {peak["点到邻线段最远米"]*1000:.2f} 毫米。'),('独立坐标',f'单独计算局部与全局形态键，峰值相差 {checked["最大值米"][2]*1000:.4f} 毫米，超过这次试验设的 0.02 毫米。'),('共用原点','直接从 v007 取一圈作检具。410 个接点与两片的三档模型共用局部原点和时间。288 帧的最大间距为 0。'),('交付口径','GLB 原件完整保留。装配增量记录到 join.json，共用原点写进 anchors.json，另存 SC_Joined。原样观察台未应用侧边增量。'))
    s+=links(('重开装配母版',art+'SC_Joined.blend'),('接边增量',pack+'join.json'),('共用坐标',pack+'anchors.json'),('初始偏差','join.json'),('逐帧求值','join_check.json'),('放大检查','RimGap.json'),('像素统计','gap_pixels.json'))
    pairs=load('Ridge_compare')['组别']
    s+=note('<b>回到现场复拍。</b>　把采用接边表的两片水装到第 52 帧街景。B、A 保留玩家相机，W2 单独钻进浪内。下方每对只换一片的级别，标题先写近片、后写远片。画幅 1152 × 648。比较差值含降噪和受光变化。')
    modes=[]
    for cam in ('B','A','W2'):
        pair=pairs[cam]
        row=pair[-1]['与双首级相比']
        modes.append((cam+'　双首级对双远级',f'外沿变化 {row["覆盖外沿变化像素"]:,} 像素。两图共有的水面区域里，任一颜色通道差超过 24 的像素有 {row["共区任意颜色通道相差超过24"]:,} 个。'))
        def wave_img(rec):
            x=rec['近远']
            return frame('Ridge/'+cam+'_'+x,cam+'　/　第 52 帧','近片 L'+x[0]+' · 远片 L'+x[1],f'按物件编号取样。近片可见 {rec["近片可见像素"]:,} 像素，远片 {rec["远片可见像素"]:,} 像素。')
        s+=gallery([[cam+'　'+p['近远']+' → '+q['近远'],wave_img(p),wave_img(q)]for p,q in zip(pair,pair[1:])])
    s+=stats(*modes,('判读限制','只能说明这一帧的显示差异。运动中的反射、换级跳变与设备上的透明排序仍待验。'))
    s+=records(('Ridge','三机位九组原图'),('Ridge_compare','同位差值与物件编号'))
    s+=records(('seam','逐通道和包围盒'),('surface_check','实际求值'),('adapt','适配与运动范围'))+endpart()
    s+=block('test',7,'先校准方向，再查三角面、接缝与颜色','非对称标尺含 1 米立方体、转角门窗、三轴、方向标和凸点法线试片。原位与 90° 实例共用网格。')
    s+=grid(png('SC_Check/Scale','Blender 回读','原位 L 形标尺','检查直角、门洞和正向颜色。'),png('SC_Check/Turn','Blender 回读','绕 Z 转 90°','导入后按实例表重组。轴端和门窗参考点最大距离误差小于 0.001 毫米。'),png('SC_Check/Normal','Blender 回读','正绿法线试片','UV0 切线微法线，UV1 承载基础色和 ORM。目标引擎需重新核对。'),n=3)
    s+=gallery([['三角与通道',frame('Web/KioskWire','桌面　/　线框','檐角和真开口','保留挑檐厚度、转角、托架和玻璃。'),frame('Web/KioskNorm','桌面　/　法线','检查面朝向','按 UV0 采样切线法线。')],['窗角与扶手',frame('Models/HomeTurn_L0','Blender　/　转角','留住窗洞进深','按原始模型切开窗套，保留密封和第二道边。'),frame('Models/Grip_L0','Blender　/　扶手','截面和接头','近手位置保留几何厚度。')],['亭檐与后场',frame('Models/Kiosk_L0','Blender　/　原型','挑檐落在两端斜托上','亭体、卷帘、员工门与后柜分件。'),frame('Models/BrewCheck_L0','Blender　/　出杯','两只杯子独立落座','第二只绕同一局部轴转 180°。')]])
    s+=stats(('失效切线','卷帘早版有 4.344 米长、短边仅约 0.5 毫米的三角形。36 个角点重算切线不足长。收口重做后为 0。'),('早版 40 对重叠','枝干 2 对、花槽植被 38 对。按环与叶片拆岛后，全部 61 件 UV1 内部交叠与共位重复三角面均为 0。'),('逐角回读',f'逐角保存的原始切线、手性与颜色误差为 0。Blender 原生重算切线最大角差 {precise["当前原生差异"]["重算切线最大角差"]:.3f}°，颜色最大分量差 0.00439。'),('外部格式检查','Khronos 校验器本地读取 61 份 GLB，0 错误、0 警告。保留未用对象或切线的 28 条提示。'))
    s+=note('米制，X 向右，Y 沿街，Z 向上。写入 glTF 时为 (x, z, −y)。街道局部厘米 (100y, 100x, 100z) 是 UE 试导候选，尚未按引擎校准。基础色为 sRGB，数据纹理为线性。2K 图集按 16 像素岛距试排。遮蔽按代表面近距射线估算，未逐纹素烘焙。')
    s+=records(('SC_Check','校准点'),('SC_Exchange','61 件回读'),('precision','切线失效与保真'),('channelsE','早版交叠'),('channels','当前几何'),('validator','Khronos 记录'))+endpart()
    s+=block('level',8,'换级最显眼的位置在树冠','每组先在独立灯光下看三个级别，再回到街景逐组交换。其余资产、时刻和机位不动。在页首滑动对照中可选择相同的换级实验。')
    s+=gallery([[caption,*[frame('Levels/'+item+'_L'+str(z),'Blender　/　L'+str(z),caption+'　·　'+str(g['分组'][group]['按实例三角面'])+' 三角面',notes[z])for z,g in enumerate(table['各级'])]]for item,caption,group,notes in [
        ('Kiosk','早餐亭','Kiosk',['超过约 2 万的起始观察值。保留拆件行程。','减小顶角与柜内层数，轮廓基本保持。','远看保留开窗与挑檐。近看不使用。']),
        ('Home','住宅','Home',['门扇与窗套分件。','先减少室内次件。','同一门洞依然贯通，边缘已简化。']),
        ('Tree','主树和树池','Tree',['主树 5,654，树池 4,420。','主树 3,208，树池 2,002。','主树 1,494，树池 908。树池不再带蕨叶。']),
        ('Guard','护栏','Guard',['握持面、立柱与玻璃分开。','减少接头细分。','只适合远看，手边仍用首级。']),
        ('Joint','两块水面','Wave',['主脊两侧加密。','保留相同共边。','两端保留一致参数。'])]])
    mapping=[('B','Tree','入口主树'),('A','Tree','高台主树'),('B','Kiosk','入口早餐亭'),('G','Kiosk','走近柜台'),('H','Kiosk','近看柜内'),('J','Home','住宅门窗'),('A','Guard','高台扶手'),('F1','Guard','低头看栏座')]
    def lodrow(view,name,title,image):
        row=[view+'　'+title]
        for n in (0,1,2):
            full=view+'_'+name+'_'+str(n)
            group=next((k for k in levels if k['名称']==full),None)
            if not group:words='首级作为基准。'
            elif image:words=f'共同区域内，{group["轮廓内公共区"]["任意通道超过24"]:,} 个像素至少一通道变化大于 24。'
            else:words=f'轮廓差 {group["轮廓改变量"]:,} 像素，交并比 {group["交并比"]:.3f}。'
            address=('ReadyDetail/'if view=='F1'else 'Ready/')+view if n==0 else 'Steps/'+full
            row.append(frame(address if image else 'LodMasks/'+full,'同街实渲'if image else '轮廓差　/　诊断',title+' · L'+str(n),words))
        return row
    s+=gallery([lodrow(*t,True)for t in mapping])
    s+=note('下方浅色为两级共有的可见区域，绿色为新增，橙色为丢失。各组含最前层玻璃。投影按单样本计算，不评价反射和锐度。观察 J 时，外轮廓不变也可能丢掉窗套内层的光影。换级对照采用开槽前的街景，重叠底板的影响见第 04 栏。')
    s+=gallery([lodrow(*t,False)for t in mapping])
    s+=stats(('树','B 从 L0 换到 L1 时，树与池的轮廓变化 19,320 像素。A 变化 10,895。两个辨认机位先保留首级。'),('亭与住宅','B 的亭子换到 L1 只变 104 个轮廓像素。到 G、H 或 J 需要近看时恢复首级。'),('护栏','F1 换到 L2 会改变 43,043 个轮廓像素。高台转身不在手边换成最远级。'),('水','只凭共边一致不能直接定距离。还要对拍浪脊阴影、反射边与运动。'))
    s+=mix_notes()
    s+=shelf_notes(art,pack)
    s+=records(('Steps','单组切换原图记录'),('lod_mask','轮廓及遮罩'),('lod_street','同机位显示差异'),('footprint','各级开销'))+endpart()
    s+=block('texture',9,'先试贴图边长减半，柜台不再继续缩小','离线桌面观察台用同一个首级模型，把原纹理读成更小的实际 WebGL 纹理再绘制。每个机位 1152 × 648。四种级别共 52 幅。原始 GLB 和独立 PNG 均没有改小。')
    def sample(label,key):
        probes=[]
        for n,size in enumerate(['原图','1/2 边长','1/4 边长','1/8 边长']):
            shot=check['画面'][key+str(n)]
            desc='本机位原图。' if not n else f'相对原图，{shot["差异"]["单通道差超24的像素"]:,} 个像素差值超过 24。'
            probes.append(frame('Mip/'+key+str(n),'WebGL 2　/　'+size,label,desc))
        return [label]+probes
    s+=gallery([sample(t,k)for k,t in [('Counter','陈列架'),('Press','出杯设备'),('Jamb','窗套'),('Crown','树冠'),('Seat','树池'),('End','护栏端头')]])
    s+=stats(('13 个观察点','减半后与原图相比，没有像素的任意颜色通道差超过 8 / 255。仍有更小的差值。'),('八分之一','柜台 5,199 个像素的通道差超过 24，窗套 697 个。远看结论不能挪给近检。'),('亭组纹理内容','按纹理名合并并计入缩略级，RGBA8 估算约 101.3 → 25.3 MiB。未计载入峰值。'),('全组首级','同摘要合并的纹理内容估算约 288 → 72 MiB。只把几何换到 L2，原尺寸图像仍约 272 MiB。'))
    s+=links(('打开贴图试验','study.html'),('13 组读数','mip.json'),('纹理预览','textures.png'),('叶片裁切','leaf_alpha.json'),('纹理检查','texture_report.json'))+endpart()
    s+=block('cost',10,'开关成本只在本机桌面成立','以下数字来自修正接边和柜罩法线后的试装包。Windows 上离线 Chrome，ANGLE 与 SwiftShader 软件光栅，WebGL 2，4 次多重采样。普通视图 1152 × 648，宽屏 1440 × 648。每组按开、关、关、开排列，每次先预热 4 帧再取 24 次。')
    s+="""<style>.reading{overflow-x:auto;background:#fffefa;border:1px solid #c7d2ce;border-radius:6px;margin:18px 0}.reading table{border-collapse:collapse;width:100%;font-size:15px;line-height:1.5;white-space:nowrap}.reading th{color:#e8f6ec;background:#123e44;font-weight:500}.reading th,.reading td{padding:12px 16px;text-align:right;border-bottom:1px solid #cadbd2}.reading tr :first-child{text-align:left}.reading tr:last-child td{border:0}.reading tr:nth-child(even){background:#eef3ee}</style>"""
    rows=[('观察组','开 · 中位','关 · 中位','开 · P95','关 · P95','变化像素占比')]
    curve=[]
    for item in timing['分组']:
        k=item['名称']
        name=item['题名']
        a,b=item['开'],item['关']
        rows.append((name,*[f'{d[z]:.1f} ms' for z in ('中位毫秒','P95毫秒')for d in (a,b)],f'{100*item["变化占比"]:.2f}%'))
        curve.append([name,frame('Kit/Timing/'+k+'On','开　/　桌面',name,'同角度、同一配置。'),frame('Kit/Timing/'+k+'Off','关　/　桌面','只关此项',f'{item["差异像素数"]:,} 个像素的最大通道差超过 3。')])
    def tabulate(items):
        h='<div class="reading" tabindex="0"><table>'
        for i,item in enumerate(items):
            t='td' if i else 'th'
            h+='<tr>'+''.join(f'<{t}>{k}</{t}>'for k in item)+'</tr>'
        return h+'</table></div>'
    s+=tabulate(rows)
    s+=note('每次从提交画面计到中心像素同步读回，含驱动和等待。这里只能比较同一桌面样件的开关，不是 GPU 独占时间、整条街帧耗或手机帧率。变化像素占比在固定时刻逐像素算出，不等于透明重绘层数。')
    s+=gallery(curve)
    s+=note('优先在后续独立试导中比较不透明水腹与局部薄沿。固定 B 保留暖光、只关最终透明时，浪口矩形内的亮度平均绝对差约为 0.38 / 255。该数字来自第 4 段 Cycles，对应开关的实时着色仍需另查。')
    s+=records(('kit_bench','试装版全部耗时样本'),('bench','初次回读版复测'),('kit_web','试装观察台实操'),('../v007/luma','同灯光开关对照'))+endpart()
    s+=block('files',11,'能交付什么，下一步决定什么','同一母版的近景、光照、原始交换、材质适配和静态装配分别保留。下面两张是设计参考。上文的受光图来自 Blender Cycles CPU，单件实时画面来自桌面 WebGL 2。')
    s+=grid(fig(design+'设计图/01-早餐亭.png','设计参考','早餐亭正面','比较结构、开窗与使用动线。未作贴图。'),fig(design+'设计图/02-退台住宅.png','设计参考','退台开间与转角','比较进深、立面分段与承托。未作尺寸标定。'))
    rows=[('按级装配','三角面','实例','按实例材质槽','同摘要合并纹理估算')]
    for group in table['各级']:
        t=group['全部']
        rows.append(('L'+str(group['级别']),f'{t["按实例三角面"]:,}',t['实例数'],t['按实例材质槽'],f'{t["纹理同摘要合并展开字节"]/1048576:.1f} MiB'))
    s+=tabulate(rows)
    s+=note('上表按独立 GLB 原件计算。装上侧边增量表后，两片合计分别为 41,808、21,008、10,608 个三角面。上表只算交换组，不含两套标尺实例、人物、列车、外壳、完整海面和其他街道体量。61 个 GLB 文件共 28,985,716 字节，包括标尺与三个级别。图像共 113 个文件名、103 种摘要。材质槽相加不能代替实测绘制调用。')
    s+=note('<b>优先使用试装包。</b>　54 份与原样导出字节相同，7 份有变化。近远两片水各改首级与远级，亭体框架三级只改玻璃的法线和切线。按实例装配合计 89,206 / 46,762 / 21,820 个三角面，包内 61 份 GLB 共 28,956,000 字节。不要把包内文件混用原样版实例表，也不重复执行接边增量。')
    s+=links(('下载完整试装包',pack+'SC_D07_Kit.zip'),('试装说明与原型索引','Kit/review.html'),('试装包 3D 观察台','Kit/viewer.html'),('试装清单','Kit/manifest.json'),('开箱检查','kit_release.json'))
    s+=links(('包内原型空文件回读',art+'SC_Kit.blend'),('接回同一条街',art+'SC_Fit.blend'),('只换柜罩材质',art+'SC_Glazing.blend'),('再调陈列灯',art+'SC_Service.blend'),('逐份重开 15 个文件','Deliveries.json'),('柜台试装重开','ServiceRead.json'),('三份陈列对照重开','StudyRead.json'))
    s+=links(('评审片的 17 章和逐帧检查','reel.json'),('评审片复播','reel_play.json'),('编码亮度复核','reel_levels.json'))
    s+=records(('mcp_kit','MCP 试装回读'),('mcp_fit','MCP 接回街景'),('mcp_glazing','MCP 薄板'),('mcp_service','MCP 柜台试装'),('validateKit','格式检查'),('kit_channels','试装通道'),('kit_seam','试装共边'),('kit_movement','试装行程'),('kit_web','试装实操'))
    s+=links(('原样观察台','viewer.html'),('贴图试验','study.html'),('前一段实走','../v007/review.html#film'),('近景评审','../v006/review.html'),('复查说明',art+'README.md'))
    s+=links(('静态装配',art+'SC_Mount.blend'),('方向标尺',art+'SC_Check.blend'),('原样回读',art+'SC_Exchange.blend'),('材质与运动',art+'SC_Surface.blend'),('水片接边',art+'SC_Joined.blend'),('叶簇源',art+'SC_Sprigs.blend'))
    s+=links(*[(label,pack+f+'.json')for f,label in [('manifest','资源清单'),('instances','实例与枢轴'),('walk','分层支撑'),('cameras','机位与站位'),('lights','受光参数'),('mount','安装尺寸')]])
    s+=records(('mcp_exchange','MCP 原样回读'),('mcp_surface','MCP 适配版'),('mcp_mount','MCP 街景装配'),('mcp_joined','MCP 水面接边'))
    s+=stats(('技术证据','Windows · Blender 4.5.16 LTS。单件和重组均可重开。原始通道与导入器差异单列。'),('美术待审','先判定是否接受 A 识别街谷与车、原位低头认窗。若坚持同框，先回到第 2 段调整相对位置。'),('UE 移动预览','待验。若另行指定，只在独立测试工程校准坐标和双画幅，再对拍透明、投影和植被。'),('安卓真机','待验。没有目标设备、同包回放、温度或内存证据。'))
    s+=end('本轮停在第 5 段。保留所有试验和失败证据，未展开街段或接入正式游戏。')
    save(EV,s)
if __name__=='__main__':docs()
