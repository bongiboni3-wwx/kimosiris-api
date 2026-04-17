# 📱 PLAN IMPLÉMENTATION COMPLET - API Kimosiris

**Date** : 17 avril 2026 - 23h00  
**Objectif** : Implémenter **100% des fonctionnalités** de SAGE Plus Windows dans l'API mobile

---

## 🎯 VISION GLOBALE

**Application Windows SAGE Plus** :
- **147 services** Python
- **326 composants UI**
- **70+ vues principales**
- **200+ fonctionnalités métier**
- **14,572 lignes** (main.py monolithique)

**API Mobile Cible** :
- **~200 endpoints REST**
- **WebSocket** (GPS tracking temps réel, notifications)
- **100% compatible** Android, iOS, Web
- **Offline-first** avec synchronisation

---

## 📊 MODULES IDENTIFIÉS (14 MODULES PRINCIPAUX)

### ✅ **MODULE 1 : AUTHENTIFICATION & UTILISATEURS**

**Status** : ✅ **100% TERMINÉ**

**Services Windows** :
- `auth_service.py` - Authentification utilisateurs
- `user_store.py` - Gestion utilisateurs
- `user_store_sql.py` - Stockage SQL Server
- `session_manager.py` - Sessions actives
- `user_preferences.py` - Préférences utilisateurs

**Models API créés** :
- ✅ `User` (mobile_users)

**Schemas API créés** :
- ✅ `LoginRequest`, `TokenResponse`, `RegisterRequest`
- ✅ `UserCreate`, `UserUpdate`, `UserResponse`
- ✅ `PasswordChange`, `PasswordReset`

**Endpoints API créés** :
```
✅ POST   /api/v1/auth/register
✅ POST   /api/v1/auth/login
✅ POST   /api/v1/auth/refresh
✅ GET    /api/v1/users/me
✅ PUT    /api/v1/users/me
✅ PUT    /api/v1/users/me/password
```

---

### ⚠️ **MODULE 2 : DASHBOARD & KPIS**

**Status** : ❌ **0% - À CRÉER**

**Services Windows** :
- `dashboard_service.py` (34KB) - KPIs temps réel
- `business_intelligence_service.py` - BI et analyses
- `report_cache_service.py` - Cache rapports
- `sage_report_system.py` - Système rapports

**Fonctionnalités** :
1. **KPIs Temps Réel**
   - CA jour/mois/année
   - Nombre clients actifs
   - Stock valorisé
   - Encours clients
   - Retard moyen paiement
   - Top 5 clients
   - Top 5 articles
   - Alertes stock

2. **Graphiques**
   - CA mensuel (12 mois)
   - CA par famille articles
   - Évolution ventes
   - Rotation stock
   - Performance vendeurs

3. **Activités Récentes**
   - Dernières factures (10)
   - Derniers devis (10)
   - Dernières commandes (10)
   - Mouvements stock récents (20)

**Models API à créer** :
```python
# Pas de model spécifique (données agrégées)
```

**Schemas API à créer** :
```python
schemas/dashboard.py:
- DashboardKPIs
- DashboardChart
- DashboardActivity
- DashboardAlert
```

**Endpoints API à créer** :
```
GET  /api/v1/dashboard/kpis
GET  /api/v1/dashboard/charts/ca_mensuel
GET  /api/v1/dashboard/charts/ca_famille
GET  /api/v1/dashboard/charts/evolution_ventes
GET  /api/v1/dashboard/activities/recent
GET  /api/v1/dashboard/top_clients?limit=5
GET  /api/v1/dashboard/top_articles?limit=5
GET  /api/v1/dashboard/alertes
```

---

### ⚠️ **MODULE 3 : ARTICLES (CATALOGUE PRODUITS)**

**Status** : ❌ **0% - À CRÉER**

**Services Windows** :
- `article_repository.py` - CRUD articles
- `data_service.py` - Accès données génériques
- `search_service.py` - Recherche articles

