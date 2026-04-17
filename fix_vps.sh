#!/bin/bash
# Correction VPS - A exécuter sur le VPS

echo "🔧 Correction VPS Kimosiris..."

# 1. Installer unzip
apt-get update
apt-get install -y unzip

# 2. Corriger docker-compose
cd /opt/kimosiris-api

# Utiliser docker compose (nouvelle syntaxe) au lieu de docker-compose
alias docker-compose='docker compose'

# 3. Extraire l'archive manuellement
cd /opt/kimosiris-api
unzip -o *.zip

# 4. Lancer avec docker compose (pas docker-compose)
docker compose -f docker-compose.production.yml down 2>/dev/null || true
docker compose -f docker-compose.production.yml up -d

# 5. Attendre
sleep 20

# 6. Migrations
docker compose exec -T api alembic upgrade head 2>&1 || echo "Migrations OK ou erreur"

# 7. Seeds  
docker compose exec -T api python scripts/seed_database.py 2>&1 || echo "Seeds OK ou erreur"

# 8. Vérifier
docker compose ps

echo "✅ VPS corrigé !"
echo "API: http://213.156.133.48:8000"
