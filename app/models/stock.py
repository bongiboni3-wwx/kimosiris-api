"""
Stock Models - Gestion stocks, mouvements, inventaires
Tables SQL Server: F_ARTSTOCK, F_DEPOT, F_INVENTAIRE
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, Date
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

from app.core.database import Base


class Depot(Base):
    """
    Model Depot - Entrepôts/dépôts
    
    Mapping table Sage: F_DEPOT
    """
    __tablename__ = "depots"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    code = Column(String(50), nullable=False, index=True)  # DE_No
    intitule = Column(String(255), nullable=False)  # DE_Intitule
    
    adresse = Column(String(255))
    code_postal = Column(String(20))
    ville = Column(String(100))
    pays = Column(String(100), default="Côte d'Ivoire")
    telephone = Column(String(20))
    
    responsable_nom = Column(String(255))
    
    depot_principal = Column(Boolean, default=False)
    actif = Column(Boolean, default=True)
    
    notes = Column(Text)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    user = relationship("User", back_populates="depots")
    stocks = relationship("Stock", back_populates="depot", cascade="all, delete-orphan")
    mouvements = relationship("MouvementStock", back_populates="depot")
    
    def __repr__(self):
        return f"<Depot {self.code} - {self.intitule}>"


class Stock(Base):
    """
    Model Stock - Stock article par dépôt
    
    Mapping table Sage: F_ARTSTOCK
    """
    __tablename__ = "stocks"
    
    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True)
    depot_id = Column(Integer, ForeignKey("depots.id", ondelete="CASCADE"), nullable=False, index=True)
    
    quantite_stock = Column(Float, default=0.0)  # AS_QteSto
    quantite_reserve = Column(Float, default=0.0)  # AS_QteRes (réservée commandes)
    quantite_disponible = Column(Float, default=0.0)  # AS_QteSto - AS_QteRes
    
    quantite_mini = Column(Float, default=0.0)  # AS_QteMini
    quantite_maxi = Column(Float, default=0.0)  # AS_QteMaxi
    
    valeur_stock = Column(Float, default=0.0)  # Valorisation
    
    dernier_mouvement = Column(DateTime)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    article = relationship("Article")
    depot = relationship("Depot", back_populates="stocks")
    
    def __repr__(self):
        return f"<Stock Article {self.article_id} Depot {self.depot_id} - Qte {self.quantite_stock}>"
    
    def recalculer_disponible(self):
        """Recalculer quantité disponible"""
        self.quantite_disponible = self.quantite_stock - self.quantite_reserve


class MouvementStock(Base):
    """
    Model MouvementStock - Historique mouvements
    
    Mapping table Sage: F_MOUVART (F_DOCLIGNE pour certains)
    """
    __tablename__ = "mouvements_stock"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    article_id = Column(Integer, ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True)
    depot_id = Column(Integer, ForeignKey("depots.id", ondelete="SET NULL"), index=True)
    
    type_mouvement = Column(String(50), nullable=False, index=True)  # entree, sortie, transfert, ajustement, inventaire
    
    date_mouvement = Column(DateTime, nullable=False, index=True)
    
    quantite = Column(Float, nullable=False)  # Positif=entrée, Négatif=sortie
    
    cout_unitaire = Column(Float, default=0.0)
    valeur_mouvement = Column(Float, default=0.0)
    
    reference_document = Column(String(100))  # N° document origine
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"))
    
    depot_destination_id = Column(Integer, ForeignKey("depots.id", ondelete="SET NULL"))  # Pour transferts
    
    motif = Column(String(255))
    notes = Column(Text)
    
    user_saisi = Column(String(255))
    
    created_at = Column(DateTime, server_default=func.now())
    
    user = relationship("User")
    article = relationship("Article")
    depot = relationship("Depot", foreign_keys=[depot_id], back_populates="mouvements")
    depot_destination = relationship("Depot", foreign_keys=[depot_destination_id])
    document = relationship("Document")
    
    def __repr__(self):
        return f"<MouvementStock {self.type_mouvement} - Article {self.article_id} - Qte {self.quantite}>"


class Inventaire(Base):
    """
    Model Inventaire - Session inventaire physique
    
    Mapping table Sage: F_INVENTAIRE
    """
    __tablename__ = "inventaires"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    numero = Column(String(50), nullable=False, unique=True, index=True)
    intitule = Column(String(255), nullable=False)
    
    date_inventaire = Column(Date, nullable=False)
    date_cloture = Column(DateTime)
    
    depot_id = Column(Integer, ForeignKey("depots.id", ondelete="SET NULL"))
    
    statut = Column(String(50), default="en_cours")  # en_cours, cloture, valide
    
    responsable = Column(String(255))
    
    nb_lignes = Column(Integer, default=0)
    nb_ecarts = Column(Integer, default=0)
    valeur_ecart = Column(Float, default=0.0)
    
    notes = Column(Text)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    user = relationship("User")
    depot = relationship("Depot")
    lignes = relationship("InventaireLigne", back_populates="inventaire", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Inventaire {self.numero} - {self.statut}>"


class InventaireLigne(Base):
    """
    Model InventaireLigne - Ligne comptage inventaire
    """
    __tablename__ = "inventaire_lignes"
    
    id = Column(Integer, primary_key=True, index=True)
    inventaire_id = Column(Integer, ForeignKey("inventaires.id", ondelete="CASCADE"), nullable=False, index=True)
    
    article_id = Column(Integer, ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True)
    
    quantite_theorique = Column(Float, default=0.0)  # Stock système
    quantite_comptee = Column(Float, default=0.0)  # Comptage physique
    quantite_ecart = Column(Float, default=0.0)  # Différence
    
    cout_unitaire = Column(Float, default=0.0)
    valeur_ecart = Column(Float, default=0.0)
    
    statut = Column(String(50), default="en_attente")  # en_attente, compte, valide
    
    compteur = Column(String(255))  # Personne qui a compté
    date_comptage = Column(DateTime)
    
    observations = Column(Text)
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    inventaire = relationship("Inventaire", back_populates="lignes")
    article = relationship("Article")
    
    def __repr__(self):
        return f"<InventaireLigne Article {self.article_id} - Ecart {self.quantite_ecart}>"
    
    def calculer_ecart(self):
        """Calculer écart inventaire"""
        self.quantite_ecart = self.quantite_comptee - self.quantite_theorique
        self.valeur_ecart = self.quantite_ecart * self.cout_unitaire


# Ajouter relations à User
from app.models.user import User
User.depots = relationship("Depot", back_populates="user", cascade="all, delete-orphan")
