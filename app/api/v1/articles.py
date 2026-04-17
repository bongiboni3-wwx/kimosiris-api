"""
Articles API Routes - Gestion catalogue produits
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, File, UploadFile
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from typing import List, Optional
from datetime import datetime

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.article import Article, Famille, Tarif, ArticlePhoto
from app.schemas.article import (
    ArticleCreate,
    ArticleUpdate,
    ArticleResponse,
    ArticleWithStock,
    ArticleStats,
    FamilleCreate,
    FamilleUpdate,
    FamilleResponse,
    FamilleWithArticles,
    TarifCreate,
    TarifUpdate,
    TarifResponse,
    ArticlePhotoCreate,
    ArticlePhotoResponse,
)
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/articles", tags=["Articles"])


# ============================================
# ARTICLES CRUD
# ============================================

@router.post("/", response_model=ArticleResponse, status_code=status.HTTP_201_CREATED)
async def create_article(
    article_data: ArticleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Créer un nouvel article
    
    Champs obligatoires:
    - **reference**: Référence unique
    - **libelle**: Libellé article
    - **prix_vente_ht**: Prix vente HT
    
    Champs optionnels:
    - **code_barres**: Code-barres (EAN13, etc.)
    - **famille_id**: ID famille article
    - **type_article**: Article, Service, Nomenclature
    - **unite_vente**: Unité (Unité, Kg, L, m, etc.)
    - **stock_actuel**: Stock initial
    - **stock_mini/maxi/alerte**: Seuils stock
    - **taux_tva**: Taux TVA (défaut 18%)
    - **suivi_stock**: Activer suivi stock
    - **publie_web**: Publier sur site web
    """
    logger.info(f"Création article: {article_data.reference} par user {current_user.id}")
    
    # Vérifier référence unique
    existing = db.query(Article).filter(
        Article.reference == article_data.reference,
        Article.user_id == current_user.id
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Un article avec la référence {article_data.reference} existe déjà"
        )
    
    # Vérifier code-barres unique si fourni
    if article_data.code_barres:
        existing_barcode = db.query(Article).filter(
            Article.code_barres == article_data.code_barres,
            Article.user_id == current_user.id
        ).first()
        if existing_barcode:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Un article avec le code-barres {article_data.code_barres} existe déjà"
            )
    
    # Vérifier famille existe si fourni
    if article_data.famille_id:
        famille = db.query(Famille).filter(
            Famille.id == article_data.famille_id,
            Famille.user_id == current_user.id
        ).first()
        if not famille:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Famille {article_data.famille_id} non trouvée"
            )
    
    # Créer article
    new_article = Article(
        user_id=current_user.id,
        **article_data.dict()
    )
    
    db.add(new_article)
    db.commit()
    db.refresh(new_article)
    
    logger.info(f"Article créé: {new_article.id} - {new_article.reference}")
    
    return new_article


