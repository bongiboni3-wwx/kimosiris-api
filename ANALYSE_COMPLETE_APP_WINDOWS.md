u) # 📱 ANALYSE COMPLÈTE - SAGE Plus lnWindows → API Mobile Kimosiris

**Date**: 17 avril 2026  
**Objectif**: Intégrer **100% des fonctionnalités** de l'application Windows dans l'API mobile (Android, iOS, Web)

---

## 🎯 RÉSUMÉ EXÉCUTIF

**Application Windows SAGE Plus**:
- **14 Modules principaux**
- **70+ Vues/Écrans**
- **200+ Fonctionnalités**
- **14,572 lignes** (main.py) + **70+ modules**

**Cible API Mobile**:
- **Endpoints REST** pour TOUTES les fonctionnalités
- **WebSocket** pour temps réel (GPS, notifications)
- **100% compatible** Android, iOS, Web
- **Offline-first** avec synchronisation

---

## 📊 MODULES DÉTECTÉS DANS APP WINDOWS

### ✅ 1. **DASHBOARD** (Vue Principale)

**Fichiers**:
- `dashboard.py` (47KB)
- `dashboard_modules_ext.py` (12KB)

**Fonctionnalités**:
1. **KPIs Temps Réel**
   - Chiffre d'affaires (jour, mois, année)
   - Nombre clients/fournisseurs actifs
   - Stock valorisé
   - Encours clients
   - Retard moyen paiement
   - Top 5 clients
   - Top 5 articles

2. **Graphiques Interactifs**
   - CA mensuel (12 mois)
   - CA par famille articles
   - Évolution ventes
   - Rotation stock
   - Performance commerciaux

3. **Activités Récentes**
   - Dernières factures
   - Derniers devis
   - Dernières commandes
   - Mouvements stock récents

4. **Actions Rapides**
   - Créer facture
   - Créer devis
   - Enregistrer vente
   - Recherche globale

**API Endpoints Requis**:
```
GET  /api/v1/dashboard/kpis
GET  /api/v1/dashboard/charts/ca_mensuel
GET  /api/v1/dashboard/charts/ca_famille
GET  /api/v1/dashboard/activities/recent
GET  /api/v1/dashboard/top_clients
GET  /api/v1/dashboard/top_articles
```

---

### ✅ 2. **ARTICLES** (Catalogue Produits)

**Fichiers**:
- `articles/articles_view.py`

**Fonctionnalités**:
1. **Gestion Articles**
   - Liste articles (pagination)
   - Recherche multi-critères (ref, libellé, code-barres)
   - Filtrage (famille, fournisseur, stock)
   - Tri (ref, libellé, prix, stock)

2. **CRUD Articles**
   - Créer article
   - Modifier article
   - Supprimer article (avec confirmations)
   - Dupliquer article

3. **Détails Article**
   - Fiche complète
   - Stock par dépôt
   - Historique mouvements
   - Tarifs multiples
   - Fournisseurs liés

4. **Actions**
   - Calculatrice prix
   - Import/Export Excel
   - Génération code-barres
   - Photos articles
   - Multi-dépôts

**API Endpoints Requis**:
```
GET    /api/v1/articles?page=1&limit=50&search=&famille=&fournisseur=
POST   /api/v1/articles
GET    /api/v1/articles/{id}
PUT    /api/v1/articles/{id}
DELETE /api/v1/articles/{id}
GET    /api/v1/articles/{id}/stock
GET    /api/v1/articles/{id}/mouvements
GET    /api/v1/articles/{id}/tarifs
POST   /api/v1/articles/{id}/photo
GET    /api/v1/articles/search?q=
POST   /api/v1/articles/import/excel
GET    /api/v1/articles/export/excel
```

---

### ✅ 3. **CLIENTS** (CRM)

**Fichiers**:
- `clients/clients_view.py`

**Fonctionnalités**:
1. **Gestion Clients**
   - Liste clients
   - Recherche (nom, téléphone, email, ville)
   - Filtrage (CA, solde, statut)
   - Tri multi-colonnes

2. **CRUD Clients**
   - Créer client
   - Modifier client
   - Supprimer client
   - Fusionner clients

3. **Détails Client**
   - Fiche complète
   - Contacts multiples
   - Adresses livraison
   - Conditions paiement
   - Historique achats

4. **Actions Client**
   - Voir documents (factures, devis, BL)
   - Relevé de compte
   - Historique transactions
   - Tableau de bord client
   - Export Excel/PDF

5. **Gestionnaire Contacts**
   - Contacts par client
   - Téléphones multiples
   - Emails multiples
   - Fonction contact

