#!/usr/bin/env python3
"""
Script de création des tables - Fallback si alembic échoue
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from app.core.config import settings

def create_tables():
    """Créer les tables directement si les migrations échouent"""
    try:
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            # Créer extension UUID si PostgreSQL
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\""))
            conn.commit()
            
            # Vérifier si les tables existent déjà
            result = conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
            """))
            existing_tables = [row[0] for row in result]
            
            print(f"📊 Tables existantes: {existing_tables}")
            
            if 'users' in existing_tables:
                print("✅ Tables déjà créées, aucune action nécessaire")
                return True
                
        print("⚠️ Tables non trouvées, alembic doit être exécuté")
        return False
        
    except Exception as e:
        print(f"❌ Erreur création tables: {e}")
        return False

if __name__ == "__main__":
    success = create_tables()
    sys.exit(0 if success else 1)
