"""将袋体可见面积与原始实走播放器共用一条时间轴。"""
from pathlib import Path
import json
def get(ev,k):return json.loads((ev/(k+'.json')).read_text('utf8'))
def compact(row):return [row['实际可见'],row['单独入画'],row['投影范围'],row['行段'],row['袋心首面']]
def view(ev):
    doc=get(ev,'BagLayers')
    detail=get(ev,'bag_roles')
    colors=detail['颜色']
    assert detail['分类']==doc['分类'] and len(colors)==len(doc['分类'])
    rows=[compact(row)for row in doc['逐帧']]
    assert len(rows)==288
    maxv=max(row[1]for row in rows)
    def area(j):
        path=' '.join(f'{n*1000/287:.3f},{70-66*row[j]/maxv:.3f}'for n,row in enumerate(rows))
        return '0,70 '+path+' 1000,70'
    keys=doc['分类'][1:]
    legend=''.join(f'<span><i style="background:{colors[i+1]}"></i>{label}</span>'for i,label in enumerate(keys)if any(r[-1]==i+1 for x in rows for y,xs in x[3]for r in xs))
    markup=f"""<style>
    #bagtrial{{margin:16px 0 14px;border-top:1px solid #436467;padding-top:16px}}
    #bagtrial .caption{{font-size:15px;color:#ffe1ac}}#bagtrial .count{{font-variant-numeric:tabular-nums;color:#e3f1e7}}
    #bagtrial .columns{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(0,1.15fr);gap:10px 17px;align-items:start;margin-top:10px}}
    #bagtrial .key{{display:flex;gap:3px 13px;flex-wrap:wrap;color:#cae2dc;font-size:13px}}
    #bagtrial i{{display:inline-block;vertical-align:middle;margin-right:6px;width:9px;height:9px;border-radius:50%}}
    #bagtrial .bagtrace{{height:61px;background:#091f25;position:relative;margin:10px 0 7px}}
    #bagtrial .bagtrace svg{{width:100%;height:100%;display:block}}
    #bagtrial canvas{{width:100%;display:block;aspect-ratio:16/9;background:#0b252c}}
    #bagtrial .shade{{image-rendering:pixelated}}#bagtrial .bagline{{position:absolute;top:0;bottom:0;width:2px;background:white;left:0}}
    #bagtrial .state{{color:#fff4cf}}#bagtrial .summary{{font-size:15px;color:#f6e4c9;margin:3px 0 9px}}
    @media(max-width:870px){{#bagtrial .columns{{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}#bagtrial .read{{grid-column:1/-1}}}}
    </style>
    <div id="bagtrial">
    <div class="bar"><strong class="caption">纸袋还露出多少</strong><b class="count" aria-live="off"></b></div>
    <div class="bagtrace">
    <svg viewBox="0 0 1000 70" role="img" aria-label="逐帧纸袋像素数，米黄为可见部分，灰蓝为被遮挡部分" preserveAspectRatio="none">
    <polygon points="{area(1)}" fill="#627e8c"/><polygon points="{area(0)}" fill="#ffc978"/></svg><div class="bagline"></div></div>
    <div class="bar light"><span>米黄是实际露出的像素，灰蓝是被挡住的部分</span><span>每帧按 1280 × 720 单样本估计</span></div>
    <div class="columns">
    <div><canvas class="direct" width="208" height="117" aria-label="实走视频同帧的纸袋局部"></canvas><p>实走片局部　/　208 × 117</p></div>
    <div><canvas class="shade" width="208" height="117" aria-label="对应区域的袋面和遮挡物分类"></canvas><p>几何分类　/　只画纸袋投影范围</p></div>
    <div class="read"><strong class="state"></strong><p class="summary"></p><div class="key">{legend}</div>
    <p>用上方滑杆逐帧看袖口和背包。手只标出手掌和手指。衣袖、前臂、背包与肩带另分色。占比按当前画幅内的袋体投影计算。袋心出画后，边角仍可能入画。</p></div>
    </div></div>"""
    renderer=(Path(__file__).parent/'parcel_view.js').read_text('utf8')
    payload=json.dumps([colors,rows,doc['分类']],ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    return markup,'const [bagColors,bagRecords,bagNames]='+payload+';\n'+renderer+'\n'