**API Endpoints Requis**:
```
GET    /api/v1/clients?page=1&limit=50&search=
POST   /api/v1/clients
GET    /api/v1/clients/{id}
PUT    /api/v1/clients/{id}
DELETE /api/v1/clients/{id}
GET    /api/v1/clients/{id}/documents
GET    /api/v1/clients/{id}/statement
GET    /api/v1/clients/{id}/history
GET    /api/v1/clients/{id}/contacts
POST   /api/v1/clients/{id}/contacts
GET    /api/v1/clients/{id}/dashboard
GET    /api/v1/clients/export/excel
GET    /api/v1/clients/export/pdf
```

---

### ✅ 4. **FOURNISSEURS** (Achats)

**Fichiers**:
- `fournisseurs/fournisseurs_view.py`

**Fonctionnalités**: (Identiques à Clients)
1. Gestion fournisseurs
2. CRUD fournisseurs
3. Commandes fournisseurs
4. Relevés fournisseurs
5. Historique achats

**API Endpoints Requis**:
```
GET    /api/v1/fournisseurs?page=1&limit=50
POST   /api/v1/fournisseurs
GET    /api/v1/fournisseurs/{id}
PUT    /api/v1/fournisseurs/{id}
DELETE /api/v1/fournisseurs/{id}
GET    /api/v1/fournisseurs/{id}/commandes
GET    /api/v1/fournisseurs/{id}/statement
GET    /api/v1/fournisseurs/{id}/history
```

---

### ✅ 5. **DOCUMENTS COMMERCIAUX** (Ventes)

**Fichiers**:
- `documents/documents_view.py`

**Fonctionnalités**:
1. **Types Documents**
   - Devis
   - Bons de commande
   - Bons de livraison
   - Factures
   - Avoirs
   - Factures proforma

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
   - Suppimer ligne

4. **Actions Documents**
   - Imprimer PDF
   - Envoyer email
   - Exporter Excel
   - Devis rapide
   - Facture rapide

5. **Filtres**
   - Par domaine (Vente/Achat/Stock)
   - Par type
   - Par client/fournisseur
   - Par date
   - Par statut

**API Endpoints Requis**:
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

### ✅ 6. **STOCK** (Gestion Stocks)

**Fichiers**:
- `stock/stock_view.py`

**Fonctionnalités**:
1. **Vues Stock**
   - Mouvements stock
   - Stock valorisé
   - Stock financier
   - Alertes rupture
   - Inventaires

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

4. **Registre Stock**
   - Historique complet article
   - Stock par dépôt
   - Valorisation stock

