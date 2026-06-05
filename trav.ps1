$ErrorActionPreference = "Stop"

$cwdFile = [System.IO.Path]::GetTempFileName()
$script = Join-Path $PSScriptRoot "trav.py"
$travExit = 0
$restoreNativePreference = $false
$oldNativePreference = $null

try {
    $nativePreference = Get-Variable -Name PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue
    if ($nativePreference) {
        $oldNativePreference = $PSNativeCommandUseErrorActionPreference
        $PSNativeCommandUseErrorActionPreference = $false
        $restoreNativePreference = $true
    }

    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        & py -3 $script --write-cwd $cwdFile @args
    } else {
        & python $script --write-cwd $cwdFile @args
    }
    $travExit = $LASTEXITCODE

    if (Test-Path -LiteralPath $cwdFile) {
        $content = Get-Content -LiteralPath $cwdFile -Raw
        $target = if ($null -eq $content) { "" } else { $content.Trim() }
        if ($target -and (Test-Path -LiteralPath $target -PathType Container)) {
            Set-Location -LiteralPath $target
        }
    }
} finally {
    if ($restoreNativePreference) {
        $PSNativeCommandUseErrorActionPreference = $oldNativePreference
    }
    if (Test-Path -LiteralPath $cwdFile) {
        Remove-Item -LiteralPath $cwdFile -Force
    }
}

$global:LASTEXITCODE = $travExit
