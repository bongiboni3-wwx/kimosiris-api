# ============================================
# Kimosiris API - Déploiement Complet Automatisé
# Script ULTIME - Tout automatiser en une commande
# À exécuter sur votre PC Windows
# ============================================

param(
    [string]$VpsIp = "213.156.133.48",
    [string]$VpsUser = "root",
    [string]$Email = ""
)

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  KIMOSIRIS - Déploiement Complet Automatisé" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Ce script va automatiser TOUT le déploiement :" -ForegroundColor Yellow
Write-Host "  1. Setup VPS (Docker, Nginx, etc.)" -ForegroundColor White
Write-Host "  2. Upload du projet" -ForegroundColor White
Write-Host "  3. Configuration .env automatique" -ForegroundColor White
Write-Host "  4. Lancement Docker" -ForegroundColor White
Write-Host "  5. Instructions DNS" -ForegroundColor White
Write-Host "  6. Installation SSL (après DNS)" -ForegroundColor White
Write-Host ""

# Demander email si non fourni
if ([string]::IsNullOrEmpty($Email)) {
    $Email = Read-Host "Entrez votre email pour Let's Encrypt"
}

Write-Host "Configuration :" -ForegroundColor Cyan
Write-Host "  VPS IP   : $VpsIp" -ForegroundColor White
Write-Host "  User     : $VpsUser" -ForegroundColor White
Write-Host "  Email    : $Email" -ForegroundColor White
Write-Host ""

$confirm = Read-Host "Continuer ? (O/n)"
if ($confirm -eq "n") {
    Write-Host "❌ Déploiement annulé" -ForegroundColor Red
    exit 0
}

Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "  PHASE 1 : Setup VPS" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""

# Copier le script sur le VPS
Write-Host "[1/6] Upload script setup..." -ForegroundColor Cyan
scp deployment\scripts\1_setup_vps.sh "${VpsUser}@${VpsIp}:/root/"

# Rendre exécutable et lancer
Write-Host "[2/6] Exécution setup VPS..." -ForegroundColor Cyan
ssh "${VpsUser}@${VpsIp}" "chmod +x /root/1_setup_vps.sh && /root/1_setup_vps.sh"

Write-Host "✅ Setup VPS terminé" -ForegroundColor Green
Write-Host ""

Write-Host "============================================" -ForegroundColor Green
Write-Host "  PHASE 2 : Upload Projet" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""

Write-Host "[3/6] Upload projet complet..." -ForegroundColor Cyan
Set-Location ..
scp -r kimosiris-api "${VpsUser}@${VpsIp}:/opt/"
Set-Location kimosiris-api

Write-Host "✅ Projet uploadé" -ForegroundColor Green
Write-Host ""

Write-Host "============================================" -ForegroundColor Green
Write-Host "  PHASE 3 : Configuration" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""

# Upload script de configuration
Write-Host "[4/6] Configuration .env automatique..." -ForegroundColor Cyan
scp deployment\scripts\3_configure_env.sh "${VpsUser}@${VpsIp}:/root/"
ssh "${VpsUser}@${VpsIp}" "chmod +x /root/3_configure_env.sh && cd /opt/kimosiris-api/deployment/scripts && chmod +x *.sh && /root/3_configure_env.sh" -t

Write-Host "✅ Configuration terminée" -ForegroundColor Green
Write-Host ""

Write-Host "============================================" -ForegroundColor Green
Write-Host "  PHASE 4 : Déploiement Docker" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""

Write-Host "[5/6] Lancement Docker..." -ForegroundColor Cyan
ssh "${VpsUser}@${VpsIp}" "cd /opt/kimosiris-api/deployment/scripts && ./4_deploy_docker.sh"

Write-Host "✅ Docker démarré" -ForegroundColor Green
Write-Host ""

Write-Host "============================================" -ForegroundColor Green
Write-Host "  PHASE 5 : Configuration DNS" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""

Write-Host "⚠️  CONFIGURATION DNS REQUISE" -ForegroundColor Yellow
Write-Host ""
Write-Host "Allez sur https://panel.lws.fr et configurez :" -ForegroundColor White
Write-Host ""
Write-Host "  Type A - api.kimosiris.com       → $VpsIp" -ForegroundColor Cyan
Write-Host "  Type A - app.kimosiris.com       → $VpsIp" -ForegroundColor Cyan
Write-Host "  Type A - admin.kimosiris.com     → $VpsIp" -ForegroundColor Cyan
Write-Host "  Type A - gps.kimosiris.com       → $VpsIp" -ForegroundColor Cyan
Write-Host ""

Write-Host "Propagation DNS : 1-24h (souvent 1-2h)" -ForegroundColor Yellow
Write-Host ""

