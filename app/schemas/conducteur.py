"""
Conducteur Schemas - Validation chauffeurs/conducteurs
"""

from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional
from datetime import datetime, date


class ConducteurBase(BaseModel):
    """Base conducteur"""
    nom: str = Field(..., min_length=1, max_length=100)
    prenom: str = Field(..., min_length=1, max_length=100)
    telephone: str = Field(..., min_length=1, max_length=20)
    email: Optional[EmailStr] = None
    numero_permis: str = Field(..., min_length=1, max_length=50)
    type_permis: str = Field(..., min_length=1, max_length=20)
    numero_carte_identite: Optional[str] = Field(None, max_length=50)
    adresse: Optional[str] = None
    ville: Optional[str] = Field(None, max_length=100)
    pays: Optional[str] = Field("Côte d'Ivoire", max_length=100)
    notes: Optional[str] = None


class ConducteurCreate(ConducteurBase):
    """Création conducteur"""
    date_expiration_permis: Optional[date] = None
    date_naissance: Optional[date] = None
    date_embauche: Optional[date] = None
    statut: Optional[str] = Field("actif", max_length=50)
    
    @validator('statut')
    def validate_statut(cls, v):
        allowed = ["actif", "en_conge", "suspendu", "inactif"]
        if v not in allowed:
            raise ValueError(f"Statut doit être parmi: {', '.join(allowed)}")
        return v
    
    @validator('type_permis')
    def validate_type_permis(cls, v):
        allowed = ["B", "C", "CE", "D", "DE"]
        if v.upper() not in allowed:
            raise ValueError(f"Type permis doit être parmi: {', '.join(allowed)}")
        return v.upper()


class ConducteurUpdate(BaseModel):
    """Mise à jour conducteur (tous champs optionnels)"""
    nom: Optional[str] = Field(None, min_length=1, max_length=100)
    prenom: Optional[str] = Field(None, min_length=1, max_length=100)
    telephone: Optional[str] = Field(None, min_length=1, max_length=20)
    email: Optional[EmailStr] = None
    numero_permis: Optional[str] = Field(None, min_length=1, max_length=50)
    type_permis: Optional[str] = Field(None, min_length=1, max_length=20)
    date_expiration_permis: Optional[date] = None
    numero_carte_identite: Optional[str] = Field(None, max_length=50)
    adresse: Optional[str] = None
    ville: Optional[str] = Field(None, max_length=100)
    pays: Optional[str] = Field(None, max_length=100)
    date_naissance: Optional[date] = None
    date_embauche: Optional[date] = None
    statut: Optional[str] = Field(None, max_length=50)
    is_active: Optional[bool] = None
    notes: Optional[str] = None
    
    @validator('statut')
    def validate_statut(cls, v):
        if v is None:
            return v
        allowed = ["actif", "en_conge", "suspendu", "inactif"]
        if v not in allowed:
            raise ValueError(f"Statut doit être parmi: {', '.join(allowed)}")
        return v


class ConducteurResponse(ConducteurBase):
    """Réponse conducteur"""
    id: int
    user_id: int
    date_expiration_permis: Optional[date] = None
    date_naissance: Optional[date] = None
    date_embauche: Optional[date] = None
    statut: str
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Propriété calculée
    nom_complet: Optional[str] = None
    
    class Config:
        from_attributes = True


class ConducteurWithStats(ConducteurResponse):
    """Conducteur avec statistiques"""
    missions_total: int = 0
    missions_en_cours: int = 0
    distance_totale_km: float = 0
    derniere_mission: Optional[datetime] = None
    
    class Config:
        from_attributes = True
