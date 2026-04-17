"""
GPS Schemas - Validation trackers GPS et positions
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any
from datetime import datetime


class GPSTrackerBase(BaseModel):
    """Base tracker GPS"""
    imei: str = Field(..., min_length=1, max_length=50)
    nom: str = Field(..., min_length=1, max_length=255)
    modele: Optional[str] = Field(None, max_length=100)
    fabricant: Optional[str] = Field(None, max_length=100)
    numero_serie: Optional[str] = Field(None, max_length=100)
    numero_sim: Optional[str] = Field(None, max_length=50)
    operateur: Optional[str] = Field(None, max_length=100)
    firmware_version: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = None


class GPSTrackerCreate(GPSTrackerBase):
    """Création tracker GPS"""
    date_activation: Optional[datetime] = None
    date_expiration: Optional[datetime] = None
    statut: Optional[str] = Field("actif", max_length=50)
    
    @validator('statut')
    def validate_statut(cls, v):
        allowed = ["actif", "inactif", "maintenance"]
        if v not in allowed:
            raise ValueError(f"Statut doit être parmi: {', '.join(allowed)}")
        return v


class GPSTrackerUpdate(BaseModel):
    """Mise à jour tracker GPS (tous champs optionnels)"""
    imei: Optional[str] = Field(None, min_length=1, max_length=50)
    nom: Optional[str] = Field(None, min_length=1, max_length=255)
    modele: Optional[str] = Field(None, max_length=100)
    fabricant: Optional[str] = Field(None, max_length=100)
    numero_serie: Optional[str] = Field(None, max_length=100)
    numero_sim: Optional[str] = Field(None, max_length=50)
    operateur: Optional[str] = Field(None, max_length=100)
    date_activation: Optional[datetime] = None
    date_expiration: Optional[datetime] = None
    statut: Optional[str] = Field(None, max_length=50)
    firmware_version: Optional[str] = Field(None, max_length=50)
    is_active: Optional[bool] = None
    notes: Optional[str] = None
    
    @validator('statut')
    def validate_statut(cls, v):
        if v is None:
            return v
        allowed = ["actif", "inactif", "maintenance"]
        if v not in allowed:
            raise ValueError(f"Statut doit être parmi: {', '.join(allowed)}")
        return v


class GPSTrackerResponse(GPSTrackerBase):
    """Réponse tracker GPS"""
    id: int
    user_id: int
    date_activation: Optional[datetime] = None
    date_expiration: Optional[datetime] = None
    statut: str
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class GPSPositionBase(BaseModel):
    """Base position GPS"""
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    altitude: Optional[float] = None
    vitesse: Optional[float] = Field(None, ge=0)
    direction: Optional[int] = Field(None, ge=0, le=360)
    precision: Optional[float] = Field(None, ge=0)
    satellites: Optional[int] = Field(None, ge=0, le=50)
    timestamp: datetime


class GPSPositionCreate(GPSPositionBase):
    """Création position GPS"""
    tracker_id: int
    statut_moteur: Optional[bool] = None
    battery_level: Optional[int] = Field(None, ge=0, le=100)
    signal_strength: Optional[int] = Field(None, ge=0, le=100)
    odometer: Optional[float] = Field(None, ge=0)
    extras: Optional[Dict[str, Any]] = None


class GPSPositionResponse(GPSPositionBase):
    """Réponse position GPS"""
    id: int
    tracker_id: int
    statut_moteur: Optional[bool] = None
    battery_level: Optional[int] = None
    signal_strength: Optional[int] = None
    odometer: Optional[float] = None
    extras: Optional[Dict[str, Any]] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class GPSPositionGeoJSON(BaseModel):
    """Position GPS en format GeoJSON Feature"""
    type: str = "Feature"
    geometry: Dict[str, Any]  # {type: "Point", coordinates: [lon, lat, alt]}
    properties: Dict[str, Any]  # {id, tracker_id, vitesse, timestamp, etc.}


class GPSTrackingLive(BaseModel):
    """Données tracking temps réel (WebSocket)"""
    tracker_id: int
    imei: str
    vehicule_immatriculation: Optional[str] = None
    position: GPSPositionResponse
    mission_id: Optional[int] = None
    mission_reference: Optional[str] = None


class GPSHistoryRequest(BaseModel):
    """Requête historique GPS"""
    tracker_id: int
    date_debut: datetime
    date_fin: datetime
    interval_minutes: Optional[int] = Field(5, ge=1, le=60)


class GPSHistoryResponse(BaseModel):
    """Réponse historique GPS"""
    tracker_id: int
    date_debut: datetime
    date_fin: datetime
    positions: list[GPSPositionResponse]
    geojson: Dict[str, Any]  # FeatureCollection GeoJSON
    stats: Dict[str, Any]  # {distance_km, vitesse_max, vitesse_moy, etc.}
