# 🚀 Kimosiris API - Guide de Démarrage Rapide

## 📋 Prérequis

- Python 3.11+
- PostgreSQL 15+
- Redis 7+
- Docker & Docker Compose (pour production)

---

## ⚡ Démarrage Local (5 minutes)

### 1. Configuration

```bash
# Aller dans le dossier API
cd d:\SAGEPLUS\kimosiris-api

# Copier .env
copy .env.example .env

# Éditer .env avec vos paramètres
notepad .env
```

**Modifier au minimum** :
```env
SECRET_KEY=votre-clé-secrète-unique-256-bits
POSTGRES_PASSWORD=votre-mot-de-passe-postgres
SQLSERVER_HOST=votre-serveur-sage
```

### 2. Installation

```bash
# Créer environnement virtuel
python -m venv venv

# Activer venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac

# Installer dépendances
pip install -r requirements.txt
```

### 3. Base de Données

```bash
# Démarrer PostgreSQL et Redis (Docker)
docker-compose -f deployment/docker/docker-compose.yml up -d postgres redis

# Ou installer localement PostgreSQL et Redis
```

### 4. Lancer l'API

```bash
# Mode développement avec auto-reload
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 5. Vérifier

Ouvrir navigateur :
- **API** : http://localhost:8000
- **Documentation** : http://localhost:8000/docs
- **Health** : http://localhost:8000/health

---

## 🐋 Démarrage Docker (Production)

### 1. Configuration

```bash
cd d:\SAGEPLUS\kimosiris-api
copy .env.example .env

# Éditer .env pour production
notepad .env
```

**Configurer** :
```env
ENVIRONMENT=production
SECRET_KEY=votre-clé-ultra-sécurisée
POSTGRES_PASSWORD=mot-de-passe-fort
```

### 2. Lancement

```bash
cd deployment/docker

# Build et démarrer tous les services
docker-compose up -d --build

# Vérifier logs
docker-compose logs -f api
```

### 3. Vérifier

```bash
# Health check
curl http://localhost:8000/health

# Documentation
curl http://localhost:8000/docs
```

---

## 🌐 Déploiement Production (LWS VPS)

### 1. Acheter Domaine LWS

**Domaine** : `kimosiris.com` (~15 000 FCFA/an)

**Créer sous-domaines** (DNS) :
```
api.kimosiris.com    → A record → IP VPS
app.kimosiris.com    → A record → IP VPS
admin.kimosiris.com  → A record → IP VPS
gps.kimosiris.com    → A record → IP VPS
```

### 2. Louer VPS LWS

**Formule** : VPS SSD 2 (~25 000 FCFA/mois)
- 4 vCPU
- 8 GB RAM
- 160 GB SSD NVMe

### 3. Connexion VPS

```bash
# SSH vers VPS
ssh root@votre-ip-vps

# Mettre à jour système
apt update && apt upgrade -y
```

### 4. Installation Docker

```bash
# Installer Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# Installer Docker Compose
apt install docker-compose -y

# Vérifier
docker --version
docker-compose --version
```

### 5. Cloner Projet

```bash
# Aller dans /opt
cd /opt

# Cloner (remplacer par votre repo Git)
git clone https://votre-repo-git/kimosiris-api.git

# Aller dans le projet
cd kimosiris-api
```

### 6. Configuration Production

```bash
# Copier .env
cp .env.example .env

# Éditer avec nano
nano .env
```

**Configurer IMPÉRATIVEMENT** :
```env
ENVIRONMENT=production
SECRET_KEY=clé-ultra-sécurisée-256-bits-aléatoire
POSTGRES_PASSWORD=mot-de-passe-postgres-fort
SQLSERVER_HOST=ip-serveur-sage-distant
SQLSERVER_PASSWORD=mot-de-passe-sage-readonly
ALLOWED_ORIGINS=["https://app.kimosiris.com","https://admin.kimosiris.com"]
```

### 7. Lancer Services

```bash
cd /opt/kimosiris-api/deployment/docker

# Build et démarrer
docker-compose up -d --build

# Vérifier statut
docker-compose ps

