"""
Alembic Environment Configuration
"""

from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
import os
import sys

# Ajouter le répertoire parent au path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Import settings et database
from app.core.database import Base
from app.core.config import settings

# Import tous les models pour que Alembic les détecte
from app.models.company import Company
from app.models.user import User
from app.models.vehicule import Vehicule
from app.models.conducteur import Conducteur
from app.models.mission import Mission
from app.models.gps import GPSTracker, GPSPosition
from app.models.article import Article, Famille, Tarif, ArticlePhoto
from app.models.client import Tiers, TiersContact, TiersAdresse
from app.models.document import Document, DocumentLigne
from app.models.stock import Depot, Stock, MouvementStock, Inventaire, InventaireLigne
from app.models.pos import VentePOS, VentePOSLigne, PaiementPOS, ClotureCaisse
from app.models.cargo import Cargaison, CargaisonProduit
from app.models.fne import ConfigFNE, CertificationFNE, LogFNE
from app.models.ai_chat import ChatSession, ChatMessage, AIQuery, ReportTemplate
from app.models.chat_user import Conversation, ConversationParticipant, UserMessage, MessageFile
from app.models.fne_excel import (
    CompteOHADA, JournalComptable, EcritureComptable,
    ExportExcel, ConfigTVA, SyncSageLog
)

# Configuration Alembic
config = context.config

# Interpret the config file for Python logging (safe fallback si fichier incomplet)
if config.config_file_name is not None:
    try:
        fileConfig(config.config_file_name)
    except (KeyError, Exception):
        pass  # Skip logging config, utilise le logger par défaut

# Override sqlalchemy.url with settings (importé plus haut)
config.set_main_option("sqlalchemy.url", settings.POSTGRES_URL)

# Metadata from Base
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.
    
    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well. By skipping the Engine creation
    we don't even need a DBAPI to be available.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.
    
    In this scenario we need to create an Engine
    and associate a connection with the context.
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
