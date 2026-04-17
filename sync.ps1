# ============================================
# Kimosiris API - Sync rapide VPS
# Usage: .\sync.ps1 [-NoRebuild]
# ============================================

param(
    [switch]$NoRebuild,
    [switch]$Logs,
    [string]$VPSHost = "root@213.156.133.48",
    [string]$DeployDir = "/opt/kimosiris-api"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot

Write-Host ""
Write-Host "🚀 Sync Kimosiris API -> $VPSHost" -ForegroundColor Cyan
Write-Host ""

# 1. Créer archive tar locale (exclut logs, __pycache__, .git, etc.)
$TempArchive = Join-Path $env:TEMP "kimosiris-sync.tar.gz"
Write-Host "📦 Création archive..." -ForegroundColor Yellow

# Utilise tar (disponible par défaut sur Windows 10+)
$excludes = @(
    "--exclude=logs",
    "--exclude=__pycache__",
    "--exclude=.git",
    "--exclude=.venv",
    "--exclude=venv",
    "--exclude=node_modules",
    "--exclude=*.pyc",
    "--exclude=uploads/*",
    "--exclude=backups/*",
    "--exclude=*.log",
    "--exclude=sync.ps1",
    "--exclude=deploy.ps1"
)

Push-Location $ProjectRoot
try {
    tar -czf $TempArchive @excludes `
        app alembic deployment scripts `
        requirements.txt Dockerfile docker-compose.production.yml entrypoint.sh `
        2>$null
    
    $archiveSize = [math]::Round((Get-Item $TempArchive).Length / 1KB, 1)
    Write-Host "✅ Archive créée ($archiveSize KB)" -ForegroundColor Green
} finally {
    Pop-Location
}

# 2. Envoyer l'archive au VPS
Write-Host "📤 Upload vers VPS..." -ForegroundColor Yellow
scp $TempArchive "${VPSHost}:/tmp/kimosiris-sync.tar.gz"
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Erreur upload" -ForegroundColor Red
    exit 1
}
Write-Host "✅ Upload OK" -ForegroundColor Green

# 3. Extraire + rebuild + redémarrer
$remoteScript = if ($NoRebuild) {
    @"
set -e
cd $DeployDir
echo "📥 Extraction..."
tar -xzf /tmp/kimosiris-sync.tar.gz
rm /tmp/kimosiris-sync.tar.gz
echo "🔄 Redémarrage API (sans rebuild)..."
docker compose restart api celery-worker flower
sleep 10
docker compose ps
"@
} else {
    @"
set -e
cd $DeployDir
echo "📥 Extraction..."
tar -xzf /tmp/kimosiris-sync.tar.gz
rm /tmp/kimosiris-sync.tar.gz
echo "🏗️  Rebuild + Restart..."
docker compose down
docker compose up -d --build
sleep 60
docker compose ps
echo ""
echo "🏥 Health check:"
curl -s http://localhost:8000/health | python3 -m json.tool 2>/dev/null || curl -s http://localhost:8000/health
"@
}

Write-Host "🛠️  Déploiement sur VPS..." -ForegroundColor Yellow
ssh $VPSHost $remoteScript

# 4. Nettoyage
Remove-Item $TempArchive -ErrorAction SilentlyContinue

Write-Host ""
Write-Host "✅ Sync terminé !" -ForegroundColor Green
Write-Host "🌐 http://213.156.133.48/health" -ForegroundColor Cyan
Write-Host "📚 http://213.156.133.48/api/v1/docs" -ForegroundColor Cyan

# 5. Logs si demandés
if ($Logs) {
    Write-Host ""
    Write-Host "📜 Logs API (Ctrl+C pour quitter)..." -ForegroundColor Yellow
    ssh $VPSHost "cd $DeployDir && docker compose logs -f api"
}
