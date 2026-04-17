"""
AI Chat Models - Assistant IA Sage
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

from app.core.database import Base


class ChatSession(Base):
    """Session de chat IA"""
    __tablename__ = "chat_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    session_token = Column(String(100), unique=True, index=True)
    
    titre = Column(String(255), default="Nouvelle conversation")
    
    contexte = Column(JSON)  # Contexte conversation
    
    statut = Column(String(50), default="active")  # active, archived
    
    nb_messages = Column(Integer, default=0)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    expires_at = Column(DateTime)  # TTL 2h
    
    user = relationship("User", back_populates="chat_sessions")
    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<ChatSession {self.session_token} - {self.titre}>"


class ChatMessage(Base):
    """Message dans conversation IA"""
    __tablename__ = "chat_messages"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    
    role = Column(String(20), nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    
    sql_generated = Column(Text)  # SQL généré si applicable
    sql_validated = Column(Boolean, default=False)
    sql_result = Column(JSON)  # Résultat exécution SQL
    
    metadata_info = Column(JSON)  # Métadonnées (tables utilisées, etc.)
    
    tokens_used = Column(Integer, default=0)
    
    created_at = Column(DateTime, server_default=func.now())
    
    session = relationship("ChatSession", back_populates="messages")
    
    def __repr__(self):
        return f"<ChatMessage {self.role} - Session {self.session_id}>"


class AIQuery(Base):
    """Requêtes IA exécutées"""
    __tablename__ = "ai_queries"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    query_text = Column(Text, nullable=False)
    query_type = Column(String(50))  # sql_generation, report, analysis
    
    sql_generated = Column(Text)
    sql_status = Column(String(50))  # success, error, validated
    
    result_rows = Column(Integer, default=0)
    result_data = Column(JSON)
    
    error_message = Column(Text)
    
    execution_time_ms = Column(Integer)
    
    model_used = Column(String(100))  # gpt-4, claude-3, etc.
    tokens_used = Column(Integer)
    
    created_at = Column(DateTime, server_default=func.now())
    
    user = relationship("User")
    
    def __repr__(self):
        return f"<AIQuery {self.query_type} - {self.sql_status}>"


class ReportTemplate(Base):
    """Templates rapports IA"""
    __tablename__ = "report_templates"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), index=True)
    
    nom = Column(String(255), nullable=False)
    description = Column(Text)
    
    categorie = Column(String(100))  # ventes, achats, stock, tresorerie
    
    sql_template = Column(Text, nullable=False)
    
    parametres = Column(JSON)  # Paramètres dynamiques
    
    format_export = Column(String(20), default="pdf")  # pdf, excel, csv
    
    is_public = Column(Boolean, default=False)
    
    nb_utilisations = Column(Integer, default=0)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    user = relationship("User")
    
    def __repr__(self):
        return f"<ReportTemplate {self.nom}>"


# Ajouter relations User
from app.models.user import User
User.chat_sessions = relationship("ChatSession", back_populates="user", cascade="all, delete-orphan")
User.ai_queries = relationship("AIQuery", back_populates="user")
User.report_templates = relationship("ReportTemplate", back_populates="user")