**Models Windows existants** :
- `Article` (table F_ARTICLE)
- `Famille` (table F_FAMILLE)
- `Tarif` (table F_TARIFC)

**Fonctionnalités** :
1. **CRUD Articles**
   - Créer article
   - Modifier article
   - Supprimer article
   - Dupliquer article
   - Import/Export Excel

2. **Recherche & Filtres**
   - Par référence
   - Par libellé
   - Par code-barres
   - Par famille
   - Par fournisseur
   - Stock disponible

3. **Détails Article**
   - Fiche complète
   - Stock par dépôt
   - Historique mouvements
   - Tarifs multiples
   - Fournisseurs principaux
   - Photos articles

4. **Outils**
   - Calculatrice prix
   - Génération code-barres
   - Étiquettes articles

**Models API à créer** :
```python
models/article.py:
- Article
- Famille
- Tarif
- ArticlePhoto
```

**Schemas API à créer** :
```python
schemas/article.py:
- ArticleBase
- ArticleCreate
- ArticleUpdate
- ArticleResponse
- ArticleWithStock
- ArticleTarif
- FamilleCreate
- FamilleResponse
```

**Endpoints API à créer** :
```
GET    /api/v1/articles?page=1&limit=50&search=&famille=&fournisseur=
POST   /api/v1/articles
GET    /api/v1/articles/{id}
PUT    /api/v1/articles/{id}
DELETE /api/v1/articles/{id}
POST   /api/v1/articles/{id}/duplicate
GET    /api/v1/articles/{id}/stock
GET    /api/v1/articles/{id}/mouvements
GET    /api/v1/articles/{id}/tarifs
POST   /api/v1/articles/{id}/tarifs
GET    /api/v1/articles/{id}/photos
POST   /api/v1/articles/{id}/photos
GET    /api/v1/articles/search?q=
POST   /api/v1/articles/import/excel
GET    /api/v1/articles/export/excel
GET    /api/v1/articles/barcode/{ref}

GET    /api/v1/familles
POST   /api/v1/familles
GET    /api/v1/familles/{id}
GET    /api/v1/familles/{id}/articles
```

---

### ⚠️ **MODULE 4 : CLIENTS (CRM)**

**Status** : ❌ **0% - À CRÉER**

**Services Windows** :
- `tiers_repository.py` - CRUD clients/fournisseurs
- `sage_chat_service.py` - IA pour analyses clients

**Models Windows existants** :
- `Tiers` (table F_COMPTET - CT_Type=0 pour clients)
- `Contact` (table F_CONTACT)

**Fonctionnalités** :
1. **CRUD Clients**
   - Créer client
   - Modifier client
   - Supprimer client
   - Fusionner clients
   - Import/Export

2. **Recherche & Filtres**
   - Par nom/raison sociale
   - Par téléphone
   - Par email
   - Par ville
   - Par CA
   - Par solde

3. **Détails Client**
   - Fiche complète
   - Contacts multiples
   - Adresses livraison
   - Conditions paiement
   - Encours autorisé
   - Historique achats

4. **Actions**
   - Voir documents (factures, devis, BL)
   - Relevé de compte
   - Historique transactions
   - Tableau de bord client
   - Statistiques CA

**Models API à créer** :
```python
models/client.py:
- Client (extends Tiers)
- ClientContact
- ClientAdresse
- ClientDocument (vue agrégée)
```

**Schemas API à créer** :
```python
schemas/client.py:
- ClientBase
- ClientCreate
- ClientUpdate
- ClientResponse
- ClientWithDetails
- ClientStats
- ClientContact
- ClientAdresse
- ClientStatement
```

