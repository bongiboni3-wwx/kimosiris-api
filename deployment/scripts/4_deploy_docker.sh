#!/bin/bash
# ============================================
# Kimosiris API - Déploiement Docker
# À exécuter sur le VPS après configuration .env
# ============================================

set -e

echo "=========================================="
echo "  KIMOSIRIS - Déploiement Docker"
echo "=========================================="
echo ""

# Vérifications préalables
echo "[0/6] Vérifications..."

if [ ! -f "/opt/kimosiris-api/.env" ]; then
    echo "❌ ERREUR: .env introuvable !"
    echo "Exécutez d'abord: ./3_configure_env.sh"
    exit 1
fi

if ! command -v docker &> /dev/null; then
    echo "❌ ERREUR: Docker non installé !"
    echo "Exécutez d'abord: ./1_setup_vps.sh"
    exit 1
fi

echo "✅ .env présent"
echo "✅ Docker installé"
echo ""

# Aller dans le dossier Docker
cd /opt/kimosiris-api/deployment/docker

# ============================================
# 1. Arrêter services existants (si présents)
# ============================================
echo "[1/6] Arrêt des services existants..."
docker-compose down 2>/dev/null || true
echo "✅ Services arrêtés"
echo ""

# ============================================
# 2. Pull images Docker
# ============================================
echo "[2/6] Téléchargement images Docker..."
docker-compose pull --quiet
echo "✅ Images téléchargées"
echo ""

# ============================================
# 3. Build image API
# ============================================
echo "[3/6] Build image API..."
docker-compose build --quiet
echo "✅ Image API buildée"
echo ""

# ============================================
# 4. Lancement services
# ============================================
echo "[4/6] Lancement services..."
echo "  - PostgreSQL"
echo "  - Redis"
echo "  - API"
echo "  - Nginx"
echo "  - Celery Workers"

docker-compose up -d

echo "✅ Services lancés"
echo ""

# Attendre que les services démarrent
echo "[5/6] Attente démarrage services (30s)..."
sleep 30

# ============================================
# 5. Vérification statut
# ============================================
echo "[6/6] Vérification statut..."
echo ""

# Statut Docker Compose
docker-compose ps

echo ""

# Test health check
echo "Test health check..."
HEALTH_CHECK=$(curl -s http://localhost:8000/health || echo "FAIL")

if echo "$HEALTH_CHECK" | grep -q "healthy"; then
    echo "✅ API répond correctement"
else
    echo "⚠️  API ne répond pas encore (normal si base de données en cours d'initialisation)"
fi
echo ""

# Test ping
echo "Test ping..."
PING=$(curl -s http://localhost:8000/ping || echo "FAIL")

if echo "$PING" | grep -q "pong"; then
    echo "✅ Ping OK"
else
    echo "⚠️  Ping échoué"
fi
echo ""

# ============================================
# Résumé
# ============================================
echo ""
echo "=========================================="
echo "  ✅ Déploiement Docker terminé !"
echo "=========================================="
echo ""

VPS_IP=$(curl -s ifconfig.me)

echo "Services démarrés :"
echo "  PostgreSQL  : port 5432"
echo "  Redis       : port 6379"
echo "  API         : port 8000"
echo "  Nginx       : port 80"
echo ""

echo "Accès API :"
echo "  Local   : http://localhost:8000"
echo "  Externe : http://${VPS_IP}:8000"
echo "  Docs    : http://${VPS_IP}:8000/docs"
echo ""

echo "Commandes utiles :"
echo "  Logs API       : docker-compose logs -f api"
echo "  Redémarrer API : docker-compose restart api"
echo "  Arrêter tout   : docker-compose down"
echo "  Statut         : docker-compose ps"
echo ""

echo "Prochaines étapes :"
echo "  1. Configurer DNS (api.kimosiris.com → ${VPS_IP})"
echo "  2. Attendre propagation DNS (1-24h)"
echo "  3. Installer SSL (./5_install_ssl.sh)"
echo ""

# Afficher logs en temps réel (optionnel)
read -p "Voulez-vous voir les logs en temps réel ? (o/N) " -n 1 -r
echo
if [[ $REPLY =~ ^[Oo]$ ]]; then
    echo ""
    echo "Affichage logs (Ctrl+C pour quitter)..."
    echo ""
    docker-compose logs -f
fi
