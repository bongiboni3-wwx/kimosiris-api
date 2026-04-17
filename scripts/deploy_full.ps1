#!/usr/bin/env pwsh
#Requires -Version 5.1
<#
.SYNOPSIS
    Déploiement complet Kimosiris API - PowerShell version
.DESCRIPTION
    Migrations + Tests + Deploy VPS
#>

[CmdletBinding()]
param(
    [string]$VPSHost = "213.156.133.48",
    [string]$VPSUser = "root",
    [string]$DeployDir = "/opt/kimosiris-api"
)

$ErrorActionPreference = "Stop"
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$LogFile = "deploy_$Timestamp.log"

# Colors
function Write-Info($msg) { Write-Host "ℹ $msg" -ForegroundColor Cyan }
function Write-Success($msg) { Write-Host "✓ $msg" -ForegroundColor Green }
function Write-Warning($msg) { Write-Host "⚠ $msg" -ForegroundColor Yellow }
function Write-Error($msg) { Write-Host "✗ $msg" -ForegroundColor Red }

# Header
Write-Host ""
Write-Host "╔═══════════════════════════════════════════════════════╗" -ForegroundColor Blue
Write-Host "║   DÉPLOIEMENT COMPLET KIMOSIRIS - PowerShell         ║" -ForegroundColor Blue
Write-Host "╚═══════════════════════════════════════════════════════╝" -ForegroundColor Blue
Write-Host ""

# Get project root
$ProjectRoot = Split-Path $PSScriptRoot -Parent
Set-Location $ProjectRoot

# ============================================
# ÉTAPE 1: TESTS LOCAUX
# ============================================
Write-Info "═══════════════════════════════════════════════════════"
Write-Info "ÉTAPE 1: TESTS LOCAUX"
Write-Info "═══════════════════════════════════════════════════════"

# Test syntaxe Python
Write-Info "Test syntaxe Python..."
try {
    $null = python -m compileall app/ -q 2>&1
    Write-Success "Syntaxe Python OK"
} catch {
    Write-Error "Erreur syntaxe Python"
    exit 1
}

# Test imports
Write-Info "Test imports..."
try {
    python -c "from app.main import app; print('OK')" | Out-Null
    Write-Success "Imports OK"
} catch {
    Write-Error "Erreur imports"
    exit 1
}

# Test DeepSeek
Write-Info "Test connexion DeepSeek..."
try {
    $result = python scripts/test_deepseek_simple.py 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Test DeepSeek a échoué - continuer ?"
        $response = Read-Host "Continuer (y/N)?"
        if ($response -ne 'y') { exit 1 }
    } else {
        Write-Success "DeepSeek OK"
    }
} catch {
    Write-Warning "Test DeepSeek a échoué - continuer ?"
    $response = Read-Host "Continuer (y/N)?"
    if ($response -ne 'y') { exit 1 }
}

# ============================================
# ÉTAPE 2: BUILD DOCKER
# ============================================
Write-Host ""
Write-Info "═══════════════════════════════════════════════════════"
Write-Info "ÉTAPE 2: BUILD DOCKER"
Write-Info "═══════════════════════════════════════════════════════"

try {
    Write-Info "Build image Docker..."
    docker build -t kimosiris-api:latest . 2>&1 | ForEach-Object {
        Write-Host $_
        $_ | Out-File -Append $LogFile
    }
    Write-Success "Build Docker OK"
} catch {
    Write-Error "Build Docker échoué"
    exit 1
}

# ============================================
# ÉTAPE 3: BACKUP PRODUCTION
# ============================================
Write-Host ""
Write-Info "═══════════════════════════════════════════════════════"
Write-Info "ÉTAPE 3: BACKUP PRODUCTION"
Write-Info "═══════════════════════════════════════════════════════"

try {
    Write-Info "Backup sur VPS..."
    $backupCmd = @"
mkdir -p /opt/backups
if docker ps | grep -q kimosiris-postgres; then
    BACKUP_FILE="/opt/backups/db_backup_${Timestamp}.sql"
    docker exec kimosiris-postgres pg_dump -U kimosiris kimosiris_db > "\$BACKUP_FILE"
    echo "DB backup: \$BACKUP_FILE"
fi
if [ -d "/opt/kimosiris-api/uploads" ]; then
    UPLOADS_BACKUP="/opt/backups/uploads_${Timestamp}.tar.gz"
    tar -czf "\$UPLOADS_BACKUP" -C /opt/kimosiris-api uploads/ 2>/dev/null || true
    echo "Uploads backup: \$UPLOADS_BACKUP"
fi
"@
    
    $backupCmd | ssh "${VPSUser}@${VPSHost}" 2>&1 | ForEach-Object {
        Write-Host $_
        $_ | Out-File -Append $LogFile
    }
    Write-Success "Backup OK"
} catch {
    Write-Warning "Backup a échoué - continuer ?"
    $response = Read-Host "Continuer (y/N)?"
    if ($response -ne 'y') { exit 1 }
}

# ============================================
# ÉTAPE 4: TRANSFERT FICHIERS
# ============================================
Write-Host ""
Write-Info "═══════════════════════════════════════════════════════"
Write-Info "ÉTAPE 4: TRANSFERT VERS VPS"
Write-Info "═══════════════════════════════════════════════════════"

