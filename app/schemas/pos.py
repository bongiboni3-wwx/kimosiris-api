"""
POS Schemas - Point de vente
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date


class VentePOSLigneCreate(BaseModel):
    article_id: int
    quantite: float = Field(1.0, gt=0)
    prix_unitaire: float = Field(..., ge=0)
    taux_remise: float = Field(0.0, ge=0, le=100)

class VentePOSLigneResponse(BaseModel):
    id: int
    article_reference: str
    article_libelle: str
    quantite: float
    prix_unitaire: float
    montant_ht: float
    montant_tva: float
    montant_ttc: float
    
    class Config:
        from_attributes = True


class VentePOSCreate(BaseModel):
    client_id: Optional[int] = None
    lignes: List[VentePOSLigneCreate]
    vendeur_nom: Optional[str] = None

class VentePOSResponse(BaseModel):
    id: int
    numero_ticket: str
    date_vente: datetime
    client_nom: Optional[str] = None
    total_ht: float
    total_tva: float
    total_ttc: float
    statut: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class PaiementPOSCreate(BaseModel):
    mode_paiement: str = Field(..., pattern="^(especes|carte|cheque|virement|mobile_money)$")
    montant: float = Field(..., gt=0)
    reference_paiement: Optional[str] = None

class PaiementPOSResponse(BaseModel):
    id: int
    mode_paiement: str
    montant: float
    created_at: datetime
    
    class Config:
        from_attributes = True


class ClotureCreate(BaseModel):
    date_cloture: date
    fonds_caisse_ouverture: float = Field(0.0, ge=0)
    especes_reel: float = Field(0.0, ge=0)
    notes: Optional[str] = None

class ClotureResponse(BaseModel):
    id: int
    numero_cloture: str
    date_cloture: date
    nb_ventes: int
    total_ventes: float
    especes_attendu: float
    especes_reel: float
    ecart_especes: float
    carte_bancaire: float
    statut: str
    
    class Config:
        from_attributes = True
