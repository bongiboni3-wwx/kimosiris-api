#!/usr/bin/env python3
"""
Script d'initialisation de la base de données PostgreSQL
Crée toutes les tables définies dans les models SQLAlchemy
"""

import sys
from pathlib import Path

# Ajouter le dossier parent au PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import Base, postgres_engine, check_postgres_connection
from app.core.logging import get_logger
from app.models import User, Vehicule, Conducteur, Mission, GPSTracker, GPSPosition

logger = get_logger(__name__)


def init_database():
    """
    Initialise la base de données PostgreSQL
    Crée toutes les tables si elles n'existent pas
    """
    logger.info("=" * 60)
    logger.info("🔨 Initialisation Base de Données PostgreSQL")
    logger.info("=" * 60)
    
    # Vérifier connexion
    logger.info("📡 Vérification connexion PostgreSQL...")
    try:
        check_postgres_connection()
        logger.info("✅ Connexion PostgreSQL OK")
    except Exception as e:
        logger.error(f"❌ Impossible de se connecter à PostgreSQL: {e}")
        logger.error("Vérifiez que:")
        logger.error("  - PostgreSQL est démarré")
        logger.error("  - Les credentials dans .env sont corrects")
        logger.error("  - Le firewall autorise la connexion")
        sys.exit(1)
    
    # Créer tables
    logger.info("")
    logger.info("🔨 Création des tables...")
    logger.info("")
    
    try:
        # Importer tous les models (pour que SQLAlchemy les connaisse)
        models_list = [User, Vehicule, Conducteur, Mission, GPSTracker, GPSPosition]
        logger.info(f"📊 Models détectés: {len(models_list)}")
        for model in models_list:
            logger.info(f"   - {model.__tablename__}")
        
        logger.info("")
        
        # Créer toutes les tables
        Base.metadata.create_all(bind=postgres_engine)
        
        logger.info("")
        logger.info("✅ Tables créées avec succès !")
        logger.info("")
        
        # Lister les tables créées
        logger.info("📋 Tables dans la base de données :")
        from sqlalchemy import inspect
        inspector = inspect(postgres_engine)
        tables = inspector.get_table_names()
        
        for table in sorted(tables):
            logger.info(f"   ✓ {table}")
        
        logger.info("")
        logger.info("=" * 60)
        logger.info("✅ Initialisation terminée !")
        logger.info("=" * 60)
        
        return True
        
    except Exception as e:
        logger.error("")
        logger.error("=" * 60)
        logger.error("❌ Erreur lors de la création des tables")
        logger.error("=" * 60)
        logger.error(f"Erreur: {e}")
        logger.exception(e)
        return False


def drop_all_tables():
    """
    ⚠️ DANGER: Supprime toutes les tables
    Utiliser uniquement en développement !
    """
    logger.warning("=" * 60)
    logger.warning("⚠️  SUPPRESSION DE TOUTES LES TABLES")
    logger.warning("=" * 60)
    logger.warning("")
    logger.warning("Cette action est IRRÉVERSIBLE !")
    logger.warning("Toutes les données seront PERDUES !")
    logger.warning("")
    
    confirmation = input("Tapez 'DELETE ALL' pour confirmer: ")
    
    if confirmation != "DELETE ALL":
        logger.info("❌ Opération annulée")
        return False
    
    try:
        Base.metadata.drop_all(bind=postgres_engine)
        logger.warning("✅ Toutes les tables ont été supprimées")
        return True
    except Exception as e:
        logger.error(f"❌ Erreur lors de la suppression: {e}")
        return False


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Gestion base de données PostgreSQL")
    parser.add_argument(
        "--drop",
        action="store_true",
        help="⚠️ Supprimer toutes les tables (DANGER)"
    )
    
    args = parser.parse_args()
    
    if args.drop:
        success = drop_all_tables()
        if success:
            logger.info("")
            logger.info("Voulez-vous recréer les tables ? (O/n)")
            if input().lower() != 'n':
                init_database()
    else:
        init_database()
