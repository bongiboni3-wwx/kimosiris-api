"""
Database Seeding Script
Peuple la base avec données initiales
"""

import sys
import os
from pathlib import Path

# Ajouter le répertoire parent au path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.orm import Session
from app.core.database import SessionLocal, engine
from app.models.user import User
from app.models.fne_excel import CompteOHADA, JournalComptable, ConfigTVA
from app.models.stock import Depot
from app.core.security import get_password_hash
from datetime import datetime
import json

def seed_admin_user(db: Session):
    """Créer utilisateur admin par défaut"""
    print("🔐 Création utilisateur admin...")
    
    admin = db.query(User).filter(User.username == "admin").first()
    if admin:
        print("   ⚠️  Admin existe déjà")
        return
    
    admin = User(
        username="admin",
        email="admin@kimosiris.com",
        hashed_password=get_password_hash("Admin@123"),
        full_name="Administrateur",
        is_active=True,
        is_superuser=True,
        role="admin"
    )
    
    db.add(admin)
    db.commit()
    print("   ✅ Admin créé (username: admin, password: Admin@123)")


def seed_plan_comptable_ohada(db: Session):
    """Créer plan comptable OHADA"""
    print("📊 Création plan comptable OHADA...")
    
    # Vérifier si existe
    if db.query(CompteOHADA).count() > 0:
        print("   ⚠️  Plan comptable existe déjà")
        return
    
    # Comptes principaux OHADA
    comptes = [
        # CLASSE 1 - Comptes de capitaux
        ("101", "Capital social", "1", "bilan", None, "credit"),
        ("106", "Réserves", "1", "bilan", None, "credit"),
        ("11", "Report à nouveau", "1", "bilan", None, "credit"),
        ("12", "Résultat de l'exercice", "1", "bilan", None, "credit"),
        ("16", "Emprunts et dettes", "1", "bilan", None, "credit"),
        
        # CLASSE 2 - Comptes d'immobilisations
        ("21", "Immobilisations incorporelles", "2", "bilan", None, "debit"),
        ("22", "Terrains", "2", "bilan", None, "debit"),
        ("23", "Bâtiments", "2", "bilan", None, "debit"),
        ("24", "Matériel", "2", "bilan", None, "debit"),
        ("28", "Amortissements", "2", "bilan", None, "credit"),
        
        # CLASSE 3 - Comptes de stocks
        ("31", "Marchandises", "3", "bilan", None, "debit"),
        ("32", "Matières premières", "3", "bilan", None, "debit"),
        ("33", "Autres approvisionnements", "3", "bilan", None, "debit"),
        ("37", "Stock de produits", "3", "bilan", None, "debit"),
        
        # CLASSE 4 - Comptes de tiers
        ("401", "Fournisseurs", "4", "bilan", None, "credit"),
        ("411", "Clients", "4", "bilan", None, "debit"),
        ("421", "Personnel - Rémunérations dues", "4", "bilan", None, "credit"),
        ("4431", "TVA collectée", "4", "bilan", None, "credit"),
        ("4451", "TVA déductible", "4", "bilan", None, "debit"),
        ("4456", "TVA à décaisser", "4", "bilan", None, "credit"),
        ("47", "Débiteurs et créditeurs divers", "4", "bilan", None, "debit"),
        
        # CLASSE 5 - Comptes financiers
        ("521", "Banques locales", "5", "bilan", None, "debit"),
        ("531", "Caisse siège social", "5", "bilan", None, "debit"),
        ("57", "Virements internes", "5", "bilan", None, "debit"),
        
        # CLASSE 6 - Comptes de charges
        ("601", "Achats de marchandises", "6", "gestion", None, "debit"),
        ("602", "Achats de matières", "6", "gestion", None, "debit"),
        ("604", "Achats stockés", "6", "gestion", None, "debit"),
        ("61", "Transports", "6", "gestion", None, "debit"),
        ("62", "Services extérieurs A", "6", "gestion", None, "debit"),
        ("63", "Services extérieurs B", "6", "gestion", None, "debit"),
        ("64", "Impôts et taxes", "6", "gestion", None, "debit"),
        ("66", "Charges de personnel", "6", "gestion", None, "debit"),
        ("67", "Frais financiers", "6", "gestion", None, "debit"),
        
        # CLASSE 7 - Comptes de produits
        ("701", "Ventes de marchandises", "7", "gestion", None, "credit"),
        ("702", "Ventes de produits finis", "7", "gestion", None, "credit"),
        ("706", "Services vendus", "7", "gestion", None, "credit"),
        ("71", "Production stockée", "7", "gestion", None, "credit"),
        ("75", "Autres produits de gestion", "7", "gestion", None, "credit"),
        ("77", "Revenus financiers", "7", "gestion", None, "credit"),
        
        # CLASSE 8 - Comptes spéciaux
        ("81", "Valeurs comptables cessions", "8", "gestion", None, "debit"),
        ("82", "Produits de cessions actifs", "8", "gestion", None, "credit"),
    ]
    
    # Créer admin user pour référence
    admin = db.query(User).filter(User.username == "admin").first()
    if not admin:
        print("   ⚠️  Admin n'existe pas, création...")
        seed_admin_user(db)
        admin = db.query(User).filter(User.username == "admin").first()
    
    for numero, intitule, classe, type_compte, parent, sens in comptes:
        compte = CompteOHADA(
            user_id=admin.id,
            numero_compte=numero,
            intitule=intitule,
            classe=classe,
            type_compte=type_compte,
            compte_parent=parent,
            sens_normal=sens,
            actif=True
        )
        db.add(compte)
    
    db.commit()
    print(f"   ✅ {len(comptes)} comptes OHADA créés")


