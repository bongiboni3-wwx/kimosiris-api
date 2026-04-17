"""
Company Model - Entreprises (multi-tenant)
Table: companies

Architecture HYBRIDE:
- Config SAGE par défaut au niveau entreprise (partagée entre users)
- Chaque utilisateur peut avoir un override personnel (User.sqlserver_*)
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Company(Base):
    """
    Entreprise/Tenant
    
    Chaque company a sa config SAGE par défaut.
    Les utilisateurs appartenant à cette company utilisent cette config
    sauf s'ils ont leurs propres credentials (override).
    """
    
    __tablename__ = "companies"
    
    # Primary Key
    id = Column(Integer, primary_key=True, index=True)
    
    # Identification
    name = Column(String(255), nullable=False, index=True)
    slug = Column(String(100), unique=True, index=True, nullable=False)  # ex: "bijou-entreprise"
    siret = Column(String(20), unique=True, nullable=True)
    vat_number = Column(String(20), nullable=True)
    
    # Contact
    email = Column(String(255), nullable=True)
    phone = Column(String(20), nullable=True)
    address = Column(Text, nullable=True)
    city = Column(String(100), nullable=True)
    country = Column(String(100), default="Côte d'Ivoire", nullable=False)
    
    # Configuration SAGE SQL Server (par défaut pour les users de cette company)
    sqlserver_host = Column(String(255), nullable=True)  # Ex: "SERVEUR\\SAGE" ou "192.168.1.10"
    sqlserver_port = Column(Integer, default=1433, nullable=False)
    sqlserver_database = Column(String(255), nullable=True)  # Ex: "BIJOU"
    sqlserver_user = Column(String(255), nullable=True)
    sqlserver_password = Column(Text, nullable=True)  # Chiffré Fernet
    sqlserver_driver = Column(String(100), default="ODBC Driver 17 for SQL Server", nullable=False)
    
    # Statut
    is_active = Column(Boolean, default=True, nullable=False)
    subscription_plan = Column(String(50), default="free", nullable=False)  # free, pro, enterprise
    max_users = Column(Integer, default=5, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # Relations
    users = relationship("User", back_populates="company", lazy="dynamic")
    
    def __repr__(self):
        return f"<Company(id={self.id}, name='{self.name}', db='{self.sqlserver_database}')>"
    
    def has_sage_config(self) -> bool:
        """Vérifie si la company a une config SAGE valide"""
        return bool(
            self.sqlserver_host 
            and self.sqlserver_database 
            and self.sqlserver_user 
            and self.sqlserver_password
        )
    
    def to_dict(self, include_sage: bool = False) -> dict:
        """Convertir en dict. include_sage=False cache la config SAGE par sécurité"""
        data = {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "siret": self.siret,
            "email": self.email,
            "phone": self.phone,
            "city": self.city,
            "country": self.country,
            "is_active": self.is_active,
            "subscription_plan": self.subscription_plan,
            "max_users": self.max_users,
            "has_sage_config": self.has_sage_config(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_sage:
            data.update({
                "sqlserver_host": self.sqlserver_host,
                "sqlserver_port": self.sqlserver_port,
                "sqlserver_database": self.sqlserver_database,
                "sqlserver_user": self.sqlserver_user,
                # password jamais exposé
            })
        return data
