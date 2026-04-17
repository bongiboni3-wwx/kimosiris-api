"""
Conducteur Model - Chauffeurs/Conducteurs
Table: conducteurs
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text, Date
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Conducteur(Base):
    """
    Conducteur (chauffeur, livreur)
    
    Attributes:
        id: ID unique
        user_id: ID propriétaire (lien User)
        nom: Nom
        prenom: Prénom
        telephone: Téléphone
        email: Email
        numero_permis: Numéro permis conduire
        type_permis: Type permis (B, C, CE, etc.)
        date_expiration_permis: Date expiration permis
        numero_carte_identite: Numéro CNI/Passeport
        adresse: Adresse complète
        ville: Ville
        pays: Pays
        date_naissance: Date naissance
        date_embauche: Date embauche
        statut: Statut (actif, en_conge, suspendu, inactif)
        notes: Notes diverses
        is_active: Conducteur actif
        created_at: Date création
        updated_at: Date modification
    """
    
    __tablename__ = "conducteurs"
    
    # Primary Key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign Keys
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Identité
    nom = Column(String(100), nullable=False)
    prenom = Column(String(100), nullable=False)
    telephone = Column(String(20), index=True, nullable=False)
    email = Column(String(255), nullable=True)
    
    # Permis de conduire
    numero_permis = Column(String(50), unique=True, nullable=False)
    type_permis = Column(String(20), nullable=False)  # B, C, CE, D, etc.
    date_expiration_permis = Column(Date, nullable=True)
    
    # Documents
    numero_carte_identite = Column(String(50), unique=True, nullable=True)
    
    # Adresse
    adresse = Column(Text, nullable=True)
    ville = Column(String(100), nullable=True)
    pays = Column(String(100), default="Côte d'Ivoire", nullable=True)
    
    # Informations personnelles
    date_naissance = Column(Date, nullable=True)
    date_embauche = Column(Date, nullable=True)
    
    # Statut
    statut = Column(String(50), default="actif", nullable=False)  # actif, en_conge, suspendu, inactif
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Notes
    notes = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # Relationships
    owner = relationship("User", backref="conducteurs")
    missions = relationship("Mission", back_populates="conducteur")
    
    def __repr__(self):
        return f"<Conducteur(id={self.id}, nom='{self.nom}', prenom='{self.prenom}')>"
    
    @property
    def nom_complet(self):
        """Retourne nom complet"""
        return f"{self.prenom} {self.nom}"
    
    def to_dict(self):
        """Convertir en dictionnaire"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "nom": self.nom,
            "prenom": self.prenom,
            "nom_complet": self.nom_complet,
            "telephone": self.telephone,
            "email": self.email,
            "numero_permis": self.numero_permis,
            "type_permis": self.type_permis,
            "date_expiration_permis": self.date_expiration_permis.isoformat() if self.date_expiration_permis else None,
            "numero_carte_identite": self.numero_carte_identite,
            "adresse": self.adresse,
            "ville": self.ville,
            "pays": self.pays,
            "date_naissance": self.date_naissance.isoformat() if self.date_naissance else None,
            "date_embauche": self.date_embauche.isoformat() if self.date_embauche else None,
            "statut": self.statut,
            "is_active": self.is_active,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
