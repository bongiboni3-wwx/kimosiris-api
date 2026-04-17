"""
Auth API Routes - Authentification JWT
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta

from app.core.database import get_db
from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    get_current_user,
)
from app.core.config import settings
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    TokenResponse,
    RegisterRequest,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.schemas.user import UserResponse
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: RegisterRequest,
    db: Session = Depends(get_db)
):
    """
    Inscription nouvel utilisateur
    
    - **email**: Email unique
    - **password**: Mot de passe (min 8 caractères, 1 maj, 1 min, 1 chiffre)
    - **full_name**: Nom complet
    - **company_name**: Nom entreprise (optionnel)
    - **phone**: Téléphone (optionnel)
    """
    logger.info(f"Tentative inscription: {user_data.email}")
    
    # Vérifier si email existe déjà
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        logger.warning(f"Email déjà utilisé: {user_data.email}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cet email est déjà utilisé"
        )
    
    # Vérifier si téléphone existe déjà (si fourni)
    if user_data.phone:
        existing_phone = db.query(User).filter(User.phone == user_data.phone).first()
        if existing_phone:
            logger.warning(f"Téléphone déjà utilisé: {user_data.phone}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ce numéro de téléphone est déjà utilisé"
            )
    
    # Créer utilisateur
    hashed_password = get_password_hash(user_data.password)
    new_user = User(
        email=user_data.email,
        hashed_password=hashed_password,
        full_name=user_data.full_name,
        company_name=user_data.company_name,
        phone=user_data.phone,
        is_active=True,
        is_verified=False,  # Email non vérifié par défaut
        role="user"  # Rôle par défaut
    )
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    logger.info(f"Utilisateur créé: {new_user.id} - {new_user.email}")
    
    # TODO: Envoyer email de vérification
    
    return new_user


@router.post("/login", response_model=TokenResponse)
async def login(
    credentials: LoginRequest,
    db: Session = Depends(get_db)
):
    """
    Connexion utilisateur - Retourne JWT token
    
    - **email**: Email utilisateur
    - **password**: Mot de passe
    """
    logger.info(f"Tentative connexion: {credentials.email}")
    
    # Rechercher utilisateur
    user = db.query(User).filter(User.email == credentials.email).first()
    
    if not user:
        logger.warning(f"Utilisateur non trouvé: {credentials.email}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Vérifier mot de passe
    if not verify_password(credentials.password, user.hashed_password):
        logger.warning(f"Mot de passe incorrect pour: {credentials.email}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Vérifier si compte actif
    if not user.is_active:
        logger.warning(f"Compte désactivé: {credentials.email}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Votre compte a été désactivé. Contactez l'administrateur."
        )
    
    # Créer token JWT
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": str(user.id), "email": user.email, "role": user.role},
        expires_delta=access_token_expires
    )
    
    logger.info(f"Connexion réussie: {user.id} - {user.email}")
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role
    )


@router.post("/login/form", response_model=TokenResponse)
async def login_form(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """
    Connexion OAuth2 compatible (pour Swagger UI)
    
    - **username**: Email utilisateur
    - **password**: Mot de passe
    """
    # Utiliser la même logique que /login
    credentials = LoginRequest(email=form_data.username, password=form_data.password)
    return await login(credentials, db)


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
):
    """
    Récupérer informations utilisateur connecté
    
    Nécessite: Bearer Token dans header Authorization
    """
    logger.info(f"Récupération profil: {current_user.id} - {current_user.email}")
    return current_user


@router.post("/verify-email", response_model=VerifyEmailResponse)
async def verify_email(
    verification: VerifyEmailRequest,
    db: Session = Depends(get_db)
):
    """
    Vérifier email utilisateur
    
    - **token**: Token de vérification reçu par email
    """
    # TODO: Implémenter logique vérification email
    logger.info(f"Vérification email avec token: {verification.token[:10]}...")
    
    # Placeholder
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Vérification email pas encore implémentée"
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Rafraîchir token JWT
    
    Nécessite: Bearer Token valide dans header Authorization
    """
    logger.info(f"Rafraîchissement token: {current_user.id} - {current_user.email}")
    
    # Créer nouveau token
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": str(current_user.id), "email": current_user.email, "role": current_user.role},
        expires_delta=access_token_expires
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role
    )


@router.post("/logout")
async def logout(
    current_user: User = Depends(get_current_user)
):
    """
    Déconnexion utilisateur
    
    Note: Avec JWT, la déconnexion est côté client (supprimer token).
    Cette route est fournie pour compatibilité.
    """
    logger.info(f"Déconnexion: {current_user.id} - {current_user.email}")
    
    return {
        "message": "Déconnexion réussie",
        "detail": "Supprimez le token côté client"
    }
