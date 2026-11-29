# yang - runs YANG, then cd to the directory it ended in (PowerShell)
$cdFile = Join-Path $env:TEMP ("dosutil_cd_" + [guid]::NewGuid().ToString("N") + ".txt")
& python (Join-Path $PSScriptRoot "yang.py") --cdfile $cdFile --cdenc utf8 @args
if (Test-Path -LiteralPath $cdFile) {
    $dir = (Get-Content -LiteralPath $cdFile -Encoding UTF8 -Raw)
    Remove-Item -LiteralPath $cdFile -ErrorAction SilentlyContinue
    if ($dir) { Set-Location -LiteralPath $dir.Trim() }
}
