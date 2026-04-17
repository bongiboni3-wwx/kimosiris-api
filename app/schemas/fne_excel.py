"""
FNE Excel Schemas - Comptabilité OHADA
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, date


class CompteOHADACreate(BaseModel):
    numero_compte: str = Field(..., min_length=1, max_length=20)
    intitule: str = Field(..., min_length=1, max_length=255)
    classe: Optional[str] = None
    type_compte: Optional[str] = None
    compte_parent: Optional[str] = None
    sens_normal: str = "debit"


class CompteOHADAResponse(BaseModel):
    id: int
    numero_compte: str
    intitule: str
    classe: Optional[str] = None
    type_compte: Optional[str] = None
    sens_normal: str
    actif: bool
    
    class Config:
        from_attributes = True


class JournalComptableCreate(BaseModel):
    code_journal: str = Field(..., min_length=1, max_length=10)
    intitule: str = Field(..., min_length=1, max_length=255)
    type_journal: Optional[str] = None


class JournalComptableResponse(BaseModel):
    id: int
    code_journal: str
    intitule: str
    type_journal: Optional[str] = None
    actif: bool
    
    class Config:
        from_attributes = True


class EcritureComptableCreate(BaseModel):
    journal_id: int
    compte_id: int
    date_ecriture: date
    numero_piece: Optional[str] = None
    libelle: str = Field(..., min_length=1, max_length=255)
    debit: float = Field(0.0, ge=0)
    credit: float = Field(0.0, ge=0)


class EcritureComptableResponse(BaseModel):
    id: int
    date_ecriture: date
    numero_piece: Optional[str] = None
    libelle: str
    debit: float
    credit: float
    validee: bool
    
    class Config:
        from_attributes = True


class BalanceRequest(BaseModel):
    date_debut: date
    date_fin: date
    classe: Optional[str] = None


class GrandLivreRequest(BaseModel):
    date_debut: date
    date_fin: date
    numero_compte: str


class ExportExcelRequest(BaseModel):
    type_export: str
    date_debut: date
    date_fin: date
    format: str = "xlsx"
    parametres: Optional[Dict[str, Any]] = None


class ExportExcelResponse(BaseModel):
    """Réponse export Excel"""
    id: int
    user_id: int
    type_export: str
    parametres: Optional[Dict[str, Any]] = None
    fichier_nom: Optional[str] = None
    fichier_chemin: Optional[str] = None
    fichier_taille: Optional[int] = None
    date_debut: Optional[date] = None
    date_fin: Optional[date] = None
    nb_lignes: int = 0
    created_at: datetime
    
    class Config:
        from_attributes = True


class ConfigTVAUpdate(BaseModel):
    compte_tva_collectee: Optional[str] = None
    compte_tva_deductible: Optional[str] = None
    compte_ventes_ht: Optional[str] = None
    compte_achats_ht: Optional[str] = None
    taux_tva_normal: Optional[float] = None
    periodicite_declaration: Optional[str] = None


class ConfigTVAResponse(BaseModel):
    id: int
    compte_tva_collectee: str
    compte_tva_deductible: str
    taux_tva_normal: float
    periodicite_declaration: str
    
    class Config:
        from_attributes = True


class SyncSageRequest(BaseModel):
    type_sync: str
    date_debut: Optional[date] = None
    date_fin: Optional[date] = None


class SyncSageResponse(BaseModel):
    id: int
    type_sync: str
    statut: str
    nb_elements_traites: int
    nb_elements_erreur: int
    duree_secondes: Optional[int] = None
    created_at: datetime
    
    class Config:
        from_attributes = True