@router.get("/", response_model=List[ArticleResponse])
async def list_articles(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    search: Optional[str] = None,
    famille_id: Optional[int] = None,
    type_article: Optional[str] = None,
    prix_min: Optional[float] = None,
    prix_max: Optional[float] = None,
    stock_disponible: Optional[bool] = None,
    rupture: Optional[bool] = None,
    actifs_uniquement: bool = True,
    tri: str = Query("reference", regex="^(reference|libelle|prix_vente_ht|stock_actuel|date_creation)$"),
    ordre: str = Query("asc", regex="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Lister mes articles
    
    Filtres:
    - **search**: Recherche texte (référence, libellé, code-barres)
    - **famille_id**: Filtrer par famille
    - **type_article**: Article, Service, Nomenclature
    - **prix_min/max**: Fourchette prix
    - **stock_disponible**: true (stock > 0), false (stock = 0)
    - **rupture**: true (stock < stock_mini)
    - **actifs_uniquement**: true (articles actifs uniquement)
    - **tri**: Champ tri (reference, libelle, prix_vente_ht, stock_actuel, date_creation)
    - **ordre**: asc ou desc
    - **skip/limit**: Pagination
    """
    logger.info(f"Liste articles user {current_user.id} (skip={skip}, limit={limit})")
    
    query = db.query(Article).filter(Article.user_id == current_user.id)
    
    # Filtres
    if actifs_uniquement:
        query = query.filter(Article.article_actif == True)
    
    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            or_(
                Article.reference.ilike(search_pattern),
                Article.libelle.ilike(search_pattern),
                Article.code_barres.ilike(search_pattern)
            )
        )
    
    if famille_id:
        query = query.filter(Article.famille_id == famille_id)
    
    if type_article:
        query = query.filter(Article.type_article == type_article)
    
    if prix_min is not None:
        query = query.filter(Article.prix_vente_ht >= prix_min)
    
    if prix_max is not None:
        query = query.filter(Article.prix_vente_ht <= prix_max)
    
    if stock_disponible is not None:
        if stock_disponible:
            query = query.filter(Article.stock_actuel > 0)
        else:
            query = query.filter(Article.stock_actuel == 0)
    
    if rupture:
        query = query.filter(Article.stock_actuel < Article.stock_mini)
    
    # Tri
    tri_column = getattr(Article, tri)
    if ordre == "desc":
        query = query.order_by(tri_column.desc())
    else:
        query = query.order_by(tri_column.asc())
    
    articles = query.offset(skip).limit(limit).all()
    
    logger.info(f"Articles trouvés: {len(articles)}")
    return articles


@router.get("/search", response_model=List[ArticleResponse])
async def search_articles(
    q: str = Query(..., min_length=2),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Recherche rapide articles (pour autocomplete)
    
    - **q**: Terme recherche (min 2 caractères)
    - **limit**: Nombre max résultats (défaut 20)
    """
    logger.info(f"Recherche articles: '{q}' user {current_user.id}")
    
    search_pattern = f"%{q}%"
    
    articles = db.query(Article).filter(
        Article.user_id == current_user.id,
        Article.article_actif == True,
        or_(
            Article.reference.ilike(search_pattern),
            Article.libelle.ilike(search_pattern),
            Article.code_barres.ilike(search_pattern)
        )
    ).limit(limit).all()
    
    logger.info(f"Résultats recherche: {len(articles)}")
    return articles


@router.get("/alertes/rupture", response_model=List[ArticleResponse])
async def get_articles_rupture(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Articles en rupture de stock ou alerte
    
    Retourne articles où stock_actuel < stock_mini
    """
    logger.info(f"Alertes rupture stock user {current_user.id}")
    
    articles = db.query(Article).filter(
        Article.user_id == current_user.id,
        Article.article_actif == True,
        Article.suivi_stock == True,
        Article.stock_actuel < Article.stock_mini
    ).order_by(Article.stock_actuel).all()
    
    logger.info(f"Articles en rupture: {len(articles)}")
    return articles


@router.get("/{article_id}", response_model=ArticleWithStock)
async def get_article(
    article_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Récupérer un article par ID avec détails complets
    
    Inclut:
    - Informations article
    - Stock par dépôt
    - Tarifs
    - Photos
    """
    logger.info(f"Consultation article {article_id} par user {current_user.id}")
    
    article = db.query(Article).filter(
        Article.id == article_id,
        Article.user_id == current_user.id
    ).first()
    
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Article {article_id} non trouvé"
        )
    
    # Préparer réponse avec stock détaillé
    article_dict = article.__dict__.copy()
    article_dict["stock_par_depot"] = []  # TODO: Implémenter multi-dépôts
    article_dict["stock_disponible"] = article.stock_actuel
    article_dict["stock_reserve"] = 0.0  # TODO: Calculer réservations
    
    return article_dict


@router.put("/{article_id}", response_model=ArticleResponse)
async def update_article(
    article_id: int,
    article_update: ArticleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Mettre à jour un article
    
    Tous les champs sont optionnels.
    """
    logger.info(f"Mise à jour article {article_id} par user {current_user.id}")
    
    article = db.query(Article).filter(
        Article.id == article_id,
        Article.user_id == current_user.id
    ).first()
    
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Article {article_id} non trouvé"
        )
    
    # Vérifier référence unique si changement
    if article_update.reference and article_update.reference != article.reference:
        existing = db.query(Article).filter(
            Article.reference == article_update.reference,
            Article.user_id == current_user.id
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Référence {article_update.reference} déjà utilisée"
            )
    
    # Vérifier code-barres unique si changement
    if article_update.code_barres and article_update.code_barres != article.code_barres:
        existing = db.query(Article).filter(
            Article.code_barres == article_update.code_barres,
            Article.user_id == current_user.id
        ).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Code-barres {article_update.code_barres} déjà utilisé"
            )
    
    # Mettre à jour
    update_data = article_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(article, field, value)
    
    article.date_modification = datetime.utcnow()
    
    db.commit()
    db.refresh(article)
    
    logger.info(f"Article mis à jour: {article.id}")
    return article


@router.delete("/{article_id}")
async def delete_article(
    article_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Supprimer un article
    
    ⚠️ Supprime aussi tarifs, photos et historique mouvements !
    """
    logger.warning(f"Suppression article {article_id} par user {current_user.id}")
    
    article = db.query(Article).filter(
        Article.id == article_id,
        Article.user_id == current_user.id
    ).first()
    
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Article {article_id} non trouvé"
        )
    
    # TODO: Vérifier pas de documents/mouvements liés
    
    reference = article.reference
    
    db.delete(article)
    db.commit()
    
    logger.info(f"Article supprimé: {article_id} - {reference}")
    
    return {
        "message": "Article supprimé avec succès",
        "reference": reference
    }


@router.post("/{article_id}/duplicate", response_model=ArticleResponse)
async def duplicate_article(
    article_id: int,
    nouvelle_reference: str = Query(..., min_length=1, max_length=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Dupliquer un article
    
    - **nouvelle_reference**: Nouvelle référence pour l'article dupliqué
    """
    logger.info(f"Duplication article {article_id} par user {current_user.id}")
    
    article = db.query(Article).filter(
        Article.id == article_id,
        Article.user_id == current_user.id
    ).first()
    
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Article {article_id} non trouvé"
        )
    
    # Vérifier nouvelle référence unique
    existing = db.query(Article).filter(
        Article.reference == nouvelle_reference,
        Article.user_id == current_user.id
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Référence {nouvelle_reference} déjà utilisée"
        )
    
    # Dupliquer
    new_article = Article(
        user_id=current_user.id,
        reference=nouvelle_reference,
        libelle=f"{article.libelle} (Copie)",
        libelle_long=article.libelle_long,
        code_barres=None,  # Ne pas dupliquer code-barres
        famille_id=article.famille_id,
        sous_famille=article.sous_famille,
        type_article=article.type_article,
        unite_vente=article.unite_vente,
        unite_achat=article.unite_achat,
        coefficient_conversion=article.coefficient_conversion,
        prix_vente_ht=article.prix_vente_ht,
        prix_achat_ht=article.prix_achat_ht,
        prix_revient=article.prix_revient,
        taux_tva=article.taux_tva,
        taux_remise=article.taux_remise,
        stock_actuel=0.0,  # Stock à 0 pour nouvel article
        stock_mini=article.stock_mini,
        stock_maxi=article.stock_maxi,
        stock_alerte=article.stock_alerte,
        poids_net=article.poids_net,
        poids_brut=article.poids_brut,
        volume=article.volume,
        longueur=article.longueur,
        largeur=article.largeur,
        hauteur=article.hauteur,
        fournisseur_principal=article.fournisseur_principal,
        delai_livraison_jours=article.delai_livraison_jours,
        suivi_stock=article.suivi_stock,
        article_actif=True,
        publie_web=False,
        notes=article.notes
    )
    
    db.add(new_article)
    db.commit()
    db.refresh(new_article)
    
    logger.info(f"Article dupliqué: {new_article.id} - {new_article.reference}")
    
    return new_article


@router.get("/{article_id}/stats", response_model=ArticleStats)
async def get_article_stats(
    article_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Statistiques détaillées article
    
    - Quantités vendues (mois/année)
    - CA (mois/année)
    - Rotation stock
    - Marge moyenne
    - Dernières transactions
    """
    logger.info(f"Stats article {article_id} par user {current_user.id}")
    
    article = db.query(Article).filter(
        Article.id == article_id,
        Article.user_id == current_user.id
    ).first()
    
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Article {article_id} non trouvé"
        )
    
    # TODO: Calculer vraies statistiques depuis mouvements stock et documents
    # Pour l'instant, retourner données existantes
    
    return ArticleStats(
        article_id=article.id,
        reference=article.reference,
        libelle=article.libelle,
        stock_actuel=article.stock_actuel,
        stock_valorise=article.stock_actuel * article.prix_revient,
        quantite_vendue_mois=0.0,  # TODO
        quantite_vendue_annee=article.quantite_vendue_total,
        ca_mois=0.0,  # TODO
        ca_annee=article.ca_total,
        rotation_stock=0.0,  # TODO: quantite_vendue_annee / stock_moyen
        marge_moyenne=0.0,  # TODO: (prix_vente - prix_revient) / prix_vente * 100
        derniere_vente=article.date_derniere_vente,
        dernier_achat=article.date_dernier_achat
    )


# ============================================
# TARIFS
# ============================================

@router.get("/{article_id}/tarifs", response_model=List[TarifResponse])
async def get_article_tarifs(
    article_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Tarifs d'un article
    """
    logger.info(f"Tarifs article {article_id} par user {current_user.id}")
    
    # Vérifier article existe
    article = db.query(Article).filter(
        Article.id == article_id,
        Article.user_id == current_user.id
    ).first()
    
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Article {article_id} non trouvé"
        )
    
    tarifs = db.query(Tarif).filter(
        Tarif.article_id == article_id
    ).order_by(Tarif.quantite_min).all()
    
    return tarifs


@router.post("/{article_id}/tarifs", response_model=TarifResponse, status_code=status.HTTP_201_CREATED)
async def create_tarif(
    article_id: int,
    tarif_data: TarifCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Créer un nouveau tarif pour un article
    """
    logger.info(f"Création tarif article {article_id} par user {current_user.id}")
    
    # Vérifier article existe
    article = db.query(Article).filter(
        Article.id == article_id,
        Article.user_id == current_user.id
    ).first()
    
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Article {article_id} non trouvé"
        )
    
    # Calculer prix TTC si non fourni
    if not tarif_data.prix_ttc:
        tarif_data.prix_ttc = tarif_data.prix_ht * (1 + article.taux_tva / 100)
    
    # Créer tarif
    new_tarif = Tarif(
        article_id=article_id,
        **tarif_data.dict(exclude={"article_id"})
    )
    
    db.add(new_tarif)
    db.commit()
    db.refresh(new_tarif)
    
    logger.info(f"Tarif créé: {new_tarif.id}")
    
    return new_tarif


# ============================================
# PHOTOS
# ============================================

@router.get("/{article_id}/photos", response_model=List[ArticlePhotoResponse])
async def get_article_photos(
    article_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Photos d'un article
    """
    logger.info(f"Photos article {article_id} par user {current_user.id}")
    
    # Vérifier article existe
    article = db.query(Article).filter(
        Article.id == article_id,
        Article.user_id == current_user.id
    ).first()
    
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Article {article_id} non trouvé"
        )
    
    photos = db.query(ArticlePhoto).filter(
        ArticlePhoto.article_id == article_id
    ).order_by(ArticlePhoto.ordre).all()
    
    return photos


@router.post("/{article_id}/photos", response_model=ArticlePhotoResponse, status_code=status.HTTP_201_CREATED)
async def upload_article_photo(
    article_id: int,
    file: UploadFile = File(...),
    is_principale: bool = False,
    legende: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Upload photo article
    
    ⚠️ TODO: Implémenter vraie gestion fichiers (S3, local storage, etc.)
    Pour l'instant, simule URL
    """
    logger.info(f"Upload photo article {article_id} par user {current_user.id}")
    
    # Vérifier article existe
    article = db.query(Article).filter(
        Article.id == article_id,
        Article.user_id == current_user.id
    ).first()
    
    if not article:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Article {article_id} non trouvé"
        )
    
    # TODO: Vraie logique upload fichier
    # Pour l'instant, mock URL
    url = f"https://cdn.kimosiris.com/articles/{article_id}/{file.filename}"
    
    # Si photo principale, retirer flag des autres
    if is_principale:
        db.query(ArticlePhoto).filter(
            ArticlePhoto.article_id == article_id,
            ArticlePhoto.is_principale == True
        ).update({"is_principale": False})
    
    # Créer photo
    new_photo = ArticlePhoto(
        article_id=article_id,
        url=url,
        filename=file.filename,
        mimetype=file.content_type,
        size_bytes=0,  # TODO: Calculer taille
        is_principale=is_principale,
        legende=legende
    )
    
    db.add(new_photo)
    
    # Mettre à jour photo_url article si principale
    if is_principale:
        article.photo_url = url
    
    db.commit()
    db.refresh(new_photo)
    
    logger.info(f"Photo créée: {new_photo.id}")
    
    return new_photo
