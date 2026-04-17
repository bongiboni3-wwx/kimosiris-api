# 🚀 DÉPLOIEMENT FINAL VPS

## 📋 **SITUATION**
Le VPS a déjà des fichiers mais c'est une **ancienne version** (avril 16, 23h).
Il manque les fichiers essentiels du nouveau déploiement.

---

## ✅ **SOLUTION RAPIDE - Transférer les fichiers manquants**

### **ÉTAPE 1 : Depuis Windows, transférez les fichiers manquants**

```powershell
# Se placer dans le dossier
cd D:\SAGEPLUS\kimosiris-api

# Transférer les fichiers essentiels manquants
scp -r alembic root@213.156.133.48:/opt/kimosiris-api/
scp -r scripts root@213.156.133.48:/opt/kimosiris-api/
scp Dockerfile root@213.156.133.48:/opt/kimosiris-api/
scp docker-compose.production.yml root@213.156.133.48:/opt/kimosiris-api/
scp .env root@213.156.133.48:/opt/kimosiris-api/
scp requirements.txt root@213.156.133.48:/opt/kimosiris-api/
```

---

### **ÉTAPE 2 : Connectez-vous au VPS et déployez**

```bash
ssh root@213.156.133.48
```

**Sur le VPS, exécutez :**

```bash
cd /opt/kimosiris-api

# Vérifier que tous les fichiers sont là
ls -la

# Vérifier docker compose
which docker

# Si Docker Compose V2 (docker compose sans tiret)
docker compose version

# Lancer le déploiement
docker compose -f docker-compose.production.yml down 2>/dev/null || true
docker system prune -f
docker compose -f docker-compose.production.yml up -d --build

# Attendre
sleep 30

# Vérifier
```

---

### **ÉTAPE 3 : Migrations et Seeds**

**Continuez sur le VPS :**

```bash
# Migrations
docker compose exec -T api alembic upgrade head

# Seeds (admin + OHADA)
docker compose exec -T api python scripts/seed_database.py

# Vérifier containers
docker compose ps

# Test API
curl http://localhost:8000/health
```

---

## 🎉 **VÉRIFICATION**

**Depuis Windows :**

```powershell
# Test API
curl http://213.156.133.48:8000/health

# Ouvrir docs
start http://213.156.133.48:8000/docs
```

---

## ⚠️ **ERREURS POSSIBLES ET SOLUTIONS**

### **Si "docker compose" n'existe pas :**
```bash
# Installer Docker Compose V2
apt-get install -y docker-compose-plugin
# Ou utiliser l'ancien :
docker-compose -f docker-compose.production.yml up -d
```

### **Si erreur "port already in use" :**
```bash
# Trouver et arrêter le process
netstat -tlnp | grep 8000
kill -9 <PID>
```

### **Si migrations échouent :**
```bash
# Voir les logs
docker compose logs api | tail -50

# Entrer dans le container
docker compose exec api bash
alembic current
alembic history
alembic upgrade head
```

---

## 📋 **BLOC COMPLET VPS (Copier/Coller)**

**Sur le VPS après transfert des fichiers :**

```bash
cd /opt/kimosiris-api && \
docker compose -f docker-compose.production.yml down 2>/dev/null || true && \
docker system prune -f && \
docker compose -f docker-compose.production.yml up -d --build && \
sleep 30 && \
docker compose exec -T api alembic upgrade head && \
docker compose exec -T api python scripts/seed_database.py && \
echo "=== VÉRIFICATION ===" && \
docker compose ps && \
curl http://localhost:8000/health && \
echo "✅ API EN LIGNE !"
```

---

## 🚀 **PROCHAINES ÉTAPES APRÈSDÉPLOIEMENT**

1. **SSL Let's Encrypt** (pour HTTPS)
2. **Monitoring** (Prometheus/Grafana)
3. **Tests charge**
4. **Documentation finale**

**Commencez par les transferts SCP (ÉTAPE 1) !**