**API Endpoints Requis**:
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
```

---

### ✅ 7. **CAISSE / POS** (Point de Vente)

**Fichiers**:
- `caisse/pos_view.py`

**Fonctionnalités**:
1. **Vente Rapide**
   - Scanner code-barres
   - Recherche article
   - Panier vente
   - Calcul total TTC

2. **Paiement**
   - Espèces
   - Carte bancaire
   - Chèque
   - Virement
   - Crédit client
   - Paiements multiples

3. **Clôture Caisse**
   - Fonds de caisse
   - Ventes du jour
   - Écart caisse
   - Impression ticket

4. **Tickets**
   - Impression thermique
   - Email ticket
   - Réimpression

**API Endpoints Requis**:
```
POST   /api/v1/pos/vente
GET    /api/v1/pos/article/scan?barcode=
POST   /api/v1/pos/paiement
GET    /api/v1/pos/cloture
POST   /api/v1/pos/cloture
GET    /api/v1/pos/tickets/{id}
POST   /api/v1/pos/tickets/{id}/print
POST   /api/v1/pos/tickets/{id}/email
```

---

### ✅ 8. **CAMIONS** (Gestion Flotte) ⭐ MODULE PRIORITAIRE

**Fichiers**:
- `camions/vehicules.py`
- `camions/conducteurs.py`
- `camions/missions.py`
- `camions/tracking.py` (4 versions)
- `camions/carburant.py`
- `camions/maintenances.py`
- `camions/incidents.py`
- `camions/documents.py`
- `camions/dashboard.py`
- `camions/stats.py`
- `camions/config.py`
- `camions/zones.py`

**Fonctionnalités**:

#### 8.1 **Véhicules**
- CRUD véhicules
- Immatriculation, marque, modèle
- Kilométrage, année
- Tracker GPS assigné
- Photos véhicule
- Assurance, contrôle technique
- Statut (disponible, en mission, maintenance, hors service)

#### 8.2 **Conducteurs**
- CRUD conducteurs
- Permis conduire (type, validité)
- CNI, contact urgence
- Affectation véhicule
- Historique missions
- Statut (actif, congé, suspendu)

#### 8.3 **Missions/Trajets**
- Créer mission
- Affecter véhicule + conducteur
- Départ/Arrivée (lieu, GPS)
- Marchandise transportée
- Client destinataire
- Statut (planifiée, en cours, terminée)
- Distance parcourue
- Temps trajet

#### 8.4 **Tracking GPS** ⭐
- Carte temps réel
- Positions GPS historique
- Traceurs GPS (IMEI, modèle)
- Vitesse instantanée
- Alertes (survitesse, zone interdite)
- Géofencing zones
- Replay trajet
- WebSocket temps réel

#### 8.5 **Carburant**
- Plein carburant
- Litre, coût, km
- Consommation moyenne
- Stations service
- Statistiques conso

#### 8.6 **Maintenances**
- Entretiens préventifs
- Réparations
- Pièces changées
- Coût maintenance
- Alertes révision

#### 8.7 **Incidents**
- Déclaration incident
- Accidents
- Pannes
- Photos incident
- Assurance déclaration

#### 8.8 **Documents Camions**
- Carte grise
- Assurance
- Contrôle technique
- Vignette
- Alertes expiration

#### 8.9 **Dashboard Camions**
- Vue d'ensemble flotte
- KPIs (km total, conso, coûts)
- Carte flotte temps réel
- Alertes maintenance
- Statistiques missions

#### 8.10 **Statistiques**
- Distance parcourue
- Consommation carburant
- Coûts exploitation
- Performance conducteurs
- Taux utilisation

#### 8.11 **Configuration GPS**
- Serveurs GPS
- Traceurs actifs
- Paramètres API GPS
- Fréquence refresh

#### 8.12 **Zones Géographiques**
- Définir zones (géofencing)
- Zones autorisées/interdites
- Alertes entrée/sortie zone

**API Endpoints Requis (CAMIONS)**:
```
# Véhicules
GET    /api/v1/camions/vehicules
POST   /api/v1/camions/vehicules
GET    /api/v1/camions/vehicules/{id}
PUT    /api/v1/camions/vehicules/{id}
DELETE /api/v1/camions/vehicules/{id}
POST   /api/v1/camions/vehicules/{id}/photo

# Conducteurs
GET    /api/v1/camions/conducteurs
POST   /api/v1/camions/conducteurs
GET    /api/v1/camions/conducteurs/{id}
PUT    /api/v1/camions/conducteurs/{id}
DELETE /api/v1/camions/conducteurs/{id}

# Missions
GET    /api/v1/camions/missions
POST   /api/v1/camions/missions
GET    /api/v1/camions/missions/{id}
PUT    /api/v1/camions/missions/{id}
DELETE /api/v1/camions/missions/{id}
POST   /api/v1/camions/missions/{id}/start
POST   /api/v1/camions/missions/{id}/end

# GPS Tracking ⭐
GET    /api/v1/gps/trackers
POST   /api/v1/gps/trackers
GET    /api/v1/gps/trackers/{id}
GET    /api/v1/gps/positions/current
GET    /api/v1/gps/positions/history?tracker_id=&date_debut=&date_fin=
POST   /api/v1/gps/positions
WS     /api/v1/gps/ws/tracking  (WebSocket temps réel)
GET    /api/v1/gps/replay?mission_id=

# Carburant
GET    /api/v1/camions/carburant
POST   /api/v1/camions/carburant
GET    /api/v1/camions/carburant/stats?vehicule_id=

# Maintenances
GET    /api/v1/camions/maintenances
POST   /api/v1/camions/maintenances
GET    /api/v1/camions/maintenances/{id}
GET    /api/v1/camions/maintenances/alertes

# Incidents
GET    /api/v1/camions/incidents
POST   /api/v1/camions/incidents
POST   /api/v1/camions/incidents/{id}/photo

# Documents
GET    /api/v1/camions/documents
POST   /api/v1/camions/documents
GET    /api/v1/camions/documents/alertes_expiration

# Dashboard
GET    /api/v1/camions/dashboard/kpis
GET    /api/v1/camions/dashboard/carte

# Stats
GET    /api/v1/camions/stats/distances
GET    /api/v1/camions/stats/consommation
GET    /api/v1/camions/stats/couts

