param([string]$Vivado = "C:\Xilinx\Vivado\2023.2\bin\vivado.bat")

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

function Invoke-Step($title, $block) {
    Write-Host "`n== $title ==" -ForegroundColor Cyan
    & $block
    if ($LASTEXITCODE -ne 0) { throw "$title failed" }
}

Invoke-Step "Reference model and vectors" { python python/gen_vectors.py }
Invoke-Step "RTL simulation in Vivado" {
    & $Vivado -mode batch -nojournal -nolog -notrace -source scripts/run_sim.tcl | Select-String "^tb_|^ERROR"
}
Invoke-Step "Error analysis" { python python/analyze_errors.py }
Invoke-Step "Plots and waveforms" { python python/plot_results.py }
Write-Host "`nAll checks passed. Results are in the results folder." -ForegroundColor Green
