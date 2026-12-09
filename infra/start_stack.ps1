<#
.SYNOPSIS
Idempotent startup script for SME AI Automation Portfolio local stack:
  1. Ollama (http://localhost:11434/v1/models)
  2. Docker Desktop + n8n (http://localhost:5678/healthz)
  3. Unified FastAPI bridge (http://localhost:8000/health)
#>

param(
    [switch]$Foreground
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$DockerBin = "C:\Program Files\Docker\Docker\resources\bin"
if (Test-Path $DockerBin) {
    $env:PATH = "$DockerBin;$env:PATH"
}

function Test-HttpOk {
    param([string]$Url, [int]$TimeoutSec = 3)
    try {
        $resp = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec $TimeoutSec
        return ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 300)
    } catch {
        return $false
    }
}

Write-Output "=== SME AI Automation Stack Startup ==="

# 1. Ollama
if (Test-HttpOk "http://localhost:11434/v1/models") {
    Write-Output "[OK] Ollama already running (http://localhost:11434)"
} else {
    Write-Output "[..] Starting Ollama..."
    Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
    $ready = $false
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 1
        if (Test-HttpOk "http://localhost:11434/v1/models") { $ready = $true; break }
    }
    if (-not $ready) {
        Write-Error "[FAIL] Ollama did not become ready on port 11434."
        exit 1
    }
    Write-Output "[OK] Ollama started (http://localhost:11434)"
}

# 2. Docker Desktop + n8n
$dockerReady = $false
try {
    docker info --format "{{.ServerVersion}}" 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $dockerReady = $true }
} catch {}

if (-not $dockerReady) {
    $dockerExe = "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    if (Test-Path $dockerExe) {
        Write-Output "[..] Starting Docker Desktop..."
        Start-Process -FilePath $dockerExe
        for ($i = 0; $i -lt 45; $i++) {
            Start-Sleep -Seconds 2
            try {
                docker info --format "{{.ServerVersion}}" 2>$null | Out-Null
                if ($LASTEXITCODE -eq 0) { $dockerReady = $true; break }
            } catch {}
        }
    }
    if (-not $dockerReady) {
        Write-Error "[FAIL] Docker Desktop is not running. Please open Docker Desktop and retry."
        exit 1
    }
}

if (Test-HttpOk "http://localhost:5678/healthz") {
    Write-Output "[OK] n8n already running (http://localhost:5678)"
} else {
    Write-Output "[..] Starting n8n container via Docker Compose..."
    Push-Location $RepoRoot
    try {
        docker compose -f infra/docker-compose.yml up -d | Out-Null
    } finally {
        Pop-Location
    }
    $n8nReady = $false
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Seconds 1
        if (Test-HttpOk "http://localhost:5678/healthz") { $n8nReady = $true; break }
    }
    if (-not $n8nReady) {
        Write-Error "[FAIL] n8n did not respond on http://localhost:5678/healthz."
        exit 1
    }
    Write-Output "[OK] n8n started (http://localhost:5678)"
}

# 3. Unified FastAPI bridge (Demo 1 + Demo 2 on port 8000)
if (Test-HttpOk "http://localhost:8000/health") {
    Write-Output "[OK] FastAPI bridge already running (http://localhost:8000/health)"
    $models = (Invoke-RestMethod -Uri "http://localhost:11434/v1/models" -TimeoutSec 5).data | ForEach-Object { $_.id }
    $apiHealth = Invoke-RestMethod -Uri "http://localhost:8000/health" -TimeoutSec 5
    Write-Output ""
    Write-Output "=== ALL SERVICES READY ==="
    Write-Output ("Ollama Models : " + ($models -join ", "))
    Write-Output "n8n UI        : http://localhost:5678"
    Write-Output ("FastAPI Bridge: http://localhost:8000/health (model=" + $apiHealth.model + ")")
} else {
    Write-Output "[..] Starting FastAPI bridge on port 8000..."
    $uvicornExe = Join-Path $RepoRoot ".venv\Scripts\uvicorn.exe"
    if (-not (Test-Path $uvicornExe)) {
        Write-Error "[FAIL] .venv not found at $uvicornExe"
        exit 1
    }
    if ($Foreground) {
        $models = (Invoke-RestMethod -Uri "http://localhost:11434/v1/models" -TimeoutSec 5).data | ForEach-Object { $_.id }
        Write-Output ""
        Write-Output "=== STARTING FASTAPI IN FOREGROUND (KEEPING STACK ALIVE) ==="
        Write-Output ("Ollama Models : " + ($models -join ", "))
        Write-Output "n8n UI        : http://localhost:5678"
        Write-Output "FastAPI Bridge: http://localhost:8000/health"
        Set-Location $RepoRoot
        & $uvicornExe --app-dir infra dev_server:app --host 0.0.0.0 --port 8000
        exit $LASTEXITCODE
    }
    Start-Process -FilePath $uvicornExe `
        -ArgumentList "--app-dir", "infra", "dev_server:app", "--host", "0.0.0.0", "--port", "8000" `
        -WorkingDirectory $RepoRoot `
        -WindowStyle Hidden
    $apiReady = $false
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 1
        if (Test-HttpOk "http://localhost:8000/health") { $apiReady = $true; break }
    }
    if (-not $apiReady) {
        Write-Error "[FAIL] FastAPI bridge did not respond on http://localhost:8000/health."
        exit 1
    }
    Write-Output "[OK] FastAPI bridge started (http://localhost:8000/health)"

    # Final verified summary
    $models = (Invoke-RestMethod -Uri "http://localhost:11434/v1/models" -TimeoutSec 5).data | ForEach-Object { $_.id }
    $apiHealth = Invoke-RestMethod -Uri "http://localhost:8000/health" -TimeoutSec 5
    Write-Output ""
    Write-Output "=== ALL SERVICES READY ==="
    Write-Output ("Ollama Models : " + ($models -join ", "))
    Write-Output "n8n UI        : http://localhost:5678"
    Write-Output ("FastAPI Bridge: http://localhost:8000/health (model=" + $apiHealth.model + ")")
}
