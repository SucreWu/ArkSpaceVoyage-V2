"""保留评审清单十列与顺序，仅在交付副本追加实做状态、依据和门禁。"""
from pathlib import Path
from collections import Counter
import csv
import json
import hashlib
import os

review=Path(os.environ["ARK_REFIT_REVIEW"])
out=Path(os.environ["ARK_REFIT_OUT_DIR"])
pre=Path(os.environ["ARK_REFIT_PRE"])
pilot=Path(os.environ["ARK_REFIT_STAGE"])
file=review/"层界-全舰内景精修清单-60项.csv"
check=json.loads((pre/"开工核对.json").read_text("utf8"))
for target,checksum in check["执行依据"].items():
    with (review/target).open('rb') as stream:
        assert hashlib.file_digest(stream,"sha256").hexdigest()==checksum.lower(),target
with file.open(encoding='utf-8-sig',newline="") as s:
    rows=list(csv.DictReader(s))
assert len(rows)==60 and len({r["编号"] for r in rows})==60 and len(rows[0])==10
assert json.loads((pilot/"Pair24/同机位数据.json").read_text("utf8"))["同位对"]==24
assert json.loads((pilot/"Pair12/同机位数据.json").read_text("utf8"))["同位对"]==24
assert json.loads((pilot/"OrbitFinal/旧入口回归.json").read_text("utf8"))["机位"]==26
technical={
"区08-1":("已补拍入口与回程，待制作","Ports7B 的 Before08、Front、Return08 和 Door06 机位。","阶段 02 用静态共用中文图集指路，回程也须读得清。"),
"区08-2":("已复现，待修复","Ports7B 贴墙前推进不了，主按钮仍显示前往生态区。判定只看位置。","阶段 02 统一门区方向判定，覆盖正面、侧面、背面及顶墙。"),
"区08-3":("已定位，待整线改造","帧时归因与跟踪表已出。样板只接入 D08 异步预取、就绪检查与原格回退。","阶段 02 处理整线分帧注册、超时与揭幕条件，再做冷热复测。"),
"舰-04":("已在样板验证","M_Deck 保留，水培用离线遮蔽和照度、冷暖半球及高光带。无新增灯。","实体设备验证两后端亮度，后续按舱段逐项复用。"),
"舰-05":("已在样板验证","接头湿痕、槽缘、杯座、釉面与金属在一张 1K 图集分区，按实际接触点分布。","以移动实机近看与侧移验收，再扩至其他部件。"),
"舰-10":("已定接法，尚未铺设","真实门牌用静态共用图集，水培的给水、回流已用相反方向箭头。","阶段 02 制作中文门牌、转角图标与低亮状态。"),
"舰-11":("已核对原线及样板","默认入口 25 项回归，两种步长各 8 次换乘，脚底行走边界不变。","后续每个新构件核对穿模、净宽和交互范围。"),
"舰-12":("已核算样板，待真机","开工核对、移动预览的 RHI 绘制和安卓包回读单独留证。","实机 4× MSAA 对照为首样门禁，双人压缩和动画映射在早餐亭前处理。")}
sample={
"区14-1":("已接入单格，待真机","首架中层 3 个 HISM 组，2 株幼苗、3 株展叶、4 株成熟，另保留 1 空杯。","同机位侧移复核叶背、LOD 与 4× MSAA，首样后才可进入镜瓣。"),
"区14-2":("已接入单格，待真机","给水支管、浅槽坡降、回收盒、下行管和底泵检修盘。灯罩最低净空 11.902 厘米。样板启用时将六架的共面立柱各向外移 8 毫米，消除共面深度竞争。","真机沿左右接头、杯座和灯下检查高光、闪片及遮挡。"),
"区14-3":("已接入舷窗，待真机","末架降亮，主窗让开行星，压框胶条与右侧回风口接入。三层深度保留，消除舱外地板反光。","真机近窗左右横移、回看隔离门，复查云带与窗沿。")}
for row in rows:
    k=row["编号"]
    group=row["执行状态"]
    if k in technical:
        status=technical[k]
    elif k in sample:
        status=sample[k]
    elif group.startswith("冻结"):
        status=("冻结保底，已回归","旧入口 OrbitFinal 与开工前 Orbit7B 同位对照。未重做旧舱美术。","保留回退和兼容测试。")
    elif group.startswith("独立"):
        status=("独立专项","本轮未加入音频框架或声音资产。","另行按 A0、A1、A2 安排。")
    elif "先补拍" in group:
        scene="10、11、12、14" if k.startswith("区10") else "13c、14b"
        status=("补拍完成，未精修","Orbit7B 的 "+scene+" 号原图与机位清单。","阶段 03 执行，等样板与全路线放行。")
    elif "样板2" in group:
        status=("未开工","已保留 D06 合星井原始同位图。","样板 1 实体安卓测试通过后，先做单片镜瓣与轴座。")
    elif "样板3" in group:
        status=("未开工","已定位双人映射错误和源目录成本，角色与动作未替换。","样板 2 通过后，先将双人整体控制到 10 MiB 内并清除映射错误。")
    else:
        status=("未开工","保留现有实现。","按「"+row["建议阶段"]+"」的前序门禁推进。")
    row.update(dict(zip(("本次进展","执行证据或边界","下一道门禁"),status)))
path=out/"全舰60项-执行台账.csv"
out.mkdir(parents=True,exist_ok=True)
with path.open('w',encoding="utf-8-sig",newline="") as stream:
    writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
with path.open('r',encoding="utf-8-sig",newline="") as stream:
    assert list(csv.DictReader(stream))==rows
print("已逐项核对",len(rows),"行，原文件字节未变。",dict(Counter(r["本次进展"] for r in rows)))