def seed_journaux_comptables(db: Session):
    """Créer journaux comptables"""
    print("📖 Création journaux comptables...")
    
    if db.query(JournalComptable).count() > 0:
        print("   ⚠️  Journaux existent déjà")
        return
    
    admin = db.query(User).filter(User.username == "admin").first()
    
    journaux = [
        ("ACH", "Journal des achats", "achat"),
        ("VTE", "Journal des ventes", "vente"),
        ("BQ", "Journal de banque", "banque"),
        ("CAI", "Journal de caisse", "caisse"),
        ("OD", "Opérations diverses", "od"),
    ]
    
    for code, intitule, type_j in journaux:
        journal = JournalComptable(
            user_id=admin.id,
            code_journal=code,
            intitule=intitule,
            type_journal=type_j,
            actif=True
        )
        db.add(journal)
    
    db.commit()
    print(f"   ✅ {len(journaux)} journaux créés")


def seed_config_tva(db: Session):
    """Créer configuration TVA"""
    print("💰 Création configuration TVA...")
    
    admin = db.query(User).filter(User.username == "admin").first()
    
    if db.query(ConfigTVA).filter(ConfigTVA.user_id == admin.id).first():
        print("   ⚠️  Config TVA existe déjà")
        return
    
    config = ConfigTVA(
        user_id=admin.id,
        compte_tva_collectee="4431",
        compte_tva_deductible="4451",
        compte_ventes_ht="701",
        compte_achats_ht="601",
        taux_tva_normal=18.0,
        taux_tva_reduit=0.0,
        periodicite_declaration="mensuel"
    )
    
    db.add(config)
    db.commit()
    print("   ✅ Configuration TVA créée (taux: 18%)")


def seed_depots(db: Session):
    """Créer dépôts par défaut"""
    print("🏭 Création dépôts...")
    
    if db.query(Depot).count() > 0:
        print("   ⚠️  Dépôts existent déjà")
        return
    
    admin = db.query(User).filter(User.username == "admin").first()
    
    depots = [
        ("DEP001", "Dépôt principal", "Abidjan, Côte d'Ivoire"),
        ("DEP002", "Dépôt secondaire", "Bouaké, Côte d'Ivoire"),
    ]
    
    for code, nom, adresse in depots:
        depot = Depot(
            user_id=admin.id,
            code=code,
            nom=nom,
            adresse=adresse,
            actif=True
        )
        db.add(depot)
    
    db.commit()
    print(f"   ✅ {len(depots)} dépôts créés")


def main():
    """Fonction principale"""
    print("\n" + "="*60)
    print("🌱 SEEDING BASE DE DONNÉES KIMOSIRIS")
    print("="*60 + "\n")
    
    db = SessionLocal()
    
    try:
        # Seeds
        seed_admin_user(db)
        seed_plan_comptable_ohada(db)
        seed_journaux_comptables(db)
        seed_config_tva(db)
        seed_depots(db)
        
        print("\n" + "="*60)
        print("✅ SEEDING TERMINÉ AVEC SUCCÈS")
        print("="*60)
        print("\n📝 Informations de connexion:")
        print("   Username : admin")
        print("   Password : Admin@123")
        print("   Email    : admin@kimosiris.com\n")
        
    except Exception as e:
        print(f"\n❌ ERREUR : {e}")
        db.rollback()
        raise
    
    finally:
        db.close()


if __name__ == "__main__":
    main()
