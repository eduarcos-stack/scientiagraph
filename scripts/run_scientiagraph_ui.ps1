# =============================================================================
# ScientiaGraph — Inicialização da Interface Local Streamlit (§12)
# Uso: .\scripts\run_scientiagraph_ui.ps1 [-DbPath data\scientiagraph.db] [-Port 8501]
# =============================================================================

param(
    [string]$DbPath = "data\scientiagraph.db",
    [int]$Port = 8501
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $RepoRoot
try {
    $env:PYTHONPATH = Join-Path $RepoRoot "src"
    $env:SCIENTIAGRAPH_DB = $DbPath
    $StreamlitExe = Join-Path $RepoRoot ".venv\Scripts\streamlit.exe"
    if (-not (Test-Path $StreamlitExe)) {
        throw "Streamlit não encontrado em $StreamlitExe. Verifique o ambiente virtual .venv."
    }
    Write-Host "Iniciando ScientiaGraph UI em http://localhost:$Port (DB: $DbPath)..." -ForegroundColor Cyan
    & $StreamlitExe run "src\scientiagraph\ui\app.py" --server.port $Port --server.headless false
}
finally {
    Pop-Location
}
