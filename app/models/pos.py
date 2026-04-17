"""
POS Models - Point de vente / Caisse
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, Date
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

from app.core.database import Base


class VentePOS(Base):
    """Vente point de vente"""
    __tablename__ = "ventes_pos"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    numero_ticket = Column(String(50), nullable=False, unique=True, index=True)
    date_vente = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    
    client_id = Column(Integer, ForeignKey("tiers.id", ondelete="SET NULL"))
    client_nom = Column(String(255))
    
    total_ht = Column(Float, default=0.0)
    total_tva = Column(Float, default=0.0)
    total_ttc = Column(Float, default=0.0)
    total_remise = Column(Float, default=0.0)
    
    statut = Column(String(50), default="en_cours")  # en_cours, paye, annule
    
    vendeur_nom = Column(String(255))
    
    created_at = Column(DateTime, server_default=func.now())
    
    user = relationship("User")
    client = relationship("Tiers")
    lignes = relationship("VentePOSLigne", back_populates="vente", cascade="all, delete-orphan")
    paiements = relationship("PaiementPOS", back_populates="vente", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<VentePOS {self.numero_ticket} - {self.total_ttc} FCFA>"


class VentePOSLigne(Base):
    """Ligne vente POS"""
    __tablename__ = "ventes_pos_lignes"
    
    id = Column(Integer, primary_key=True, index=True)
    vente_id = Column(Integer, ForeignKey("ventes_pos.id", ondelete="CASCADE"), nullable=False, index=True)
    
    article_id = Column(Integer, ForeignKey("articles.id", ondelete="SET NULL"))
    article_reference = Column(String(50))
    article_libelle = Column(String(255))
    
    quantite = Column(Float, default=1.0)
    prix_unitaire = Column(Float, default=0.0)
    taux_tva = Column(Float, default=18.0)
    taux_remise = Column(Float, default=0.0)
    
    montant_ht = Column(Float, default=0.0)
    montant_tva = Column(Float, default=0.0)
    montant_ttc = Column(Float, default=0.0)
    
    vente = relationship("VentePOS", back_populates="lignes")
    article = relationship("Article")
    
    def __repr__(self):
        return f"<VentePOSLigne {self.article_reference} x{self.quantite}>"


class PaiementPOS(Base):
    """Paiement vente POS"""
    __tablename__ = "paiements_pos"
    
    id = Column(Integer, primary_key=True, index=True)
    vente_id = Column(Integer, ForeignKey("ventes_pos.id", ondelete="CASCADE"), nullable=False, index=True)
    
    mode_paiement = Column(String(50), nullable=False)  # especes, carte, cheque, virement, mobile_money
    montant = Column(Float, nullable=False)
    
    reference_paiement = Column(String(100))
    
    created_at = Column(DateTime, server_default=func.now())
    
    vente = relationship("VentePOS", back_populates="paiements")
    
    def __repr__(self):
        return f"<PaiementPOS {self.mode_paiement} - {self.montant} FCFA>"


class ClotureCaisse(Base):
    """Clôture journée caisse"""
    __tablename__ = "clotures_caisse"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    numero_cloture = Column(String(50), nullable=False, unique=True)
    date_cloture = Column(Date, nullable=False, index=True)
    date_heure_cloture = Column(DateTime, nullable=False)
    
    fonds_caisse_ouverture = Column(Float, default=0.0)
    fonds_caisse_fermeture = Column(Float, default=0.0)
    
    nb_ventes = Column(Integer, default=0)
    total_ventes = Column(Float, default=0.0)
    
    especes_attendu = Column(Float, default=0.0)
    especes_reel = Column(Float, default=0.0)
    ecart_especes = Column(Float, default=0.0)
    
    carte_bancaire = Column(Float, default=0.0)
    cheque = Column(Float, default=0.0)
    virement = Column(Float, default=0.0)
    mobile_money = Column(Float, default=0.0)
    
    encaissements_divers = Column(Float, default=0.0)
    decaissements = Column(Float, default=0.0)
    
    statut = Column(String(50), default="ouverte")  # ouverte, cloturee, validee
    
    responsable = Column(String(255))
    notes = Column(Text)
    
    created_at = Column(DateTime, server_default=func.now())
    
    user = relationship("User")
    
    def __repr__(self):
        return f"<ClotureCaisse {self.numero_cloture} - {self.date_cloture}>"


# Ajouter relations
from app.models.user import User
User.ventes_pos = relationship("VentePOS", back_populates="user")
User.clotures_caisse = relationship("ClotureCaisse", back_populates="user")