**Endpoints API à créer** :
```
GET    /api/v1/clients?page=1&limit=50&search=&ville=&ca_min=
POST   /api/v1/clients
GET    /api/v1/clients/{id}
PUT    /api/v1/clients/{id}
DELETE /api/v1/clients/{id}
GET    /api/v1/clients/{id}/documents?type=facture|devis|bl
GET    /api/v1/clients/{id}/statement?date_debut=&date_fin=
GET    /api/v1/clients/{id}/history
GET    /api/v1/clients/{id}/stats
GET    /api/v1/clients/{id}/contacts
POST   /api/v1/clients/{id}/contacts
PUT    /api/v1/clients/{id}/contacts/{contact_id}
DELETE /api/v1/clients/{id}/contacts/{contact_id}
GET    /api/v1/clients/{id}/adresses
POST   /api/v1/clients/{id}/adresses
GET    /api/v1/clients/export/excel
GET    /api/v1/clients/export/pdf
```

---

### ⚠️ **MODULE 5 : FOURNISSEURS (ACHATS)**

**Status** : ❌ **0% - À CRÉER**

**Services Windows** :
- `tiers_repository.py` - CRUD fournisseurs
- (Même structure que Clients mais CT_Type=1)

**Fonctionnalités** : Identiques aux Clients

**Models API** : Réutilise `Tiers` avec type=1

**Endpoints API à créer** :
```
GET    /api/v1/fournisseurs?page=1&limit=50
POST   /api/v1/fournisseurs
GET    /api/v1/fournisseurs/{id}
PUT    /api/v1/fournisseurs/{id}
DELETE /api/v1/fournisseurs/{id}
GET    /api/v1/fournisseurs/{id}/commandes
GET    /api/v1/fournisseurs/{id}/statement
GET    /api/v1/fournisseurs/{id}/stats
```

---

### ⚠️ **MODULE 6 : DOCUMENTS COMMERCIAUX (VENTES & ACHATS)**

**Status** : ❌ **0% - À CRÉER**

**Services Windows** :
- `document_repository.py` - CRUD documents
- `document_workflow_service.py` - Workflow documents
- `facturation_service.py` - Facturation

**Models Windows existants** :
- `DocEntete` (table F_DOCENTETE)
- `DocLigne` (table F_DOCLIGNE)

**Fonctionnalités** :
1. **Types Documents**
   - Devis (type 0)
   - Bons commande (type 1)
   - Bons livraison (type 3)
   - Factures (type 6)
   - Avoirs (type 7)
   - Factures proforma (type 4)

2. **CRUD Documents**
   - Créer document
   - Modifier document
   - Supprimer document
   - Dupliquer document
   - Transformer (Devis → Facture)

3. **Gestion Lignes**
   - Ajouter article
   - Modifier quantité/prix
   - Remises lignes
   - Supprimer ligne
   - Recalculer totaux

4. **Actions**
   - Imprimer PDF
   - Envoyer email
   - Exporter Excel
   - Devis rapide
   - Facture rapide

**Models API à créer** :
```python
models/document.py:
- Document (F_DOCENTETE)
- DocumentLigne (F_DOCLIGNE)
- DocumentType (enum)
```

**Schemas API à créer** :
```python
schemas/document.py:
- DocumentBase
- DocumentCreate
- DocumentUpdate
- DocumentResponse
- DocumentWithLignes
- DocumentLigneCreate
- DocumentLigneUpdate
- DocumentTransform
- DocumentQuickCreate
```

**Endpoints API à créer** :
```
GET    /api/v1/documents?domaine=vente&type=facture&date_debut=&date_fin=
POST   /api/v1/documents
GET    /api/v1/documents/{id}
PUT    /api/v1/documents/{id}
DELETE /api/v1/documents/{id}
GET    /api/v1/documents/{id}/lignes
POST   /api/v1/documents/{id}/lignes
PUT    /api/v1/documents/{id}/lignes/{ligne_id}
DELETE /api/v1/documents/{id}/lignes/{ligne_id}
POST   /api/v1/documents/{id}/transform?to=facture
GET    /api/v1/documents/{id}/pdf
POST   /api/v1/documents/{id}/email
POST   /api/v1/documents/quick/devis
POST   /api/v1/documents/quick/facture
```

---

### ⚠️ **MODULE 7 : STOCK (GESTION STOCKS)**

**Status** : ❌ **0% - À CRÉER**

**Services Windows** :
- `stock_repository.py` - CRUD stock
- (Intégré dans article_repository)

