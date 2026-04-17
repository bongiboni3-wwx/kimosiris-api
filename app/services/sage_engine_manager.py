"""
SageEngineManager - Gestionnaire dynamique des connexions SQL Server SAGE
Multi-tenant: chaque utilisateur/entreprise a sa propre connexion SAGE.

Architecture HYBRIDE:
- Priorité: config SAGE personnelle du user
- Fallback: config SAGE de la company
- Cache: engines SQLAlchemy en mémoire (1 par config unique)

Usage:
    from app.services.sage_engine_manager import sage_manager
    
    # Dans une route FastAPI
    engine = sage_manager.get_engine_for_user(current_user)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT * FROM F_ARTICLE"))
"""

import threading
from typing import Optional
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.encryption import decrypt
from app.core.logging import get_logger

logger = get_logger(__name__)


class SageEngineManager:
    """
    Gestionnaire thread-safe des engines SQL Server SAGE.
    
    Cache les engines par signature (host+db+user) pour éviter de recréer
    des connexions. Les engines SQLAlchemy gèrent eux-mêmes le pooling.
    """
    
    def __init__(self):
        self._engines: dict[str, Engine] = {}
        self._lock = threading.Lock()
    
    @staticmethod
    def _build_signature(host: str, port: int, database: str, user: str) -> str:
        """Génère une clé unique pour le cache"""
        return f"{user}@{host}:{port}/{database}"
    
    @staticmethod
    def _build_connection_url(
        host: str,
        port: int,
        database: str,
        user: str,
        password_plaintext: str,
        driver: str = "ODBC Driver 17 for SQL Server",
    ) -> str:
        """Construit l'URL SQLAlchemy pour SQL Server"""
        from urllib.parse import quote_plus
        driver_encoded = driver.replace(" ", "+")
        password_encoded = quote_plus(password_plaintext)
        user_encoded = quote_plus(user)
        
        # Gérer les instances nommées (SERVEUR\INSTANCE)
        if "\\" in host:
            # Format: SERVEUR\INSTANCE -> pas de port
            server_part = host
            return (
                f"mssql+pyodbc://{user_encoded}:{password_encoded}@{server_part}/{database}"
                f"?driver={driver_encoded}&TrustServerCertificate=yes"
            )
        else:
            return (
                f"mssql+pyodbc://{user_encoded}:{password_encoded}@{host}:{port}/{database}"
                f"?driver={driver_encoded}&TrustServerCertificate=yes"
            )
    
    def get_engine(self, sage_config: dict) -> Optional[Engine]:
        """
        Obtient ou crée un engine SQLAlchemy pour une config SAGE.
        
        Args:
            sage_config: Dict avec sqlserver_host, sqlserver_port, sqlserver_database,
                        sqlserver_user, sqlserver_password (chiffré), sqlserver_driver
        
        Returns:
            Engine SQLAlchemy ou None si config invalide
        """
        if not sage_config:
            return None
        
        host = sage_config.get("sqlserver_host")
        port = sage_config.get("sqlserver_port", 1433)
        database = sage_config.get("sqlserver_database")
        user = sage_config.get("sqlserver_user")
        password_encrypted = sage_config.get("sqlserver_password")
        driver = sage_config.get("sqlserver_driver", "ODBC Driver 17 for SQL Server")
        
        if not all([host, database, user, password_encrypted]):
            logger.warning("⚠️ Config SAGE incomplète - connexion impossible")
            return None
        
        signature = self._build_signature(host, port, database, user)
        
        # Check cache (thread-safe)
        with self._lock:
            if signature in self._engines:
                logger.debug(f"🔁 Engine SAGE cache HIT: {signature}")
                return self._engines[signature]
        
        # Déchiffrer password
        password_plaintext = decrypt(password_encrypted)
        if not password_plaintext:
            logger.error(f"❌ Impossible de déchiffrer password SAGE pour {signature}")
            return None
        
        # Construire URL et créer engine
        try:
            url = self._build_connection_url(host, port, database, user, password_plaintext, driver)
            engine = create_engine(
                url,
                pool_pre_ping=True,
                pool_size=3,
                max_overflow=5,
                pool_recycle=3600,  # Recycler après 1h
                echo=False,
            )
            
            # Test rapide de connexion
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            
            # Ajouter au cache
            with self._lock:
                self._engines[signature] = engine
            
            logger.info(f"✅ Engine SAGE créé et testé: {signature}")
            return engine
        except SQLAlchemyError as e:
            logger.error(f"❌ Erreur SQLAlchemy création engine SAGE {signature}: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Erreur inattendue création engine SAGE {signature}: {e}")
            return None
    
    def get_engine_for_user(self, user) -> Optional[Engine]:
        """
        Obtient l'engine SAGE pour un utilisateur.
        Utilise l'architecture hybride (user override ou company fallback).
        
        Args:
            user: Instance User (avec relation company chargée)
        
        Returns:
            Engine SQLAlchemy ou None si pas de config SAGE
        """
        config = user.get_effective_sage_config()
        if not config:
            logger.warning(f"⚠️ Pas de config SAGE pour user {user.id} ({user.email})")
            return None
        
        logger.debug(f"📌 Config SAGE pour user {user.id}: source={config['source']}")
        return self.get_engine(config)
    
    def invalidate(self, sage_config: dict) -> bool:
        """Supprime un engine du cache (utile après changement de password)"""
        host = sage_config.get("sqlserver_host")
        port = sage_config.get("sqlserver_port", 1433)
        database = sage_config.get("sqlserver_database")
        user = sage_config.get("sqlserver_user")
        
        if not all([host, database, user]):
            return False
        
        signature = self._build_signature(host, port, database, user)
        
        with self._lock:
            engine = self._engines.pop(signature, None)
            if engine:
                engine.dispose()
                logger.info(f"🗑️ Engine SAGE invalidé: {signature}")
                return True
        return False
    
    def invalidate_all(self) -> int:
        """Vide complètement le cache (utile pour maintenance)"""
        with self._lock:
            count = len(self._engines)
            for engine in self._engines.values():
                try:
                    engine.dispose()
                except Exception:
                    pass
            self._engines.clear()
        logger.info(f"🗑️ {count} engines SAGE invalidés")
        return count
    
    def test_connection(self, sage_config: dict) -> tuple[bool, str]:
        """
        Test une config SAGE sans la mettre en cache.
        Utile pour l'UI de configuration.
        
        Returns:
            (success, message)
        """
        host = sage_config.get("sqlserver_host")
        port = sage_config.get("sqlserver_port", 1433)
        database = sage_config.get("sqlserver_database")
        user = sage_config.get("sqlserver_user")
        password = sage_config.get("sqlserver_password_plaintext") or decrypt(
            sage_config.get("sqlserver_password", "")
        )
        driver = sage_config.get("sqlserver_driver", "ODBC Driver 17 for SQL Server")
        
        if not all([host, database, user, password]):
            return False, "Configuration incomplète"
        
        try:
            url = self._build_connection_url(host, port, database, user, password, driver)
            test_engine = create_engine(url, pool_pre_ping=True)
            with test_engine.connect() as conn:
                conn.execute(text("SELECT @@VERSION"))
            test_engine.dispose()
            return True, "Connexion SAGE OK"
        except Exception as e:
            return False, str(e)
    
    def stats(self) -> dict:
        """Statistiques du cache"""
        with self._lock:
            return {
                "cached_engines": len(self._engines),
                "signatures": list(self._engines.keys()),
            }


# Instance globale (singleton)
sage_manager = SageEngineManager()
