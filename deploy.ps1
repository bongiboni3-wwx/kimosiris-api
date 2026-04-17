#!/usr/bin/env pwsh
#Requires -Version 5.1
<#
.SYNOPSIS
    Déploiement complet Kimosiris API - PowerShell
.DESCRIPTION
    Script de déploiement automatisé pour Windows
#>

param(
    [string]$VPSHost = "213.156.133.48",
    [string]$VPSUser = "root",
    [string]$DeployDir = "/opt/kimosiris-api"
)

$ErrorActionPreference = "Stop"
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"

function Write-Info($msg) { Write-Host "[INFO] $msg" -ForegroundColor Cyan }
function Write-Success($msg) { Write-Host "[OK] $msg" -ForegroundColor Green }
function Write-Warning($msg) { Write-Host "[WARN] $msg" -ForegroundColor Yellow }
function Write-Error($msg) { Write-Host "[ERR] $msg" -ForegroundColor Red }

# Header
Write-Host ""
Write-Host "========================================" -ForegroundColor Blue
Write-Host "  DEPLOIEMENT KIMOSIRIS API" -ForegroundColor Blue
Write-Host "========================================" -ForegroundColor Blue
Write-Host ""

$ProjectRoot = Split-Path $PSScriptRoot -Parent
Set-Location $ProjectRoot

# ============================================
# ÉTAPE 1: TESTS
# ============================================
Write-Info "ETAPE 1: Tests locaux..."

try {
    python -m compileall app/ -q
    Write-Success "Syntaxe Python OK"
} catch {
    Write-Error "Erreur syntaxe Python"
    exit 1
}

try {
    python -c "from app.main import app; print('OK')" | Out-Null
    Write-Success "Imports OK"
} catch {
    Write-Error "Erreur imports"
    exit 1
}

try {
    python scripts/test_deepseek_simple.py | Out-Null
    Write-Success "DeepSeek OK"
} catch {
    Write-Warning "DeepSeek test a echoue mais on continue"
}

# ============================================
# ÉTAPE 2: BUILD DOCKER
# ============================================
Write-Host ""
Write-Info "ETAPE 2: Build Docker..."

try {
    docker build -t kimosiris-api:latest . 2>&1 | Out-Null
    Write-Success "Build Docker OK"
} catch {
    Write-Error "Build Docker a echoue"
    exit 1
}

# ============================================
# ÉTAPE 3: TRANSFERT
# ============================================
Write-Host ""
Write-Info "ETAPE 3: Transfert vers VPS..."

try {
    ssh "${VPSUser}@${VPSHost}" "mkdir -p ${DeployDir}" 2>$null
    Write-Info "Repertoire cree sur VPS"
} catch {
    Write-Error "Impossible de creer repertoire sur VPS"
    exit 1
}

# Liste des fichiers/dossiers a transferer
$items = @(
    "app",
    "alembic", 
    "scripts",
    "deployment",
    "requirements.txt",
    "Dockerfile",
    "docker-compose.production.yml",
    ".env"
)

foreach ($item in $items) {
    if (Test-Path $item) {
        Write-Info "Transfert de $item..."
        try {
            if ((Get-Item $item) -is [System.IO.DirectoryInfo]) {
                scp -r -C $item "${VPSUser}@${VPSHost}:${DeployDir}/" 2>$null
            } else {
                scp -C $item "${VPSUser}@${VPSHost}:${DeployDir}/" 2>$null
            }
        } catch {
            Write-Warning "Erreur transfert $item : $_"
        }
    }
}

Write-Success "Transfert termine"

# ============================================
# ÉTAPE 4: DEPLOY VPS
# ============================================
Write-Host ""
Write-Info "ETAPE 4: Deploiement sur VPS..."
Write-Info "Connexion SSH pour deploy..."
Write-Host ""
Write-Host "Executez ces commandes sur le VPS:" -ForegroundColor Yellow
Write-Host ""
Write-Host "cd /opt/kimosiris-api" -ForegroundColor Cyan
Write-Host "docker-compose -f docker-compose.production.yml down 2>/dev/null || true" -ForegroundColor Cyan
Write-Host "docker-compose -f docker-compose.production.yml up -d" -ForegroundColor Cyan
Write-Host "sleep 15" -ForegroundColor Cyan
Write-Host "docker-compose exec api alembic upgrade head" -ForegroundColor Cyan
Write-Host "docker-compose exec api python scripts/seed_database.py" -ForegroundColor Cyan
Write-Host "docker-compose ps" -ForegroundColor Cyan
Write-Host ""
Write-Host "Ou copiez ce bloc complet:" -ForegroundColor Yellow
Write-Host ""
Write-Host @"
cd /opt/kimosiris-api && \
docker-compose -f docker-compose.production.yml down 2>/dev/null; \
docker-compose -f docker-compose.production.yml up -d && \
sleep 15 && \
docker-compose exec -T api alembic upgrade head && \
docker-compose exec -T api python scripts/seed_database.py && \
echo "Deploy termine!" && \
docker-compose ps
"@ -ForegroundColor Cyan
Write-Host ""

Read-Host "Appuyez sur ENTREE quand le deploy VPS est termine"

# ============================================
# ÉTAPE 5: VERIFICATIONS
# ============================================
Write-Host ""
Write-Info "ETAPE 5: Verifications..."

$healthOK = $false
for ($i = 1; $i -le 5; $i++) {
    try {
        $response = Invoke-RestMethod -Uri "http://${VPSHost}:8000/health" -TimeoutSec 5 -ErrorAction Stop
        Write-Success "Health check OK: $($response.status)"
        $healthOK = $true
        break
    } catch {
        Write-Info "Tentative $i..."
        Start-Sleep -Seconds 2
    }
}

if (-not $healthOK) {
    Write-Error "Health check a echoue"
    exit 1
}

# Test API
try {
    $apiInfo = Invoke-RestMethod -Uri "http://${VPSHost}:8000/api/v1/health" -TimeoutSec 5
    Write-Success "API version: $($apiInfo.version)"
} catch {
    Write-Warning "Test API secondaire a echoue"
}

# ============================================
# RÉSUMÉ
# ============================================
Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  DEPLOIEMENT REUSSI !" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "URLs:" -ForegroundColor White
Write-Host "  API:    http://${VPSHost}:8000" -ForegroundColor Blue
Write-Host "  Docs:   http://${VPSHost}:8000/docs" -ForegroundColor Blue
Write-Host "  Health: http://${VPSHost}:8000/health" -ForegroundColor Blue
Write-Host ""
Write-Host "Commandes utiles:" -ForegroundColor White
Write-Host "  ssh ${VPSUser}@${VPSHost} 'docker-compose -f /opt/kimosiris-api/docker-compose.production.yml logs -f api'" -ForegroundColor Yellow
Write-Host ""
Write-Host "API KIMOSIRIS EST EN PRODUCTION !" -ForegroundColor Green
Write-Host ""

# Ouvrir navigateur
try {
    Start-Process "http://${VPSHost}:8000/docs"
} catch {
    Write-Info "Ouvrez manuellement: http://${VPSHost}:8000/docs"
}
