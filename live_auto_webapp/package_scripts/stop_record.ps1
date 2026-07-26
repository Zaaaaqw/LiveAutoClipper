$root = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $root "recorder.pid"
$project = Join-Path $root "DouyinLiveRecorder"
$recordsDir = Join-Path $root "records"

if (Test-Path $pidFile) {
  $pidText = (Get-Content $pidFile -Raw).Trim()
  if ($pidText) {
    Stop-Process -Id ([int]$pidText) -Force -ErrorAction SilentlyContinue
    Write-Host "Recorder stopped. PID=$pidText"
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
    Write-Host "Stopped residual Python process. PID=$($_.ProcessId)"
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


