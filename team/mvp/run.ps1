$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$pythonPath = Join-Path $repoRoot ".venv\Scripts\python.exe"
$requirementsPath = Join-Path $repoRoot "team\scripts\requirements.txt"
$appPath = Join-Path $repoRoot "team\mvp\app.py"

if (-not (Test-Path -LiteralPath $pythonPath)) {
    python -m venv (Join-Path $repoRoot ".venv")
}

& $pythonPath -c "import ddgs, pandas, pytrends, requests, streamlit" 2>$null
if ($LASTEXITCODE -ne 0) {
    & $pythonPath -m pip install -r $requirementsPath
}

Set-Location -LiteralPath $repoRoot
& $pythonPath -m streamlit run $appPath --server.address localhost --server.port 8501
