"""仅在已核验的 MuMu 3 游戏前台记录单段安卓画面。保留设备端 MP4 原始时间戳，不混入任何计时成绩。"""
import contextlib
import hashlib
from pathlib import Path
import re
import subprocess
import time
import uuid

@contextlib.contextmanager
def recorded(adb,folder,game,package,guard,metadata,shell):
    if adb[-1]!="127.0.0.1:16480" or package!="com.arkspacevoyage.v2" or not game.isdigit():
        raise RuntimeError("录像只面向指定的测试实例和已锁定的进程")
    guard()
    if shell("pidof screenrecord",check=False):
        raise RuntimeError("已有其他录屏会话，保留现场")
    # 专用临时文件只用随机十六进制后缀，不把用户文本传给设备。
    src="/data/local/tmp/ArkD08_"+uuid.uuid4().hex+".mp4"
    target=folder/"Android.mp4"
    if target.exists() or shell("if [ ! -e "+src+" ]; then echo free; fi",check=False)!="free":
        raise RuntimeError("录像文件已存在，停止")
    run=("echo $$; exec screenrecord --size 1280x720 --bit-rate 8000000 --time-limit 165 "+src)
    start=time.monotonic()
    child=subprocess.Popen([*adb,"shell",run],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    ok=False
    token=child.stdout.readline().decode("utf8","replace").strip()
    if not token.isdigit():
        raise RuntimeError("未获得本轮专属录屏进程")
    begin=time.time()
    def owned():
        if child.poll() is not None:
            return False
        args=shell("cat /proc/"+token+"/cmdline",check=False).split("\0")
        return bool(args and Path(args[0]).name=="screenrecord" and src in args)
    try:
        time.sleep(1.2)
        if not owned():
            raise RuntimeError("指定模拟器无法启动屏幕录制，未继续录制路线")
        guard()
        metadata["录制起点"]=float(shell("date +%s.%3N"))
        metadata["录像节点"]=[]
        yield
        time.sleep(1.)
        guard()
        if not owned():
            raise RuntimeError("录屏意外结束，保留路线日志")
        ok=True
    finally:
        # 只给本脚本发起、文件名与进程号均匹配的 screenrecord 发正常结束信号。
        if owned():
            shell("kill -2 "+token,check=False)
        stream=child.communicate(timeout=max(15,180-int(time.monotonic()-start)))[0]
        (folder/"录制.log").write_text(stream.decode("utf-8","replace"),encoding="utf-8")
        metadata["录制原始秒"]=round(time.time()-begin,3)
    if not ok:
        return
    guard()
    line=shell("sha256sum "+src)
    remote=line.split()[0]
    if not re.fullmatch("[a-f0-9]{64}",remote):
        raise RuntimeError("录像源文件摘要无法核对")
    subprocess.run([*adb,"pull",src,str(target)],check=True,capture_output=True,timeout=300)
    with target.open("rb") as f:
        digest=hashlib.file_digest(f,"sha256").hexdigest()
    if digest!=remote or target.stat().st_size<10000:
        raise RuntimeError("录制内容与本机副本有差异，保留本次临时档")
    # 设备临时副本已经原样转存到本机，仅清理由本次专门创建且哈希逐字节一致的随机文件。
    if (re.fullmatch(r"/data/local/tmp/ArkD08_[0-9a-f]{32}\.mp4",src)
            and line==shell("sha256sum "+src) and not owned()):
        shell("unlink "+src,check=False)
    metadata["录像哈希"]=digest
    metadata["录像字节"]=target.stat().st_size
    print("安卓原始录像已写入 D 盘，独立批次，不用于设备性能成绩",target.stat().st_size,flush=True)

