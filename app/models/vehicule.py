"""
Vehicule Model - Camions/Véhicules
Table: vehicules
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Vehicule(Base):
    """
    Véhicule (camion, voiture, etc.)
    
    Attributes:
        id: ID unique
        user_id: ID propriétaire (lien User)
        immatriculation: Plaque d'immatriculation (unique)
        marque: Marque (Mercedes, Volvo, etc.)
        modele: Modèle
        type_vehicule: Type (Camion, Tracteur, Fourgon, etc.)
        annee: Année fabrication
        capacite_charge: Capacité charge (tonnes)
        kilometrage: Kilométrage actuel
        numero_chassis: Numéro chassis (VIN)
        couleur: Couleur
        gps_tracker_id: ID tracker GPS assigné
        statut: Statut (disponible, en_mission, maintenance, hors_service)
        date_acquisition: Date achat
        date_derniere_revision: Dernière révision
        notes: Notes diverses
        is_active: Véhicule actif
        created_at: Date création
        updated_at: Date modification
    """
    
    __tablename__ = "vehicules"
    
    # Primary Key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign Keys
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    gps_tracker_id = Column(Integer, ForeignKey("gps_trackers.id", ondelete="SET NULL"), nullable=True, index=True)
    
    # Identification
    immatriculation = Column(String(50), unique=True, index=True, nullable=False)
    marque = Column(String(100), nullable=False)
    modele = Column(String(100), nullable=True)
    type_vehicule = Column(String(50), nullable=True)  # Camion, Tracteur, Fourgon, etc.
    annee = Column(Integer, nullable=True)
    
    # Caractéristiques
    capacite_charge = Column(Float, nullable=True)  # Tonnes
    kilometrage = Column(Integer, nullable=True)  # KM
    numero_chassis = Column(String(100), unique=True, nullable=True)
    couleur = Column(String(50), nullable=True)
    
    # Statut
    statut = Column(String(50), default="disponible", nullable=False)  # disponible, en_mission, maintenance, hors_service
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Dates
    date_acquisition = Column(DateTime(timezone=True), nullable=True)
    date_derniere_revision = Column(DateTime(timezone=True), nullable=True)
    
    # Notes
    notes = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # Relationships
    owner = relationship("User", backref="vehicules")
    gps_tracker = relationship("GPSTracker", backref="vehicule", uselist=False)
    missions = relationship("Mission", back_populates="vehicule", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Vehicule(id={self.id}, immat='{self.immatriculation}', marque='{self.marque}')>"
    
    def to_dict(self):
        """Convertir en dictionnaire"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "immatriculation": self.immatriculation,
            "marque": self.marque,
            "modele": self.modele,
            "type_vehicule": self.type_vehicule,
            "annee": self.annee,
            "capacite_charge": self.capacite_charge,
            "kilometrage": self.kilometrage,
            "numero_chassis": self.numero_chassis,
            "couleur": self.couleur,
            "gps_tracker_id": self.gps_tracker_id,
            "statut": self.statut,
            "is_active": self.is_active,
            "date_acquisition": self.date_acquisition.isoformat() if self.date_acquisition else None,
            "date_derniere_revision": self.date_derniere_revision.isoformat() if self.date_derniere_revision else None,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