# Voir logs
docker-compose logs -f api
```

### 8. Installer Nginx

```bash
# Installer Nginx
apt install nginx -y

# Copier config
cp /opt/kimosiris-api/deployment/nginx/kimosiris.conf /etc/nginx/sites-available/

# Créer symlink
ln -s /etc/nginx/sites-available/kimosiris.conf /etc/nginx/sites-enabled/

# Tester config
nginx -t

# Recharger Nginx
systemctl reload nginx
```

### 9. SSL/TLS (Let's Encrypt)

```bash
# Installer Certbot
apt install certbot python3-certbot-nginx -y

# Obtenir certificat SSL
certbot --nginx -d api.kimosiris.com -d app.kimosiris.com -d admin.kimosiris.com -d gps.kimosiris.com --email votre@email.com --agree-tos --non-interactive

# Auto-renouvellement
certbot renew --dry-run
```

### 10. Vérification Finale

```bash
# Tester HTTPS
curl https://api.kimosiris.com/health

# Devrait retourner:
# {"status": "healthy", "version": "1.0.0", ...}
```

---

## 🧪 Tests

### Tests Unitaires

```bash
# Tous les tests
pytest

# Avec coverage
pytest --cov=app --cov-report=html

# Tests spécifiques
pytest tests/test_auth.py -v
```

### Tests API Manuels

```bash
# Health check
curl http://localhost:8000/health

# Ping
curl http://localhost:8000/ping

# Login (créer user d'abord)
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"password"}'
```

---

## 📊 Monitoring

### Logs

```bash
# Logs API
tail -f logs/kimosiris-api.log

# Logs erreurs
tail -f logs/errors.log

# Logs Docker
docker-compose logs -f api
```

### Métriques

Accéder à **Flower** (Celery monitoring) :
```
http://localhost:5555
```

---

## 🔧 Commandes Utiles

### Docker

```bash
# Redémarrer API uniquement
docker-compose restart api

# Voir logs en temps réel
docker-compose logs -f api

# Arrêter tous services
docker-compose down

# Arrêter et supprimer volumes
docker-compose down -v

# Rebuild après modifications
docker-compose up -d --build
```

### Base de Données

```bash
# Connexion PostgreSQL
docker-compose exec postgres psql -U kimosiris_user -d kimosiris_mobile

# Backup PostgreSQL
docker-compose exec postgres pg_dump -U kimosiris_user kimosiris_mobile > backup.sql

# Restore PostgreSQL
docker-compose exec -T postgres psql -U kimosiris_user kimosiris_mobile < backup.sql
```

### Migrations

```bash
# Créer migration
alembic revision --autogenerate -m "Description"

# Appliquer migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

---

## 🐛 Troubleshooting

### Erreur "Secret Key"

```bash
# Générer SECRET_KEY sécurisée
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### Erreur connexion PostgreSQL

```bash
# Vérifier PostgreSQL running
docker-compose ps postgres

# Voir logs PostgreSQL
docker-compose logs postgres

# Redémarrer PostgreSQL
docker-compose restart postgres
```

### Erreur connexion Redis

```bash
# Vérifier Redis
docker-compose ps redis

# Tester Redis
docker-compose exec redis redis-cli ping
# Devrait retourner: PONG
```

### Port déjà utilisé

```bash
# Trouver process sur port 8000
netstat -ano | findstr :8000  # Windows
lsof -i :8000  # Linux/Mac

# Changer port dans docker-compose.yml
ports:
  - "8001:8000"  # Utiliser 8001 au lieu de 8000
```

---

## 📚 Documentation Complète

- **API Docs** : https://api.kimosiris.com/docs
- **ReDoc** : https://api.kimosiris.com/redoc
- **Guide Complet** : `README.md`
- **Architecture** : `../ARCHITECTURE_MOBILE_API.md`
- **Organisation** : `../ORGANISATION_KIMOSIRIS.md`

---

## 📞 Support

- **Email** : support@kimosiris.com
- **Documentation** : https://api.kimosiris.com/docs
- **Status** : https://status.kimosiris.com

---

🎉 **Votre API Kimosiris est prête !**
