"""
Stock Schemas - Gestion stocks complets
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date


# DEPOT SCHEMAS
class DepotBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=50)
    intitule: str = Field(..., min_length=1, max_length=255)
    adresse: Optional[str] = Field(None, max_length=255)
    code_postal: Optional[str] = Field(None, max_length=20)
    ville: Optional[str] = Field(None, max_length=100)
    pays: str = Field("Côte d'Ivoire", max_length=100)
    telephone: Optional[str] = Field(None, max_length=20)
    responsable_nom: Optional[str] = Field(None, max_length=255)
    depot_principal: bool = False
    actif: bool = True
    notes: Optional[str] = None

class DepotCreate(DepotBase):
    pass

class DepotUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=1, max_length=50)
    intitule: Optional[str] = Field(None, min_length=1, max_length=255)
    adresse: Optional[str] = None
    ville: Optional[str] = None
    telephone: Optional[str] = None
    responsable_nom: Optional[str] = None
    depot_principal: Optional[bool] = None
    actif: Optional[bool] = None
    notes: Optional[str] = None

class DepotResponse(DepotBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


# STOCK SCHEMAS
class StockResponse(BaseModel):
    id: int
    article_id: int
    depot_id: int
    quantite_stock: float
    quantite_reserve: float
    quantite_disponible: float
    quantite_mini: float
    quantite_maxi: float
    valeur_stock: float
    dernier_mouvement: Optional[datetime] = None
    
    class Config:
        from_attributes = True


# MOUVEMENT STOCK SCHEMAS
class MouvementStockCreate(BaseModel):
    article_id: int
    depot_id: int
    type_mouvement: str = Field(..., pattern="^(entree|sortie|transfert|ajustement|inventaire)$")
    date_mouvement: datetime
    quantite: float
    cout_unitaire: float = Field(0.0, ge=0)
    reference_document: Optional[str] = Field(None, max_length=100)
    depot_destination_id: Optional[int] = None
    motif: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = None

class MouvementStockResponse(MouvementStockCreate):
    id: int
    user_id: int
    valeur_mouvement: float
    user_saisi: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


# INVENTAIRE SCHEMAS
class InventaireCreate(BaseModel):
    numero: str = Field(..., min_length=1, max_length=50)
    intitule: str = Field(..., min_length=1, max_length=255)
    date_inventaire: date
    depot_id: Optional[int] = None
    responsable: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = None

class InventaireResponse(InventaireCreate):
    id: int
    user_id: int
    date_cloture: Optional[datetime] = None
    statut: str
    nb_lignes: int
    nb_ecarts: int
    valeur_ecart: float
    created_at: datetime
    
    class Config:
        from_attributes = True


class InventaireLigneCreate(BaseModel):
    article_id: int
    quantite_theorique: float = Field(0.0, ge=0)
    quantite_comptee: float = Field(0.0, ge=0)
    cout_unitaire: float = Field(0.0, ge=0)
    compteur: Optional[str] = Field(None, max_length=255)
    observations: Optional[str] = None

class InventaireLigneResponse(InventaireLigneCreate):
    id: int
    inventaire_id: int
    quantite_ecart: float
    valeur_ecart: float
    statut: str
    date_comptage: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class InventaireWithLignes(InventaireResponse):
    lignes: List[InventaireLigneResponse] = []
    
    class Config:
        from_attributes = True


# TRANSFERT SCHEMAS
class TransfertStockRequest(BaseModel):
    article_id: int
    depot_source_id: int
    depot_destination_id: int
    quantite: float = Field(..., gt=0)
    motif: Optional[str] = None
    notes: Optional[str] = None
