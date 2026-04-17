"""
Cargo Models - Gestion conteneurs et transit
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, Date
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

from app.core.database import Base


class Cargaison(Base):
    """
    Model Cargaison - Conteneurs et transport maritime
    """
    __tablename__ = "cargaisons"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Identification
    numero_cargaison = Column(String(50), nullable=False, unique=True, index=True)
    reference_client = Column(String(100))
    
    # Conteneur
    numero_conteneur = Column(String(50), nullable=False, index=True)
    type_conteneur = Column(String(20), default="20")  # 20', 40', 40'HC
    
    # Documents
    numero_facture = Column(String(50))
    numero_bl = Column(String(50))
    
    # Ports et dates
    port_chargement = Column(String(100))
    port_destination = Column(String(100))
    date_chargement = Column(Date, index=True)
    date_arrivee_prevue = Column(Date)
    date_arrivee_reelle = Column(Date)
    
    # Client
    client_id = Column(Integer, ForeignKey("tiers.id", ondelete="SET NULL"))
    client_nom = Column(String(255))
    
    # Transitaire
    transitaire_nom = Column(String(255))
    transitaire_contact = Column(String(100))
    
    # Compagnie maritime
    compagnie_maritime = Column(String(255))
    numero_booking = Column(String(100))
    
    # Statut
    statut = Column(String(50), default="en_preparation")  # en_preparation, charge, en_transit, arrive, decharge, livre
    
    # Poids et valeur
    poids_brut_kg = Column(Float, default=0.0)
    volume_m3 = Column(Float, default=0.0)
    valeur_declaree = Column(Float, default=0.0)
    
    # Douane
    numero_declaration_douane = Column(String(100))
    frais_douane = Column(Float, default=0.0)
    
    # Notes
    observations = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relations
    user = relationship("User", back_populates="cargaisons")
    client = relationship("Tiers")
    produits = relationship("CargaisonProduit", back_populates="cargaison", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Cargaison {self.numero_cargaison} - {self.numero_conteneur}>"


class CargaisonProduit(Base):
    """
    Model CargaisonProduit - Produits dans conteneur
    """
    __tablename__ = "cargaison_produits"
    
    id = Column(Integer, primary_key=True, index=True)
    cargaison_id = Column(Integer, ForeignKey("cargaisons.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Article
    article_id = Column(Integer, ForeignKey("articles.id", ondelete="SET NULL"))
    article_reference = Column(String(50))
    designation = Column(String(255), nullable=False)
    
    # Quantités
    quantite = Column(Float, nullable=False)
    unite = Column(String(20), default="Unité")
    
    # Poids et dimensions
    poids_unitaire_kg = Column(Float, default=0.0)
    poids_total_kg = Column(Float, default=0.0)
    volume_m3 = Column(Float, default=0.0)
    
    # Valeur
    valeur_unitaire = Column(Float, default=0.0)
    valeur_totale = Column(Float, default=0.0)
    
    # Numéros de série/lots
    numero_lot = Column(String(100))
    numero_serie = Column(String(100))
    
    # Observations
    observations = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    
    # Relations
    cargaison = relationship("Cargaison", back_populates="produits")
    article = relationship("Article")
    
    def __repr__(self):
        return f"<CargaisonProduit {self.designation} x{self.quantite}>"
    
    def calculer_totaux(self):
        """Calculer poids et valeur totaux"""
        self.poids_total_kg = self.quantite * self.poids_unitaire_kg
        self.valeur_totale = self.quantite * self.valeur_unitaire


# Ajouter relation User
from app.models.user import User
User.cargaisons = relationship("Cargaison", back_populates="user", cascade="all, delete-orphan")
