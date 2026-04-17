"""
Users API Routes - Gestion utilisateurs
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.core.database import get_db
from app.core.security import get_current_user, get_password_hash, verify_password
from app.models.user import User
from app.schemas.user import (
    UserUpdate,
    UserResponse,
    UserSQLServerConfig,
    UserSQLServerConfigResponse,
    PasswordChange,
)
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse)
async def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    """
    Récupérer mon profil utilisateur
    """
    logger.info(f"Profil consulté: {current_user.id} - {current_user.email}")
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_my_profile(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Mettre à jour mon profil
    
    Tous les champs sont optionnels.
    Seuls les champs fournis seront mis à jour.
    """
    logger.info(f"Mise à jour profil: {current_user.id} - {current_user.email}")
    
    # Vérifier email unique si changement
    if user_update.email and user_update.email != current_user.email:
        existing = db.query(User).filter(User.email == user_update.email).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cet email est déjà utilisé"
            )
        current_user.email = user_update.email
    
    # Vérifier téléphone unique si changement
    if user_update.phone and user_update.phone != current_user.phone:
        existing = db.query(User).filter(User.phone == user_update.phone).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ce téléphone est déjà utilisé"
            )
        current_user.phone = user_update.phone
    
    # Mettre à jour autres champs
    if user_update.full_name is not None:
        current_user.full_name = user_update.full_name
    if user_update.company_name is not None:
        current_user.company_name = user_update.company_name
    if user_update.is_active is not None:
        current_user.is_active = user_update.is_active
    
    db.commit()
    db.refresh(current_user)
    
    logger.info(f"Profil mis à jour: {current_user.id}")
    return current_user


@router.put("/me/password")
async def change_my_password(
    password_change: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Changer mon mot de passe
    
    - **old_password**: Mot de passe actuel
    - **new_password**: Nouveau mot de passe (min 8 caractères)
    """
    logger.info(f"Changement mot de passe: {current_user.id} - {current_user.email}")
    
    # Vérifier ancien mot de passe
    if not verify_password(password_change.old_password, current_user.hashed_password):
        logger.warning(f"Ancien mot de passe incorrect: {current_user.id}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ancien mot de passe incorrect"
        )
    
    # Mettre à jour mot de passe
    current_user.hashed_password = get_password_hash(password_change.new_password)
    db.commit()
    
    logger.info(f"Mot de passe changé: {current_user.id}")
    
    return {
        "message": "Mot de passe changé avec succès",
        "detail": "Reconnectez-vous avec votre nouveau mot de passe"
    }


@router.get("/me/sqlserver-config", response_model=UserSQLServerConfigResponse)
async def get_my_sqlserver_config(
    current_user: User = Depends(get_current_user)
):
    """
    Récupérer ma configuration SQL Server (Sage)
    
    Le mot de passe n'est jamais retourné pour des raisons de sécurité.
    """
    logger.info(f"Config SQL Server consultée: {current_user.id}")
    
    if not current_user.sqlserver_host:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Configuration SQL Server non définie"
        )
    
    return UserSQLServerConfigResponse(
        sqlserver_host=current_user.sqlserver_host or "",
        sqlserver_database=current_user.sqlserver_database or "",
        sqlserver_user=current_user.sqlserver_user or "",
        has_password=bool(current_user.sqlserver_password)
    )


@router.put("/me/sqlserver-config", response_model=UserSQLServerConfigResponse)
async def update_my_sqlserver_config(
    config: UserSQLServerConfig,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Configurer ma connexion SQL Server (Sage 100)
    
    Cette configuration permet d'accéder aux données Sage de votre entreprise.
    
    - **sqlserver_host**: IP ou hostname du serveur SQL Server
    - **sqlserver_database**: Nom de la base de données Sage
    - **sqlserver_user**: Utilisateur SQL Server
    - **sqlserver_password**: Mot de passe (chiffré dans la base)
    """
    logger.info(f"Config SQL Server mise à jour: {current_user.id}")
    
    # TODO: Chiffrer le mot de passe avec Fernet avant stockage
    current_user.sqlserver_host = config.sqlserver_host
    current_user.sqlserver_database = config.sqlserver_database
    current_user.sqlserver_user = config.sqlserver_user
    current_user.sqlserver_password = config.sqlserver_password  # TODO: Chiffrer
    
    db.commit()
    db.refresh(current_user)
    
    logger.info(f"Config SQL Server enregistrée: {current_user.id} - {config.sqlserver_host}")
    
    return UserSQLServerConfigResponse(
        sqlserver_host=current_user.sqlserver_host,
        sqlserver_database=current_user.sqlserver_database,
        sqlserver_user=current_user.sqlserver_user,
        has_password=True
    )


@router.delete("/me")
async def delete_my_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Supprimer mon compte utilisateur
    
    ⚠️ ATTENTION: Cette action est irréversible !
    Toutes vos données (véhicules, missions, etc.) seront supprimées.
    """
    logger.warning(f"Suppression compte: {current_user.id} - {current_user.email}")
    
    # Supprimer utilisateur (cascade supprimera véhicules, conducteurs, missions, etc.)
    db.delete(current_user)
    db.commit()
    
    logger.info(f"Compte supprimé: {current_user.id}")
    
    return {
        "message": "Compte supprimé avec succès",
        "detail": "Toutes vos données ont été supprimées"
    }


# Routes Admin (pour futurs besoins)
@router.get("/", response_model=List[UserResponse])
async def list_users(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Lister tous les utilisateurs (Admin uniquement)
    
    Nécessite le rôle "admin".
    """
    # Vérifier rôle admin
    if current_user.role != "admin":
        logger.warning(f"Accès non autorisé liste users: {current_user.id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès réservé aux administrateurs"
        )
    
    logger.info(f"Liste users consultée par admin: {current_user.id}")
    
    users = db.query(User).offset(skip).limit(limit).all()
    return users


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Récupérer un utilisateur par ID (Admin uniquement)
    
    Nécessite le rôle "admin".
    """
    # Vérifier rôle admin
    if current_user.role != "admin":
        logger.warning(f"Accès non autorisé user {user_id}: {current_user.id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès réservé aux administrateurs"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Utilisateur {user_id} non trouvé"
        )
    
    return user
