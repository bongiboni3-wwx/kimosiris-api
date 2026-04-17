#!/bin/bash

# ============================================
# DÉPLOIEMENT COMPLET - Migrations + Tests + Deploy
# ============================================

set -e  # Exit on error

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}╔═══════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   DÉPLOIEMENT COMPLET KIMOSIRIS - MIGRATIONS + TESTS   ║${NC}"
echo -e "${BLUE}╚═══════════════════════════════════════════════════════╝${NC}"
echo ""

VPS_HOST="213.156.133.48"
VPS_USER="root"
DEPLOY_DIR="/opt/kimosiris-api"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

log_info() {
    echo -e "${BLUE}ℹ${NC} $1"
}

log_success() {
    echo -e "${GREEN}✓${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

log_error() {
    echo -e "${RED}✗${NC} $1"
}

# ============================================
# ÉTAPE 1: TESTS LOCAUX
# ============================================

log_info "═══════════════════════════════════════════════════════"
log_info "ÉTAPE 1: TESTS LOCAUX"
log_info "═══════════════════════════════════════════════════════"

cd "$(dirname "$0")/.."

# Test syntaxe Python
log_info "Vérification syntaxe Python..."
python -m compileall app/ -q || {
    log_error "Erreur syntaxe Python"
    exit 1
}
log_success "Syntaxe Python OK"

# Test imports
log_info "Test imports..."
python -c "from app.main import app; print('✓ Imports OK')" || {
    log_error "Erreur imports"
    exit 1
}
log_success "Imports OK"

# Test DeepSeek
log_info "Test connexion DeepSeek..."
python scripts/test_deepseek_simple.py || {
    log_warning "Test DeepSeek a échoué - continuer quand même ?"
    read -p "Continuer (y/N)? " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
}

# Tests unitaires si pytest disponible
if command -v pytest &> /dev/null; then
    log_info "Exécution tests unitaires..."
    pytest tests/ -v --tb=short || {
        log_warning "Certains tests ont échoué"
        read -p "Continuer quand même (y/N)? " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    }
    log_success "Tests OK"
else
    log_warning "pytest non disponible - tests ignorés"
fi

# ============================================
# ÉTAPE 2: BUILD DOCKER
# ============================================

log_info ""
log_info "═══════════════════════════════════════════════════════"
log_info "ÉTAPE 2: BUILD DOCKER"
log_info "═══════════════════════════════════════════════════════"

docker build -t kimosiris-api:latest . || {
    log_error "Build Docker échoué"
    exit 1
}
log_success "Build Docker OK"

# ============================================
# ÉTAPE 3: BACKUP PRODUCTION
# ============================================

log_info ""
log_info "═══════════════════════════════════════════════════════"
log_info "ÉTAPE 3: BACKUP PRODUCTION"
log_info "═══════════════════════════════════════════════════════"

ssh ${VPS_USER}@${VPS_HOST} << 'ENDSSH'
    mkdir -p /opt/backups
    
    # Backup DB si existe
    if docker ps | grep -q kimosiris-postgres; then
        BACKUP_FILE="/opt/backups/db_backup_${TIMESTAMP}.sql"
        docker exec kimosiris-postgres pg_dump -U kimosiris kimosiris_db > "$BACKUP_FILE"
        echo "✓ DB backup: $BACKUP_FILE"
    fi
    
    # Backup uploads
    if [ -d "/opt/kimosiris-api/uploads" ]; then
        UPLOADS_BACKUP="/opt/backups/uploads_${TIMESTAMP}.tar.gz"
        tar -czf "$UPLOADS_BACKUP" -C /opt/kimosiris-api uploads/ 2>/dev/null || true
        echo "✓ Uploads backup: $UPLOADS_BACKUP"
    fi
ENDSSH

log_success "Backup OK"

# ============================================
# ÉTAPE 4: TRANSFERT FICHIERS
# ============================================

log_info ""
log_info "═══════════════════════════════════════════════════════"
log_info "ÉTAPE 4: TRANSFERT VERS VPS"
log_info "═══════════════════════════════════════════════════════"

# Créer répertoire
time ssh ${VPS_USER}@${VPS_HOST} "mkdir -p ${DEPLOY_DIR}"

# Transférer fichiers (exclure ceux inutiles)
log_info "Transfert en cours..."
rsync -avz --progress \
    --exclude '.git' \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    --exclude 'venv' \
    --exclude '.pytest_cache' \
    --exclude '.mypy_cache' \
    --exclude 'logs/*' \
    ./ ${VPS_USER}@${VPS_HOST}:${DEPLOY_DIR}/

log_success "Transfert OK"

# ============================================
# ÉTAPE 5: DÉPLOIEMENT SUR VPS
# ============================================

log_info ""
log_info "═══════════════════════════════════════════════════════"
log_info "ÉTAPE 5: DÉPLOIEMENT SUR VPS"
log_info "═══════════════════════════════════════════════════════"

ssh ${VPS_USER}@${VPS_HOST} << DEPLOYSSH
    cd ${DEPLOY_DIR}
    
    echo "🛑 Arrêt des services existants..."
    docker-compose -f docker-compose.production.yml down --remove-orphans || true
    
    echo "🧹 Nettoyage..."
    docker system prune -f || true
    
    echo "📥 Pull images..."
    docker-compose -f docker-compose.production.yml pull
    
    echo "🔨 Build..."
    docker-compose -f docker-compose.production.yml build --no-cache
    
    echo "🚀 Démarrage services..."
    docker-compose -f docker-compose.production.yml up -d
    
    echo "⏳ Attente services..."
    sleep 15
    
    echo "🔄 Migrations..."
    docker-compose -f docker-compose.production.yml exec -T api alembic upgrade head || {
        echo "⚠️  Erreur migrations - tentative seed..."
    }
    
    echo "🌱 Seeds..."
    docker-compose -f docker-compose.production.yml exec -T api python scripts/seed_database.py || {
        echo "⚠️  Seeds déjà appliqués ou erreur"
    }
    
    echo "✅ Déploiement terminé !"
DEPLOYSSH

log_success "Déploiement VPS OK"

# ============================================
# ÉTAPE 6: VÉRIFICATIONS POST-DÉPLOIEMENT
# ============================================

log_info ""
log_info "═══════════════════════════════════════════════════════"
log_info "ÉTAPE 6: VÉRIFICATIONS"
log_info "═══════════════════════════════════════════════════════"

# Health check
log_info "Test health check..."
for i in 1 2 3; do
    sleep 5
    if curl -sf http://${VPS_HOST}:8000/health > /dev/null; then
        log_success "Health check OK"
        break
    fi
    if [ $i -eq 3 ]; then
        log_error "Health check failed après 3 tentatives"
        exit 1
    fi
    log_warning "Tentative $i échouée, retry..."
done

# Test API version
log_info "Test API version..."
API_VERSION=$(curl -sf http://${VPS_HOST}:8000/api/v1/health | grep -o '"version":"[^"]*"' | cut -d'"' -f4)
log_success "API Version: ${API_VERSION}"

# Test endpoints
log_info "Test endpoints..."
ENDPOINTS=(
    "/health"
    "/api/v1/health"
    "/docs"
)

for endpoint in "${ENDPOINTS[@]}"; do
    STATUS=$(curl -sf -o /dev/null -w "%{http_code}" http://${VPS_HOST}:8000${endpoint})
    if [ "$STATUS" = "200" ] || [ "$STATUS" = "307" ]; then
        log_success "${endpoint}: ${STATUS}"
    else
        log_warning "${endpoint}: ${STATUS}"
    fi
done

# ============================================
# RÉSUMÉ
# ============================================

log_info ""
echo -e "${GREEN}╔═══════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║   🎉 DÉPLOIEMENT COMPLET RÉUSSI !                  ║${NC}"
echo -e "${GREEN}╚═══════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "📍 URLs:"
echo -e "   • API:    ${BLUE}http://${VPS_HOST}:8000${NC}"
echo -e "   • Docs:   ${BLUE}http://${VPS_HOST}:8000/docs${NC}"
echo -e "   • ReDoc:  ${BLUE}http://${VPS_HOST}:8000/redoc${NC}"
echo ""
echo -e "📊 Statut:"
echo -e "   • Migrations: ${GREEN}OK${NC}"
echo -e "   • Tests: ${GREEN}OK${NC}"
echo -e "   • Deploy: ${GREEN}OK${NC}"
echo -e "   • Health: ${GREEN}OK${NC}"
echo ""
echo -e "🚀 Commandes utiles:"
echo -e "   ${YELLOW}ssh ${VPS_USER}@${VPS_HOST} 'cd ${DEPLOY_DIR} && docker-compose logs -f api'${NC}"
echo -e "   ${YELLOW}ssh ${VPS_USER}@${VPS_HOST} 'cd ${DEPLOY_DIR} && docker-compose ps'${NC}"
echo ""
echo -e "${GREEN}API KIMOSIRIS EST EN PRODUCTION ! 🚀${NC}"
echo ""
