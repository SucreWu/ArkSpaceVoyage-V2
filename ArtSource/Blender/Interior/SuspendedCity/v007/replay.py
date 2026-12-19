"""保留首次播放报告。在长渲染全部退出后，播放同一批原片并记录新结果。"""
from film import *
from datetime import datetime
def run():
    dest=ev/'final_play.json'
    if dest.exists():raise FileExistsError('已记录，不覆盖复播证据')
    report=dict(口径='每片都以同一视频文件、同一浏览器设置和原始 1 倍速播放。记录初检与后台批量出图任务结束后各一次。丢帧为 Chrome 本地播放读数，不作游戏帧率或真机性能证明。',开始=datetime.now().isoformat(timespec='seconds'),视频={})
    for clip in ('Ascent','HandOver','TrackA','TrackH','WalkIn','LookBack','Palm'):
        path=ev/(clip+'.mp4')
        head=ev/(clip+'.json')
        data=read(head)
        assert data['成片摘要']==digest(path)
        old=data['实际播放']
        play(path,data)
        assert data['实际播放']['ended']
        report['视频'][clip]=dict(成片摘要=data['成片摘要'],初检报告=digest(head),初检丢帧=old['droppedFrames'],复播=data['实际播放'])
        print(clip,'初检丢帧',old['droppedFrames'],'复播丢帧',data['实际播放']['droppedFrames'],flush=True)
    report['完成']=datetime.now().isoformat(timespec='seconds')
    with dest.open('x',encoding='utf8')as file:json.dump(report,file,ensure_ascii=False,indent=2)
if __name__=='__main__':run()
