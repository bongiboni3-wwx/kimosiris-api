"""
FNE Excel API Routes - Comptabilité OHADA + Exports
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
from typing import List
from datetime import datetime
import time

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.fne_excel import *
from app.schemas.fne_excel import *
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/fne-excel", tags=["FNE Excel"])


# ══════════════════════════════════════════════════════════════
# PLAN COMPTABLE OHADA
# ══════════════════════════════════════════════════════════════

@router.get("/accounting/plan-comptable", response_model=List[CompteOHADAResponse])
async def get_plan_comptable(
    classe: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Plan comptable OHADA"""
    query = db.query(CompteOHADA).filter(
        CompteOHADA.user_id == current_user.id,
        CompteOHADA.actif == True
    )
    
    if classe:
        query = query.filter(CompteOHADA.classe == classe)
    
    return query.order_by(CompteOHADA.numero_compte).all()


@router.post("/accounting/compte", response_model=CompteOHADAResponse)
async def create_compte(
    compte_data: CompteOHADACreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer compte OHADA"""
    existing = db.query(CompteOHADA).filter(
        CompteOHADA.numero_compte == compte_data.numero_compte,
        CompteOHADA.user_id == current_user.id
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Numéro compte existe")
    
    new_compte = CompteOHADA(
        user_id=current_user.id,
        **compte_data.dict()
    )
    
    db.add(new_compte)
    db.commit()
    db.refresh(new_compte)
    
    return new_compte


# ══════════════════════════════════════════════════════════════
# JOURNAUX COMPTABLES
# ══════════════════════════════════════════════════════════════

@router.get("/accounting/journaux", response_model=List[JournalComptableResponse])
async def get_journaux(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste journaux comptables"""
    return db.query(JournalComptable).filter(
        JournalComptable.user_id == current_user.id,
        JournalComptable.actif == True
    ).order_by(JournalComptable.code_journal).all()


@router.post("/accounting/journal", response_model=JournalComptableResponse)
async def create_journal(
    journal_data: JournalComptableCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer journal comptable"""
    new_journal = JournalComptable(
        user_id=current_user.id,
        **journal_data.dict()
    )
    
    db.add(new_journal)
    db.commit()
    db.refresh(new_journal)
    
    return new_journal


# ══════════════════════════════════════════════════════════════
# ÉCRITURES COMPTABLES
# ══════════════════════════════════════════════════════════════

@router.post("/accounting/ecriture", response_model=EcritureComptableResponse)
async def create_ecriture(
    ecriture_data: EcritureComptableCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer écriture comptable"""
    new_ecriture = EcritureComptable(
        user_id=current_user.id,
        **ecriture_data.dict()
    )
    
    db.add(new_ecriture)
    db.commit()
    db.refresh(new_ecriture)
    
    return new_ecriture


@router.get("/accounting/ecritures", response_model=List[EcritureComptableResponse])
async def get_ecritures(
    date_debut: date,
    date_fin: date,
    journal_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste écritures comptables"""
    query = db.query(EcritureComptable).filter(
        EcritureComptable.user_id == current_user.id,
        EcritureComptable.date_ecriture >= date_debut,
        EcritureComptable.date_ecriture <= date_fin
    )
    
    if journal_id:
        query = query.filter(EcritureComptable.journal_id == journal_id)
    
    return query.order_by(EcritureComptable.date_ecriture).all()


# ══════════════════════════════════════════════════════════════
# BALANCE & GRAND LIVRE
# ══════════════════════════════════════════════════════════════

@router.post("/accounting/balance")
async def get_balance(
    request: BalanceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Balance comptable"""
    query = db.query(
        CompteOHADA.numero_compte,
        CompteOHADA.intitule,
        func.sum(EcritureComptable.debit).label('total_debit'),
        func.sum(EcritureComptable.credit).label('total_credit')
    ).join(EcritureComptable).filter(
        CompteOHADA.user_id == current_user.id,
        EcritureComptable.date_ecriture >= request.date_debut,
        EcritureComptable.date_ecriture <= request.date_fin
    ).group_by(CompteOHADA.id, CompteOHADA.numero_compte, CompteOHADA.intitule)
    
    if request.classe:
        query = query.filter(CompteOHADA.classe == request.classe)
    
    results = query.all()
    
    lignes = [
        {
            "numero_compte": r.numero_compte,
            "intitule": r.intitule,
            "debit": float(r.total_debit or 0),
            "credit": float(r.total_credit or 0),
            "solde": float((r.total_debit or 0) - (r.total_credit or 0))
        }
        for r in results
    ]
    
    return {
        "date_debut": request.date_debut,
        "date_fin": request.date_fin,
        "lignes": lignes,
        "totaux": {
            "total_debit": sum(l['debit'] for l in lignes),
            "total_credit": sum(l['credit'] for l in lignes)
        }
    }


@router.post("/accounting/grand-livre")
async def get_grand_livre(
    request: GrandLivreRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Grand livre compte"""
    compte = db.query(CompteOHADA).filter(
        CompteOHADA.numero_compte == request.numero_compte,
        CompteOHADA.user_id == current_user.id
    ).first()
    
    if not compte:
        raise HTTPException(status_code=404, detail="Compte non trouvé")
    
    ecritures = db.query(EcritureComptable).filter(
        EcritureComptable.compte_id == compte.id,
        EcritureComptable.date_ecriture >= request.date_debut,
        EcritureComptable.date_ecriture <= request.date_fin
    ).order_by(EcritureComptable.date_ecriture).all()
    
    lignes = []
    solde = 0.0
    
    for e in ecritures:
        solde += e.debit - e.credit
        lignes.append({
            "date": e.date_ecriture.isoformat(),
            "numero_piece": e.numero_piece,
            "libelle": e.libelle,
            "debit": e.debit,
            "credit": e.credit,
            "solde": solde
        })
    
    return {
        "compte": {
            "numero": compte.numero_compte,
            "intitule": compte.intitule
        },
        "lignes": lignes,
        "solde_final": solde
    }


# ══════════════════════════════════════════════════════════════
# EXPORTS EXCEL
# ══════════════════════════════════════════════════════════════

@router.post("/export/excel")
async def export_excel(
    request: ExportExcelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Export Excel (balance, grand livre, etc.)"""
    
    # TODO: Génération Excel réelle avec openpyxl
    fichier_nom = f"{request.type_export}_{request.date_debut}_{request.date_fin}.xlsx"
    
    export_record = ExportExcel(
        user_id=current_user.id,
        type_export=request.type_export,
        parametres=request.parametres,
        fichier_nom=fichier_nom,
        fichier_chemin=f"/exports/{fichier_nom}",
        date_debut=request.date_debut,
        date_fin=request.date_fin,
        nb_lignes=0
    )
    
    db.add(export_record)
    db.commit()
    db.refresh(export_record)
    
    return {
        "export_id": export_record.id,
        "filename": fichier_nom,
        "download_url": f"/api/v1/fne-excel/export/download/{export_record.id}"
    }


@router.get("/export/history", response_model=List[ExportExcelResponse])
async def get_export_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Historique exports"""
    return db.query(ExportExcel).filter(
        ExportExcel.user_id == current_user.id
    ).order_by(ExportExcel.created_at.desc()).limit(50).all()


# ══════════════════════════════════════════════════════════════
# CONFIGURATION TVA
# ══════════════════════════════════════════════════════════════

@router.get("/config/tva", response_model=ConfigTVAResponse)
async def get_config_tva(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Configuration TVA"""
    config = db.query(ConfigTVA).filter(
        ConfigTVA.user_id == current_user.id
    ).first()
    
    if not config:
        # Créer config par défaut
        config = ConfigTVA(user_id=current_user.id)
        db.add(config)
        db.commit()
        db.refresh(config)
    
    return config


@router.put("/config/tva", response_model=ConfigTVAResponse)
async def update_config_tva(
    config_update: ConfigTVAUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Modifier configuration TVA"""
    config = db.query(ConfigTVA).filter(
        ConfigTVA.user_id == current_user.id
    ).first()
    
    if not config:
        config = ConfigTVA(user_id=current_user.id)
        db.add(config)
    
    update_data = config_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(config, field, value)
    
    db.commit()
    db.refresh(config)
    
    return config


# ══════════════════════════════════════════════════════════════
# SYNCHRONISATION SAGE
# ══════════════════════════════════════════════════════════════

@router.post("/sync/sage", response_model=SyncSageResponse)
async def sync_sage(
    request: SyncSageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Synchroniser avec Sage 100"""
    
    start_time = time.time()
    
    # TODO: Logique synchronisation réelle avec Sage
    nb_traites = 0
    nb_erreurs = 0
    
    sync_log = SyncSageLog(
        user_id=current_user.id,
        type_sync=request.type_sync,
        statut="success",
        nb_elements_traites=nb_traites,
        nb_elements_erreur=nb_erreurs,
        duree_secondes=int(time.time() - start_time),
        message="Synchronisation simulée"
    )
    
    db.add(sync_log)
    db.commit()
    db.refresh(sync_log)
    
    return sync_log


@router.get("/sync/logs", response_model=List[SyncSageResponse])
async def get_sync_logs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Logs synchronisation"""
    return db.query(SyncSageLog).filter(
        SyncSageLog.user_id == current_user.id
    ).order_by(SyncSageLog.created_at.desc()).limit(50).all()
