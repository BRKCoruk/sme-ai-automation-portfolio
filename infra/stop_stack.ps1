<#
.SYNOPSIS
Cleanly stops all local SME AI Automation Portfolio services (FastAPI bridge, n8n container, and Ollama).
#>

$RepoRoot = Split-Path -Parent $PSScriptRoot
$DockerBin = "C:\Program Files\Docker\Docker\resources\bin"
if (Test-Path $DockerBin) {
    $env:PATH = "$DockerBin;$env:PATH"
}

Write-Output "=== Stopping SME AI Automation Stack ==="

# 1. Stop FastAPI uvicorn listener on port 8000 (if any)
$conns = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($conns) {
    foreach ($pidVal in ($conns | Select-Object -ExpandProperty OwningProcess -Unique)) {
        Stop-Process -Id $pidVal -Force -ErrorAction SilentlyContinue
        Write-Output "[OK] Stopped FastAPI bridge (PID $pidVal)"
    }
} else {
    Write-Output "[--] FastAPI bridge not running on port 8000"
}

# 2. Stop n8n container
Push-Location $RepoRoot
try {
    docker compose -f infra/docker-compose.yml stop 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Output "[OK] Stopped n8n container"
    } else {
        Write-Output "[--] n8n container already stopped or Docker not running"
    }
} finally {
    Pop-Location
}

# 3. Stop Ollama processes (frees RAM/VRAM)
$ollamaProcs = Get-Process -Name "ollama", "ollama app" -ErrorAction SilentlyContinue
if ($ollamaProcs) {
    foreach ($proc in $ollamaProcs) {
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    }
    Write-Output "[OK] Stopped Ollama (RAM/VRAM freed)"
} else {
    Write-Output "[--] Ollama not running"
}

Write-Output "=== All Stack Services Stopped ==="
