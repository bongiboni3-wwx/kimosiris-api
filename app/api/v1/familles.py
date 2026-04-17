"""
Familles API Routes - Catégories articles
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from typing import List, Optional

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.article import Famille, Article
from app.schemas.article import (
    FamilleCreate,
    FamilleUpdate,
    FamilleResponse,
    FamilleWithArticles,
)
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/familles", tags=["Familles"])


@router.post("/", response_model=FamilleResponse, status_code=status.HTTP_201_CREATED)
async def create_famille(
    famille_data: FamilleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Créer une nouvelle famille articles
    
    - **code**: Code unique famille
    - **libelle**: Libellé famille
    - **parent_id**: ID famille parente (pour hiérarchie)
    - **niveau**: Niveau hiérarchie (1-10)
    - **compte_vente**: Compte comptable ventes
    - **compte_achat**: Compte comptable achats
    """
    logger.info(f"Création famille: {famille_data.code} par user {current_user.id}")
    
    # Vérifier code unique
    existing = db.query(Famille).filter(
        Famille.code == famille_data.code,
        Famille.user_id == current_user.id
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Une famille avec le code {famille_data.code} existe déjà"
        )
    
    # Vérifier parent existe si fourni
    if famille_data.parent_id:
        parent = db.query(Famille).filter(
            Famille.id == famille_data.parent_id,
            Famille.user_id == current_user.id
        ).first()
        if not parent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Famille parent {famille_data.parent_id} non trouvée"
            )
        # Niveau = parent niveau + 1
        famille_data.niveau = parent.niveau + 1
    
    # Créer famille
    new_famille = Famille(
        user_id=current_user.id,
        **famille_data.dict()
    )
    
    db.add(new_famille)
    db.commit()
    db.refresh(new_famille)
    
    logger.info(f"Famille créée: {new_famille.id} - {new_famille.code}")
    
    return new_famille


