"""
FNE Schemas - Facturation électronique
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime


class ConfigFNECreate(BaseModel):
    ifu: str = Field(..., min_length=1, max_length=50)
    nom_entreprise: str = Field(..., min_length=1, max_length=255)
    api_token: Optional[str] = None
    mode_test: bool = True
    auto_certify: bool = False

class ConfigFNEUpdate(BaseModel):
    nom_entreprise: Optional[str] = None
    api_token: Optional[str] = None
    api_url: Optional[str] = None
    mode_test: Optional[bool] = None
    auto_certify: Optional[bool] = None
    include_qr: Optional[bool] = None

class ConfigFNEResponse(BaseModel):
    id: int
    user_id: int
    ifu: str
    nom_entreprise: str
    mode_test: bool
    auto_certify: bool
    include_qr: bool
    nb_factures_certifiees: int
    derniere_certification: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class CertificationRequest(BaseModel):
    document_id: int
    force_recertify: bool = False

class CertificationResponse(BaseModel):
    id: int
    document_id: int
    numero_facture: str
    statut: str
    date_certification: Optional[datetime] = None
    code_mecef: Optional[str] = None
    qr_code_data: Optional[str] = None
    message_erreur: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class FNEDashboard(BaseModel):
    total_certifications: int
    certifications_reussies: int
    certifications_erreur: int
    taux_reussite: float
    derniere_certification: Optional[datetime] = None
    factures_a_certifier: int