**Models Windows existants** :
- `MouvementStock` (table F_ARTSTOCK)
- `Depot` (table F_DEPOT)

**Fonctionnalités** :
1. **Vues Stock**
   - Mouvements stock
   - Stock valorisé
   - Stock financier
   - Alertes rupture
   - Inventaires physiques

2. **Mouvements**
   - Entrée stock
   - Sortie stock
   - Transfert inter-dépôts
   - Ajustement inventaire

3. **Inventaire Physique**
   - Créer session inventaire
   - Saisie comptages
   - Écarts inventaire
   - Validation inventaire

**Models API à créer** :
```python
models/stock.py:
- Stock (F_ARTSTOCK)
- MouvementStock (F_MOUVART)
- Depot (F_DEPOT)
- Inventaire
- InventaireLigne
```

**Schemas API à créer** :
```python
schemas/stock.py:
- StockResponse
- MouvementCreate
- MouvementResponse
- DepotCreate
- DepotResponse
- InventaireCreate
- InventaireResponse
- InventaireLigneCreate
```

**Endpoints API à créer** :
```
GET    /api/v1/stock/mouvements?article=&depot=&date_debut=&date_fin=
POST   /api/v1/stock/mouvements
GET    /api/v1/stock/valorise?depot=
GET    /api/v1/stock/alertes
GET    /api/v1/stock/inventaires
POST   /api/v1/stock/inventaires
GET    /api/v1/stock/inventaires/{id}
POST   /api/v1/stock/inventaires/{id}/comptages
POST   /api/v1/stock/inventaires/{id}/validate
POST   /api/v1/stock/transfert
GET    /api/v1/stock/registre/{article_id}

GET    /api/v1/depots
POST   /api/v1/depots
GET    /api/v1/depots/{id}
GET    /api/v1/depots/{id}/stock
```

---

### ⚠️ **MODULE 8 : CAISSE / POS (POINT DE VENTE)**

**Status** : ❌ **0% - À CRÉER**

**Services Windows** :
- `pos_service.py` (29KB) - Service POS complet
- `cash_report_service.py` - Rapports caisse

**Fonctionnalités** :
1. **Vente Rapide**
   - Scanner code-barres
   - Recherche article
   - Panier vente
   - Calcul total TTC
   - Remises globales

2. **Paiement**
   - Espèces (rendu monnaie)
   - Carte bancaire
   - Chèque
   - Virement
   - Crédit client
   - Paiements multiples

3. **Clôture Caisse**
   - Fonds de caisse
   - Ventes du jour
   - Encaissements/Décaissements
   - Écart caisse
   - Validation clôture

4. **Tickets**
   - Impression thermique
   - Email ticket
   - Réimpression

**Models API à créer** :
```python
models/pos.py:
- VentePOS
- VentePOSLigne
- PaiementPOS
- ClotureCaisse
```

**Schemas API à créer** :
```python
schemas/pos.py:
- VentePOSCreate
- VentePOSResponse
- PaiementCreate
- ClotureCreate
- ClotureResponse
- TicketResponse
```

**Endpoints API à créer** :
```
POST   /api/v1/pos/vente
GET    /api/v1/pos/article/scan?barcode=
POST   /api/v1/pos/paiement
GET    /api/v1/pos/cloture
POST   /api/v1/pos/cloture
GET    /api/v1/pos/tickets/{id}
POST   /api/v1/pos/tickets/{id}/print
POST   /api/v1/pos/tickets/{id}/email
GET    /api/v1/pos/ventes?date=
GET    /api/v1/pos/stats?date_debut=&date_fin=
```

---

### ✅ **MODULE 9 : CAMIONS (GESTION FLOTTE)** ⭐

**Status** : ✅ **40% TERMINÉ** (Véhicules créés)

**Services Windows** :
- `camions_service.py` (74KB) - Service principal
- `gps_adapter_service.py` - Adaptateur GPS
- `gps_mapping_service.py` - Cartographie
- `gps_sync_manager.py` - Synchronisation GPS
- `gps_universal_adapter.py` - Adaptateur universel
- `gps_vehicle_sync_service.py` - Sync véhicules

