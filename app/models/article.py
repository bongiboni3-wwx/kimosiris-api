"""
Article Model - Catalogue produits
Table SQL Server: F_ARTICLE
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

from app.core.database import Base


class Article(Base):
    """
    Model Article - Produits du catalogue
    
    Mapping table Sage: F_ARTICLE
    """
    __tablename__ = "articles"
    
    # Clé primaire
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Identification
    reference = Column(String(50), nullable=False, index=True)  # AR_Ref
    libelle = Column(String(255), nullable=False)  # AR_Design
    libelle_long = Column(Text)  # AR_Design2
    code_barres = Column(String(50), index=True)  # AR_CodeBarre
    
    # Classification
    famille_id = Column(Integer, ForeignKey("familles.id", ondelete="SET NULL"), index=True)
    sous_famille = Column(String(100))
    
    # Caractéristiques
    type_article = Column(String(50))  # Article, Service, Nomenclature
    unite_vente = Column(String(20), default="Unité")  # AR_UniteVen
    unite_achat = Column(String(20))  # AR_UniteAch
    coefficient_conversion = Column(Float, default=1.0)
    
    # Prix et coûts
    prix_vente_ht = Column(Float, default=0.0)  # AR_PrixVen
    prix_achat_ht = Column(Float, default=0.0)  # AR_PrixAch
    prix_revient = Column(Float, default=0.0)  # AR_PrixRev
    taux_tva = Column(Float, default=18.0)  # AR_TauxTVA (18% en CI)
    taux_remise = Column(Float, default=0.0)
    
    # Stock
    stock_actuel = Column(Float, default=0.0)  # AS_QteSto
    stock_mini = Column(Float, default=0.0)  # AS_QteMini
    stock_maxi = Column(Float, default=0.0)  # AS_QteMaxi
    stock_alerte = Column(Float, default=0.0)
    
    # Poids et dimensions
    poids_net = Column(Float)  # AR_PoidsNet
    poids_brut = Column(Float)  # AR_PoidsBrut
    volume = Column(Float)  # AR_Volume
    longueur = Column(Float)
    largeur = Column(Float)
    hauteur = Column(Float)
    
    # Fournisseur principal
    fournisseur_principal = Column(String(255))
    delai_livraison_jours = Column(Integer)
    
    # Gestion
    suivi_stock = Column(Boolean, default=True)  # AR_Soc
    article_actif = Column(Boolean, default=True)
    publie_web = Column(Boolean, default=False)
    
    # Dates
    date_creation = Column(DateTime, default=datetime.utcnow)
    date_modification = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    date_dernier_achat = Column(DateTime)
    date_derniere_vente = Column(DateTime)
    
    # Statistiques
    quantite_vendue_total = Column(Float, default=0.0)
    ca_total = Column(Float, default=0.0)
    
    # Divers
    notes = Column(Text)
    photo_url = Column(String(500))
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relations
    user = relationship("User", back_populates="articles")
    famille = relationship("Famille", back_populates="articles")
    tarifs = relationship("Tarif", back_populates="article", cascade="all, delete-orphan")
    photos = relationship("ArticlePhoto", back_populates="article", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Article {self.reference} - {self.libelle}>"
    
    def to_dict(self):
        return {
            "id": self.id,
            "reference": self.reference,
            "libelle": self.libelle,
            "prix_vente_ht": self.prix_vente_ht,
            "stock_actuel": self.stock_actuel,
            "famille_id": self.famille_id
        }


class Famille(Base):
    """
    Model Famille - Catégories articles
    
    Mapping table Sage: F_FAMILLE
    """
    __tablename__ = "familles"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Identification
    code = Column(String(50), nullable=False, index=True)  # FA_CodeFamille
    libelle = Column(String(255), nullable=False)  # FA_Intitule
    
    # Hiérarchie
    parent_id = Column(Integer, ForeignKey("familles.id", ondelete="SET NULL"))
    niveau = Column(Integer, default=1)
    
    # Classification comptable
    compte_vente = Column(String(20))  # FA_CompteVente
    compte_achat = Column(String(20))  # FA_CompteAchat
    
    # Statistiques
    nb_articles = Column(Integer, default=0)
    
    # Gestion
    actif = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relations
    user = relationship("User", back_populates="familles")
    articles = relationship("Article", back_populates="famille")
    children = relationship("Famille", backref="parent", remote_side=[id])
    
    def __repr__(self):
        return f"<Famille {self.code} - {self.libelle}>"


class Tarif(Base):
    """
    Model Tarif - Tarifs multiples par article
    
    Mapping table Sage: F_TARIFC
    """
    __tablename__ = "tarifs"
    
    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Identification
    type_tarif = Column(String(50), nullable=False, index=True)  # Standard, Promo, Revendeur, etc.
    libelle = Column(String(255))
    
    # Prix
    prix_ht = Column(Float, nullable=False)
    prix_ttc = Column(Float)
    remise_pourcent = Column(Float, default=0.0)
    
    # Conditions
    quantite_min = Column(Float, default=1.0)
    quantite_max = Column(Float)
    
    # Validité
    date_debut = Column(DateTime)
    date_fin = Column(DateTime)
    actif = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relations
    article = relationship("Article", back_populates="tarifs")
    
    def __repr__(self):
        return f"<Tarif {self.type_tarif} - {self.prix_ht} FCFA>"


class ArticlePhoto(Base):
    """
    Model ArticlePhoto - Photos articles
    """
    __tablename__ = "article_photos"
    
    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Photo
    url = Column(String(500), nullable=False)
    filename = Column(String(255))
    mimetype = Column(String(100))
    size_bytes = Column(Integer)
    
    # Ordre affichage
    ordre = Column(Integer, default=0)
    is_principale = Column(Boolean, default=False)
    
    # Légende
    legende = Column(String(255))
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    
    # Relations
    article = relationship("Article", back_populates="photos")
    
    def __repr__(self):
        return f"<ArticlePhoto {self.id} - Article {self.article_id}>"


# Ajouter relations à User
from app.models.user import User
User.articles = relationship("Article", back_populates="user", cascade="all, delete-orphan")
User.familles = relationship("Famille", back_populates="user", cascade="all, delete-orphan")
