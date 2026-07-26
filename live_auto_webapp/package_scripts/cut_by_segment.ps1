param(
  [Parameter(Mandatory=$true)][int]$StartIndex,
  [Parameter(Mandatory=$false)][int]$EndIndex = $StartIndex
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$csvPath = Join-Path $root "transcripts\latest_segments.csv"
if (-not (Test-Path $csvPath)) {
  throw "Segments file not found: $csvPath. Run transcribe_latest.ps1 first."
}
$segments = Import-Csv -Path $csvPath
$startRow = $segments | Where-Object { [int]$_.index -eq $StartIndex } | Select-Object -First 1
$endRow = $segments | Where-Object { [int]$_.index -eq $EndIndex } | Select-Object -First 1
if (-not $startRow) { throw "Start segment not found: $StartIndex" }
if (-not $endRow) { throw "End segment not found: $EndIndex" }
Write-Host "Cutting segment $StartIndex to $EndIndex"
Write-Host "Start: $($startRow.start)"
Write-Host "End: $($endRow.end)"
Write-Host "Text:"
($segments | Where-Object { [int]$_.index -ge $StartIndex -and [int]$_.index -le $EndIndex } | ForEach-Object { "[$($_.index)] $($_.text)" }) -join "`n" | Write-Host
& (Join-Path $root "scripts\cut_clip.ps1") -Start $startRow.start -End $endRow.end



