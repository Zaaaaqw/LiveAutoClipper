$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$project = Join-Path $root "DouyinLiveRecorder"
$python = Join-Path $project ".venv\Scripts\python.exe"
$outLog = Join-Path $root "logs\recorder.out.log"
$errLog = Join-Path $root "logs\recorder.err.log"
$pidFile = Join-Path $root "recorder.pid"
$sessionFile = Join-Path $root "recording_session_start.txt"
$recordsDir = Join-Path $root "records"
$configPath = Join-Path $project "config\config.ini"

New-Item -ItemType Directory -Force -Path (Join-Path $root "logs") | Out-Null
New-Item -ItemType Directory -Force -Path $recordsDir | Out-Null

if (Test-Path -LiteralPath $configPath) {
  $configText = [IO.File]::ReadAllText($configPath, [Text.Encoding]::UTF8)
  $escapedRecordsDir = $recordsDir.Replace('$', '$$')
  $configText = [Text.RegularExpressions.Regex]::Replace(
    $configText,
    '(?m)^直播保存路径\(不填则默认\)\s*=.*$',
    "直播保存路径(不填则默认) = $escapedRecordsDir"
  )
  [IO.File]::WriteAllText($configPath, $configText, [Text.UTF8Encoding]::new($false))
}

if (-not (Test-Path $python)) {
  throw "Recorder python not found: $python"
}

if (Test-Path $pidFile) {
  $pidText = (Get-Content $pidFile -Raw).Trim()
  if ($pidText) {
    Stop-Process -Id ([int]$pidText) -Force -ErrorAction SilentlyContinue
    Write-Host "Stopped previous recorder. PID=$pidText"
  }
  Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}

Get-CimInstance Win32_Process |
  Where-Object {
    $_.CommandLine -and $_.Name -like "python*" -and
    $_.CommandLine.IndexOf($project, [StringComparison]::OrdinalIgnoreCase) -ge 0
  } |
  ForEach-Object {
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    Write-Host "Stopped residual recorder process. PID=$($_.ProcessId)"
  }

Get-CimInstance Win32_Process |
  Where-Object {
    $_.Name -like "ffmpeg*" -and
    $_.CommandLine -and
    $_.CommandLine.Replace("/", "\").IndexOf($recordsDir, [StringComparison]::OrdinalIgnoreCase) -ge 0
  } |
  ForEach-Object {
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    Write-Host "Stopped residual ffmpeg process. PID=$($_.ProcessId)"
  }

Set-Content -Path $sessionFile -Value (Get-Date).ToString("o") -Encoding ASCII
Remove-Item -LiteralPath $outLog,$errLog -Force -ErrorAction SilentlyContinue

$p = Start-Process -FilePath $python -ArgumentList "main.py" -WorkingDirectory $project -RedirectStandardOutput $outLog -RedirectStandardError $errLog -WindowStyle Hidden -PassThru
$null = $p.Handle
Write-Host "DouyinLiveRecorder process created. PID=$($p.Id)"
Write-Host "Checking recorder startup for 12 seconds..."

for ($second = 1; $second -le 12; $second++) {
  Start-Sleep -Seconds 1
  $p.Refresh()
  if ($p.HasExited) {
    [void]$p.WaitForExit()
    $exitCode = $p.ExitCode
    Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
    $details = New-Object System.Collections.Generic.List[string]
    if (Test-Path -LiteralPath $errLog) {
      $tail = Get-Content -LiteralPath $errLog -Tail 40 -Encoding UTF8 -ErrorAction SilentlyContinue
      if ($tail) {
        $details.Add("recorder.err.log:")
        $details.AddRange([string[]]$tail)
      }
    }
    if (Test-Path -LiteralPath $outLog) {
      $tail = Get-Content -LiteralPath $outLog -Tail 40 -Encoding UTF8 -ErrorAction SilentlyContinue
      if ($tail) {
        $details.Add("recorder.out.log:")
        $details.AddRange([string[]]$tail)
      }
    }
    $detailText = if ($details.Count) { "`n" + ($details -join "`n") } else { "`n录制器没有输出启动日志。" }
    throw "录制器启动后立即退出，退出码：$exitCode。$detailText"
  }
}

Set-Content -Path $pidFile -Value $p.Id -Encoding ASCII
Write-Host "DouyinLiveRecorder startup check passed. PID=$($p.Id)"
Write-Host "Stdout: $outLog"
Write-Host "Stderr: $errLog"