**Sous-modules** :
1. ✅ Véhicules (FAIT)
2. ❌ Conducteurs (À FAIRE)
3. ❌ Missions (À FAIRE)
4. ❌ Tracking GPS (À FAIRE)
5. ❌ Carburant (À FAIRE)
6. ❌ Maintenances (À FAIRE)
7. ❌ Incidents (À FAIRE)
8. ❌ Documents véhicules (À FAIRE)
9. ❌ Zones géofencing (À FAIRE)

**À créer** : Voir détails dans ANALYSE_COMPLETE_APP_WINDOWS.md

---

### ⚠️ **MODULE 10 : CARGO / TRANSIT (CONTENEURS)**

**Status** : ❌ **0% - À CRÉER**

**Services Windows** :
- `cargo_service.py` (9KB) - Service cargo

**Fonctionnalités** :
1. **Cargaisons**
   - N° Facture, BL
   - Container (N°, type 20', 40')
   - Port chargement/destination
   - Dates chargement/arrivée
   - Produits transportés
   - Statut (en cours, livré, transit)

2. **Produits Cargaison**
   - Liste produits
   - Quantités
   - Poids/Volume
   - Valeur douanière

**Models API à créer** :
```python
models/cargo.py:
- Cargaison
- CargaisonProduit
- Container
```

**Endpoints API à créer** :
```
GET    /api/v1/cargo/cargaisons
POST   /api/v1/cargo/cargaisons
GET    /api/v1/cargo/cargaisons/{id}
PUT    /api/v1/cargo/cargaisons/{id}
DELETE /api/v1/cargo/cargaisons/{id}
GET    /api/v1/cargo/cargaisons/{id}/produits
POST   /api/v1/cargo/cargaisons/{id}/produits
```

---

### ⚠️ **MODULE 11 : FNE (FACTURATION ÉLECTRONIQUE DGI)**

**Status** : ❌ **0% - À CRÉER**

**Services Windows** :
- `fne_service.py` (118KB) - Service FNE principal
- `fne_config_service.py` - Configuration
- `fne_report_service.py` - Rapports
- `fne_excel_import_service.py` (80KB) - Import Excel
- `fne_excel_standalone_service.py` - Standalone

**Fonctionnalités** :
1. **Certification Factures**
   - Envoyer facture DGI
   - Recevoir QR Code
   - Recevoir MECeF/NIM
   - Génération PDF certifié

2. **Historique FNE**
   - Factures certifiées
   - Statuts certification
   - Logs erreurs
   - Retry automatique

3. **Configuration**
   - IFU Entreprise
   - Token API DGI
   - Mode (test/production)

**Models API à créer** :
```python
models/fne.py:
- CertificationFNE
- LogFNE
- ConfigFNE
```

**Endpoints API à créer** :
```
POST   /api/v1/fne/certify
GET    /api/v1/fne/historique
GET    /api/v1/fne/dashboard
GET    /api/v1/fne/settings
PUT    /api/v1/fne/settings
POST   /api/v1/fne/retry/{id}
GET    /api/v1/fne/{id}/pdf
```

---

### ⚠️ **MODULE 12 : RAPPORTS (33 RAPPORTS)**

**Status** : ❌ **0% - À CRÉER**

**Services Windows** :
- `report_service.py` (193KB) - Service rapports principal
- `dynamic_report_service.py` - Rapports dynamiques
- `margin_report_service.py` - Marges
- `expense_report_service.py` - Frais
- `cash_report_service.py` - Trésorerie

**Catégories** (33 rapports) :
1. **Ventes** (13 rapports)
2. **Stock** (6 rapports)
3. **Finances** (9 rapports)
4. **Achats** (10 rapports)
5. **Caisse** (4 rapports)
6. **Analyses** (5 rapports)

