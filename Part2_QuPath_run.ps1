# =============================================================================
# Part2_QuPath_run.ps1
# Purpose : Run the QuPath scripts written by Part 1 on TRPM4 Fig 2 and Fig 4
#           (positive cell detection in each analysis region)
# Usage   : powershell -ExecutionPolicy Bypass -File .\Part2_QuPath_run.ps1
#           optional: -QuPathExe "C:\path\to\QuPath-x.y.z (console).exe"
# Outputs : Part2_QuPath\Part2_QuPath_Fig2_cells.tsv, _panels.tsv, _cells_qupath.tsv
#           Part2_QuPath\Part2_QuPath_Fig4_cells.tsv, _panels.tsv, _cells_qupath.tsv
#           Part2_QuPath\Part2_QuPath_log.txt
# =============================================================================
param([string]$QuPathExe = "")

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$out  = Join-Path $root "Part2_QuPath"
$log  = Join-Path $out "Part2_QuPath_log.txt"
Set-Content -Path $log -Value "Part2_QuPath_run.ps1  $(Get-Date -Format 'yyyy-MM-dd HH:mm')" -Encoding UTF8

function Log([string]$m) { Write-Host $m; Add-Content -Path $log -Value $m -Encoding UTF8 }

# ---------------------------------------------------------------- find QuPath
if ($QuPathExe -eq "") {
    $exe = Get-ChildItem -Path $env:LOCALAPPDATA, $env:ProgramFiles -Directory -Filter "QuPath*" -ErrorAction SilentlyContinue |
           ForEach-Object { Get-ChildItem -Path $_.FullName -Filter "*console*.exe" -ErrorAction SilentlyContinue } |
           Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($exe) { $QuPathExe = $exe.FullName }
}
if ($QuPathExe -eq "" -or -not (Test-Path $QuPathExe)) {
    Log "[FAIL] GR-P2-00: QuPath console .exe not found under AppData\Local or Program Files. Rerun with -QuPathExe."
    exit 1
}
Log "[PASS] GR-P2-00: QuPath console found: $QuPathExe"

# ---------------------------------------------------------------- run
foreach ($tag in "Fig2", "Fig4") {
    $img = Join-Path $root "images\TRPM4_$tag.tif"
    $scr = Join-Path $out "Part2_QuPath_$tag.groovy"
    foreach ($f in @($img, $scr)) {
        if (-not (Test-Path $f)) { Log "[FAIL] GR-P2-00: missing $f (run Part 1 first)"; exit 1 }
    }
    Get-ChildItem -Path $out -Filter "Part2_QuPath_${tag}_*.tsv" -ErrorAction SilentlyContinue | Remove-Item
    Log "---- $tag ----"
    & $QuPathExe script -i $img $scr 2>&1 | ForEach-Object { Log "$_" }
    $cells = Join-Path $out "Part2_QuPath_${tag}_cells.tsv"
    if (-not (Test-Path $cells)) {
        Log "[FAIL] GR-P2-06: $tag cell table was not written; see the QuPath messages above"
        exit 1
    }
    $n = (Get-Content $cells | Measure-Object -Line).Lines - 1
    Log "[PASS] GR-P2-06: $tag cell table written ($n cells)"
}
Log "Done. Next: python3 Part3_Agreement_code.py"
