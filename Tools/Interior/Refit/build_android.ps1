# 在 D 盘新目录构建单包开发版。此脚本不连接设备，不卸载、不安装游戏。
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9_]+$')][string]$Tag,
    [ValidatePattern('^[a-zA-Z0-9_]+$')][string]$GeometryBase,
    [string]$Engine=$env:UE_ROOT,
    [string]$Player="D:\program\game\Unity\6000.6.10f1\Editor\Data\PlaybackEngines\AndroidPlayer",
    [string]$Java="D:\program\openjdk-21.0.2",
    [string]$HostSDK="D:\UE5-Projects\v012\D07Block\HostSDK",
    [string]$Work="D:\UE5-Projects\v015_Refit02"
)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
if (!$Engine){$Engine="D:\Epic Games\UE_5.8"}
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$dir=Join-Path $Work $Tag
$game="$dir\G"
$repoEditor="$root\Binaries\Win64\UnrealEditor-ArkSpaceVoyage.dll"
if (Test-Path -LiteralPath $dir){throw "构建批次不可覆盖，请使用新批次名"}
if ((Get-ChildItem -LiteralPath "$root\Content\Voyage\Interior\Hydroponics" -Filter "*.uasset").Count -ne 10) {throw "样板资产清单不符"}
if ((Get-ChildItem -LiteralPath "$root\Source\ArkSpaceVoyage\Private" -File | Where-Object {$_.LastWriteTime -gt (Get-Item $repoEditor).LastWriteTime}).Count -gt 0) {throw "需先重建编辑器模块"}
$env:UE_SDKS_ROOT=(Resolve-Path $HostSDK).Path
$env:ANDROID_HOME=(Resolve-Path "$Player\SDK").Path
$env:ANDROID_SDK_ROOT=$env:ANDROID_HOME
$env:NDK_ROOT=(Resolve-Path "$Player\NDK").Path
$env:NDKROOT=$env:NDK_ROOT
$env:JAVA_HOME=(Resolve-Path $Java).Path
$env:Path="$env:JAVA_HOME\bin;$env:ANDROID_HOME\platform-tools;$env:Path"
$prop=Get-Content "$env:NDK_ROOT\source.properties" -Encoding UTF8 |Where-Object {$_ -match '^Pkg.Revision'}
if($prop -notmatch '^Pkg.Revision\s*=\s*(\d+\.\d+\.\d+)\s*$'){throw '未能核对 NDK 版本'}
$ndk=$Matches[1]
$env:GRADLE_OPTS="-Dorg.gradle.workers.max=2 -Dorg.gradle.project.NDK_VERSION=$ndk -Dorg.gradle.daemon=false"
$env:PYTHONUTF8="1"
$env:PYTHONDONTWRITEBYTECODE="1"
$cookFlags=@('-cook','-stage')
if($GeometryBase){
    $parent=Join-Path $Work $GeometryBase
    $prev=Get-Content -LiteralPath "$parent\构建.json" -Raw -Encoding utf8|ConvertFrom-Json
    $signature=Get-Content -LiteralPath "$parent\Check\样板校验.json" -Raw -Encoding utf8|ConvertFrom-Json
    $state=Import-Csv "$parent\Check\输入快照.csv" -Encoding utf8
    $game=Join-Path $parent 'G'
    if ($prev.工程 -ne "$game\ArkSpaceVoyage.uproject" -or $prev.退出码 -ne 0 -or $prev.SHA256 -ne $signature.摘要 -or $prev.NDK -ne $ndk -or
        !(Test-Path "$game\Saved\StagedBuilds\Android_ASTC.obb") -or !(Test-Path "$game\Saved\StagedBuilds\Android_ASTC\ArkSpaceVoyage\Content\Paks\ArkSpaceVoyage-Android_ASTC.ucas")) {
        throw '上一批次原生输入、资源容器或构建信息不完整，请使用完整构建'
    }
    if ((Get-Item -LiteralPath $game).Attributes -band [IO.FileAttributes]::ReparsePoint) {throw '只允许使用独立构建临时目录'}
    if ((Get-FileHash "$game\ArkSpaceVoyage.uproject").Hash -ne (Get-FileHash "$root\ArkSpaceVoyage.uproject").Hash) {throw '工程定义变更，请用完整构建'}
    $target='Source\ArkSpaceVoyage\Private\ArkAnnex.cpp'
    $changed=@()
    foreach($line in $state){
        $filename=$line.文件
        if($filename -notmatch '^(?:Source|Config|Content\\Voyage\\Interior\\Hydroponics)\\' -or $filename.Contains('..')){throw '输入清单路径异常'}
        if((Get-FileHash -LiteralPath "$game\$filename").Hash -ne $line.SHA256){throw "上一构建临时副本已改变 $filename"}
        if((Get-FileHash -LiteralPath "$root\$filename").Hash -ne $line.SHA256){$changed+=$filename}
    }
    if($changed.Count -ne 1 -or $changed[0] -ne $target){throw '仅允许生态室立柱几何一处修改，其他情况请使用完整构建'}
    $current=@(Get-ChildItem "$root\Config","$root\Source","$root\Content\Voyage\Interior\Hydroponics" -File -Recurse)
    if ($current.Count -ne $state.Count){throw '输入文件数量有变化，需重烹饪'}
    $cookFlags=@('-skipcook','-skipstage')
}
$null=New-Item -ItemType Directory -Path "$dir\Temp","$dir\Check"
if(!$GeometryBase){$null=New-Item -ItemType Directory -Path "$game\Binaries\Win64"}
$env:TEMP="$dir\Temp"
$env:TMP=$env:TEMP
$start=Get-Date
if($GeometryBase){
    # 前一批的归档包、签名和检查资料保留，仅在其专用的 G 构建副本内增量重新编译。
    Copy-Item -LiteralPath "$game\$target" -Destination "$dir\Check\原装架.cpp"
    Copy-Item -LiteralPath "$root\$target" -Destination "$game\$target"
}else{
    Copy-Item -LiteralPath "$root\ArkSpaceVoyage.uproject" -Destination $game
    foreach($folder in 'Config','Source','Content') {
        Copy-Item -LiteralPath "$root\$folder" -Recurse -Destination $game
    }
}
foreach($name in 'ArkSpaceVoyageEditor.target','UnrealEditor-ArkSpaceVoyage.dll','UnrealEditor-ArkSpaceVoyage.pdb','UnrealEditor.modules') {
    Copy-Item -LiteralPath "$root\Binaries\Win64\$name" -Destination "$game\Binaries\Win64"
}
$info=[ordered]@{开始=$start.ToString("o");工程="$game\ArkSpaceVoyage.uproject";模式="Development";架构="arm64";贴图="ASTC";NDK=$ndk;编辑器=(Get-FileHash $repoEditor).Hash;包体预算=976539487}
if($GeometryBase){$info.复用构建=$GeometryBase;$info.更新源码=$target}
$info|ConvertTo-Json|Set-Content "$dir\构建.json" -Encoding utf8
$watch=@('Config','Source','Content\Voyage\Interior\Hydroponics')
$hashes=foreach($group in $watch) {
    foreach($file in (Get-ChildItem "$game\$group" -Recurse -File)) {
        $rel=$file.FullName.Substring($game.Length+1)
        $sum=(Get-FileHash $file.FullName).Hash
        if ($sum -ne (Get-FileHash "$root\$rel").Hash) {throw "副本与开发工程不一致 $rel"}
        [pscustomobject]@{文件=$rel;SHA256=$sum}
    }
}
$hashes|Export-Csv -Path "$dir\Check\输入快照.csv" -Encoding utf8BOM
$options='-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=22 -ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreadsDuringGame=22 -ini:Engine:[DevOptions.Shaders]:PercentageUnusedShaderCompilingThreads=91 -NoAnalytics'
& "$Engine\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$game\ArkSpaceVoyage.uproject" -platform=Android -clientarchitecture=arm64 -cookflavor=ASTC -clientconfig=Development -skipbuildeditor -build @cookFlags -pak -package -archive "-archivedirectory=$dir\Archive" -unattended -nop4 -utf8output "-ubtargs=-WaitMutex -MaxParallelActions=2 -NoUBA" "-AdditionalCookerOptions=$options" *> "$dir\Android.log"
$rc=$LASTEXITCODE
Get-Content "$dir\Android.log" -Encoding utf8 -Tail 8
$info.结束=(Get-Date).ToString("o")
$info.退出码=$rc
$info|ConvertTo-Json|Set-Content "$dir\构建.json" -Encoding utf8
if ($rc -ne 0){throw "烹饪或打包失败，详见 $dir\Android.log"}
$package=@(Get-ChildItem "$dir\Archive" -File -Recurse -Filter '*.apk')
if ($package.Count -ne 1){ throw "预期单 APK，实际 $($package.Count)" }
if ($package[0].Length -gt $info.包体预算){ throw "包体超预算" }
$info.安装包=$package[0].FullName
$info.包字节=$package[0].Length
$info.SHA256=(Get-FileHash $info.安装包).Hash
if($GeometryBase -and ($info.SHA256 -eq $prev.SHA256 -or !(Select-String -LiteralPath "$dir\Android.log" -Pattern 'Compile.*ArkAnnex.cpp'))){throw '未发现新原生代码编译或新包未发生变化'}
$info|ConvertTo-Json|Set-Content "$dir\构建.json" -Encoding utf8
& "$Engine\Engine\Binaries\ThirdParty\Python3\Win64\python.exe" -X utf8 "$root\Tools\M0\verify_android_package.py" $info.安装包 --engine $Engine *> "$dir\Check\M0.log"
$rc=$LASTEXITCODE
Get-Content "$dir\Check\M0.log" -Encoding utf8 -Tail 7
if ($rc -ne 0) {throw "安卓包回读校验失败"}
$info
