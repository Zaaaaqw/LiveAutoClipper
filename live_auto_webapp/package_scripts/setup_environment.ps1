param(
  [switch]$ValidateOnly
)

$ErrorActionPreference = "Stop"
$OutputEncoding = [Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$SetupVersion = "3"
$root = Split-Path -Parent $PSScriptRoot
$runtimePython = Join-Path $root "runtime\python\python.exe"
$ffmpeg = Join-Path $root "tools\ffmpeg\ffmpeg.exe"
$ffprobe = Join-Path $root "tools\ffmpeg\ffprobe.exe"
$mirror = "https://mirrors.aliyun.com/pypi/simple/"
$official = "https://pypi.org/simple/"
$readyMarker = Join-Path $root "runtime\environment.ready"
$cacheBase = if ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA "LiveAutoClipper\pip-cache" } else { Join-Path $root "runtime\pip-cache" }
$setupLog = Join-Path $root "logs\setup_environment.log"

New-Item -ItemType Directory -Force -Path $cacheBase,(Split-Path -Parent $setupLog) | Out-Null
try { Start-Transcript -Path $setupLog -Append | Out-Null } catch {}

function Write-SetupProgress([int]$Percent, [string]$Message) {
  Write-Output "PROGRESS:$Percent`:$Message"
}

function Assert-LastExitCode([string]$Message) {
  if ($LASTEXITCODE -ne 0) {
    throw "$Message (exit code $LASTEXITCODE)"
  }
}

function Invoke-PipInstall([string]$Python, [string[]]$Arguments) {
  $common = @(
    "--cache-dir", $cacheBase,
    "--disable-pip-version-check",
    "--prefer-binary",
    "--retries", "6",
    "--timeout", "90"
  )
  foreach ($source in @($mirror, $official)) {
    for ($attempt = 1; $attempt -le 3; $attempt++) {
      Write-Output "依赖安装源：$source，尝试 $attempt/3。已下载文件会保留在缓存中。"
      & $Python -m pip install --index-url $source @common @Arguments
      if ($LASTEXITCODE -eq 0) { return }
      Start-Sleep -Seconds ([Math]::Min(12, $attempt * 3))
    }
    Write-Output "当前镜像连续失败，正在切换备用源。"
  }
  throw "依赖安装失败。缓存已保留，可在软件中点击重试继续。"
}

function Ensure-Venv([string]$ProjectName, [string]$ProjectDir, [string]$Requirements, [string]$Marker, [int]$CreateProgress, [int]$InstallProgress, [int]$CompleteProgress, [string[]]$SmokeImports, [string[]]$ExtraPipArguments) {
  $venv = Join-Path $ProjectDir ".venv"
  $python = Join-Path $venv "Scripts\python.exe"
  if ((Test-Path -LiteralPath $Marker) -and ((Get-Content -LiteralPath $Marker -Raw).Trim() -eq $SetupVersion) -and (Test-Path -LiteralPath $python)) {
    Write-Output "$ProjectName 环境已就绪，跳过重复安装。"
    return
  }

  Write-SetupProgress $CreateProgress "正在创建 $ProjectName Python 环境"
  if (-not (Test-Path -LiteralPath $python)) {
    & $runtimePython -m venv $venv
    Assert-LastExitCode "创建 $ProjectName 虚拟环境失败"
  }

  & $python -m pip --version
  if ($LASTEXITCODE -ne 0) {
    & $python -m ensurepip --upgrade
    Assert-LastExitCode "修复 $ProjectName pip 失败"
  }

  Write-SetupProgress $InstallProgress "正在下载并安装 $ProjectName 依赖"
  Invoke-PipInstall $python @("--upgrade", "pip<26")
  $downloadProgress = [Math]::Floor(($InstallProgress + $CompleteProgress) / 2)
  Write-SetupProgress $downloadProgress "正在安装 $ProjectName 核心依赖"
  $installArgs = @("-r", $Requirements) + $ExtraPipArguments
  Invoke-PipInstall $python $installArgs

  Write-SetupProgress ($CompleteProgress - 2) "正在检查 $ProjectName 依赖"
  $imports = $SmokeImports -join ","
  & $python -c "import $imports; print('dependency check passed')"
  Assert-LastExitCode "$ProjectName 依赖检查失败"
  & $python -m pip check
  Assert-LastExitCode "$ProjectName 依赖存在版本冲突"
  [IO.File]::WriteAllText($Marker, $SetupVersion, [Text.UTF8Encoding]::new($false))
  Write-SetupProgress $CompleteProgress "$ProjectName 环境安装完成"
}

Write-SetupProgress 2 "正在检查内置运行时"
foreach ($required in @($runtimePython, $ffmpeg, $ffprobe)) {
  if (-not (Test-Path -LiteralPath $required)) {
    throw "缺少内置运行文件：$required"
  }
}

& $runtimePython --version
Assert-LastExitCode "内置 Python 无法运行"
& $ffmpeg -version | Select-Object -First 1
Assert-LastExitCode "内置 FFmpeg 无法运行"

$driveRoot = [IO.Path]::GetPathRoot($root)
if ($driveRoot) {
  $drive = [IO.DriveInfo]::new($driveRoot)
  $freeGB = [Math]::Round($drive.AvailableFreeSpace / 1GB, 1)
  Write-Output "安装盘可用空间：$freeGB GB"
  if ($drive.AvailableFreeSpace -lt 6GB) {
    throw "可用空间不足 6 GB。请清理磁盘或重新选择安装位置。"
  }
}

if ($ValidateOnly) {
  Write-SetupProgress 100 "内置运行时检查通过"
  try { Stop-Transcript | Out-Null } catch {}
  exit 0
}

Remove-Item -LiteralPath $readyMarker -Force -ErrorAction SilentlyContinue
$recorder = Join-Path $root "DouyinLiveRecorder"
$funclip = Join-Path $root "FunClip"
$recorderRequirements = Join-Path $recorder "requirements.txt"
$funclipRequirements = Join-Path $PSScriptRoot "funclip_runtime_requirements.txt"
$constraints = Join-Path $PSScriptRoot "funclip_constraints.txt"
$recorderConstraints = Join-Path $PSScriptRoot "recorder_constraints.txt"

foreach ($required in @($recorderRequirements, $funclipRequirements, $constraints, $recorderConstraints)) {
  if (-not (Test-Path -LiteralPath $required)) {
    throw "缺少依赖清单：$required"
  }
}

New-Item -ItemType Directory -Force -Path (Join-Path $root "runtime") | Out-Null
$recorderMarker = Join-Path $recorder ".setup_complete"
$funclipMarker = Join-Path $funclip ".setup_complete"

Ensure-Venv -ProjectName "直播录制器" -ProjectDir $recorder -Requirements $recorderRequirements -Marker $recorderMarker -CreateProgress 8 -InstallProgress 16 -CompleteProgress 35 -SmokeImports @("requests", "httpx", "Crypto", "loguru") -ExtraPipArguments @("-c", $recorderConstraints)
Ensure-Venv -ProjectName "FunClip" -ProjectDir $funclip -Requirements $funclipRequirements -Marker $funclipMarker -CreateProgress 40 -InstallProgress 48 -CompleteProgress 94 -SmokeImports @("funasr", "torch", "modelscope", "librosa", "moviepy") -ExtraPipArguments @("-c", $constraints)

Write-SetupProgress 96 "正在写入环境状态"
[IO.File]::WriteAllText($readyMarker, $SetupVersion, [Text.UTF8Encoding]::new($false))
Write-SetupProgress 100 "运行环境安装完成"
try { Stop-Transcript | Out-Null } catch {}