# Zones
GET    /api/v1/camions/zones
POST   /api/v1/camions/zones
GET    /api/v1/camions/zones/{id}
PUT    /api/v1/camions/zones/{id}
DELETE /api/v1/camions/zones/{id}
```

---

### ✅ 9. **CARGO / TRANSIT** (Conteneurs)

**Fichiers**:
- `cargo/cargo_view.py`

**Fonctionnalités**:
1. **Cargaisons**
   - N° Facture, BL
   - Container (N°, type)
   - Port chargement/destination
   - Dates chargement/arrivée
   - Produits transportés
   - Statut (en cours, livré, transit)

2. **Produits Cargaison**
   - Liste produits
   - Quantités
   - Poids/Volume
   - Valeur douanière

3. **Dashboard Cargo**
   - Cargaisons en cours
   - Valeur totale
   - Alertes retard

4. **Assistant IA Cargo**
   - Questions sur cargaisons
   - Statistiques auto

**API Endpoints Requis**:
```
GET    /api/v1/cargo/cargaisons
POST   /api/v1/cargo/cargaisons
GET    /api/v1/cargo/cargaisons/{id}
PUT    /api/v1/cargo/cargaisons/{id}
DELETE /api/v1/cargo/cargaisons/{id}
GET    /api/v1/cargo/cargaisons/{id}/produits
POST   /api/v1/cargo/cargaisons/{id}/produits
GET    /api/v1/cargo/dashboard
```

---

### ✅ 10. **FNE** (Facturation Électronique DGI Côte d'Ivoire)

**Fichiers**:
- `fne/fne_dashboard.py`
- `fne/fne_certification.py`
- `fne/fne_historique.py`
- `fne/fne_settings.py`

**Fonctionnalités**:
1. **Certification Factures**
   - Envoyer facture DGI
   - Recevoir QR Code
   - Recevoir MECeF/NIM

2. **Historique FNE**
   - Factures certifiées
   - Statuts certification
   - Logs erreurs

3. **Dashboard FNE**
   - Factures certifiées aujourd'hui
   - Taux succès
   - Erreurs en attente

4. **Paramètres FNE**
   - IFU Entreprise
   - Token API DGI
   - Mode (test/production)

**API Endpoints Requis**:
```
POST   /api/v1/fne/certify
GET    /api/v1/fne/historique
GET    /api/v1/fne/dashboard
GET    /api/v1/fne/settings
PUT    /api/v1/fne/settings
```

---

### ✅ 11. **RAPPORTS** (33 Rapports)

**Fichiers**:
- `rapports/rapports_view.py`

**Catégories Rapports**:

#### 11.1 **Ventes** (13 rapports)
- CA par client
- CA par article
- CA par famille
- CA mensuel
- Top clients
- Top articles
- Marge par article
- Marge par client
- ABC clients
- Taux transformation
- Perte clients (churn)
- CA par dépôt
- Analyse remises

#### 11.2 **Stock** (6 rapports)
- État du stock
- Alertes rupture
- Mouvements stock
- Rotation stock
- Surstock (>90j)
- Valorisation par famille

#### 11.3 **Finances** (9 rapports)
- Règlements clients
- Balance tiers
- Déclaration TVA
- Échéancier clients
- Règlements en retard
- Suivi règlements
- DSO commercial
- Dépassement encours
- Analyse litiges

#### 11.4 **Achats** (10 rapports)
- Achats par article
- Articles dormants
- Achats par fournisseur
- Échéancier fournisseurs
- Règlements fournisseurs
- ABC fournisseurs
- Suivi règlements FRS
- Performance fournisseurs
- Évolution prix achat
- Reliquats commandes

#### 11.5 **Caisse & Trésorerie** (4 rapports)
- Journal caisse
- Encaissements/Décaissements
- Prévisions trésorerie
- Rapprochement bancaire

#### 11.6 **Reporting Avancé** (5 rapports)
- Analyse Pareto
- Saisonnalité ventes
- Prévisions ventes
- Scoring clients
- Analyse rentabilité

**API Endpoints Requis**:
```
GET    /api/v1/rapports/ventes/ca_client?date_debut=&date_fin=
GET    /api/v1/rapports/ventes/ca_article
GET    /api/v1/rapports/ventes/ca_mensuel
GET    /api/v1/rapports/stock/etat_stock
GET    /api/v1/rapports/stock/alertes
GET    /api/v1/rapports/finances/balance_tiers
GET    /api/v1/rapports/finances/tva
GET    /api/v1/rapports/achats/achats_article
GET    /api/v1/rapports/caisse/journal
POST   /api/v1/rapports/{type}/export?format=excel|pdf
```

---

### ✅ 12. **DÉPÔTS** (Multi-dépôts)

**Fichiers**:
- `depots/depots_view.py`

**Fonctionnalités**:
- CRUD dépôts
- Stock par dépôt
- Transferts inter-dépôts
- Dépôt principal

**API Endpoints Requis**:
```
GET    /api/v1/depots
POST   /api/v1/depots
GET    /api/v1/depots/{id}
PUT    /api/v1/depots/{id}
DELETE /api/v1/depots/{id}
GET    /api/v1/depots/{id}/stock
```

---

### ✅ 13. **FAMILLES ARTICLES**

**Fichiers**:
- `familles/familles_view.py`

**Fonctionnalités**:
- CRUD familles
- Hiérarchie familles
- Articles par famille

**API Endpoints Requis**:
```
GET    /api/v1/familles
POST   /api/v1/familles
GET    /api/v1/familles/{id}
PUT    /api/v1/familles/{id}
DELETE /api/v1/familles/{id}
GET    /api/v1/familles/{id}/articles
```

---

### ✅ 14. **PARAMÈTRES / SETTINGS**

**Fichiers**:
- `settings/settings_view.py`

**Onglets Paramètres**:
1. Général
2. Base de données
3. Thème
4. Notifications & Sons
5. Modules
6. POS
7. Documents
8. FNE Excel
9. IA (Intelligence Artificielle)
10. Email
11. WhatsApp
12. Rapports IA Auto
13. API / VPN
14. Migration SQL Server

**API Endpoints Requis**:
```
GET    /api/v1/settings
PUT    /api/v1/settings
GET    /api/v1/settings/modules
PUT    /api/v1/settings/modules/{module}
```

---

## 📋 RÉCAPITULATIF COMPLET

### **Statistiques**

```
Modules Principaux       : 14
Vues/Écrans             : 70+
Fonctionnalités         : 200+
Endpoints API Estimés   : 150+
Models SQLAlchemy       : 25+
Schemas Pydantic        : 50+
Services Métier         : 20+
```

### **Priorités Développement**

#### **Phase 1 - Core Backend** ✅ (FAIT)
- ✅ Infrastructure
- ✅ Database + Security + Cache
- ✅ Models (User, Vehicule, Conducteur, Mission, GPS)

#### **Phase 2 - Modules Prioritaires** (2-3 semaines)
1. **Auth API** (Login, Register, JWT)
2. **Camions Module** (Véhicules, Conducteurs, Missions)
3. **GPS Tracking** (Temps réel + WebSocket) ⭐
4. **Dashboard Mobile**
5. **Articles + Stock**

#### **Phase 3 - CRM & Commercial** (2 semaines)
6. Clients
7. Fournisseurs
8. Documents (Devis, Factures)
9. Caisse/POS

#### **Phase 4 - Avancé** (2 semaines)
10. Cargo/Transit
11. FNE (Certification)
12. Rapports (33 rapports)
13. Paramètres

---

## 🚀 PLAN D'IMPLÉMENTATION

### **Semaine 1-2** : Backend Core + Camions
- Models complets
- Schemas Pydantic
- Auth API
- Camions CRUD API
- GPS Tracking API + WebSocket

### **Semaine 3-4** : CRM + Commercial
- Clients API
- Fournisseurs API
- Articles API
- Documents API
- Stock API

### **Semaine 5-6** : Avancé + Mobile
- Cargo API
- FNE API
- Rapports API
- App Mobile Flutter (UI)

### **Semaine 7-8** : Tests + Déploiement
- Tests unitaires
- Tests intégration
- Documentation API
- Déploiement production

---

## 📱 ARCHITECTURE APP MOBILE

### **Écrans Mobiles**

1. **Splash Screen**
2. **Login / Register**
3. **Dashboard**
4. **Menu Latéral** (14 modules)
5. **Véhicules** (Liste + Détails + Form)
6. **Conducteurs** (Liste + Détails + Form)
7. **Missions** (Liste + Détails + Form + Carte)
8. **Tracking GPS** (Carte temps réel)
9. **Clients** (Liste + Détails)
10. **Articles** (Liste + Scanner)
11. **Documents** (Liste + Création)
12. **Stock** (Inventaire mobile)
13. **Rapports** (Graphiques)
14. **Paramètres**

---

## 🎯 CONCLUSION

**L'application Windows SAGE Plus contient 200+ fonctionnalités** réparties sur **14 modules**.

**Pour l'API mobile**, nous devons implémenter **~150 endpoints REST** + **WebSocket GPS** pour couvrir 100% des besoins.

**Priorité absolue** : **Module Camions + GPS Tracking** (déjà modélisé à 100%)

**Prochaine étape** : Continuer avec **Schemas Pydantic** puis **API Routes**

---

**Document créé le** : 17 avril 2026  
**Prochaine mise à jour** : Après implémentation Schemas Pydantic
