"""
Vehicule Schemas - Validation camions/véhicules
"""

from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime


class VehiculeBase(BaseModel):
    """Base véhicule"""
    immatriculation: str = Field(..., min_length=1, max_length=50)
    marque: str = Field(..., min_length=1, max_length=100)
    modele: Optional[str] = Field(None, max_length=100)
    type_vehicule: Optional[str] = Field(None, max_length=50)
    annee: Optional[int] = Field(None, ge=1900, le=2100)
    capacite_charge: Optional[float] = Field(None, ge=0)
    kilometrage: Optional[int] = Field(None, ge=0)
    numero_chassis: Optional[str] = Field(None, max_length=100)
    couleur: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = None


class VehiculeCreate(VehiculeBase):
    """Création véhicule"""
    gps_tracker_id: Optional[int] = None
    statut: Optional[str] = Field("disponible", max_length=50)
    
    @validator('statut')
    def validate_statut(cls, v):
        allowed = ["disponible", "en_mission", "maintenance", "hors_service"]
        if v not in allowed:
            raise ValueError(f"Statut doit être parmi: {', '.join(allowed)}")
        return v


class VehiculeUpdate(BaseModel):
    """Mise à jour véhicule (tous champs optionnels)"""
    immatriculation: Optional[str] = Field(None, min_length=1, max_length=50)
    marque: Optional[str] = Field(None, min_length=1, max_length=100)
    modele: Optional[str] = Field(None, max_length=100)
    type_vehicule: Optional[str] = Field(None, max_length=50)
    annee: Optional[int] = Field(None, ge=1900, le=2100)
    capacite_charge: Optional[float] = Field(None, ge=0)
    kilometrage: Optional[int] = Field(None, ge=0)
    numero_chassis: Optional[str] = Field(None, max_length=100)
    couleur: Optional[str] = Field(None, max_length=50)
    gps_tracker_id: Optional[int] = None
    statut: Optional[str] = Field(None, max_length=50)
    is_active: Optional[bool] = None
    notes: Optional[str] = None
    date_derniere_revision: Optional[datetime] = None
    
    @validator('statut')
    def validate_statut(cls, v):
        if v is None:
            return v
        allowed = ["disponible", "en_mission", "maintenance", "hors_service"]
        if v not in allowed:
            raise ValueError(f"Statut doit être parmi: {', '.join(allowed)}")
        return v


class VehiculeResponse(VehiculeBase):
    """Réponse véhicule"""
    id: int
    user_id: int
    gps_tracker_id: Optional[int] = None
    statut: str
    is_active: bool
    date_acquisition: Optional[datetime] = None
    date_derniere_revision: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class VehiculeWithTracker(VehiculeResponse):
    """Véhicule avec infos tracker GPS"""
    tracker_imei: Optional[str] = None
    tracker_nom: Optional[str] = None
    derniere_position: Optional[dict] = None
    
    class Config:
        from_attributes = True


class VehiculeStats(BaseModel):
    """Statistiques véhicule"""
    vehicule_id: int
    immatriculation: str
    missions_total: int
    missions_en_cours: int
    distance_totale_km: float
    carburant_total_litres: float
    cout_total_maintenance: float
    derniere_mission: Optional[datetime] = None
