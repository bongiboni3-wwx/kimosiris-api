# ============================================
# Kimosiris API - Upload vers VPS
# À exécuter sur votre PC Windows
# ============================================

param(
    [string]$VpsIp = "213.156.133.48",
    [string]$VpsUser = "root"
)

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  KIMOSIRIS - Upload vers VPS" -ForegroundColor Cyan
Write-Host "  Destination: $VpsUser@$VpsIp" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# Vérifier que nous sommes dans le bon dossier
$currentPath = Get-Location
if (-not (Test-Path "app\main.py")) {
    Write-Host "❌ ERREUR: Ce script doit être exécuté depuis d:\SAGEPLUS\kimosiris-api\" -ForegroundColor Red
    Write-Host "Chemin actuel: $currentPath" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Exécutez :" -ForegroundColor Yellow
    Write-Host "  cd d:\SAGEPLUS\kimosiris-api" -ForegroundColor White
    Write-Host "  .\deployment\scripts\2_upload_to_vps.ps1" -ForegroundColor White
    exit 1
}

Write-Host "[1/4] Vérification fichiers..." -ForegroundColor Green
$files = @(
    "app\main.py",
    "app\core\config.py",
    "deployment\docker\docker-compose.yml",
    ".env.example"
)

foreach ($file in $files) {
    if (Test-Path $file) {
        Write-Host "  ✅ $file" -ForegroundColor Gray
    } else {
        Write-Host "  ❌ $file manquant !" -ForegroundColor Red
        exit 1
    }
}
Write-Host ""

Write-Host "[2/4] Préparation upload..." -ForegroundColor Green
Write-Host "  Taille projet: " -NoNewline
$size = (Get-ChildItem -Recurse -File | Measure-Object -Property Length -Sum).Sum / 1MB
Write-Host "$([math]::Round($size, 2)) MB" -ForegroundColor Cyan
Write-Host ""

Write-Host "[3/4] Upload vers VPS..." -ForegroundColor Green
Write-Host "  ⚠️  Vous allez être invité à entrer le mot de passe root du VPS" -ForegroundColor Yellow
Write-Host ""

# Upload avec SCP (récursif)
try {
    # Aller au dossier parent
    Set-Location ..
    
    Write-Host "  📤 Upload en cours (peut prendre 2-3 minutes)..." -ForegroundColor Cyan
    scp -r kimosiris-api "${VpsUser}@${VpsIp}:/opt/"
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  ✅ Upload terminé !" -ForegroundColor Green
    } else {
        Write-Host "  ❌ Erreur lors de l'upload" -ForegroundColor Red
        exit 1
    }
    
    # Retourner au dossier projet
    Set-Location kimosiris-api
} catch {
    Write-Host "  ❌ Erreur: $_" -ForegroundColor Red
    exit 1
}
Write-Host ""

Write-Host "[4/4] Vérification sur VPS..." -ForegroundColor Green
Write-Host "  🔍 Vérification des fichiers uploadés..." -ForegroundColor Cyan

# Vérifier que les fichiers sont bien sur le VPS
$checkCmd = "ls -lh /opt/kimosiris-api/app/main.py"
ssh "${VpsUser}@${VpsIp}" $checkCmd 2>&1 | Out-Null

if ($LASTEXITCODE -eq 0) {
    Write-Host "  ✅ Fichiers présents sur VPS" -ForegroundColor Green
} else {
    Write-Host "  ⚠️  Impossible de vérifier (vérifiez manuellement)" -ForegroundColor Yellow
}
Write-Host ""

# ============================================
# Résumé
# ============================================
Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "  ✅ Upload terminé !" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Projet uploadé vers:" -ForegroundColor White
Write-Host "  /opt/kimosiris-api/" -ForegroundColor Cyan
Write-Host ""
Write-Host "Prochaines étapes:" -ForegroundColor White
Write-Host "  1. Se connecter au VPS:" -ForegroundColor Yellow
Write-Host "     ssh $VpsUser@$VpsIp" -ForegroundColor Cyan
Write-Host ""
Write-Host "  2. Configurer .env:" -ForegroundColor Yellow
Write-Host "     cd /opt/kimosiris-api" -ForegroundColor Cyan
Write-Host "     cp .env.example .env" -ForegroundColor Cyan
Write-Host "     nano .env" -ForegroundColor Cyan
Write-Host ""
Write-Host "  3. Lancer Docker:" -ForegroundColor Yellow
Write-Host "     cd deployment/docker" -ForegroundColor Cyan
Write-Host "     docker-compose up -d" -ForegroundColor Cyan
Write-Host ""
