#!/bin/bash
set -e

echo "🚀 Démarrage API Kimosiris..."

# Attendre que PostgreSQL soit prêt
echo "⏳ Attente PostgreSQL..."
until pg_isready -h postgres -p 5432 -U kimosiris; do
  echo "   PostgreSQL non disponible, nouvelle tentative dans 2s..."
  sleep 2
done
echo "✅ PostgreSQL prêt"

# Attendre Redis
echo "⏳ Attente Redis..."
until python -c "import redis; r = redis.Redis(host='redis', port=6379, password='${REDIS_PASSWORD}', socket_connect_timeout=1); r.ping()" 2>/dev/null; do
  echo "   Redis non disponible, nouvelle tentative dans 2s..."
  sleep 2
done
echo "✅ Redis prêt"

# Vérifier si alembic.ini existe
if [ ! -f "alembic.ini" ]; then
    echo "❌ ERREUR: alembic.ini non trouvé!"
    exit 1
fi

# Exécuter les migrations
echo "🔄 Exécution des migrations..."
alembic upgrade head || {
    echo "⚠️  Erreur migrations, tentative de création des tables..."
    python scripts/create_tables.py 2>/dev/null || true
}

# Créer le répertoire logs si inexistant
mkdir -p /app/logs

# Démarrer l'API avec Gunicorn
echo "🌟 Démarrage Gunicorn..."
exec gunicorn app.main:app \
    --workers 4 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000 \
    --timeout 120 \
    --access-logfile /app/logs/access.log \
    --error-logfile /app/logs/error.log \
    --log-level info \
    --preload