**Endpoints API à créer** :
```
GET    /api/v1/rapports/ventes/ca_client?date_debut=&date_fin=
GET    /api/v1/rapports/ventes/ca_article
GET    /api/v1/rapports/stock/etat_stock
GET    /api/v1/rapports/finances/balance_tiers
GET    /api/v1/rapports/achats/achats_article
POST   /api/v1/rapports/{type}/export?format=excel|pdf
```

---

### ⚠️ **MODULE 13 : DÉPÔTS (MULTI-DÉPÔTS)**

**Status** : ❌ **0% - À CRÉER**

**Endpoints API à créer** :
```
GET    /api/v1/depots
POST   /api/v1/depots
GET    /api/v1/depots/{id}
GET    /api/v1/depots/{id}/stock
POST   /api/v1/depots/transfert
```

---

### ⚠️ **MODULE 14 : PARAMÈTRES / SETTINGS**

**Status** : ❌ **0% - À CRÉER**

**Endpoints API à créer** :
```
GET    /api/v1/settings
PUT    /api/v1/settings
GET    /api/v1/settings/modules
PUT    /api/v1/settings/modules/{module}
```

---

## 📊 RÉCAPITULATIF COMPLET

### **Statistiques Totales**

```
Modules Principaux              : 14
Services Windows identifiés     : 147
Vues/Écrans Windows            : 70+
Fonctionnalités                : 200+

Models SQLAlchemy à créer      : ~40
Schemas Pydantic à créer       : ~80
Endpoints API à créer          : ~200
Services métier à créer        : ~25
```

### **État Actuel**

```
✅ Module 1  : Auth & Users      (100%)
✅ Module 9  : Camions (partial) ( 40%)
❌ Module 2  : Dashboard         (  0%)
❌ Module 3  : Articles          (  0%)
❌ Module 4  : Clients           (  0%)
❌ Module 5  : Fournisseurs      (  0%)
❌ Module 6  : Documents         (  0%)
❌ Module 7  : Stock             (  0%)
❌ Module 8  : POS               (  0%)
❌ Module 10 : Cargo             (  0%)
❌ Module 11 : FNE               (  0%)
❌ Module 12 : Rapports          (  0%)
❌ Module 13 : Dépôts            (  0%)
❌ Module 14 : Paramètres        (  0%)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TOTAL BACKEND API             : ███░░░░░░░░░░░░░░  15% 🚧
```

---

## 🎯 PLAN D'IMPLÉMENTATION (ORDRE PRIORITAIRE)

### **Semaine 1** : Backend Core + Camions
- ✅ Auth & Users (FAIT)
- 🔜 Camions complet (Conducteurs, Missions, GPS)
- 🔜 WebSocket GPS tracking

### **Semaine 2** : CRM + Catalogue
- 🔜 Articles
- 🔜 Clients
- 🔜 Fournisseurs
- 🔜 Dashboard

### **Semaine 3** : Commercial + Stock
- 🔜 Documents (Devis, Factures, BL)
- 🔜 Stock
- 🔜 Caisse/POS

### **Semaine 4** : Modules Avancés
- 🔜 Cargo/Transit
- 🔜 FNE (Certification DGI)
- 🔜 Rapports (33 rapports)
- 🔜 Paramètres

### **Semaine 5-6** : Tests + Mobile
- 🔜 Tests unitaires
- 🔜 Tests intégration
- 🔜 App mobile Flutter
- 🔜 Synchronisation offline

### **Semaine 7-8** : Déploiement Production
- 🔜 SSL/TLS
- 🔜 Monitoring
- 🔜 Documentation complète
- 🔜 Formation utilisateurs

---

## 🚀 PROCHAINE SESSION

**À créer maintenant** :
1. **Conducteurs API** (compléter module Camions)
2. **Missions API** (compléter module Camions)
3. **GPS API + WebSocket** (tracking temps réel)
4. **Articles API** (catalogue produits)
5. **Clients API** (CRM)

---

**Document créé le** : 17 avril 2026 - 23h00  
**Prochaine mise à jour** : Après chaque module terminé  
**Objectif** : API complète en 6-8 semaines