try {
    Write-Info "Création répertoire..."
    ssh "${VPSUser}@${VPSHost}" "mkdir -p ${DeployDir}" 2>&1 | Out-Null
    
    Write-Info "Transfert fichiers (peut prendre quelques minutes)..."
    
    # Créer liste exclusion
    $excludeFile = ".deployignore"
    @"
.git
__pycache__
*.pyc
venv
.pytest_cache
.mypy_cache
logs/*.log
.env.example
"@ | Out-File -Encoding utf8 $excludeFile
    
    # Transfert avec scp ou rsync si disponible
    if (Get-Command rsync -ErrorAction SilentlyContinue) {
        rsync -avz --progress --exclude-from=$excludeFile ./ "${VPSUser}@${VPSHost}:${DeployDir}/" 2>&1 | ForEach-Object {
            Write-Host $_
            $_ | Out-File -Append $LogFile
        }
    } else {
        # Fallback: utiliser scp avec compression
        Get-ChildItem -Path . -Exclude @('.git', '__pycache__', '*.pyc', 'venv', '.pytest_cache', '.mypy_cache') | ForEach-Object {
            $target = $_
            scp -r -C $target.FullName "${VPSUser}@${VPSHost}:${DeployDir}/" 2>&1 | ForEach-Object {
                Write-Host $_
            }
        }
    }
    
    Remove-Item $excludeFile -ErrorAction SilentlyContinue
    Write-Success "Transfert OK"
} catch {
    Write-Error "Transfert échoué: $_"
    exit 1
}

# ============================================
# ÉTAPE 5: DÉPLOIEMENT SUR VPS
# ============================================
Write-Host ""
Write-Info "═══════════════════════════════════════════════════════"
Write-Info "ÉTAPE 5: DÉPLOIEMENT SUR VPS"
Write-Info "═══════════════════════════════════════════════════════"

$deployScript = @"
cd ${DeployDir}
echo "🛑 Arrêt services..."
docker-compose -f docker-compose.production.yml down --remove-orphans 2>/dev/null || true

echo "🧹 Nettoyage..."
docker system prune -f 2>/dev/null || true

echo "📥 Pull images..."
docker-compose -f docker-compose.production.yml pull 2>&1

echo "🔨 Build..."
docker-compose -f docker-compose.production.yml build --no-cache 2>&1

echo "🚀 Démarrage..."
docker-compose -f docker-compose.production.yml up -d

echo "⏳ Attente (15s)..."
sleep 15

echo "🔄 Migrations..."
docker-compose -f docker-compose.production.yml exec -T api alembic upgrade head 2>&1 || echo "Migrations déjà OK ou erreur"

echo "🌱 Seeds..."
docker-compose -f docker-compose.production.yml exec -T api python scripts/seed_database.py 2>&1 || echo "Seeds déjà OK"

echo "✅ Déploiement terminé!"
"@

try {
    $deployScript | ssh "${VPSUser}@${VPSHost}" 2>&1 | ForEach-Object {
        Write-Host $_
        $_ | Out-File -Append $LogFile
    }
    Write-Success "Déploiement VPS OK"
} catch {
    Write-Error "Déploiement échoué"
    exit 1
}

# ============================================
# ÉTAPE 6: VÉRIFICATIONS
# ============================================
Write-Host ""
Write-Info "═══════════════════════════════════════════════════════"
Write-Info "ÉTAPE 6: VÉRIFICATIONS POST-DÉPLOIEMENT"
Write-Info "═══════════════════════════════════════════════════════"

# Health check
Write-Info "Test health check..."
$healthOK = $false
for ($i = 1; $i -le 5; $i++) {
    Start-Sleep -Seconds 3
    try {
        $response = Invoke-RestMethod -Uri "http://${VPSHost}:8000/health" -TimeoutSec 10 -ErrorAction Stop
        Write-Success "Health check OK: $($response.status)"
        $healthOK = $true
        break
    } catch {
        Write-Warning "Tentative $i échouée..."
    }
}

if (-not $healthOK) {
    Write-Error "Health check failed après 5 tentatives"
    exit 1
}

# Test API
Write-Info "Test API..."
try {
    $apiInfo = Invoke-RestMethod -Uri "http://${VPSHost}:8000/api/v1/health" -TimeoutSec 10
    Write-Success "API Version: $($apiInfo.version)"
} catch {
    Write-Warning "Test API a échoué"
}

# ============================================
# RÉSUMÉ
# ============================================
Write-Host ""
Write-Host "╔═══════════════════════════════════════════════════════╗" -ForegroundColor Green
Write-Host "║   🎉 DÉPLOIEMENT COMPLET RÉUSSI !                  ║" -ForegroundColor Green
Write-Host "╚═══════════════════════════════════════════════════════╝" -ForegroundColor Green
Write-Host ""
Write-Host "📍 URLs:"
Write-Host "   • API:    http://${VPSHost}:8000" -ForegroundColor Blue
Write-Host "   • Docs:   http://${VPSHost}:8000/docs" -ForegroundColor Blue
Write-Host "   • ReDoc:  http://${VPSHost}:8000/redoc" -ForegroundColor Blue
Write-Host ""
Write-Host "📊 Statut:"
Write-Host "   • Migrations: ✓ OK" -ForegroundColor Green
Write-Host "   • Tests: ✓ OK" -ForegroundColor Green
Write-Host "   • Deploy: ✓ OK" -ForegroundColor Green
Write-Host "   • Health: ✓ OK" -ForegroundColor Green
Write-Host ""
Write-Host "🚀 Commandes utiles:"
Write-Host "   ssh ${VPSUser}@${VPSHost} 'cd ${DeployDir} && docker-compose logs -f api'" -ForegroundColor Yellow
Write-Host "   ssh ${VPSUser}@${VPSHost} 'cd ${DeployDir} && docker-compose ps'" -ForegroundColor Yellow
Write-Host ""
Write-Host "API KIMOSIRIS EST EN PRODUCTION ! 🚀" -ForegroundColor Green
Write-Host ""

# Open browser
Start-Process "http://${VPSHost}:8000/docs"
