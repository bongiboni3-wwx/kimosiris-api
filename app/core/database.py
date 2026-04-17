"""
Gestion des connexions bases de données
- PostgreSQL (mobile sync - READ/WRITE)
- SQL Server (Sage 100 - READ ONLY)
"""

from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from typing import AsyncGenerator, Generator
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# ============================================
# Base SQLAlchemy
# ============================================
Base = declarative_base()

# ============================================
# PostgreSQL (Mobile Sync Database)
# ============================================

# Engine synchrone
postgres_engine = create_engine(
    settings.POSTGRES_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    echo=settings.DEBUG,
)

# Session synchrone
PostgresSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=postgres_engine,
)

# Engine asynchrone
async_postgres_engine = create_async_engine(
    settings.ASYNC_POSTGRES_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    echo=settings.DEBUG,
)

# Session asynchrone
AsyncPostgresSessionLocal = async_sessionmaker(
    async_postgres_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


def get_postgres_db() -> Generator[Session, None, None]:
    """
    Dependency pour obtenir session PostgreSQL synchrone
    
    Usage:
        @app.get("/items")
        def get_items(db: Session = Depends(get_postgres_db)):
            return db.query(Item).all()
    """
    db = PostgresSessionLocal()
    try:
        yield db
    finally:
        db.close()


# Alias simple pour get_postgres_db (utilisé par toutes les routes)
get_db = get_postgres_db


async def get_async_postgres_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency pour obtenir session PostgreSQL asynchrone
    
    Usage:
        @app.get("/items")
        async def get_items(db: AsyncSession = Depends(get_async_postgres_db)):
            result = await db.execute(select(Item))
            return result.scalars().all()
    """
    async with AsyncPostgresSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ============================================
# SQL Server (Sage 100 - READ ONLY) - Optionnel
# ============================================

sqlserver_engine = None
SQLServerSessionLocal = None

if settings.SQLSERVER_HOST:
    try:
        sqlserver_engine = create_engine(
            settings.SQLSERVER_URL,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            echo=settings.DEBUG,
        )
        SQLServerSessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=sqlserver_engine,
        )
        logger.info("✅ SQL Server (Sage 100) engine initialisé")
    except ImportError as e:
        logger.warning(f"⚠️  SQL Server non disponible (pyodbc/libodbc manquant): {e}")
    except Exception as e:
        logger.warning(f"⚠️  Erreur init SQL Server: {e}")
else:
    logger.info("ℹ️  SQLSERVER_HOST non configuré - Sage 100 désactivé")


def get_sqlserver_db() -> Generator[Session, None, None]:
    """
    Dependency pour obtenir session SQL Server (READ ONLY)
    
    Usage:
        @app.get("/sage/articles")
        def get_articles(db: Session = Depends(get_sqlserver_db)):
            # ATTENTION: READ ONLY !
            return db.execute(text("SELECT * FROM F_ARTICLE")).fetchall()
    """
    if SQLServerSessionLocal is None:
        raise RuntimeError("SQL Server (Sage 100) non configuré ou indisponible")
    db = SQLServerSessionLocal()
    try:
        # Forcer READ ONLY
        db.execute("SET TRANSACTION READ ONLY")
        yield db
    finally:
        db.close()


# ============================================
# Event Listeners (Performance & Monitoring)
# ============================================

@event.listens_for(postgres_engine, "connect")
def receive_postgres_connect(dbapi_conn, connection_record):
    """Callback connexion PostgreSQL"""
    logger.debug("✅ Nouvelle connexion PostgreSQL établie")


@event.listens_for(postgres_engine, "checkout")
def receive_postgres_checkout(dbapi_conn, connection_record, connection_proxy):
    """Callback avant utilisation connexion PostgreSQL"""
    pass


if sqlserver_engine is not None:
    @event.listens_for(sqlserver_engine, "connect")
    def receive_sqlserver_connect(dbapi_conn, connection_record):
        """Callback connexion SQL Server"""
        logger.debug("✅ Nouvelle connexion SQL Server (Sage) établie")


# ============================================
# Initialisation Base de Données
# ============================================

def create_postgres_tables():
    """
    Crée toutes les tables PostgreSQL
    À appeler au démarrage de l'application
    """
    logger.info("🔨 Création des tables PostgreSQL...")
    Base.metadata.create_all(bind=postgres_engine)
    logger.info("✅ Tables PostgreSQL créées")


def drop_postgres_tables():
    """
    Supprime toutes les tables PostgreSQL
    ⚠️ ATTENTION: Utiliser uniquement en développement !
    """
    if not settings.is_development():
        raise RuntimeError("❌ drop_postgres_tables() interdit en production !")
    
    logger.warning("⚠️ Suppression des tables PostgreSQL...")
    Base.metadata.drop_all(bind=postgres_engine)
    logger.warning("✅ Tables PostgreSQL supprimées")


async def check_postgres_connection() -> bool:
    """Vérifie la connexion PostgreSQL"""
    from sqlalchemy import text
    try:
        async with AsyncPostgresSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        logger.info("✅ Connexion PostgreSQL OK")
        return True
    except Exception as e:
        logger.error(f"❌ Connexion PostgreSQL échouée: {e}")
        return False


def check_sqlserver_connection() -> bool:
    """Vérifie la connexion SQL Server (optionnel)"""
    from sqlalchemy import text
    if SQLServerSessionLocal is None:
        logger.debug("ℹ️  SQL Server non configuré - check ignoré")
        return True  # Non configuré = pas d'erreur
    try:
        db = SQLServerSessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        logger.info("✅ Connexion SQL Server (Sage) OK")
        return True
    except Exception as e:
        logger.error(f"❌ Connexion SQL Server échouée: {e}")
        return False


# ============================================
# Utilities
# ============================================

def get_db_info() -> dict:
    """Retourne infos sur les bases de données"""
    return {
        "postgres": {
            "url": settings.POSTGRES_URL.split("@")[-1],  # Masquer password
            "pool_size": postgres_engine.pool.size(),
            "checked_out": postgres_engine.pool.checked_out_connections(),
        },
        "sqlserver": {
            "url": settings.SQLSERVER_URL.split("@")[-1],
            "pool_size": sqlserver_engine.pool.size(),
            "checked_out": sqlserver_engine.pool.checked_out_connections(),
        },
    }