@router.get("/", response_model=List[FamilleResponse])
async def list_familles(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    search: Optional[str] = None,
    parent_id: Optional[int] = None,
    niveau: Optional[int] = None,
    actives_uniquement: bool = True,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Lister mes familles articles
    
    Filtres:
    - **search**: Recherche texte (code, libellé)
    - **parent_id**: Familles enfants d'une famille parente
    - **niveau**: Filtrer par niveau hiérarchie
    - **actives_uniquement**: true (familles actives uniquement)
    """
    logger.info(f"Liste familles user {current_user.id}")
    
    query = db.query(Famille).filter(Famille.user_id == current_user.id)
    
    if actives_uniquement:
        query = query.filter(Famille.actif == True)
    
    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            or_(
                Famille.code.ilike(search_pattern),
                Famille.libelle.ilike(search_pattern)
            )
        )
    
    if parent_id is not None:
        query = query.filter(Famille.parent_id == parent_id)
    
    if niveau:
        query = query.filter(Famille.niveau == niveau)
    
    query = query.order_by(Famille.code)
    
    familles = query.offset(skip).limit(limit).all()
    
    # Mettre à jour nb_articles
    for famille in familles:
        famille.nb_articles = db.query(func.count(Article.id)).filter(
            Article.famille_id == famille.id
        ).scalar() or 0
    
    db.commit()
    
    logger.info(f"Familles trouvées: {len(familles)}")
    return familles


@router.get("/arbre", response_model=List[FamilleResponse])
async def get_familles_arbre(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Arbre hiérarchique familles (racines uniquement)
    
    Retourne familles niveau 1 (sans parent)
    """
    logger.info(f"Arbre familles user {current_user.id}")
    
    familles = db.query(Famille).filter(
        Famille.user_id == current_user.id,
        Famille.parent_id == None,
        Famille.actif == True
    ).order_by(Famille.code).all()
    
    return familles


@router.get("/{famille_id}", response_model=FamilleResponse)
async def get_famille(
    famille_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Récupérer une famille par ID
    """
    logger.info(f"Consultation famille {famille_id} par user {current_user.id}")
    
    famille = db.query(Famille).filter(
        Famille.id == famille_id,
        Famille.user_id == current_user.id
    ).first()
    
    if not famille:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Famille {famille_id} non trouvée"
        )
    
    # Mettre à jour nb_articles
    famille.nb_articles = db.query(func.count(Article.id)).filter(
        Article.famille_id == famille.id
    ).scalar() or 0
    db.commit()
    
    return famille


@router.get("/{famille_id}/articles", response_model=FamilleWithArticles)
async def get_famille_articles(
    famille_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Articles d'une famille
    """
    logger.info(f"Articles famille {famille_id} par user {current_user.id}")
    
    famille = db.query(Famille).filter(
        Famille.id == famille_id,
        Famille.user_id == current_user.id
    ).first()
    
    if not famille:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Famille {famille_id} non trouvée"
        )
    
    # Récupérer articles
    articles = db.query(Article).filter(
        Article.famille_id == famille_id,
        Article.article_actif == True
    ).order_by(Article.reference).offset(skip).limit(limit).all()
    
    # Préparer réponse
    famille_dict = famille.__dict__.copy()
    famille_dict["articles"] = articles
    
    return famille_dict


@router.get("/{famille_id}/children", response_model=List[FamilleResponse])
async def get_famille_children(
    famille_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Sous-familles (familles enfants)
    """
    logger.info(f"Sous-familles de {famille_id} par user {current_user.id}")
    
    # Vérifier famille existe
    famille = db.query(Famille).filter(
        Famille.id == famille_id,
        Famille.user_id == current_user.id
    ).first()
    
    if not famille:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Famille {famille_id} non trouvée"
        )
    
    children = db.query(Famille).filter(
        Famille.parent_id == famille_id,
        Famille.actif == True
    ).order_by(Famille.code).all()
    
    return children


@router.put("/{famille_id}", response_model=FamilleResponse)
async def update_famille(
    famille_id: int,
    famille_update: FamilleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Mettre à jour une famille
    """
    logger.info(f"Mise à jour famille {famille_id} par user {current_user.id}")
    
    famille = db.query(Famille).filter(
        Famille.id == famille_id,
        Famille.user_id == current_user.id
    ).first()
    
    if not famille:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Famille {famille_id} non trouvée"
        )
    
    # Vérifier code unique si changement
    if famille_update.code and famille_update.code != famille.code:
        existing = db.query(Famille).filter(
            Famille.code == famille_update.code,
            Famille.user_id == current_user.id
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Code {famille_update.code} déjà utilisé"
            )
    
    # Vérifier parent si changement
    if famille_update.parent_id is not None and famille_update.parent_id != famille.parent_id:
        if famille_update.parent_id > 0:
            parent = db.query(Famille).filter(
                Famille.id == famille_update.parent_id,
                Famille.user_id == current_user.id
            ).first()
            if not parent:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Famille parent non trouvée"
                )
            # Empêcher boucle (parent = enfant)
            if famille_update.parent_id == famille_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Une famille ne peut pas être son propre parent"
                )
    
    # Mettre à jour
    update_data = famille_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(famille, field, value)
    
    db.commit()
    db.refresh(famille)
    
    logger.info(f"Famille mise à jour: {famille.id}")
    return famille


@router.delete("/{famille_id}")
async def delete_famille(
    famille_id: int,
    force: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Supprimer une famille
    
    - **force**: true pour forcer suppression même si articles liés
    
    ⚠️ Si force=false et articles liés, erreur.
    ⚠️ Si force=true, articles deviennent sans famille.
    """
    logger.warning(f"Suppression famille {famille_id} par user {current_user.id}")
    
    famille = db.query(Famille).filter(
        Famille.id == famille_id,
        Famille.user_id == current_user.id
    ).first()
    
    if not famille:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Famille {famille_id} non trouvée"
        )
    
    # Vérifier articles liés
    nb_articles = db.query(func.count(Article.id)).filter(
        Article.famille_id == famille_id
    ).scalar()
    
    if nb_articles > 0 and not force:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Famille contient {nb_articles} articles. Utilisez force=true pour forcer la suppression."
        )
    
    # Si force, détacher articles
    if force and nb_articles > 0:
        db.query(Article).filter(Article.famille_id == famille_id).update({"famille_id": None})
    
    # Vérifier sous-familles
    nb_children = db.query(func.count(Famille.id)).filter(
        Famille.parent_id == famille_id
    ).scalar()
    
    if nb_children > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Famille contient {nb_children} sous-familles. Supprimez-les d'abord."
        )
    
    code = famille.code
    
    db.delete(famille)
    db.commit()
    
    logger.info(f"Famille supprimée: {famille_id} - {code}")
    
    return {
        "message": "Famille supprimée avec succès",
        "code": code,
        "articles_detaches": nb_articles if force else 0
    }
