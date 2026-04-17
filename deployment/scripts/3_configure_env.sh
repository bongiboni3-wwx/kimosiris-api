#!/bin/bash
# ============================================
# Kimosiris API - Configuration .env automatique
# À exécuter sur le VPS après upload
# ============================================

set -e

echo "=========================================="
echo "  KIMOSIRIS - Configuration .env"
echo "=========================================="
echo ""

# Aller dans le projet
cd /opt/kimosiris-api

# Vérifier que .env.example existe
if [ ! -f ".env.example" ]; then
    echo "❌ ERREUR: .env.example introuvable !"
    echo "Assurez-vous que le projet est bien dans /opt/kimosiris-api"
    exit 1
fi

# Copier .env.example vers .env
if [ -f ".env" ]; then
    echo "⚠️  .env existe déjà"
    read -p "Voulez-vous le remplacer ? (o/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Oo]$ ]]; then
        echo "❌ Configuration annulée"
        exit 1
    fi
    cp .env .env.backup.$(date +%Y%m%d_%H%M%S)
    echo "✅ Backup créé : .env.backup.*"
fi

cp .env.example .env
echo "✅ .env créé depuis .env.example"
echo ""

# Génération clé secrète sécurisée
echo "[1/5] Génération SECRET_KEY..."
SECRET_KEY=$(openssl rand -base64 48 | tr -d '\n')
sed -i "s|SECRET_KEY=.*|SECRET_KEY=${SECRET_KEY}|" .env
echo "✅ SECRET_KEY générée (64 caractères aléatoires)"
echo ""

# Configuration environnement
echo "[2/5] Configuration ENVIRONMENT..."
sed -i "s|ENVIRONMENT=.*|ENVIRONMENT=production|" .env
echo "✅ ENVIRONMENT=production"
echo ""

# Configuration PostgreSQL
echo "[3/5] Configuration PostgreSQL..."
echo "Entrez le mot de passe PostgreSQL (appuyez sur Entrée pour générer automatiquement):"
read -s POSTGRES_PWD
if [ -z "$POSTGRES_PWD" ]; then
    POSTGRES_PWD=$(openssl rand -base64 24 | tr -d '\n')
    echo "✅ Mot de passe PostgreSQL généré automatiquement"
else
    echo "✅ Mot de passe PostgreSQL défini"
fi
sed -i "s|POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=${POSTGRES_PWD}|" .env
echo ""

# Configuration SQL Server (optionnel)
echo "[4/5] Configuration SQL Server (Sage)..."
echo "Avez-vous un serveur SQL Server (Sage) à connecter ? (o/N)"
read -n 1 -r
echo
if [[ $REPLY =~ ^[Oo]$ ]]; then
    echo "Adresse IP du serveur SQL Server:"
    read SQLSERVER_HOST
    sed -i "s|SQLSERVER_HOST=.*|SQLSERVER_HOST=${SQLSERVER_HOST}|" .env
    
    echo "Nom d'utilisateur SQL Server:"
    read SQLSERVER_USER
    sed -i "s|SQLSERVER_USER=.*|SQLSERVER_USER=${SQLSERVER_USER}|" .env
    
    echo "Mot de passe SQL Server:"
    read -s SQLSERVER_PWD
    sed -i "s|SQLSERVER_PASSWORD=.*|SQLSERVER_PASSWORD=${SQLSERVER_PWD}|" .env
    echo
    
    echo "Nom de la base de données:"
    read SQLSERVER_DB
    sed -i "s|SQLSERVER_DB=.*|SQLSERVER_DB=${SQLSERVER_DB}|" .env
    
    echo "✅ SQL Server configuré"
else
    echo "⚠️  SQL Server non configuré (peut être fait plus tard)"
fi
echo ""

# Configuration CORS
echo "[5/5] Configuration CORS..."
VPS_IP=$(curl -s ifconfig.me)
sed -i "s|ALLOWED_ORIGINS=.*|ALLOWED_ORIGINS=[\"https://api.kimosiris.com\",\"https://app.kimosiris.com\",\"https://admin.kimosiris.com\",\"http://${VPS_IP}:8000\"]|" .env
echo "✅ CORS configuré pour kimosiris.com et ${VPS_IP}"
echo ""

# Résumé
echo "=========================================="
echo "  ✅ Configuration .env terminée !"
echo "=========================================="
echo ""
echo "Fichier créé : /opt/kimosiris-api/.env"
echo ""
echo "Configuration appliquée :"
echo "  ENVIRONMENT      : production"
echo "  SECRET_KEY       : [généré automatiquement]"
echo "  POSTGRES_PASSWORD: [défini]"
if [[ $REPLY =~ ^[Oo]$ ]]; then
    echo "  SQLSERVER_HOST   : ${SQLSERVER_HOST}"
fi
echo "  ALLOWED_ORIGINS  : kimosiris.com + ${VPS_IP}"
echo ""
echo "⚠️  IMPORTANT: Sauvegardez le mot de passe PostgreSQL !"
echo "Mot de passe PostgreSQL: ${POSTGRES_PWD}"
echo ""
echo "Prochaine étape :"
echo "  cd /opt/kimosiris-api/deployment/docker"
echo "  docker-compose up -d"
echo ""
