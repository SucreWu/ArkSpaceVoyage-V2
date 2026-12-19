# 使用本机已经编译的同版 UE 工程单独试玩。只向新建的 Saved 子目录写入试玩记录。
[CmdletBinding()]
param(
    [switch]$Original,
    [switch]$Check,
    [string]$ProjectDir=(Resolve-Path "$PSScriptRoot\..\..\..").Path,
    [string]$Engine=$env:UE_ROOT
)
$ErrorActionPreference='Stop'
if (!$Engine) { $Engine='D:\Epic Games\UE_5.8' }
# 仅把本工程已存在的资产注册缓存复制到专用目录。由引擎按原规则重查有变动的资产，不共享配置或用户目录。
function Get-RefitAssetOptions([string]$SourceRoot,[string]$PrivateRoot) {
    $source="$SourceRoot\Intermediate\CachedAssetRegistry"
    $ref="$source\CachedAssetRegistry_0.ref"
    if(!(Test-Path -LiteralPath $ref -PathType Leaf)){return}
    $file=([IO.File]::ReadAllText($ref)).Trim()
    if ($file -notmatch '^CachedAssetRegistry_0_[0-9a-fA-F]{32}\.bin$' -or !(Test-Path -LiteralPath "$source\$file" -PathType Leaf)){return}
    $folder=Join-Path $PrivateRoot ([IO.Path]::GetFileNameWithoutExtension($file))
    $copy="$folder\CachedAssetRegistry"
    $data="$copy\$file"
    $link="$copy\CachedAssetRegistry_0.ref"
    if(!(Test-Path -LiteralPath $folder)){
        $null=[IO.Directory]::CreateDirectory($copy)
        [IO.File]::Copy("$source\$file",$data,$false)
        [IO.File]::WriteAllText($link,$file,[Text.UTF8Encoding]::new($false))
    }
    if((Test-Path -LiteralPath $link -PathType Leaf) -and (Test-Path -LiteralPath $data -PathType Leaf) -and
       ([IO.File]::ReadAllText($link)).Trim() -eq $file -and
       (Get-Item -LiteralPath $data).Length -eq (Get-Item -LiteralPath "$source\$file").Length) {
        "-AssetRegistryCacheRootFolder=$($folder.Replace('\','/'))/"
        '-NoAssetRegistryCacheWrite'
        '-NoAssetRegistryDiscoveryCache'
    }
}
$game=(Resolve-Path -LiteralPath $ProjectDir).Path
$project="$game\ArkSpaceVoyage.uproject"
$entry="$game\Tools\Interior\Refit\verify_ports.py"
$program=if($Check){"$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"}else{"$Engine\Engine\Binaries\Win64\UnrealEditor.exe"}
foreach($file in $program,$project,$entry,"$game\Binaries\Win64\UnrealEditor-ArkSpaceVoyage.dll"){
    if(!(Test-Path -LiteralPath $file -PathType Leaf)){throw "缺少 $file。请用已编译的 UE 5.8.4 工程试玩。"}
}
if($game.Contains("'") -or $game.Contains('"')){throw '工程路径中含有脚本不能使用的引号。'}
if((Get-ChildItem -LiteralPath "$game\Content\Voyage\Interior\Hydroponics" -Filter '*.uasset').Count -ne 10){
    throw '请先核对齐全的 D08 资产再试玩。'
}
$mode=if($Check){'visitCheck'}else{'visit'}
$selection=if($Original){'原景'}else{'首样'}
$tag=(Get-Date -Format 'yyyyMMdd_HHmmss_fff')+'_'+(New-Guid).ToString('N').Substring(0,6)
$dir="$game\Saved\Cabin\SuspendedCity\v015_Refit02\Desktop\$tag"
if(Test-Path -LiteralPath $dir){ throw "保留目录 $dir" }
$null=New-Item -ItemType Directory -Path "$dir\User"
$previous=@{}
try{
    # 使用保守的摇杆减速距离。试玩按实时渲染，不锁定成取证用的固定步长。
    $vars=@{ARK_REFIT_OUT=$dir.Replace('\','/');ARK_REFIT_CELL=[int](!$Original);ARK_REFIT_MODE=$mode;ARK_REFIT_FPS=12}
    foreach($name in $vars.Keys){
        $previous[$name]=[Environment]::GetEnvironmentVariable($name,'Process')
        [Environment]::SetEnvironmentVariable($name,$vars[$name],'Process')
    }
    $argsUE=@($project,'/Game/Voyage/Maps/E04_Mooring','-game','-windowed','-ForceRes','-ResX=1280','-ResY=720',
        '-d3d11','-featureleveles31','-NoSplash','-NoLiveCoding','-NoP4','-NoAnalytics','-EnablePlugins=PythonScriptPlugin',
        "-UserDir=$env:ARK_REFIT_OUT/User/","-abslog=$env:ARK_REFIT_OUT/run.log",'-UTF8Output',
        "-ExecCmds=py import runpy; runpy.run_path('$($entry.Replace('\','/'))')")
    $argsUE+=@(Get-RefitAssetOptions $game "$game\Saved\Cabin\SuspendedCity\v015_Refit02\DesktopCache")
    Write-Output "启动层界 D08 $selection。先等待走到水培架，镜头停下后再移动。试玩记录位于 $dir"
    if($Check){
        $argsUE+=@('-RenderOffScreen','-NoSound','-unattended','-NoCrashDialog','-Seconds=620','-stdout','-FullStdOutLogOutput')
        & $program @argsUE *> "$dir\控制台.log"
        if($LASTEXITCODE -ne 0){throw "桌面试玩检查进程异常，请查看 $dir\run.log"}
        $evidence=Get-Content "$dir\取证.json" -Encoding utf8 -Raw|ConvertFrom-Json
        if(!$evidence.通过 -or $evidence.模式 -ne 'visitCheck' -or !$evidence.移交 -or $evidence.换乘.Count -ne 2){
            throw "桌面试玩检查未通过 $($evidence.错误)"
        }
        Write-Output "已确认到达、转向、后续行走与返回。检查项共 $($evidence.检查.Count) 条。"
    }else{
        & $program @argsUE
    }
}finally{
    foreach($name in $previous.Keys){
        [Environment]::SetEnvironmentVariable($name,$previous[$name],'Process')
    }
}
