"""
Documents API Routes - Gestion documents commerciaux (Devis, Factures, BL, Avoirs)
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_, and_
from typing import List, Optional
from datetime import datetime, date

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.document import Document, DocumentLigne
from app.models.client import Tiers
from app.models.article import Article
from app.schemas.document import (
    DocumentCreate,
    DocumentUpdate,
    DocumentResponse,
    DocumentWithLignes,
    DocumentLigneCreate,
    DocumentLigneUpdate,
    DocumentLigneResponse,
    DocumentTransform,
    DocumentQuickCreate,
)
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_document(
    doc_data: DocumentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer document commercial complet avec lignes"""
    logger.info(f"Création document {doc_data.numero_piece} type {doc_data.type_document}")
    
    existing = db.query(Document).filter(
        Document.numero_piece == doc_data.numero_piece,
        Document.user_id == current_user.id
    ).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Numéro pièce existe déjà")
    
    if doc_data.tiers_id:
        tiers = db.query(Tiers).filter(
            Tiers.id == doc_data.tiers_id,
            Tiers.user_id == current_user.id
        ).first()
        if not tiers:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tiers non trouvé")
    
    new_doc = Document(
        user_id=current_user.id,
        **doc_data.dict(exclude={"lignes"})
    )
    
    db.add(new_doc)
    db.flush()
    
    if doc_data.lignes:
        for idx, ligne_data in enumerate(doc_data.lignes, 1):
            ligne = DocumentLigne(
                document_id=new_doc.id,
                ligne_numero=idx,
                **ligne_data.dict()
            )
            ligne.recalculer_montants()
            db.add(ligne)
    
    db.flush()
    new_doc.recalculer_totaux()
    
    db.commit()
    db.refresh(new_doc)
    
    new_doc.type_libelle = new_doc.type_libelle
    return new_doc


