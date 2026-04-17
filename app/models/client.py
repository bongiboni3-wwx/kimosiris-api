"""
Client & Tiers Models - CRM
Tables SQL Server: F_COMPTET (clients/fournisseurs)
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, Date
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

from app.core.database import Base


class Tiers(Base):
    """
    Model Tiers - Clients et Fournisseurs
    
    Mapping table Sage: F_COMPTET
    CT_Type = 0 : Client
    CT_Type = 1 : Fournisseur
    CT_Type = 2 : Salarié
    """
    __tablename__ = "tiers"
    
    # Clé primaire
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Type tiers
    type_tiers = Column(String(20), nullable=False, index=True)  # client, fournisseur, salarie
    
    # Identification
    code = Column(String(50), nullable=False, index=True)  # CT_Num
    raison_sociale = Column(String(255), nullable=False)  # CT_Intitule
    raison_sociale_2 = Column(String(255))  # CT_Complement
    
    # Catégorie
    categorie = Column(String(100))  # CT_Categorie
    
    # Contacts
    contact_principal = Column(String(255))  # CT_Contact
    telephone = Column(String(20), index=True)  # CT_Telephone
    telecopie = Column(String(20))  # CT_Telecopie
    email = Column(String(255), index=True)  # CT_EMail
    site_web = Column(String(255))  # CT_Site
    
    # Adresse
    adresse_1 = Column(String(255))  # CT_Adresse
    adresse_2 = Column(String(255))  # CT_Complement
    code_postal = Column(String(20))  # CT_CodePostal
    ville = Column(String(100), index=True)  # CT_Ville
    region = Column(String(100))  # CT_Region
    pays = Column(String(100), default="Côte d'Ivoire")  # CT_Pays
    
    # Identifiants légaux
    siret = Column(String(50))  # CT_Siret
    nif = Column(String(50))  # NIF (CI)
    numero_tva = Column(String(50))  # CT_NumeroTVA
    code_naf = Column(String(20))  # CT_CodeNAF
    
    # Conditions commerciales
    conditions_paiement = Column(String(100))  # CT_CondPaiement
    delai_paiement_jours = Column(Integer, default=30)  # DO_Condition
    mode_paiement = Column(String(50))  # Espèces, Chèque, Virement, etc.
    banque_nom = Column(String(255))  # CT_Banque
    banque_iban = Column(String(100))  # CT_IBAN
    banque_swift = Column(String(20))  # CT_SWIFT
    
    # Financier clients
    encours_autorise = Column(Float, default=0.0)  # CT_Encours
    encours_actuel = Column(Float, default=0.0)  # Calculé
    solde_compte = Column(Float, default=0.0)  # CT_Solde
    total_ca = Column(Float, default=0.0)  # CT_TotalTTC
    
    # Remises
    taux_remise = Column(Float, default=0.0)  # CT_Remise
    taux_escompte = Column(Float, default=0.0)  # CT_Escompte
    
    # Commercial
    commercial_id = Column(Integer)  # CO_No (représentant)
    commercial_nom = Column(String(255))
    
    # Gestion
    tiers_actif = Column(Boolean, default=True)  # CT_Sommeil
    bloque = Column(Boolean, default=False)  # CT_Bloque
    notes = Column(Text)  # CT_Commentaire
    
    # Statistiques
    nb_documents_total = Column(Integer, default=0)
    nb_documents_en_cours = Column(Integer, default=0)
    date_dernier_achat = Column(DateTime)
    date_derniere_vente = Column(DateTime)
    date_creation_compte = Column(Date)  # CT_DateCreate
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relations
    user = relationship("User", back_populates="tiers")
    contacts = relationship("TiersContact", back_populates="tiers", cascade="all, delete-orphan")
    adresses_livraison = relationship("TiersAdresse", back_populates="tiers", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Tiers {self.code} - {self.raison_sociale} ({self.type_tiers})>"
    
    @property
    def is_client(self):
        return self.type_tiers == "client"
    
    @property
    def is_fournisseur(self):
        return self.type_tiers == "fournisseur"
    
    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "raison_sociale": self.raison_sociale,
            "type_tiers": self.type_tiers,
            "telephone": self.telephone,
            "email": self.email,
            "ville": self.ville,
            "solde_compte": self.solde_compte
        }


class TiersContact(Base):
    """
    Model TiersContact - Contacts multiples par tiers
    
    Mapping table Sage: P_CONTACT
    """
    __tablename__ = "tiers_contacts"
    
    id = Column(Integer, primary_key=True, index=True)
    tiers_id = Column(Integer, ForeignKey("tiers.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Identification
    nom = Column(String(100), nullable=False)
    prenom = Column(String(100))
    fonction = Column(String(100))  # Directeur, Acheteur, etc.
    
    # Coordonnées
    telephone_fixe = Column(String(20))
    telephone_mobile = Column(String(20))
    email = Column(String(255))
    
    # Gestion
    contact_principal = Column(Boolean, default=False)
    actif = Column(Boolean, default=True)
    
    # Notes
    notes = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    # Relations
    tiers = relationship("Tiers", back_populates="contacts")
    
    @property
    def nom_complet(self):
        if self.prenom:
            return f"{self.prenom} {self.nom}"
        return self.nom
    
    def __repr__(self):
        return f"<TiersContact {self.nom_complet} - {self.fonction}>"


class TiersAdresse(Base):
    """
    Model TiersAdresse - Adresses livraison multiples
    
    Mapping table Sage: F_LIVRAISON
    """
    __tablename__ = "tiers_adresses"
    
    id = Column(Integer, primary_key=True, index=True)
    tiers_id = Column(Integer, ForeignKey("tiers.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Identification
    intitule = Column(String(255), nullable=False)  # LI_Intitule
    contact = Column(String(255))  # LI_Contact
    
    # Adresse
    adresse_1 = Column(String(255))  # LI_Adresse
    adresse_2 = Column(String(255))  # LI_Complement
    code_postal = Column(String(20))  # LI_CodePostal
    ville = Column(String(100))  # LI_Ville
    region = Column(String(100))  # LI_Region
    pays = Column(String(100), default="Côte d'Ivoire")  # LI_Pays
    
    # Coordonnées
    telephone = Column(String(20))  # LI_Telephone
    email = Column(String(255))  # LI_EMail
    
    # Gestion
    adresse_principale = Column(Boolean, default=False)
    actif = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now())
    
    # Relations
    tiers = relationship("Tiers", back_populates="adresses_livraison")
    
    def __repr__(self):
        return f"<TiersAdresse {self.intitule} - {self.ville}>"


# Ajouter relations à User
from app.models.user import User
User.tiers = relationship("Tiers", back_populates="user", cascade="all, delete-orphan")
