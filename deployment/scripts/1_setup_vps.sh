#!/bin/bash
# ============================================
# Kimosiris API - Setup VPS Automatique
# À exécuter sur le VPS après première connexion SSH
# ============================================

set -e  # Arrêter en cas d'erreur

echo "=========================================="
echo "  KIMOSIRIS - Setup VPS Automatique"
echo "  IP: 213.156.133.48"
echo "=========================================="
echo ""

# Couleurs
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# ============================================
# 1. Mise à jour système
# ============================================
echo -e "${GREEN}[1/8] Mise à jour système...${NC}"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get upgrade -y -qq
echo "✅ Système mis à jour"
echo ""

# ============================================
# 2. Installation Docker
# ============================================
echo -e "${GREEN}[2/8] Installation Docker...${NC}"
if ! command -v docker &> /dev/null; then
    curl -fsSL https://get.docker.com -o get-docker.sh
    sh get-docker.sh > /dev/null 2>&1
    rm get-docker.sh
    systemctl start docker
    systemctl enable docker
    echo "✅ Docker installé"
else
    echo "✅ Docker déjà installé"
fi
echo ""

# ============================================
# 3. Installation Docker Compose
# ============================================
echo -e "${GREEN}[3/8] Installation Docker Compose...${NC}"
if ! command -v docker-compose &> /dev/null; then
    apt-get install -y -qq docker-compose
    echo "✅ Docker Compose installé"
else
    echo "✅ Docker Compose déjà installé"
fi
echo ""

# ============================================
# 4. Installation Nginx
# ============================================
echo -e "${GREEN}[4/8] Installation Nginx...${NC}"
if ! command -v nginx &> /dev/null; then
    apt-get install -y -qq nginx
    systemctl start nginx
    systemctl enable nginx
    echo "✅ Nginx installé"
else
    echo "✅ Nginx déjà installé"
fi
echo ""

# ============================================
# 5. Installation Certbot (SSL)
# ============================================
echo -e "${GREEN}[5/8] Installation Certbot...${NC}"
if ! command -v certbot &> /dev/null; then
    apt-get install -y -qq certbot python3-certbot-nginx
    echo "✅ Certbot installé"
else
    echo "✅ Certbot déjà installé"
fi
echo ""

# ============================================
# 6. Installation Git
# ============================================
echo -e "${GREEN}[6/8] Installation Git...${NC}"
if ! command -v git &> /dev/null; then
    apt-get install -y -qq git
    echo "✅ Git installé"
else
    echo "✅ Git déjà installé"
fi
echo ""

# ============================================
# 7. Création structure dossiers
# ============================================
echo -e "${GREEN}[7/8] Création dossiers...${NC}"
mkdir -p /opt/kimosiris-api
mkdir -p /var/log/kimosiris
mkdir -p /backups/kimosiris
chmod 755 /opt/kimosiris-api
echo "✅ Dossiers créés"
echo ""

# ============================================
# 8. Configuration firewall (optionnel)
# ============================================
echo -e "${GREEN}[8/8] Configuration firewall...${NC}"
if command -v ufw &> /dev/null; then
    ufw --force enable
    ufw allow 22/tcp    # SSH
    ufw allow 80/tcp    # HTTP
    ufw allow 443/tcp   # HTTPS
    ufw allow 8000/tcp  # API (temporaire)
    echo "✅ Firewall configuré"
else
    echo "⚠️  UFW non disponible"
fi
echo ""

# ============================================
# Résumé
# ============================================
echo ""
echo "=========================================="
echo -e "${GREEN}✅ Setup VPS terminé !${NC}"
echo "=========================================="
echo ""
echo "Informations serveur :"
echo "  OS      : $(cat /etc/os-release | grep PRETTY_NAME | cut -d'"' -f2)"
echo "  RAM     : $(free -h | awk '/^Mem:/ {print $2}')"
echo "  CPU     : $(nproc) cores"
echo "  Disque  : $(df -h / | awk 'NR==2 {print $4}') disponible"
echo ""
echo "Logiciels installés :"
echo "  Docker         : $(docker --version | cut -d' ' -f3)"
echo "  Docker Compose : $(docker-compose --version | cut -d' ' -f3)"
echo "  Nginx          : $(nginx -v 2>&1 | cut -d'/' -f2)"
echo "  Certbot        : $(certbot --version | cut -d' ' -f2)"
echo "  Git            : $(git --version | cut -d' ' -f3)"
echo ""
echo "Prochaines étapes :"
echo "  1. Upload du projet depuis votre PC"
echo "  2. Configuration .env"
echo "  3. Lancement Docker"
echo "  4. Configuration DNS"
echo "  5. Installation SSL"
echo ""
