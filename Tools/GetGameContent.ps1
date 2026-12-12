# 在已克隆的源码工程中补齐发行版资源。已有资源始终保留。
[CmdletBinding()]
param([string]$Archive)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$destination = Join-Path $root 'Content/Voyage'
if (Test-Path -LiteralPath $destination) {
    throw '本地已存在 Content/Voyage，为保护现有资源，已停止。请在新的源码目录中运行。'
}

$fileName = 'ArkSpaceVoyage-0.1.0-UE5.8.zip'
$baseUrl = 'https://github.com/SucreWu/ArkSpaceVoyage-V2/releases/download/v0.1.0'
$stage = Join-Path $root "Saved/Downloads/$([guid]::NewGuid().ToString('N'))"
if (!$Archive) {
    New-Item -ItemType Directory -Path $stage -Force | Out-Null
    $Archive = Join-Path $stage $fileName
    Write-Host "正在下载 36 站工程包到 $Archive"
    $ProgressPreference = 'SilentlyContinue'
    Invoke-WebRequest -Uri "$baseUrl/$fileName" -OutFile $Archive
}
$Archive = (Resolve-Path -LiteralPath $Archive).Path
$expected = 'bd604d76853afa90d2cf2e8eec656a6ad1fa0404f04dc6875f35fdd5665493b0'
if ((Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash -ne $expected) {
    throw "工程包的 SHA-256 校验失败。请在 v0.1.0 发布页重新下载 $fileName。"
}

# 只提取已校验发行包的运行资源，在同一卷准备好整个目录后再移入工程。
$zip = [IO.Compression.ZipFile]::OpenRead($Archive)
$prefix = 'Content/Voyage/'
$staged = Join-Path $stage 'Voyage'
try {
    $count = 0
    foreach ($entry in $zip.Entries) {
        if (!$entry.FullName.StartsWith($prefix, [StringComparison]::Ordinal)) {
            continue
        }
        $relative = $entry.FullName.Substring($prefix.Length)
        if ($relative -notmatch '^[^:\\]+[.](uasset|umap|stars)$' -or $relative -match '(^|/)([.]{1,2})?(/|$)') {
            throw "包内资源路径无效 $relative"
        }
        $target = Join-Path $staged $relative
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target, $false)
        $count++
    }
} finally {
    $zip.Dispose()
}
if ($count -ne 1592 -or !(Test-Path -LiteralPath (Join-Path $staged 'Maps/E04_Mooring.umap'))) {
    throw "本次读取到 $count 个资源，未通过完整性检查。"
}
[IO.Directory]::CreateDirectory((Split-Path -Parent $destination)) | Out-Null
[IO.Directory]::Move($staged, $destination)
Write-Host "已安装 36 站资源，共 $count 个文件。可运行 ./Tools/BuildEditor.ps1 编译编辑器模块。"