$dnsDone = Read-Host "DNS configuré ? (O/n)"
if ($dnsDone -eq "n") {
    Write-Host ""
    Write-Host "⚠️  Configurez DNS puis relancez Phase 6 manuellement :" -ForegroundColor Yellow
    Write-Host "  ssh $VpsUser@$VpsIp" -ForegroundColor Cyan
    Write-Host "  cd /opt/kimosiris-api/deployment/scripts" -ForegroundColor Cyan
    Write-Host "  ./5_install_ssl.sh" -ForegroundColor Cyan
    exit 0
}

Write-Host ""
Write-Host "⏳ Vérification propagation DNS..." -ForegroundColor Cyan
Write-Host "   Cela peut prendre du temps..." -ForegroundColor Yellow
Write-Host ""

$maxAttempts = 10
$attempt = 0
$dnsReady = $false

while ($attempt -lt $maxAttempts -and -not $dnsReady) {
    $attempt++
    Write-Host "   Tentative $attempt/$maxAttempts..." -NoNewline
    
    try {
        $resolved = [System.Net.Dns]::GetHostAddresses("api.kimosiris.com") | Select-Object -First 1
        if ($resolved.IPAddressToString -eq $VpsIp) {
            Write-Host " ✅" -ForegroundColor Green
            $dnsReady = $true
        } else {
            Write-Host " ⏳ (résolu: $($resolved.IPAddressToString))" -ForegroundColor Yellow
            Start-Sleep -Seconds 30
        }
    } catch {
        Write-Host " ❌" -ForegroundColor Red
        Start-Sleep -Seconds 30
    }
}

if (-not $dnsReady) {
    Write-Host ""
    Write-Host "⚠️  DNS pas encore propagé après $maxAttempts tentatives" -ForegroundColor Yellow
    Write-Host "   Attendez 1-2h puis installez SSL manuellement :" -ForegroundColor White
    Write-Host "   ssh $VpsUser@$VpsIp" -ForegroundColor Cyan
    Write-Host "   cd /opt/kimosiris-api/deployment/scripts" -ForegroundColor Cyan
    Write-Host "   ./5_install_ssl.sh" -ForegroundColor Cyan
    exit 0
}

Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "  PHASE 6 : Installation SSL" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""

Write-Host "[6/6] Installation SSL/TLS..." -ForegroundColor Cyan
ssh "${VpsUser}@${VpsIp}" "cd /opt/kimosiris-api/deployment/scripts && ./5_install_ssl.sh" -t

Write-Host "✅ SSL installé" -ForegroundColor Green
Write-Host ""

# ============================================
# RÉSUMÉ FINAL
# ============================================
Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "  🎉 DÉPLOIEMENT COMPLET TERMINÉ !" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""

Write-Host "Votre API est maintenant en production :" -ForegroundColor White
Write-Host ""
Write-Host "  API     : https://api.kimosiris.com" -ForegroundColor Cyan
Write-Host "  Docs    : https://api.kimosiris.com/docs" -ForegroundColor Cyan
Write-Host "  Health  : https://api.kimosiris.com/health" -ForegroundColor Cyan
Write-Host ""

Write-Host "Services démarrés :" -ForegroundColor White
Write-Host "  ✅ PostgreSQL" -ForegroundColor Green
Write-Host "  ✅ Redis" -ForegroundColor Green
Write-Host "  ✅ API FastAPI" -ForegroundColor Green
Write-Host "  ✅ Nginx + SSL" -ForegroundColor Green
Write-Host "  ✅ Celery Workers" -ForegroundColor Green
Write-Host ""

Write-Host "Accès SSH :" -ForegroundColor White
Write-Host "  ssh $VpsUser@$VpsIp" -ForegroundColor Cyan
Write-Host ""

Write-Host "Commandes utiles :" -ForegroundColor White
Write-Host "  Logs API        : docker-compose logs -f api" -ForegroundColor Cyan
Write-Host "  Redémarrer API  : docker-compose restart api" -ForegroundColor Cyan
Write-Host "  Statut services : docker-compose ps" -ForegroundColor Cyan
Write-Host ""

Write-Host "Prochaines étapes :" -ForegroundColor White
Write-Host "  1. Développer Models + Schemas" -ForegroundColor Yellow
Write-Host "  2. Implémenter Auth API" -ForegroundColor Yellow
Write-Host "  3. Implémenter Camions API" -ForegroundColor Yellow
Write-Host "  4. Implémenter GPS Tracking" -ForegroundColor Yellow
Write-Host "  5. Développer app mobile Flutter" -ForegroundColor Yellow
Write-Host ""

# Ouvrir navigateur
$openBrowser = Read-Host "Ouvrir la documentation dans le navigateur ? (O/n)"
if ($openBrowser -ne "n") {
    Start-Process "https://api.kimosiris.com/docs"
}

Write-Host ""
Write-Host "🎉 Félicitations ! Votre infrastructure est prête !" -ForegroundColor Green
Write-Host ""
