"""
FNE Excel Models - Comptabilité OHADA complète
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, Date, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

from app.core.database import Base


class CompteOHADA(Base):
    """Plan comptable OHADA"""
    __tablename__ = "comptes_ohada"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    numero_compte = Column(String(20), nullable=False, index=True)
    intitule = Column(String(255), nullable=False)
    
    classe = Column(String(10))  # 1-8
    type_compte = Column(String(50))  # bilan, gestion
    
    compte_parent = Column(String(20))
    
    sens_normal = Column(String(10), default="debit")  # debit, credit
    
    actif = Column(Boolean, default=True)
    
    created_at = Column(DateTime, server_default=func.now())
    
    user = relationship("User")
    ecritures = relationship("EcritureComptable", back_populates="compte")
    
    def __repr__(self):
        return f"<CompteOHADA {self.numero_compte} - {self.intitule}>"


class JournalComptable(Base):
    """Journal comptable"""
    __tablename__ = "journaux_comptables"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    code_journal = Column(String(10), nullable=False, index=True)
    intitule = Column(String(255), nullable=False)
    
    type_journal = Column(String(50))  # achat, vente, banque, caisse, od
    
    actif = Column(Boolean, default=True)
    
    created_at = Column(DateTime, server_default=func.now())
    
    user = relationship("User")
    ecritures = relationship("EcritureComptable", back_populates="journal")
    
    def __repr__(self):
        return f"<JournalComptable {self.code_journal} - {self.intitule}>"


class EcritureComptable(Base):
    """Écriture comptable"""
    __tablename__ = "ecritures_comptables"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    journal_id = Column(Integer, ForeignKey("journaux_comptables.id", ondelete="CASCADE"), nullable=False, index=True)
    compte_id = Column(Integer, ForeignKey("comptes_ohada.id", ondelete="CASCADE"), nullable=False, index=True)
    
    date_ecriture = Column(Date, nullable=False, index=True)
    numero_piece = Column(String(50))
    
    libelle = Column(String(255), nullable=False)
    
    debit = Column(Float, default=0.0)
    credit = Column(Float, default=0.0)
    
    lettrage = Column(String(10))
    date_lettrage = Column(Date)
    
    validee = Column(Boolean, default=False)
    date_validation = Column(DateTime)
    
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"))
    
    created_at = Column(DateTime, server_default=func.now())
    
    user = relationship("User")
    journal = relationship("JournalComptable", back_populates="ecritures")
    compte = relationship("CompteOHADA", back_populates="ecritures")
    document = relationship("Document")
    
    def __repr__(self):
        return f"<EcritureComptable {self.date_ecriture} - {self.libelle}>"


class ExportExcel(Base):
    """Historique exports Excel"""
    __tablename__ = "exports_excel"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    type_export = Column(String(100), nullable=False)  # balance, grand_livre, journal, etc.
    
    parametres = Column(JSON)
    
    fichier_nom = Column(String(255))
    fichier_chemin = Column(String(500))
    fichier_taille = Column(Integer)
    
    date_debut = Column(Date)
    date_fin = Column(Date)
    
    nb_lignes = Column(Integer, default=0)
    
    created_at = Column(DateTime, server_default=func.now())
    
    user = relationship("User")
    
    def __repr__(self):
        return f"<ExportExcel {self.type_export} - {self.fichier_nom}>"


class ConfigTVA(Base):
    """Configuration TVA et comptes"""
    __tablename__ = "config_tva"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    
    compte_tva_collectee = Column(String(20), default="4431")
    compte_tva_deductible = Column(String(20), default="4451")
    
    compte_ventes_ht = Column(String(20), default="701")
    compte_achats_ht = Column(String(20), default="601")
    
    taux_tva_normal = Column(Float, default=18.0)
    taux_tva_reduit = Column(Float, default=0.0)
    
    periodicite_declaration = Column(String(20), default="mensuel")  # mensuel, trimestriel
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    user = relationship("User")
    
    def __repr__(self):
        return f"<ConfigTVA User {self.user_id}>"


class SyncSageLog(Base):
    """Log synchronisation Sage"""
    __tablename__ = "sync_sage_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    type_sync = Column(String(100))  # documents, articles, tiers, comptes
    
    statut = Column(String(50))  # success, error, partial
    
    nb_elements_traites = Column(Integer, default=0)
    nb_elements_erreur = Column(Integer, default=0)
    
    message = Column(Text)
    erreurs = Column(JSON)
    
    duree_secondes = Column(Integer)
    
    created_at = Column(DateTime, server_default=func.now())
    
    user = relationship("User")
    
    def __repr__(self):
        return f"<SyncSageLog {self.type_sync} - {self.statut}>"


# Ajouter relations User
from app.models.user import User
User.comptes_ohada = relationship("CompteOHADA", back_populates="user")
User.journaux_comptables = relationship("JournalComptable", back_populates="user")
User.ecritures_comptables = relationship("EcritureComptable", back_populates="user")
User.exports_excel = relationship("ExportExcel", back_populates="user")
User.config_tva = relationship("ConfigTVA", back_populates="user", uselist=False)
User.sync_sage_logs = relationship("SyncSageLog", back_populates="user")
