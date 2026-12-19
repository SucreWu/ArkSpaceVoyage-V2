"""按指定序列号采集本次游戏进程，仅在操作者输入拍摄命令且游戏位于前台时截屏。"""
from pathlib import Path
from datetime import datetime
import argparse, csv, hashlib, json, os, re, subprocess as sp, sys, time
from metrics import analyse, dump
base=Path(__file__).resolve().parent
package='com.arkspacevoyage.v2'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('serial',help='已授权实体安卓手机的序列号')
parser.add_argument('--tag',choices=('Vulkan','OpenGL','Auto'),default='Auto',help='启动时的后端请求，实际选择从日志复核')
parser.add_argument('--adb',default='adb')
parser.add_argument('--out',type=Path,default=base/'Phone')
args=parser.parse_args()
adb=[args.adb,'-s',args.serial]
def call(*cmd,required=True):
    p=sp.run([*adb,*cmd],capture_output=True,timeout=1800)
    if p.returncode and required:raise RuntimeError('读取指定设备失败 '+p.stderr.decode('utf8','replace')[:240])
    return p.stdout.decode('utf8','replace').strip()
def shell(line):
    return call('shell',line,required=False)
def pid():
    return shell('pidof -s '+package)
def focus():
    return package+'/' in shell('dumpsys window | grep mCurrentFocus')
def stamp():
    return datetime.now().astimezone().isoformat(timespec='milliseconds')
def verify():
    assert call('get-state')=='device','设备尚未授权'
    model={k:shell('getprop '+k) for k in ('ro.product.manufacturer','ro.product.model','ro.soc.manufacturer','ro.soc.model','ro.hardware','ro.board.platform','ro.build.version.release','ro.build.version.sdk','ro.kernel.qemu','ro.boot.qemu')}
    assert not (any(model[k]=='1' for k in ('ro.kernel.qemu','ro.boot.qemu')) or args.serial.startswith('emulator-')),'检测到虚拟设备，勿作为手机验收'
    file=base/'ArkSpaceVoyage_D07_v014_7B.apk'
    with file.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
    loc=re.fullmatch(r'package:(/[A-Za-z0-9./=_+~-]+\.apk)',shell('pm path '+package))
    assert loc and h==shell('sha256sum '+loc[1]).split()[0],'设备不是同一合包，未执行安装或覆盖操作'
    current=pid()
    assert current.isdigit() and focus(),'先用 StartD07.ps1 启动游戏并进入母港'
    return dict(device=model,screen=shell('wm size'),time=stamp(),pid=current,requested=args.tag,sha256=h,hardware='需人工确认型号、芯片与机身测温来源')
def sensor(folder,index):
    prefix=folder/('sample_%04d'%index)
    data={'time':stamp(),'pid':pid(),'foreground':focus()}
    data['batteryTenthsC']=shell('dumpsys battery | grep temperature')
    data['thermal']=shell('dumpsys thermalservice | grep -E "Thermal Status|Temperature\\{|THROTTLING"')
    data['cpu']=shell('for p in /sys/devices/system/cpu/cpufreq/policy*; do echo "$p"; cat "$p/scaling_cur_freq" "$p/scaling_max_freq" 2>/dev/null; done')
    data['memory']=shell('dumpsys meminfo '+package+' | grep -E "TOTAL PSS|TOTAL RSS|TOTAL SWAP|  TOTAL "')
    dump(prefix.with_suffix('.json'),data)
def main():
    meta=verify()
    folder=args.out/(datetime.now().strftime('%Y%m%d_%H%M%S_')+args.tag)
    folder.mkdir(parents=True)
    dump(folder/'start.json',meta)
    print('已核对同包名和摘要。请确认是实体手机，启动时应带 -RouteStats。')
    print('输入 B、G、D、H、J、A、A1、F、F1、C、E 等机位名保存游戏画面。')
    print('用 enter、hot、home、lock、back、trip、finish 标记计时，输入 quit 结束。不自动切后台或解锁。')
    counter=0
    with (folder/'run.log').open('wb') as stream,(folder/'marks.csv').open('w',encoding='utf-8-sig',newline='') as mf:
        rec=sp.Popen([*adb,'logcat','-v','epoch','--pid='+meta['pid']],stdout=stream,stderr=sp.STDOUT)
        marks=csv.writer(mf)
        marks.writerow(['设备秒','本地时间','事件','游戏当前在前台','进程号','文件'])
        try:
            while True:
                label=input('记录 > ').strip()
                if label=='quit':break
                if not re.fullmatch('[a-zA-Z0-9_]{1,24}',label):
                    print('请用短英文标记本次事件')
                    continue
                current=pid()
                if current!=meta['pid']:
                    marks.writerow([shell('date +%s'),stamp(),'进程变化',focus(),current,''])
                    print('游戏进程已改变，本次采样停止。请保留日志。')
                    break
                front=focus()
                at=shell('date +%s.%3N')
                image=''
                if label not in ('enter','hot','home','lock','back','trip','finish','lift','stable','cold','temp'):
                    if not front:
                        print('游戏不在前台，不记录画面')
                        continue
                    shot=sp.run([*adb,'exec-out','screencap','-p'],check=True,capture_output=True,timeout=35).stdout
                    if focus() and shot.startswith(b'\x89PNG'):
                        image=f'{counter:04d}_{label}.png'
                        (folder/image).write_bytes(shot)
                marks.writerow([at,stamp(),label,front,current,image])
                mf.flush()
                sensor(folder,counter)
                counter+=1
                print('已记录',label)
        except (KeyboardInterrupt,EOFError):
            print('结束本次采样')
        finally:
            rec.terminate()
            rec.wait(timeout=15)
    data=analyse(folder)
    print('原始数据目录',folder)
    print('实际图形平台',data['platforms'],'缓存写入',len(data['cacheSaved']),'数据组',data['groups'])
    if not data['groups']:print('未采到漫游记录，不能据此验收性能')
if __name__=='__main__':main()
