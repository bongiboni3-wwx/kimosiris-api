#!/usr/bin/env pwsh
#Requires -Version 5.1
<#
.SYNOPSIS
    Déploiement VPS direct - Transfert fichiers + Commandes SSH
#>

param(
    [string]$VPSHost = "213.156.133.48",
    [string]$VPSUser = "root",
    [string]$DeployDir = "/opt/kimosiris-api"
)

function Write-Info($msg) { Write-Host "[INFO] $msg" -ForegroundColor Cyan }
function Write-Success($msg) { Write-Host "[OK] $msg" -ForegroundColor Green }
function Write-Error($msg) { Write-Host "[ERR] $msg" -ForegroundColor Red }

# Header
Write-Host ""
Write-Host "========================================" -ForegroundColor Blue
Write-Host "  DEPLOIEMENT VPS DIRECT" -ForegroundColor Blue
Write-Host "========================================" -ForegroundColor Blue
Write-Host ""

Set-Location $PSScriptRoot

# ============================================
# ÉTAPE 1: TESTS
# ============================================
Write-Info "Tests rapides..."

try {
    python -m compileall app/ -q
    Write-Success "Syntaxe OK"
} catch {
    Write-Error "Erreur syntaxe"
    exit 1
}

try {
    python -c "from app.main import app; print('OK')" 2>$null
    Write-Success "Imports OK"
} catch {
    Write-Error "Erreur imports"
    exit 1
}

# ============================================
# ÉTAPE 2: CREER ARCHIVE
# ============================================
Write-Host ""
Write-Info "Creation archive deploiement..."

$exclude = @(
    '.git', '__pycache__', '*.pyc', 'venv', '.pytest_cache',
    '.mypy_cache', 'logs', '*.log', 'deploy*.ps1', 'deploy*.sh',
    'DEPLOIEMENT*.md', 'PROGRESSION*.md', 'API*.md', 'INTEGRATION*.md'
)

# Créer fichier de compression
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$archiveName = "kimosiris_deploy_${timestamp}.zip"

Write-Info "Compression des fichiers..."

# Utiliser Compress-Archive avec exclusion
$itemsToArchive = Get-ChildItem -Path . -Exclude $exclude | Where-Object {
    $_.Name -notlike 'deploy*' -and
    $_.Name -notlike '*.md' -and
    $_.Name -notlike '.*'
}

Compress-Archive -Path $itemsToArchive.FullName -DestinationPath $archiveName -Force

Write-Success "Archive cree: $archiveName"

# ============================================
# ÉTAPE 3: TRANSFERT
# ============================================
Write-Host ""
Write-Info "Transfert vers VPS..."

# Créer répertoire
ssh "${VPSUser}@${VPSHost}" "mkdir -p ${DeployDir}" 2>$null

# Transfert archive
scp $archiveName "${VPSUser}@${VPSHost}:${DeployDir}/" 2>$null
Write-Success "Archive transferee"

# ============================================
# ÉTAPE 4: EXTRACTION ET DEPLOY
# ============================================
Write-Host ""
Write-Info "Deploiement sur VPS..."

$deployScript = @"
#!/bin/bash
cd ${DeployDir}

echo "📦 Extraction archive..."
unzip -o ${archiveName} -d .
rm ${archiveName}

echo "🛑 Arret services..."
docker-compose -f docker-compose.production.yml down 2>/dev/null || true

echo "🧹 Nettoyage..."
docker system prune -f 2>/dev/null || true

echo "🔨 Build Docker..."
docker-compose -f docker-compose.production.yml build --no-cache

echo "🚀 Demarrage..."
docker-compose -f docker-compose.production.yml up -d

echo "⏳ Attente (20s)..."
sleep 20

echo "🔄 Migrations..."
docker-compose exec -T api alembic upgrade head 2>&1 || echo "Migrations: deja a jour ou erreur"

echo "🌱 Seeds..."
docker-compose exec -T api python scripts/seed_database.py 2>&1 || echo "Seeds: deja fait ou erreur"

echo "📊 Statut..."
docker-compose ps

echo "✅ Deploy termine!"
"@

# Écrire script temporaire
$tempScript = "deploy_vps_${timestamp}.sh"
$deployScript | Out-File -Encoding UTF8 $tempScript

# Transfert et exécution
scp $tempScript "${VPSUser}@${VPSHost}:${DeployDir}/" 2>$null
ssh "${VPSUser}@${VPSHost}" "chmod +x ${DeployDir}/${tempScript} && bash ${DeployDir}/${tempScript}" 2>&1 | ForEach-Object {
    Write-Host $_
}

# Cleanup local
Remove-Item $archiveName -ErrorAction SilentlyContinue
Remove-Item $tempScript -ErrorAction SilentlyContinue

ssh "${VPSUser}@${VPSHost}" "rm -f ${DeployDir}/${tempScript}" 2>$null

# ============================================
# ÉTAPE 5: VERIFICATION
# ============================================
Write-Host ""
Write-Info "Verification..."

$healthOK = $false
for ($i = 1; $i -le 5; $i++) {
    try {
        $response = Invoke-RestMethod -Uri "http://${VPSHost}:8000/health" -TimeoutSec 5
        Write-Success "API repond! Status: $($response.status)"
        $healthOK = $true
        break
    } catch {
        Write-Info "Attente API... ($i/5)"
        Start-Sleep -Seconds 3
    }
}

if (-not $healthOK) {
    Write-Error "API ne repond pas"
    exit 1
}

# ============================================
# RÉSUMÉ
# ============================================
Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  🎉 DEPLOIEMENT REUSSI !" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "API: http://${VPSHost}:8000" -ForegroundColor Blue
Write-Host "Docs: http://${VPSHost}:8000/docs" -ForegroundColor Blue
Write-Host ""
Write-Host "Logs: ssh ${VPSUser}@${VPSHost} 'docker-compose -f ${DeployDir}/docker-compose.production.yml logs -f api'" -ForegroundColor Yellow
Write-Host ""

# Ouvrir navigateur
try {
    Start-Process "http://${VPSHost}:8000/docs"
} catch {
    Write-Info "Ouvrez: http://${VPSHost}:8000/docs"
}
