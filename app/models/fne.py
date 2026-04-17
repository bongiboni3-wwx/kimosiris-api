"""
FNE Models - Facturation électronique DGI Côte d'Ivoire
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

from app.core.database import Base


class ConfigFNE(Base):
    """
    Configuration FNE par utilisateur
    """
    __tablename__ = "config_fne"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    
    # Identification entreprise
    ifu = Column(String(50), nullable=False)  # Identifiant Fiscal Unique
    nom_entreprise = Column(String(255), nullable=False)
    
    # API DGI
    api_token = Column(String(500))
    api_url = Column(String(255), default="https://sygmef-emcf.finances.ci/api")
    
    # Mode
    mode_test = Column(Boolean, default=True)
    
    # Configuration
    auto_certify = Column(Boolean, default=False)  # Certification automatique
    include_qr = Column(Boolean, default=True)  # QR code sur PDF
    
    # Compteurs
    nb_factures_certifiees = Column(Integer, default=0)
    derniere_certification = Column(DateTime)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relations
    user = relationship("User", back_populates="config_fne")
    
    def __repr__(self):
        return f"<ConfigFNE {self.ifu} - {self.nom_entreprise}>"


class CertificationFNE(Base):
    """
    Historique certifications factures
    """
    __tablename__ = "certifications_fne"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Document origine
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), index=True)
    numero_facture = Column(String(50), nullable=False, index=True)
    
    # Données envoyées
    data_envoyee = Column(JSON)
    
    # Réponse DGI
    statut = Column(String(50), default="en_attente")  # en_attente, certifiee, erreur, rejetee
    date_certification = Column(DateTime, index=True)
    
    # Codes retour DGI
    code_mecef = Column(String(100))  # Code MECeF/NIM
    qr_code_data = Column(Text)  # Données QR code
    compteur_mecef = Column(String(50))
    date_heure_mecef = Column(DateTime)
    
    # Erreurs
    code_erreur = Column(String(50))
    message_erreur = Column(Text)
    
    # Retry
    nb_tentatives = Column(Integer, default=0)
    derniere_tentative = Column(DateTime)
    
    # Notes
    observations = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relations
    user = relationship("User")
    document = relationship("Document")
    
    def __repr__(self):
        return f"<CertificationFNE {self.numero_facture} - {self.statut}>"


class LogFNE(Base):
    """
    Logs appels API FNE
    """
    __tablename__ = "logs_fne"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    certification_id = Column(Integer, ForeignKey("certifications_fne.id", ondelete="CASCADE"))
    
    # Type action
    action = Column(String(50), nullable=False)  # certify, verify, cancel
    
    # Requête
    request_data = Column(JSON)
    request_headers = Column(JSON)
    
    # Réponse
    response_status = Column(Integer)
    response_data = Column(JSON)
    
    # Durée
    duree_ms = Column(Integer)
    
    # Erreur
    erreur = Column(Text)
    
    # Timestamp
    created_at = Column(DateTime, server_default=func.now())
    
    # Relations
    user = relationship("User")
    certification = relationship("CertificationFNE")
    
    def __repr__(self):
        return f"<LogFNE {self.action} - {self.response_status}>"


# Ajouter relations User
from app.models.user import User
User.config_fne = relationship("ConfigFNE", back_populates="user", uselist=False)
User.certifications_fne = relationship("CertificationFNE", back_populates="user")
User.logs_fne = relationship("LogFNE", back_populates="user")
