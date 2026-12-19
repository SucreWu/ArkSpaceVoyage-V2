"""隔离的 Blender 出图队列，按任务保留原图和中文进度。单个任务异常时停止后续命令。"""
from pathlib import Path
import subprocess,sys,json,datetime,os
src=Path(__file__).resolve().parent
out=src.parents[4]/'Saved/Cabin/SuspendedCity'/src.name
def brief(txt):
    print(datetime.datetime.now().isoformat(timespec='seconds'),txt,flush=True)
def single(exe,source,job,log):
    if not source.is_file():raise FileNotFoundError(source)
    sc=src/(job[0]+'.py')
    cmd=[exe,'--background','--factory-startup','--disable-autoexec',str(source),'--python-exit-code','1','--python',str(sc),'--',*job[1:]]
    brief('开始 '+' '.join(job))
    p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf8',errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    for line in p.stdout:
        if line.startswith('Fra:') or line.startswith('Info:'):continue
        log.write(line)
        if '逐帧出图' in line or '原幅出图' in line:log.flush()
    log.flush()
    if p.wait()!=0:raise RuntimeError('后台制作中止，请查看 '+log.name)
    brief('完成 '+job[1])
if __name__=='__main__':
    exe,file,name,*listings=sys.argv[1:]
    with (out/(name+'.log')).open('x',encoding='utf8') as f:
        for job in listings:single(exe,src/(file+'.blend'),job.split(),f)
