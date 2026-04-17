#!/bin/bash
# ============================================
# Kimosiris API - Déploiement VPS LWS
# À exécuter sur le VPS après connexion SSH
# ============================================

set -e  # Arrêter en cas d'erreur

echo ""
echo "========================================"
echo "  KIMOSIRIS API - Déploiement VPS"
echo "========================================"
echo ""

# Couleurs
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 1. Mise à jour système
echo -e "${GREEN}[1/10] Mise à jour du système...${NC}"
apt update && apt upgrade -y
echo "✅ Système mis à jour"
echo ""

# 2. Installation Docker
echo -e "${GREEN}[2/10] Installation Docker...${NC}"
if ! command -v docker &> /dev/null; then
    curl -fsSL https://get.docker.com -o get-docker.sh
    sh get-docker.sh
    rm get-docker.sh
    systemctl start docker
    systemctl enable docker
    echo "✅ Docker installé"
else
    echo "✅ Docker déjà installé"
fi
echo ""

# 3. Installation Docker Compose
echo -e "${GREEN}[3/10] Installation Docker Compose...${NC}"
if ! command -v docker-compose &> /dev/null; then
    apt install -y docker-compose
    echo "✅ Docker Compose installé"
else
    echo "✅ Docker Compose déjà installé"
fi
echo ""

# 4. Installation Nginx
echo -e "${GREEN}[4/10] Installation Nginx...${NC}"
if ! command -v nginx &> /dev/null; then
    apt install -y nginx
    systemctl start nginx
    systemctl enable nginx
    echo "✅ Nginx installé"
else
    echo "✅ Nginx déjà installé"
fi
echo ""

# 5. Installation Certbot (SSL)
echo -e "${GREEN}[5/10] Installation Certbot...${NC}"
if ! command -v certbot &> /dev/null; then
    apt install -y certbot python3-certbot-nginx
    echo "✅ Certbot installé"
else
    echo "✅ Certbot déjà installé"
fi
echo ""

# 6. Installation Git
echo -e "${GREEN}[6/10] Installation Git...${NC}"
if ! command -v git &> /dev/null; then
    apt install -y git
    echo "✅ Git installé"
else
    echo "✅ Git déjà installé"
fi
echo ""

# 7. Création structure dossiers
echo -e "${GREEN}[7/10] Création structure dossiers...${NC}"
mkdir -p /opt/kimosiris-api
mkdir -p /var/log/kimosiris
mkdir -p /backups/kimosiris
echo "✅ Dossiers créés"
echo ""

# 8. Clone projet (manuel)
echo -e "${YELLOW}[8/10] Clone du projet...${NC}"
echo ""
echo "⚠️  ACTION MANUELLE REQUISE ⚠️"
echo ""
echo "Vous devez maintenant cloner votre projet Git :"
echo ""
echo "Option A - Si vous avez un repo Git :"
echo "  cd /opt"
echo "  git clone https://github.com/votre-user/kimosiris-api.git"
echo ""
echo "Option B - Transfert depuis votre PC :"
echo "  Sur votre PC Windows, ouvrir PowerShell :"
echo "  scp -r d:\\SAGEPLUS\\kimosiris-api root@VOTRE_IP_VPS:/opt/"
echo ""
read -p "Appuyez sur ENTRÉE quand c'est fait..."
echo ""

# 9. Configuration .env
echo -e "${GREEN}[9/10] Configuration .env...${NC}"
if [ -f "/opt/kimosiris-api/.env.example" ]; then
    cd /opt/kimosiris-api
    if [ ! -f ".env" ]; then
        cp .env.example .env
        echo "✅ Fichier .env créé"
        echo ""
        echo -e "${YELLOW}⚠️  IMPORTANT : Éditez maintenant le fichier .env !${NC}"
        echo ""
        echo "Paramètres OBLIGATOIRES à configurer :"
        echo "  - ENVIRONMENT=production"
        echo "  - SECRET_KEY=votre-clé-ultra-sécurisée"
        echo "  - POSTGRES_PASSWORD=mot-de-passe-fort"
        echo "  - SQLSERVER_HOST=ip-serveur-sage"
        echo "  - SQLSERVER_PASSWORD=mot-de-passe-sage"
        echo ""
        read -p "Voulez-vous éditer .env maintenant ? (O/n) " edit_env
        if [ "$edit_env" != "n" ]; then
            nano .env
        fi
    else
        echo "✅ Fichier .env existe déjà"
    fi
else
    echo "❌ ERREUR: .env.example introuvable !"
    echo "Vérifiez que le projet est bien dans /opt/kimosiris-api"
    exit 1
fi
echo ""

# 10. Configuration Nginx
echo -e "${GREEN}[10/10] Configuration Nginx...${NC}"
if [ -f "/opt/kimosiris-api/deployment/nginx/kimosiris.conf" ]; then
    # Remplacer les chemins dans la config
    sed -i 's|/etc/letsencrypt/live/api.kimosiris.com|/etc/letsencrypt/live/api.kimosiris.com|g' /opt/kimosiris-api/deployment/nginx/kimosiris.conf
    
    # Copier config temporaire (sans SSL)
    cat > /etc/nginx/sites-available/kimosiris <<EOF
server {
    listen 80;
    server_name api.kimosiris.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    location /api/v1/gps/ws/ {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_read_timeout 3600s;
    }
}
EOF

    # Activer site
    ln -sf /etc/nginx/sites-available/kimosiris /etc/nginx/sites-enabled/
    rm -f /etc/nginx/sites-enabled/default
    
    # Tester config
    nginx -t
    systemctl reload nginx
    echo "✅ Nginx configuré"
else
    echo "⚠️  Config Nginx non trouvée, configuration manuelle requise"
fi
echo ""

# Résumé
echo ""
echo "========================================"
echo "  ✅ Installation terminée !"
echo "========================================"
echo ""
echo "Prochaines étapes :"
echo ""
echo "1. Configurer DNS (dans panel LWS) :"
echo "   api.kimosiris.com → A → $(curl -s ifconfig.me)"
echo ""
echo "2. Attendre propagation DNS (1-24h)"
echo ""
echo "3. Lancer Docker containers :"
echo "   cd /opt/kimosiris-api/deployment/docker"
echo "   docker-compose up -d"
echo ""
echo "4. Installer SSL (après DNS propagé) :"
echo "   certbot --nginx -d api.kimosiris.com"
echo ""
echo "5. Vérifier l'API :"
echo "   curl http://$(curl -s ifconfig.me):8000/health"
echo ""
echo "Documentation complète :"
echo "   /opt/kimosiris-api/QUICK_START.md"
echo ""
