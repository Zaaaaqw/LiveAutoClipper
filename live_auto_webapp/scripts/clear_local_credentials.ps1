[CmdletBinding()]
param(
    [string]$InstallRoot = "G:\LiveAutoClipper"
)

$ErrorActionPreference = "Stop"
$configPath = Join-Path $InstallRoot "DouyinLiveRecorder\config\config.ini"
$credentialPattern = '(?i)cookie|token|account|password|passwd|username|authorization|密钥|账号|密码|授权码'

if (Test-Path -LiteralPath $configPath) {
    $lines = Get-Content -LiteralPath $configPath -Encoding UTF8
    $clearedCount = 0
    $updatedLines = foreach ($line in $lines) {
        if ($line -match '^(\s*)([^#;][^=]*?)(\s*=\s*)(.*)$') {
            $key = $matches[2].Trim()
            if ($key -match $credentialPattern) {
                $clearedCount++
                "$($matches[1])$($matches[2])$($matches[3])"
                continue
            }
        }
        $line
    }
    Set-Content -LiteralPath $configPath -Value $updatedLines -Encoding UTF8
} else {
    $clearedCount = 0
    Write-Warning "Recorder config was not found: $configPath"
}

$licenseDir = Join-Path $env:APPDATA "LiveAutoClipper"
$licenseFiles = @(
    (Join-Path $licenseDir "activation.json"),
    (Join-Path $licenseDir "used_keys.json")
)
Remove-Item -LiteralPath $licenseFiles -Force -ErrorAction SilentlyContinue

$nonEmptyCount = 0
if (Test-Path -LiteralPath $configPath) {
    $nonEmptyCount = @(
        Get-Content -LiteralPath $configPath -Encoding UTF8 | ForEach-Object {
            if ($_ -match '^\s*([^#;][^=]*?)\s*=\s*(.+?)\s*$' -and
                $matches[1].Trim() -match $credentialPattern) {
                $matches[1].Trim()
            }
        }
    ).Count
}

[pscustomobject]@{
    ClearedCredentialFields   = $clearedCount
    NonEmptyCredentialFields = $nonEmptyCount
    ActivationFileExists     = Test-Path -LiteralPath $licenseFiles[0]
    UsedKeysFileExists       = Test-Path -LiteralPath $licenseFiles[1]
}

