# Build docs/report/bao-cao-sen-viet-mau-truong.pdf from model.json using XeLaTeX in Docker.
$ErrorActionPreference = "Stop"

$LatexDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SrcDir = Split-Path -Parent $LatexDir
$ReportDir = Split-Path -Parent $SrcDir
$OutPdf = Join-Path $ReportDir "bao-cao-sen-viet-mau-truong.pdf"
$ImageName = "sen-viet-latex"
$PythonExe = "C:\Users\ngoso\AppData\Local\Programs\Python\Python312\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

Write-Host "[1/4] Generating report.tex from model.json..."
& $PythonExe -I -X utf8 (Join-Path $LatexDir "build_latex.py")

Write-Host "[2/4] Ensuring Docker image '$ImageName' exists..."
docker image inspect $ImageName *> $null
if ($LASTEXITCODE -ne 0) {
    docker build -t $ImageName $LatexDir
    if ($LASTEXITCODE -ne 0) { throw "Docker build failed." }
}

Write-Host "[3/4] Compiling report.tex with XeLaTeX (latexmk) in Docker..."
$env:MSYS_NO_PATHCONV = "1"
docker run --rm -v "${SrcDir}:/work" -w /work/latex $ImageName `
    latexmk -xelatex -g -interaction=nonstopmode -halt-on-error report.tex
if ($LASTEXITCODE -ne 0) { throw "XeLaTeX compilation failed." }

Write-Host "[4/4] Copying PDF to $OutPdf..."
Copy-Item -Force (Join-Path $LatexDir "report.pdf") $OutPdf

# Check for Overfull \hbox > 5pt in report.log
$LogPath = Join-Path $LatexDir "report.log"
if (Test-Path $LogPath) {
    $overfulls = Select-String -Path $LogPath -Pattern 'Overfull \\hbox \(([0-9.]+)pt too wide\)'
    $bad = @()
    foreach ($m in $overfulls) {
        $pt = [double]$m.Matches[0].Groups[1].Value
        if ($pt -gt 5.0) { $bad += "$($m.LineNumber): $($m.Line.Trim())" }
    }
    if ($bad.Count -gt 0) {
        Write-Warning "Found $($bad.Count) Overfull \hbox > 5pt:"
        $bad | ForEach-Object { Write-Warning "  $_" }
    } else {
        Write-Host "Overfull \hbox (>5pt): 0"
    }
}

Write-Host "Done: $OutPdf"
