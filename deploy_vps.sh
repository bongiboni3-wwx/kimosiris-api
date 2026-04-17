#!/bin/bash
# Script de déploiement VPS Kimosiris API
set -e

echo "=========================================="
echo "🚀 DÉPLOIEMENT VPS KIMOSIRIS API"
echo "=========================================="

# Couleurs
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Vérifier qu'on est dans le bon répertoire
if [ ! -f "docker-compose.production.yml" ]; then
    echo -e "${RED}❌ ERREUR: docker-compose.production.yml non trouvé${NC}"
    echo "   Veuillez exécuter ce script depuis /opt/kimosiris-api"
    exit 1
fi

echo -e "${YELLOW}📋 Étape 1/7: Arrêt des containers existants...${NC}"
docker compose down 2>/dev/null || true
docker stop $(docker ps -aq --filter "name=kimosiris") 2>/dev/null || true
docker rm $(docker ps -aq --filter "name=kimosiris") 2>/dev/null || true

echo -e "${YELLOW}📋 Étape 2/7: Nettoyage des volumes orphelins...${NC}"
docker volume prune -f 2>/dev/null || true

echo -e "${YELLOW}📋 Étape 3/7: Vérification des fichiers...${NC}"
if [ ! -f "alembic.ini" ]; then
    echo -e "${RED}❌ alembic.ini manquant!${NC}"
    exit 1
fi
if [ ! -f "entrypoint.sh" ]; then
    echo -e "${RED}❌ entrypoint.sh manquant!${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Tous les fichiers présents${NC}"

echo -e "${YELLOW}📋 Étape 4/7: Build et démarrage...${NC}"
docker compose up -d --build

echo -e "${YELLOW}📋 Étape 5/7: Attente démarrage (60s)...${NC}"
sleep 60

echo -e "${YELLOW}📋 Étape 6/7: Vérification santé...${NC}"
# Attendre que l'API réponde
for i in {1..10}; do
    if curl -sf http://localhost:8000/health > /dev/null 2>&1; then
        echo -e "${GREEN}✅ API répond!${NC}"
        break
    fi
    echo "   Tentative $i/10..."
    sleep 5
done

echo -e "${YELLOW}📋 Étape 7/7: Statut final...${NC}"
echo ""
docker compose ps
echo ""

# Test final
if curl -sf http://localhost:8000/health > /dev/null 2>&1; then
    echo -e "${GREEN}==========================================${NC}"
    echo -e "${GREEN}✅ DÉPLOIEMENT RÉUSSI!${NC}"
    echo -e "${GREEN}==========================================${NC}"
    echo ""
    echo "🔗 URLs:"
    echo "   API:     http://localhost:8000"
    echo "   Docs:    http://localhost:8000/docs"
    echo "   Health:  http://localhost:8000/health"
    echo ""
    echo "📊 Containers:"
    docker compose ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
else
    echo -e "${RED}==========================================${NC}"
    echo -e "${RED}❌ ERREUR: API ne répond pas${NC}"
    echo -e "${RED}==========================================${NC}"
    echo ""
    echo "📋 Logs API:"
    docker compose logs api --tail 50
    exit 1
fi
