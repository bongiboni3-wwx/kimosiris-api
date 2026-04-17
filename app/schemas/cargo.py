"""
Cargo Schemas - Transit conteneurs
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date


class CargaisonProduitBase(BaseModel):
    designation: str = Field(..., min_length=1, max_length=255)
    quantite: float = Field(..., gt=0)
    unite: str = Field("Unité", max_length=20)
    poids_unitaire_kg: float = Field(0.0, ge=0)
    volume_m3: float = Field(0.0, ge=0)
    valeur_unitaire: float = Field(0.0, ge=0)
    numero_lot: Optional[str] = Field(None, max_length=100)
    observations: Optional[str] = None

class CargaisonProduitCreate(CargaisonProduitBase):
    article_id: Optional[int] = None

class CargaisonProduitResponse(CargaisonProduitBase):
    id: int
    cargaison_id: int
    article_reference: Optional[str] = None
    poids_total_kg: float
    valeur_totale: float
    created_at: datetime
    
    class Config:
        from_attributes = True


class CargaisonBase(BaseModel):
    numero_cargaison: str = Field(..., min_length=1, max_length=50)
    reference_client: Optional[str] = Field(None, max_length=100)
    numero_conteneur: str = Field(..., min_length=1, max_length=50)
    type_conteneur: str = Field("20", pattern="^(20|40|40HC)$")
    numero_facture: Optional[str] = Field(None, max_length=50)
    numero_bl: Optional[str] = Field(None, max_length=50)
    port_chargement: Optional[str] = Field(None, max_length=100)
    port_destination: Optional[str] = Field(None, max_length=100)
    date_chargement: Optional[date] = None
    date_arrivee_prevue: Optional[date] = None
    client_id: Optional[int] = None
    client_nom: Optional[str] = Field(None, max_length=255)
    transitaire_nom: Optional[str] = Field(None, max_length=255)
    transitaire_contact: Optional[str] = Field(None, max_length=100)
    compagnie_maritime: Optional[str] = Field(None, max_length=255)
    numero_booking: Optional[str] = Field(None, max_length=100)
    statut: str = Field("en_preparation", max_length=50)
    observations: Optional[str] = None

class CargaisonCreate(CargaisonBase):
    produits: Optional[List[CargaisonProduitCreate]] = []

class CargaisonUpdate(BaseModel):
    reference_client: Optional[str] = None
    numero_facture: Optional[str] = None
    numero_bl: Optional[str] = None
    port_chargement: Optional[str] = None
    port_destination: Optional[str] = None
    date_chargement: Optional[date] = None
    date_arrivee_prevue: Optional[date] = None
    date_arrivee_reelle: Optional[date] = None
    statut: Optional[str] = None
    transitaire_nom: Optional[str] = None
    compagnie_maritime: Optional[str] = None
    numero_booking: Optional[str] = None
    numero_declaration_douane: Optional[str] = None
    frais_douane: Optional[float] = None
    observations: Optional[str] = None

class CargaisonResponse(CargaisonBase):
    id: int
    user_id: int
    date_arrivee_reelle: Optional[date] = None
    poids_brut_kg: float
    volume_m3: float
    valeur_declaree: float
    numero_declaration_douane: Optional[str] = None
    frais_douane: float
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class CargaisonWithProduits(CargaisonResponse):
    produits: List[CargaisonProduitResponse] = []
    
    class Config:
        from_attributes = True