@router.get("/", response_model=List[DocumentResponse])
async def list_documents(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    type_document: Optional[int] = None,
    domaine: Optional[int] = None,
    tiers_id: Optional[int] = None,
    statut: Optional[str] = None,
    date_debut: Optional[date] = None,
    date_fin: Optional[date] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lister documents avec filtres"""
    query = db.query(Document).filter(Document.user_id == current_user.id)
    
    if type_document is not None:
        query = query.filter(Document.type_document == type_document)
    
    if domaine is not None:
        query = query.filter(Document.domaine == domaine)
    
    if tiers_id:
        query = query.filter(Document.tiers_id == tiers_id)
    
    if statut:
        query = query.filter(Document.statut == statut)
    
    if date_debut:
        query = query.filter(Document.date_document >= date_debut)
    
    if date_fin:
        query = query.filter(Document.date_document <= date_fin)
    
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Document.numero_piece.ilike(pattern),
                Document.reference.ilike(pattern),
                Document.code_tiers.ilike(pattern)
            )
        )
    
    docs = query.order_by(Document.date_document.desc()).offset(skip).limit(limit).all()
    
    for doc in docs:
        doc.type_libelle = doc.type_libelle
    
    return docs


@router.get("/{document_id}", response_model=DocumentWithLignes)
async def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Document avec lignes complètes"""
    doc = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document non trouvé")
    
    doc.type_libelle = doc.type_libelle
    return doc


@router.put("/{document_id}", response_model=DocumentResponse)
async def update_document(
    document_id: int,
    doc_update: DocumentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Mettre à jour document"""
    doc = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document non trouvé")
    
    update_data = doc_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(doc, field, value)
    
    doc.recalculer_totaux()
    
    db.commit()
    db.refresh(doc)
    
    doc.type_libelle = doc.type_libelle
    return doc


@router.delete("/{document_id}")
async def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Supprimer document et lignes"""
    doc = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document non trouvé")
    
    numero = doc.numero_piece
    db.delete(doc)
    db.commit()
    
    return {"message": "Document supprimé", "numero_piece": numero}


@router.get("/{document_id}/lignes", response_model=List[DocumentLigneResponse])
async def get_document_lignes(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lignes d'un document"""
    doc = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document non trouvé")
    
    return doc.lignes


@router.post("/{document_id}/lignes", response_model=DocumentLigneResponse, status_code=status.HTTP_201_CREATED)
async def add_document_ligne(
    document_id: int,
    ligne_data: DocumentLigneCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Ajouter ligne à document"""
    doc = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document non trouvé")
    
    max_ligne = db.query(func.max(DocumentLigne.ligne_numero)).filter(
        DocumentLigne.document_id == document_id
    ).scalar() or 0
    
    if ligne_data.article_id:
        article = db.query(Article).filter(
            Article.id == ligne_data.article_id,
            Article.user_id == current_user.id
        ).first()
        if article:
            ligne_data.article_reference = article.reference
            ligne_data.article_libelle = article.libelle
            ligne_data.prix_unitaire_ht = article.prix_vente_ht
            ligne_data.taux_tva = article.taux_tva
    
    new_ligne = DocumentLigne(
        document_id=document_id,
        ligne_numero=max_ligne + 1,
        **ligne_data.dict()
    )
    
    new_ligne.recalculer_montants()
    db.add(new_ligne)
    db.flush()
    
    doc.recalculer_totaux()
    
    db.commit()
    db.refresh(new_ligne)
    
    return new_ligne


@router.put("/{document_id}/lignes/{ligne_id}", response_model=DocumentLigneResponse)
async def update_document_ligne(
    document_id: int,
    ligne_id: int,
    ligne_update: DocumentLigneUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Modifier ligne document"""
    ligne = db.query(DocumentLigne).join(Document).filter(
        DocumentLigne.id == ligne_id,
        DocumentLigne.document_id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not ligne:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ligne non trouvée")
    
    update_data = ligne_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(ligne, field, value)
    
    ligne.recalculer_montants()
    
    doc = ligne.document
    doc.recalculer_totaux()
    
    db.commit()
    db.refresh(ligne)
    
    return ligne


@router.delete("/{document_id}/lignes/{ligne_id}")
async def delete_document_ligne(
    document_id: int,
    ligne_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Supprimer ligne document"""
    ligne = db.query(DocumentLigne).join(Document).filter(
        DocumentLigne.id == ligne_id,
        DocumentLigne.document_id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not ligne:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ligne non trouvée")
    
    doc = ligne.document
    db.delete(ligne)
    db.flush()
    
    doc.recalculer_totaux()
    
    db.commit()
    
    return {"message": "Ligne supprimée"}


@router.post("/{document_id}/transform", response_model=DocumentResponse)
async def transform_document(
    document_id: int,
    transform_data: DocumentTransform,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Transformer document (Devis → Facture, etc.)"""
    doc_source = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == current_user.id
    ).first()
    
    if not doc_source:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document non trouvé")
    
    max_piece = db.query(func.max(Document.numero_piece)).filter(
        Document.user_id == current_user.id,
        Document.type_document == transform_data.nouveau_type
    ).scalar()
    
    nouveau_numero = f"DOC{transform_data.nouveau_type}{int(max_piece[-6:]) + 1:06d}" if max_piece else f"DOC{transform_data.nouveau_type}000001"
    
    new_doc = Document(
        user_id=current_user.id,
        type_document=transform_data.nouveau_type,
        domaine=doc_source.domaine,
        numero_piece=nouveau_numero,
        tiers_id=doc_source.tiers_id,
        code_tiers=doc_source.code_tiers,
        date_document=transform_data.nouvelle_date or date.today(),
        conditions_paiement=doc_source.conditions_paiement,
        mode_paiement=doc_source.mode_paiement,
        taux_remise_globale=doc_source.taux_remise_globale,
        notes=doc_source.notes,
        statut="brouillon"
    )
    
    db.add(new_doc)
    db.flush()
    
    if transform_data.copier_lignes:
        for ligne_source in doc_source.lignes:
            new_ligne = DocumentLigne(
                document_id=new_doc.id,
                ligne_numero=ligne_source.ligne_numero,
                article_id=ligne_source.article_id,
                article_reference=ligne_source.article_reference,
                article_libelle=ligne_source.article_libelle,
                type_ligne=ligne_source.type_ligne,
                quantite=ligne_source.quantite,
                prix_unitaire_ht=ligne_source.prix_unitaire_ht,
                taux_remise=ligne_source.taux_remise,
                taux_tva=ligne_source.taux_tva,
                depot_code=ligne_source.depot_code
            )
            new_ligne.recalculer_montants()
            db.add(new_ligne)
    
    db.flush()
    new_doc.recalculer_totaux()
    
    doc_source.document_transfere = True
    
    db.commit()
    db.refresh(new_doc)
    
    new_doc.type_libelle = new_doc.type_libelle
    return new_doc


@router.post("/quick", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def create_document_quick(
    doc_data: DocumentQuickCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Création rapide devis/facture"""
    tiers = db.query(Tiers).filter(
        Tiers.id == doc_data.tiers_id,
        Tiers.user_id == current_user.id
    ).first()
    
    if not tiers:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tiers non trouvé")
    
    max_piece = db.query(func.max(Document.numero_piece)).filter(
        Document.user_id == current_user.id,
        Document.type_document == doc_data.type_document
    ).scalar()
    
    numero = f"DOC{doc_data.type_document}{int(max_piece[-6:]) + 1:06d}" if max_piece else f"DOC{doc_data.type_document}000001"
    
    new_doc = Document(
        user_id=current_user.id,
        type_document=doc_data.type_document,
        domaine=0,
        numero_piece=numero,
        tiers_id=doc_data.tiers_id,
        code_tiers=tiers.code,
        date_document=doc_data.date_document or date.today(),
        notes=doc_data.notes,
        statut="brouillon"
    )
    
    db.add(new_doc)
    db.flush()
    
    for idx, ligne_data in enumerate(doc_data.lignes, 1):
        ligne = DocumentLigne(
            document_id=new_doc.id,
            ligne_numero=idx,
            **ligne_data.dict()
        )
        ligne.recalculer_montants()
        db.add(ligne)
    
    db.flush()
    new_doc.recalculer_totaux()
    
    db.commit()
    db.refresh(new_doc)
    
    new_doc.type_libelle = new_doc.type_libelle
    return new_doc
