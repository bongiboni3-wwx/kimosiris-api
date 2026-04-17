# 🚀 DÉPLOIEMENT MANUEL - ÉTAPES PAR ÉTAPES

**Alternative au script automatique** - Exécutez chaque commande manuellement

---

## ✅ ÉTAPE 1: TESTS LOCAUX (2 min)

```powershell
# 1.1 Test syntaxe Python
python -m compileall app/ -q
if ($LASTEXITCODE -eq 0) { Write-Host "✓ Syntaxe OK" -ForegroundColor Green }

# 1.2 Test imports
python -c "from app.main import app; print('✓ Imports OK')"

# 1.3 Test DeepSeek
python scripts/test_deepseek_simple.py
```

---

## ✅ ÉTAPE 2: BUILD DOCKER (5 min)

```powershell
# 2.1 Build image Docker
docker build -t kimosiris-api:latest .

# 2.2 Vérifier image créée
docker images | findstr kimosiris-api
```

---

## ✅ ÉTAPE 3: BACKUP PRODUCTION (1 min)

**SSH vers VPS**:
```powershell
# Connexion VPS
ssh root@213.156.133.48

# Sur le VPS, exécutez:
mkdir -p /opt/backups

# Backup DB si existe
if docker ps | grep -q kimosiris-postgres; then
    docker exec kimosiris-postgres pg_dump -U kimosiris kimosiris_db > /opt/backups/db_backup_$(date +%Y%m%d_%H%M%S).sql
fi

# Quitter SSH
exit
```

---

## ✅ ÉTAPE 4: TRANSFERT FICHIERS (3-5 min)

```powershell
# Créer répertoire sur VPS
ssh root@213.156.133.48 "mkdir -p /opt/kimosiris-api"

# Transfert avec SCP (exécutez depuis D:\SAGEPLUS\kimosiris-api)
# Exclure dossiers inutiles:

# Méthode 1: scp dossier par dossier
scp -r app root@213.156.133.48:/opt/kimosiris-api/
scp -r alembic root@213.156.133.48:/opt/kimosiris-api/
scp -r scripts root@213.156.133.48:/opt/kimosiris-api/
scp -r deployment root@213.156.133.48:/opt/kimosiris-api/
scp requirements.txt root@213.156.133.48:/opt/kimosiris-api/
scp Dockerfile root@213.156.133.48:/opt/kimosiris-api/
scp docker-compose.production.yml root@213.156.133.48:/opt/kimosiris-api/
scp .env root@213.156.133.48:/opt/kimosiris-api/
```

---

## ✅ ÉTAPE 5: DÉPLOIEMENT VPS (5 min)

**SSH vers VPS**:
```powershell
ssh root@213.156.133.48
```

**Sur le VPS**:
```bash
cd /opt/kimosiris-api

# 5.1 Arrêter services existants
docker-compose -f docker-compose.production.yml down --remove-orphans

# 5.2 Nettoyer
docker system prune -f

# 5.3 Pull images
docker-compose -f docker-compose.production.yml pull

# 5.4 Build
docker-compose -f docker-compose.production.yml build --no-cache

# 5.5 Démarrer
docker-compose -f docker-compose.production.yml up -d

# 5.6 Attendre
sleep 15

# 5.7 Migrations
docker-compose -f docker-compose.production.yml exec -T api alembic upgrade head

# 5.8 Seeds
docker-compose -f docker-compose.production.yml exec -T api python scripts/seed_database.py

# 5.9 Vérifier
 docker-compose ps
```

---

## ✅ ÉTAPE 6: VÉRIFICATIONS (2 min)

**Depuis votre machine**:
```powershell
# Test health
curl http://213.156.133.48:8000/health

# Test API
curl http://213.156.133.48:8000/api/v1/health

# Ouvrir docs dans navigateur
start http://213.156.133.48:8000/docs
```

---

## 🎉 RÉSULTAT ATTENDU

```
✅ API accessible: http://213.156.133.48:8000
✅ Documentation: http://213.156.133.48:8000/docs
✅ Health check: OK
✅ Migrations: OK
✅ Seeds: OK
```

---

## ⚡ COMMANDES RAPIDES (Copier/Coller)

### **Tout en un bloc** (si confiant):
```powershell
# ÉTAPE 1: Tests
python -m compileall app/ -q
python scripts/test_deepseek_simple.py

# ÉTAPE 2: Build
docker build -t kimosiris-api:latest .

# ÉTAPE 3-4: Transfert
ssh root@213.156.133.48 "mkdir -p /opt/kimosiris-api"
scp -r app alembic scripts deployment requirements.txt Dockerfile docker-compose.production.yml .env root@213.156.133.48:/opt/kimosiris-api/

# ÉTAPE 5: Deploy (SSH manuel requis)
# Ouvrir terminal SSH et exécuter les commandes de l'étape 5
```

---

## 🔧 DÉPANNAGE

### **Si scp ne fonctionne pas**:
```powershell
# Utiliser FileZilla ou WinSCP à la place
# Hôte: 213.156.133.48
# Utilisateur: root
# Protocole: SFTP (port 22)
# Transférer dossier vers: /opt/kimosiris-api
```

### **Si Docker pas sur VPS**:
```bash
# Installer Docker sur VPS
curl -fsSL https://get.docker.com | sh
```

### **Si erreur migrations**:
```bash
# Sur VPS:
docker-compose -f docker-compose.production.yml exec api bash
alembic current  # Voir version
alembic history  # Voir historique
alembic stamp head  # Forcer à jour
alembic upgrade head  # Appliquer
```

---

## ✅ CHECKLIST POST-DÉPLOIEMENT

- [ ] API répond sur http://213.156.133.48:8000/health
- [ ] Swagger docs accessibles
- [ ] Tables créées en base
- [ ] Admin user créé (admin/Admin@123)
- [ ] DeepSeek configuré
- [ ] Logs sans erreurs

---

## 🚀 PROCHAINE ÉTAPE: SSL

Après déploiement réussi:
```bash
# Sur VPS
apt install certbot python3-certbot-nginx
certbot --nginx -d api.kimosiris.com
```

---

**Prêt ? Commencez par l'ÉTAPE 1 !**
