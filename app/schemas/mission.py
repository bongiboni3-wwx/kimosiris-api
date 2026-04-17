"""
Mission Schemas - Validation missions/trajets
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any
from datetime import datetime


class MissionBase(BaseModel):
    """Base mission"""
    reference: str = Field(..., min_length=1, max_length=100)
    type_mission: str = Field(..., min_length=1, max_length=50)
    depart_lieu: str = Field(..., min_length=1, max_length=255)
    depart_adresse: Optional[str] = None
    depart_lat: Optional[float] = Field(None, ge=-90, le=90)
    depart_lon: Optional[float] = Field(None, ge=-180, le=180)
    arrivee_lieu: str = Field(..., min_length=1, max_length=255)
    arrivee_adresse: Optional[str] = None
    arrivee_lat: Optional[float] = Field(None, ge=-90, le=90)
    arrivee_lon: Optional[float] = Field(None, ge=-180, le=180)
    marchandise: Optional[str] = None
    poids_kg: Optional[float] = Field(None, ge=0)
    nombre_colis: Optional[int] = Field(None, ge=0)
    client_nom: Optional[str] = Field(None, max_length=255)
    client_telephone: Optional[str] = Field(None, max_length=20)
    montant: Optional[float] = Field(None, ge=0)
    notes: Optional[str] = None


class MissionCreate(MissionBase):
    """Création mission"""
    vehicule_id: Optional[int] = None
    conducteur_id: Optional[int] = None
    date_depart_prevue: Optional[datetime] = None
    date_arrivee_prevue: Optional[datetime] = None
    distance_km: Optional[float] = Field(None, ge=0)
    duree_estimee_minutes: Optional[int] = Field(None, ge=0)
    statut: Optional[str] = Field("planifiee", max_length=50)
    metadata: Optional[Dict[str, Any]] = None
    
    @validator('type_mission')
    def validate_type_mission(cls, v):
        allowed = ["livraison", "transport", "collecte", "transfert", "autre"]
        if v not in allowed:
            raise ValueError(f"Type mission doit être parmi: {', '.join(allowed)}")
        return v
    
    @validator('statut')
    def validate_statut(cls, v):
        allowed = ["planifiee", "en_cours", "en_attente", "terminee", "annulee"]
        if v not in allowed:
            raise ValueError(f"Statut doit être parmi: {', '.join(allowed)}")
        return v


class MissionUpdate(BaseModel):
    """Mise à jour mission (tous champs optionnels)"""
    reference: Optional[str] = Field(None, min_length=1, max_length=100)
    type_mission: Optional[str] = Field(None, min_length=1, max_length=50)
    vehicule_id: Optional[int] = None
    conducteur_id: Optional[int] = None
    depart_lieu: Optional[str] = Field(None, min_length=1, max_length=255)
    depart_adresse: Optional[str] = None
    depart_lat: Optional[float] = Field(None, ge=-90, le=90)
    depart_lon: Optional[float] = Field(None, ge=-180, le=180)
    arrivee_lieu: Optional[str] = Field(None, min_length=1, max_length=255)
    arrivee_adresse: Optional[str] = None
    arrivee_lat: Optional[float] = Field(None, ge=-90, le=90)
    arrivee_lon: Optional[float] = Field(None, ge=-180, le=180)
    date_depart_prevue: Optional[datetime] = None
    date_arrivee_prevue: Optional[datetime] = None
    date_depart_reelle: Optional[datetime] = None
    date_arrivee_reelle: Optional[datetime] = None
    distance_km: Optional[float] = Field(None, ge=0)
    duree_estimee_minutes: Optional[int] = Field(None, ge=0)
    statut: Optional[str] = Field(None, max_length=50)
    marchandise: Optional[str] = None
    poids_kg: Optional[float] = Field(None, ge=0)
    nombre_colis: Optional[int] = Field(None, ge=0)
    client_nom: Optional[str] = Field(None, max_length=255)
    client_telephone: Optional[str] = Field(None, max_length=20)
    montant: Optional[float] = Field(None, ge=0)
    notes: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    @validator('statut')
    def validate_statut(cls, v):
        if v is None:
            return v
        allowed = ["planifiee", "en_cours", "en_attente", "terminee", "annulee"]
        if v not in allowed:
            raise ValueError(f"Statut doit être parmi: {', '.join(allowed)}")
        return v


class MissionResponse(MissionBase):
    """Réponse mission"""
    id: int
    user_id: int
    vehicule_id: Optional[int] = None
    conducteur_id: Optional[int] = None
    date_depart_prevue: Optional[datetime] = None
    date_arrivee_prevue: Optional[datetime] = None
    date_depart_reelle: Optional[datetime] = None
    date_arrivee_reelle: Optional[datetime] = None
    distance_km: Optional[float] = None
    duree_estimee_minutes: Optional[int] = None
    duree_reelle_minutes: Optional[int] = None  # Calculée
    statut: str
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class MissionWithDetails(MissionResponse):
    """Mission avec détails véhicule/conducteur"""
    vehicule_immatriculation: Optional[str] = None
    vehicule_marque: Optional[str] = None
    conducteur_nom_complet: Optional[str] = None
    conducteur_telephone: Optional[str] = None
    positions_count: int = 0
    derniere_position: Optional[Dict[str, Any]] = None
    
    class Config:
        from_attributes = True


class MissionStart(BaseModel):
    """Démarrage mission"""
    date_depart_reelle: datetime


class MissionEnd(BaseModel):
    """Fin mission"""
    date_arrivee_reelle: datetime
    distance_reelle_km: Optional[float] = Field(None, ge=0)
    notes_fin: Optional[str] = None
