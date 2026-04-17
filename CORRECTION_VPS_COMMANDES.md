# 🔧 CORRECTION VPS - COMMANDES ÉTAPE PAR ÉTAPE

## **ÉTAPE 1 : Se connecter au VPS**

```powershell
ssh root@213.156.133.48
```

**Entrez votre mot de passe root quand demandé**

---

## **ÉTAPE 2 : Une fois connecté sur le VPS, exécutez ces commandes**

### **2.1 Installer unzip (pour extraire l'archive)**
```bash
apt-get update && apt-get install -y unzip
```

### **2.2 Aller dans le répertoire de l'application**
```bash
cd /opt/kimosiris-api
```

### **2.3 Extraire l'archive**
```bash
unzip -o kimosiris_deploy_*.zip
```

### **2.4 Corriger les permissions**
```bash
chmod +x scripts/*.py
```

---

## **ÉTAPE 3 : Lancer Docker (avec la nouvelle syntaxe)**

### **3.1 Arrêter les anciens containers (si existants)**
```bash
docker compose -f docker-compose.production.yml down 2>/dev/null || true
```

### **3.2 Nettoyer Docker**
```bash
docker system prune -f
```

### **3.3 Démarrer les services**
```bash
docker compose -f docker-compose.production.yml up -d
```

**⚠️ Important** : Utilisez `docker compose` (sans tiret) pas `docker-compose`

---

## **ÉTAPE 4 : Attendre et vérifier**

### **4.1 Attendre 30 secondes que les services démarrent**
```bash
sleep 30
```

### **4.2 Vérifier les containers**
```bash
docker compose ps
```

**Vous devriez voir :**
- postgres : running
- redis : running  
- api : running
- nginx : running

---

## **ÉTAPE 5 : Migrations base de données**

### **5.1 Appliquer les migrations**
```bash
docker compose exec -T api alembic upgrade head
```

**Résultat attendu :**
```
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl
INFO  [alembic.runtime.migration] Will assume transactional DDL
INFO  [alembic.runtime.migration] Running upgrade  -> 001, Initial schema with all models
```

---

## **ÉTAPE 6 : Insérer les données initiales (Seeds)**

### **6.1 Exécuter les seeds**
```bash
docker compose exec -T api python scripts/seed_database.py
```

**Résultat attendu :**
```
🌱 SEEDING BASE DE DONNÉES KIMOSIRIS
✅ Admin créé (username: admin, password: Admin@123)
✅ 40 comptes OHADA créés
✅ 5 journaux créés
✅ Configuration TVA créée
✅ 2 dépôts créés
```

---

## **ÉTAPE 7 : Vérification finale**

### **7.1 Tester l'API**
```bash
curl http://localhost:8000/health
```

**Résultat attendu :**
```json
{"status": "healthy", "version": "1.0.0"}
```

### **7.2 Vérifier les logs**
```bash
docker compose logs api | tail -20
```

---

## **ÉTAPE 8 : Quitter le VPS**

```bash
exit
```

---

## **ÉTAPE 9 : Tester depuis votre machine**

```powershell
# Test health
curl http://213.156.133.48:8000/health

# Ouvrir la documentation
start http://213.156.133.48:8000/docs
```

---

## 📋 **RÉCAPITULATIF - BLOC COMPLET**

**Copiez-collez ce bloc entier sur le VPS :**

```bash
apt-get update && apt-get install -y unzip && \
cd /opt/kimosiris-api && \
unzip -o kimosiris_deploy_*.zip && \
chmod +x scripts/*.py && \
docker compose -f docker-compose.production.yml down 2>/dev/null || true && \
docker system prune -f && \
docker compose -f docker-compose.production.yml up -d && \
sleep 30 && \
docker compose exec -T api alembic upgrade head && \
docker compose exec -T api python scripts/seed_database.py && \
echo "=== VERIFICATION ===" && \
docker compose ps && \
curl http://localhost:8000/health && \
echo "✅ DEPLOIEMENT TERMINE !"
```

---

## 🎉 **APRÈSSUCCÈS**

L'API sera accessible sur :
- **API** : http://213.156.133.48:8000
- **Docs** : http://213.156.133.48:8000/docs
- **Admin** : admin / Admin@123

---

## ⚠️ **SI ERREUR**

Si vous voyez une erreur, arrêtez et copiez le message d'erreur exact.

Les erreurs courantes :
1. **"docker: command not found"** → Installer Docker
2. **"port already in use"** → Arrêter le service existant
3. **"permission denied"** → Ajouter `sudo` devant les commandes

**Prêt ? Commencez par ÉTAPE 1 : `ssh root@213.156.133.48`**
