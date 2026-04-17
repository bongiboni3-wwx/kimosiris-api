"""
Mission Model - Missions/Trajets/Livraisons
Table: missions
"""

from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Mission(Base):
    """
    Mission (trajet, livraison, transport)
    
    Attributes:
        id: ID unique
        user_id: ID propriétaire
        vehicule_id: ID véhicule assigné
        conducteur_id: ID conducteur assigné
        reference: Référence mission (unique)
        type_mission: Type (livraison, transport, collecte, etc.)
        depart_lieu: Lieu départ
        depart_adresse: Adresse départ
        depart_lat: Latitude départ
        depart_lon: Longitude départ
        arrivee_lieu: Lieu arrivée
        arrivee_adresse: Adresse arrivée
        arrivee_lat: Latitude arrivée
        arrivee_lon: Longitude arrivée
        date_depart_prevue: Date départ prévue
        date_arrivee_prevue: Date arrivée prévue
        date_depart_reelle: Date départ réelle
        date_arrivee_reelle: Date arrivée réelle
        distance_km: Distance en KM
        duree_estimee_minutes: Durée estimée (minutes)
        statut: Statut mission
        marchandise: Description marchandise
        poids_kg: Poids total (KG)
        nombre_colis: Nombre colis/palettes
        client_nom: Nom client
        client_telephone: Téléphone client
        montant: Montant mission
        notes: Notes diverses
        extra_data: Données supplémentaires (JSON)
        created_at: Date création
        updated_at: Date modification
    """
    
    __tablename__ = "missions"
    
    # Primary Key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign Keys
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    vehicule_id = Column(Integer, ForeignKey("vehicules.id", ondelete="SET NULL"), nullable=True, index=True)
    conducteur_id = Column(Integer, ForeignKey("conducteurs.id", ondelete="SET NULL"), nullable=True, index=True)
    
    # Identification
    reference = Column(String(100), unique=True, index=True, nullable=False)
    type_mission = Column(String(50), nullable=False)  # livraison, transport, collecte, etc.
    
    # Départ
    depart_lieu = Column(String(255), nullable=False)
    depart_adresse = Column(Text, nullable=True)
    depart_lat = Column(Float, nullable=True)
    depart_lon = Column(Float, nullable=True)
    
    # Arrivée
    arrivee_lieu = Column(String(255), nullable=False)
    arrivee_adresse = Column(Text, nullable=True)
    arrivee_lat = Column(Float, nullable=True)
    arrivee_lon = Column(Float, nullable=True)
    
    # Dates/Horaires
    date_depart_prevue = Column(DateTime(timezone=True), nullable=True)
    date_arrivee_prevue = Column(DateTime(timezone=True), nullable=True)
    date_depart_reelle = Column(DateTime(timezone=True), nullable=True)
    date_arrivee_reelle = Column(DateTime(timezone=True), nullable=True)
    
    # Trajet
    distance_km = Column(Float, nullable=True)
    duree_estimee_minutes = Column(Integer, nullable=True)
    
    # Statut
    statut = Column(String(50), default="planifiee", nullable=False)  
    # planifiee, en_cours, en_attente, terminee, annulee
    
    # Marchandise
    marchandise = Column(Text, nullable=True)
    poids_kg = Column(Float, nullable=True)
    nombre_colis = Column(Integer, nullable=True)
    
    # Client
    client_nom = Column(String(255), nullable=True)
    client_telephone = Column(String(20), nullable=True)
    
    # Financier
    montant = Column(Float, nullable=True)
    
    # Notes
    notes = Column(Text, nullable=True)
    
    # Données supplémentaires en JSON (renommé de 'metadata' qui est réservé par SQLAlchemy)
    extra_data = Column("metadata", JSON, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # Relationships
    owner = relationship("User", backref="missions")
    vehicule = relationship("Vehicule", back_populates="missions")
    conducteur = relationship("Conducteur", back_populates="missions")
    
    def __repr__(self):
        return f"<Mission(id={self.id}, ref='{self.reference}', statut='{self.statut}')>"
    
    @property
    def duree_reelle_minutes(self):
        """Calcule durée réelle si dates réelles disponibles"""
        if self.date_depart_reelle and self.date_arrivee_reelle:
            delta = self.date_arrivee_reelle - self.date_depart_reelle
            return int(delta.total_seconds() / 60)
        return None
    
    def to_dict(self):
        """Convertir en dictionnaire"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "vehicule_id": self.vehicule_id,
            "conducteur_id": self.conducteur_id,
            "reference": self.reference,
            "type_mission": self.type_mission,
            "depart_lieu": self.depart_lieu,
            "depart_adresse": self.depart_adresse,
            "depart_lat": self.depart_lat,
            "depart_lon": self.depart_lon,
            "arrivee_lieu": self.arrivee_lieu,
            "arrivee_adresse": self.arrivee_adresse,
            "arrivee_lat": self.arrivee_lat,
            "arrivee_lon": self.arrivee_lon,
            "date_depart_prevue": self.date_depart_prevue.isoformat() if self.date_depart_prevue else None,
            "date_arrivee_prevue": self.date_arrivee_prevue.isoformat() if self.date_arrivee_prevue else None,
            "date_depart_reelle": self.date_depart_reelle.isoformat() if self.date_depart_reelle else None,
            "date_arrivee_reelle": self.date_arrivee_reelle.isoformat() if self.date_arrivee_reelle else None,
            "distance_km": self.distance_km,
            "duree_estimee_minutes": self.duree_estimee_minutes,
            "duree_reelle_minutes": self.duree_reelle_minutes,
            "statut": self.statut,
            "marchandise": self.marchandise,
            "poids_kg": self.poids_kg,
            "nombre_colis": self.nombre_colis,
            "client_nom": self.client_nom,
            "client_telephone": self.client_telephone,
            "montant": self.montant,
            "notes": self.notes,
            "metadata": self.extra_data,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
