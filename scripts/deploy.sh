#!/bin/bash

# ============================================
# Script de déploiement Kimosiris API
# Usage: ./scripts/deploy.sh [environment]
# ============================================

set -e  # Exit on error

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Variables
ENVIRONMENT=${1:-production}
VPS_HOST="213.156.133.48"
VPS_USER="root"
DEPLOY_DIR="/opt/kimosiris-api"
BACKUP_DIR="/opt/backups"

echo -e "${BLUE}╔══════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   DÉPLOIEMENT KIMOSIRIS API ${ENVIRONMENT^^}   ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════════╝${NC}"
echo ""

# ============================================
# Fonctions
# ============================================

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
# Vérifications pré-déploiement
# ============================================

log_info "Vérification des prérequis..."

# Vérifier que docker-compose.production.yml existe
if [ ! -f "docker-compose.production.yml" ]; then
    log_error "docker-compose.production.yml introuvable"
    exit 1
fi

# Vérifier que .env existe
if [ ! -f ".env" ]; then
    log_warning ".env introuvable, création depuis .env.example..."
    cp .env.example .env
    log_warning "⚠️  IMPORTANT: Éditer .env avec vos vraies valeurs !"
    exit 1
fi

log_success "Prérequis OK"

# ============================================
# Tests locaux
# ============================================

log_info "Exécution tests locaux..."

# Tests unitaires
if command -v pytest &> /dev/null; then
    pytest tests/ -v --tb=short || {
        log_error "Tests échoués"
        read -p "Continuer quand même ? (y/N) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    }
    log_success "Tests OK"
else
    log_warning "pytest non installé, tests ignorés"
fi

# ============================================
# Build Docker image
# ============================================

log_info "Build de l'image Docker..."

docker build -t kimosiris-api:latest . || {
    log_error "Build Docker échoué"
    exit 1
}

log_success "Image Docker construite"

# ============================================
# Backup de la production
# ============================================

log_info "Backup de la production actuelle..."

ssh ${VPS_USER}@${VPS_HOST} << 'ENDSSH'
    # Créer dossier backup
    mkdir -p /opt/backups
    
    # Backup base de données
    if docker ps | grep -q kimosiris-postgres; then
        BACKUP_FILE="/opt/backups/db_backup_$(date +%Y%m%d_%H%M%S).sql"
        docker exec kimosiris-postgres pg_dump -U kimosiris kimosiris_db > $BACKUP_FILE
        echo "✓ Database backed up to $BACKUP_FILE"
    fi
    
    # Backup fichiers uploads
    if [ -d "/opt/kimosiris-api/uploads" ]; then
        UPLOADS_BACKUP="/opt/backups/uploads_backup_$(date +%Y%m%d_%H%M%S).tar.gz"
        tar -czf $UPLOADS_BACKUP -C /opt/kimosiris-api uploads/
        echo "✓ Uploads backed up to $UPLOADS_BACKUP"
    fi
    
    # Garder seulement les 7 derniers backups
    find /opt/backups -name "*.sql" -mtime +7 -delete
    find /opt/backups -name "*.tar.gz" -mtime +7 -delete
ENDSSH

log_success "Backup terminé"

# ============================================
# Transfert des fichiers
# ============================================

log_info "Transfert des fichiers vers VPS..."

# Créer dossier de déploiement
ssh ${VPS_USER}@${VPS_HOST} "mkdir -p ${DEPLOY_DIR}"

# Transférer fichiers
rsync -avz --progress \
    --exclude '.git' \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    --exclude 'venv' \
    --exclude 'tests' \
    --exclude '.pytest_cache' \
    --exclude 'logs/*' \
    --exclude '.env.example' \
    ./ ${VPS_USER}@${VPS_HOST}:${DEPLOY_DIR}/

log_success "Fichiers transférés"

# ============================================
# Déploiement sur VPS
# ============================================

log_info "Déploiement sur VPS..."

ssh ${VPS_USER}@${VPS_HOST} << ENDSSH
    cd ${DEPLOY_DIR}
    
    # Arrêter services existants
    if [ -f "docker-compose.production.yml" ]; then
        echo "⏸  Arrêt des services..."
        docker-compose -f docker-compose.production.yml down
    fi
    
    # Pull images
    echo "📥 Pull des images Docker..."
    docker-compose -f docker-compose.production.yml pull
    
    # Build services
    echo "🔨 Build des services..."
    docker-compose -f docker-compose.production.yml build
    
    # Démarrer services
    echo "🚀 Démarrage des services..."
    docker-compose -f docker-compose.production.yml up -d
    
    # Attendre que l'API soit prête
    echo "⏳ Attente démarrage API..."
    sleep 10
    
    # Vérifier santé
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ API démarrée avec succès"
    else
        echo "❌ Erreur démarrage API"
        docker-compose -f docker-compose.production.yml logs api
        exit 1
    fi
    
    # Appliquer migrations
    echo "🔄 Application migrations..."
    docker-compose -f docker-compose.production.yml exec -T api alembic upgrade head
    
    # Logs
    echo "📋 Derniers logs:"
    docker-compose -f docker-compose.production.yml logs --tail=50 api
ENDSSH

log_success "Déploiement terminé"

# ============================================
# Tests post-déploiement
# ============================================

log_info "Tests post-déploiement..."

# Test health check
if curl -f http://${VPS_HOST}:8000/health > /dev/null 2>&1; then
    log_success "Health check OK"
else
    log_error "Health check échoué"
    exit 1
fi

# Test API version
API_VERSION=$(curl -s http://${VPS_HOST}:8000/api/v1/health | grep -o '"version":"[^"]*"' | cut -d'"' -f4)
log_success "API Version: ${API_VERSION}"

# ============================================
# Résumé
# ============================================

echo ""
echo -e "${GREEN}╔══════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║   DÉPLOIEMENT RÉUSSI ! 🎉               ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════╝${NC}"
echo ""
echo -e "📍 URLs:"
echo -e "   • API:     ${BLUE}http://${VPS_HOST}:8000${NC}"
echo -e "   • Docs:    ${BLUE}http://${VPS_HOST}:8000/docs${NC}"
echo -e "   • ReDoc:   ${BLUE}http://${VPS_HOST}:8000/redoc${NC}"
echo -e "   • Flower:  ${BLUE}http://${VPS_HOST}:5555${NC}"
echo ""
echo -e "📊 Commandes utiles:"
echo -e "   • Logs:    ${YELLOW}ssh ${VPS_USER}@${VPS_HOST} 'cd ${DEPLOY_DIR} && docker-compose logs -f api'${NC}"
echo -e "   • Status:  ${YELLOW}ssh ${VPS_USER}@${VPS_HOST} 'cd ${DEPLOY_DIR} && docker-compose ps'${NC}"
echo -e "   • Restart: ${YELLOW}ssh ${VPS_USER}@${VPS_HOST} 'cd ${DEPLOY_DIR} && docker-compose restart api'${NC}"
echo ""
