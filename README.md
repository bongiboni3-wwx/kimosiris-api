# 🌐 Kimosiris API - Backend pour Applications Mobiles

API REST professionnelle pour les applications mobiles SAGE Plus.

## 📋 Informations

- **Domaine** : kimosiris.com
- **API Backend** : api.kimosiris.com
- **Dashboard Admin** : admin.kimosiris.com
- **GPS Tracking** : gps.kimosiris.com
- **Version** : 1.0.0
- **Framework** : FastAPI (Python 3.11+)

## 🏗️ Architecture

```
kimosiris-api/
├── app/                        # Application FastAPI
│   ├── api/                    # Endpoints API
│   │   └── v1/                 # Version 1 de l'API
│   │       ├── auth.py         # Authentification JWT
│   │       ├── camions.py      # Module Camions
│   │       ├── gps.py          # Tracking GPS
│   │       ├── transit.py      # Module Transit
│   │       ├── fne.py          # Module FNE
│   │       └── sage.py         # Lecture Sage (read-only)
│   │
│   ├── core/                   # Configuration centrale
│   │   ├── config.py           # Settings
│   │   ├── security.py         # JWT, passwords
│   │   └── database.py         # Connexions BDD
│   │
│   ├── models/                 # SQLAlchemy models
│   │   ├── user.py
│   │   ├── camions.py
│   │   └── gps.py
│   │
│   ├── schemas/                # Pydantic schemas
│   │   ├── auth.py
│   │   ├── camions.py
│   │   └── gps.py
│   │
│   ├── services/               # Business logic
│   │   ├── camions_service.py
│   │   ├── gps_service.py
│   │   └── sage_service.py
│   │
│   └── main.py                 # Entry point
│
├── deployment/                 # Fichiers déploiement
│   ├── nginx/
│   │   └── kimosiris.conf      # Config Nginx
│   ├── docker/
│   │   ├── Dockerfile
│   │   └── docker-compose.yml
│   └── scripts/
│       ├── deploy.sh
│       └── backup.sh
│
├── tests/                      # Tests unitaires
│   ├── test_auth.py
│   ├── test_camions.py
│   └── test_gps.py
│
├── migrations/                 # Migrations DB (Alembic)
├── .env.example               # Variables d'environnement
├── requirements.txt           # Dépendances Python
└── README.md                  # Cette documentation
```

## 🚀 Installation

### 1. Prérequis
```bash
Python 3.11+
PostgreSQL 15+
Redis 7+
```

### 2. Installation locale
```bash
# Cloner le projet
cd d:\SAGEPLUS\kimosiris-api

# Environnement virtuel
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac

# Installer dépendances
pip install -r requirements.txt

# Copier .env
cp .env.example .env
# Éditer .env avec vos paramètres

# Migrations base de données
alembic upgrade head

# Lancer serveur dev
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Accès
- API : http://localhost:8000
- Documentation : http://localhost:8000/docs
- ReDoc : http://localhost:8000/redoc

## 🔧 Configuration (.env)

```env
# API Configuration
API_TITLE=Kimosiris API
API_VERSION=1.0.0
API_PREFIX=/api/v1
SECRET_KEY=votre-clé-secrète-ultra-longue-256-bits

# Database PostgreSQL (Mobile Sync)
POSTGRES_SERVER=localhost
POSTGRES_PORT=5432
POSTGRES_USER=kimosiris
POSTGRES_PASSWORD=votre-mot-de-passe-sécurisé
POSTGRES_DB=kimosiris_mobile

# Database SQL Server (Sage 100 - READ ONLY)
SQLSERVER_HOST=votre-serveur-sage
SQLSERVER_PORT=1433
SQLSERVER_USER=sage_readonly
SQLSERVER_PASSWORD=votre-mot-de-passe
SQLSERVER_DB=BIJOU

# Redis Cache
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0

# JWT Settings
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# CORS
ALLOWED_ORIGINS=["https://app.kimosiris.com", "https://admin.kimosiris.com"]

# Production
ENVIRONMENT=development  # development | production
```

## 📡 Endpoints API

### Authentification
```
POST   /api/v1/auth/login       # Login
POST   /api/v1/auth/register    # Inscription
POST   /api/v1/auth/refresh     # Refresh token
GET    /api/v1/auth/me          # Profil utilisateur
```

### Camions
```
GET    /api/v1/camions/vehicules              # Liste véhicules
GET    /api/v1/camions/vehicules/{id}         # Détail véhicule
POST   /api/v1/camions/vehicules               # Créer véhicule
PUT    /api/v1/camions/vehicules/{id}         # Modifier véhicule
DELETE /api/v1/camions/vehicules/{id}         # Supprimer véhicule

GET    /api/v1/camions/missions                # Liste missions
GET    /api/v1/camions/missions/{id}          # Détail mission
```

### GPS Tracking
```
GET    /api/v1/gps/positions                   # Toutes positions
GET    /api/v1/gps/positions/{vehicule_id}    # Position véhicule
WS     /api/v1/gps/ws/tracking                # WebSocket temps réel
GET    /api/v1/gps/history/{vehicule_id}      # Historique trajets
```

### FNE
```
GET    /api/v1/fne/certifications              # Liste certifications
GET    /api/v1/fne/certifications/{id}         # Détail certification
POST   /api/v1/fne/certify                     # Certifier document
```

## 🐋 Déploiement Docker

```bash
# Build image
docker-compose build

# Démarrer services
docker-compose up -d

# Vérifier logs
docker-compose logs -f api

# Arrêter services
docker-compose down
```

## 🔒 Sécurité

- ✅ HTTPS obligatoire (SSL/TLS Let's Encrypt)
- ✅ JWT Authentication (Access + Refresh tokens)
- ✅ Rate limiting (100 req/min par IP)
- ✅ CORS configuré
- ✅ SQL injection protection (SQLAlchemy ORM)
- ✅ Input validation (Pydantic)
- ✅ Secrets dans .env (jamais dans le code)

## 📊 Monitoring

- Sentry : Tracking erreurs
- Prometheus : Métriques
- Grafana : Dashboards
- Logs structurés JSON

## 🧪 Tests

```bash
# Tests unitaires
pytest

# Tests avec coverage
pytest --cov=app --cov-report=html

# Tests spécifiques
pytest tests/test_auth.py -v
```

## 📝 Logs

```bash
# Logs de l'API
tail -f logs/kimosiris-api.log

# Logs Docker
docker-compose logs -f api
```

## 🚀 Déploiement Production (LWS VPS)

Voir `deployment/scripts/deploy.sh`

```bash
# Sur le serveur VPS
cd /opt/kimosiris-api
bash deployment/scripts/deploy.sh
```

## 📞 Support

- Email : support@kimosiris.com
- Documentation : https://api.kimosiris.com/docs
- Status : https://status.kimosiris.com

## 📄 Licence

Propriétaire - Kimosiris © 2026
