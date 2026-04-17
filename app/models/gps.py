"""
GPS Models - Trackers GPS et Positions
Tables: gps_trackers, gps_positions
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class GPSTracker(Base):
    """
    Tracker GPS (dispositif physique)
    
    Attributes:
        id: ID unique
        user_id: ID propriétaire
        imei: IMEI du tracker (unique)
        nom: Nom descriptif
        modele: Modèle tracker
        fabricant: Fabricant
        numero_serie: Numéro série
        numero_sim: Numéro SIM carte
        operateur: Opérateur télécom
        date_activation: Date activation
        date_expiration: Date expiration abonnement
        statut: Statut (actif, inactif, maintenance)
        firmware_version: Version firmware
        notes: Notes diverses
        is_active: Tracker actif
        created_at: Date création
        updated_at: Date modification
    """
    
    __tablename__ = "gps_trackers"
    
    # Primary Key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign Keys
    user_id = Column(Integer, ForeignKey("mobile_users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Identification
    imei = Column(String(50), unique=True, index=True, nullable=False)
    nom = Column(String(255), nullable=False)
    modele = Column(String(100), nullable=True)
    fabricant = Column(String(100), nullable=True)
    numero_serie = Column(String(100), unique=True, nullable=True)
    
    # SIM Card
    numero_sim = Column(String(50), nullable=True)
    operateur = Column(String(100), nullable=True)
    
    # Dates
    date_activation = Column(DateTime(timezone=True), nullable=True)
    date_expiration = Column(DateTime(timezone=True), nullable=True)
    
    # Statut
    statut = Column(String(50), default="actif", nullable=False)  # actif, inactif, maintenance
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Technique
    firmware_version = Column(String(50), nullable=True)
    
    # Notes
    notes = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)
    
    # Relationships
    owner = relationship("User", backref="gps_trackers")
    positions = relationship("GPSPosition", back_populates="tracker", cascade="all, delete-orphan", 
                            order_by="desc(GPSPosition.timestamp)")
    
    def __repr__(self):
        return f"<GPSTracker(id={self.id}, imei='{self.imei}', nom='{self.nom}')>"
    
    @property
    def derniere_position(self):
        """Retourne la dernière position GPS enregistrée"""
        if self.positions:
            return self.positions[0]
        return None
    
    def to_dict(self):
        """Convertir en dictionnaire"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "imei": self.imei,
            "nom": self.nom,
            "modele": self.modele,
            "fabricant": self.fabricant,
            "numero_serie": self.numero_serie,
            "numero_sim": self.numero_sim,
            "operateur": self.operateur,
            "date_activation": self.date_activation.isoformat() if self.date_activation else None,
            "date_expiration": self.date_expiration.isoformat() if self.date_expiration else None,
            "statut": self.statut,
            "is_active": self.is_active,
            "firmware_version": self.firmware_version,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class GPSPosition(Base):
    """
    Position GPS (point de localisation)
    
    Attributes:
        id: ID unique
        tracker_id: ID tracker GPS
        latitude: Latitude
        longitude: Longitude
        altitude: Altitude (mètres)
        vitesse: Vitesse (km/h)
        direction: Direction/Cap (degrés 0-360)
        precision: Précision GPS (mètres)
        satellites: Nombre satellites
        timestamp: Horodatage position
        statut_moteur: Moteur allumé/éteint
        battery_level: Niveau batterie (%)
        signal_strength: Force signal GSM
        odometer: Compteur kilométrique
        extras: Données supplémentaires (JSON)
        created_at: Date enregistrement
    """
    
    __tablename__ = "gps_positions"
    
    # Primary Key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign Keys
    tracker_id = Column(Integer, ForeignKey("gps_trackers.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Localisation
    latitude = Column(Float, nullable=False, index=True)
    longitude = Column(Float, nullable=False, index=True)
    altitude = Column(Float, nullable=True)
    
    # Mouvement
    vitesse = Column(Float, nullable=True)  # km/h
    direction = Column(Integer, nullable=True)  # 0-360 degrés
    
    # Qualité GPS
    precision = Column(Float, nullable=True)  # mètres
    satellites = Column(Integer, nullable=True)
    
    # Horodatage
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    
    # État véhicule
    statut_moteur = Column(Boolean, nullable=True)  # True=allumé, False=éteint
    battery_level = Column(Integer, nullable=True)  # 0-100%
    signal_strength = Column(Integer, nullable=True)  # 0-100%
    odometer = Column(Float, nullable=True)  # km total
    
    # Données supplémentaires
    extras = Column(JSON, nullable=True)
    
    # Timestamp enregistrement
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    
    # Relationships
    tracker = relationship("GPSTracker", back_populates="positions")
    
    def __repr__(self):
        return f"<GPSPosition(id={self.id}, tracker_id={self.tracker_id}, lat={self.latitude}, lon={self.longitude})>"
    
    def to_dict(self):
        """Convertir en dictionnaire"""
        return {
            "id": self.id,
            "tracker_id": self.tracker_id,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "altitude": self.altitude,
            "vitesse": self.vitesse,
            "direction": self.direction,
            "precision": self.precision,
            "satellites": self.satellites,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "statut_moteur": self.statut_moteur,
            "battery_level": self.battery_level,
            "signal_strength": self.signal_strength,
            "odometer": self.odometer,
            "extras": self.extras,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
    
    def to_geojson_feature(self):
        """Convertir en format GeoJSON Feature"""
        return {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [self.longitude, self.latitude, self.altitude or 0]
            },
            "properties": {
                "id": self.id,
                "tracker_id": self.tracker_id,
                "vitesse": self.vitesse,
                "direction": self.direction,
                "timestamp": self.timestamp.isoformat() if self.timestamp else None,
                "statut_moteur": self.statut_moteur,
                "battery_level": self.battery_level,
            }
        }
