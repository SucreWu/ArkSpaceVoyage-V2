param(
    [Parameter(Mandatory)][string]$Path,
    [string]$Engine=$env:UE_ROOT,
    [ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Tag="Analysis"
)
$ErrorActionPreference='Stop'
if (!$Engine) { $Engine='D:\Epic Games\UE_5.8' }
$trace=Get-Item -LiteralPath $Path
if (!$trace.Name.EndsWith('.utrace')) {throw "需要原始追踪文件"}
$dir=Join-Path $trace.DirectoryName $Tag
if (Test-Path -LiteralPath $dir) { throw "已存在分析目录，请指定新批次" }
$null=New-Item -ItemType Directory -Path $dir
$base=$dir.Replace('\','/')
$entries=@(
    "TimingInsights.ExportThreads $base/threads.csv",
    "TimingInsights.ExportTimers $base/timers.csv",
    "TimingInsights.ExportTimingEvents $base/events.csv -columns=ThreadId,TimerId,StartTime,EndTime,Depth -threads=GameThread,RenderThread*,RHIThread*,GPU*,*Submission* -timers=*"
)
[IO.File]::WriteAllLines("$dir\export.rsp",$entries,[Text.Encoding]::ASCII)
$exe="$Engine\Engine\Binaries\Win64\UnrealInsights.exe"
$argsList=@("-OpenTraceFile=""$($trace.FullName)""","-ABSLOG=""$dir\insights.log""","-AutoQuit","-NoUI","-unattended","-NoAnalytics","-ExecOnAnalysisCompleteCmd=""@=$base/export.rsp""")
$p=Start-Process -FilePath $exe -WorkingDirectory $dir -ArgumentList $argsList -WindowStyle Hidden -PassThru -Wait
if ($p.ExitCode -ne 0 -or !(Test-Path "$dir\events.csv")) { throw "跟踪导出失败，请检查 $dir\insights.log" }
Get-ChildItem -LiteralPath $dir -Filter *.csv|ForEach-Object { "$($_.Name) $($_.Length) 字节"; Get-Content $_.FullName -First 2 }
