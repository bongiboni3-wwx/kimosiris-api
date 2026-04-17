"""
User Model - Utilisateurs mobiles
Table: mobile_users
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class User(Base):
    """
    Utilisateur de l'application mobile
    
    Attributes:
        id: ID unique
        email: Email (unique, pour login)
        phone: Téléphone (optionnel)
        hashed_password: Mot de passe hashé (bcrypt)
        full_name: Nom complet
        company_name: Nom entreprise
        is_active: Compte actif
        is_verified: Email vérifié
        role: Rôle (admin, user, driver)
        sqlserver_host: IP serveur Sage (par entreprise)
        sqlserver_database: Nom base Sage
        sqlserver_user: User Sage
        sqlserver_password: Password Sage (chiffré)
        created_at: Date création
        updated_at: Date dernière modification
    """
    
    __tablename__ = "mobile_users"
    
    # Primary Key
    id = Column(Integer, primary_key=True, index=True)
    
    # Authentication
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(20), unique=True, index=True, nullable=True)
    hashed_password = Column(String(255), nullable=False)
    
    # Profile
    full_name = Column(String(255), nullable=False)
    company_name = Column(String(255), nullable=True)
    
    # Status
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    
    # Role-Based Access Control
    role = Column(String(50), default="user", nullable=False)  # admin, user, driver
    
    # Multi-tenant: Company (entreprise d'appartenance)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=True, index=True)
    
    # Sage SQL Server - Override personnel (optionnel)
    # Si défini, prioritaire sur la config de la Company
    sqlserver_host = Column(String(255), nullable=True)
    sqlserver_database = Column(String(255), nullable=True)
    sqlserver_user = Column(String(255), nullable=True)
    sqlserver_password = Column(Text, nullable=True)  # Chiffré avec Fernet
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # Relations
    company = relationship("Company", back_populates="users")
    
    def __repr__(self):
        return f"<User(id={self.id}, email='{self.email}', company_id={self.company_id})>"
    
    def has_personal_sage_override(self) -> bool:
        """Vérifie si l'utilisateur a son propre override SAGE"""
        return bool(
            self.sqlserver_host 
            and self.sqlserver_database 
            and self.sqlserver_user 
            and self.sqlserver_password
        )
    
    def get_effective_sage_config(self) -> dict | None:
        """
        Retourne la config SAGE effective selon l'architecture hybride:
        1. Priorité: override personnel du user
        2. Fallback: config de la Company
        3. Sinon: None
        """
        if self.has_personal_sage_override():
            return {
                "source": "user",
                "sqlserver_host": self.sqlserver_host,
                "sqlserver_port": 1433,
                "sqlserver_database": self.sqlserver_database,
                "sqlserver_user": self.sqlserver_user,
                "sqlserver_password": self.sqlserver_password,  # Encore chiffré
                "sqlserver_driver": "ODBC Driver 17 for SQL Server",
            }
        if self.company and self.company.has_sage_config():
            return {
                "source": "company",
                "sqlserver_host": self.company.sqlserver_host,
                "sqlserver_port": self.company.sqlserver_port,
                "sqlserver_database": self.company.sqlserver_database,
                "sqlserver_user": self.company.sqlserver_user,
                "sqlserver_password": self.company.sqlserver_password,  # Encore chiffré
                "sqlserver_driver": self.company.sqlserver_driver,
            }
        return None
    
    def to_dict(self):
        """Convertir en dictionnaire (sans mot de passe)"""
        return {
            "id": self.id,
            "email": self.email,
            "phone": self.phone,
            "full_name": self.full_name,
            "company_name": self.company_name,
            "is_active": self.is_active,
            "is_verified": self.is_verified,
            "role": self.role,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
