"""
Sécurité - JWT, Hashing, Permissions
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# ============================================
# Password Hashing (Bcrypt)
# ============================================

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """
    Hash un mot de passe avec bcrypt
    
    Args:
        password: Mot de passe en clair
        
    Returns:
        Hash bcrypt du mot de passe
    """
    return pwd_context.hash(password)


# Alias pour compatibilité
get_password_hash = hash_password


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Vérifie un mot de passe contre son hash
    
    Args:
        plain_password: Mot de passe en clair
        hashed_password: Hash bcrypt
        
    Returns:
        True si le mot de passe correspond
    """
    return pwd_context.verify(plain_password, hashed_password)


# ============================================
# JWT Token Generation
# ============================================

def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """
    Crée un JWT access token
    
    Args:
        data: Payload à encoder (user_id, email, roles, etc.)
        expires_delta: Durée de validité (défaut: 30 min)
        
    Returns:
        JWT token encodé
        
    Example:
        token = create_access_token({"sub": user.email, "user_id": user.id})
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "iss": settings.JWT_ISSUER,
    })
    
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt


def create_refresh_token(data: Dict[str, Any]) -> str:
    """
    Crée un JWT refresh token (durée longue)
    
    Args:
        data: Payload à encoder
        
    Returns:
        JWT refresh token
    """
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "iss": settings.JWT_ISSUER,
        "type": "refresh",
    })
    
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt


def decode_token(token: str) -> Dict[str, Any]:
    """
    Décode et valide un JWT token
    
    Args:
        token: JWT token à décoder
        
    Returns:
        Payload du token
        
    Raises:
        HTTPException: Si token invalide ou expiré
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            issuer=settings.JWT_ISSUER,
        )
        return payload
    except JWTError as e:
        logger.warning(f"❌ Token JWT invalide: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide ou expiré",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ============================================
# FastAPI Dependencies (Protection Routes)
# ============================================

security = HTTPBearer()


async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> int:
    """
    Extrait l'ID utilisateur du token JWT
    
    Usage:
        @app.get("/me")
        async def get_me(user_id: int = Depends(get_current_user_id)):
            return {"user_id": user_id}
    
    Args:
        credentials: Token JWT depuis header Authorization
        
    Returns:
        ID de l'utilisateur
        
    Raises:
        HTTPException: Si token invalide
    """
    token = credentials.credentials
    payload = decode_token(token)
    
    user_id: Optional[int] = payload.get("user_id")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide: user_id manquant",
        )
    
    return user_id


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    """
    Récupère l'objet User complet (depuis PostgreSQL) depuis le token JWT.
    Dépendance utilisée par toutes les routes authentifiées.
    
    Usage:
        @app.get("/me")
        async def get_me(current_user: User = Depends(get_current_user)):
            return current_user
    """
    from app.core.database import PostgresSessionLocal
    from app.models.user import User
    
    token = credentials.credentials
    payload = decode_token(token)
    
    user_id: Optional[int] = payload.get("user_id")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide: user_id manquant",
        )
    
    db = PostgresSessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Utilisateur introuvable",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Compte désactivé",
            )
        return user
    finally:
        db.close()


async def get_current_user_email(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> str:
    """
    Extrait l'email utilisateur du token JWT
    
    Returns:
        Email de l'utilisateur
    """
    token = credentials.credentials
    payload = decode_token(token)
    
    email: Optional[str] = payload.get("sub")
    if email is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide: email manquant",
        )
    
    return email


async def get_current_user_payload(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> Dict[str, Any]:
    """
    Retourne le payload complet du token JWT
    
    Returns:
        Payload du token (user_id, email, roles, etc.)
    """
    token = credentials.credentials
    return decode_token(token)


# ============================================
# Role-Based Access Control (RBAC)
# ============================================

def require_role(*allowed_roles: str):
    """
    Decorator pour protéger une route par rôle
    
    Usage:
        @app.get("/admin/users")
        @require_role("admin", "super_admin")
        async def get_users(payload: dict = Depends(get_current_user_payload)):
            return {"users": [...]}
    
    Args:
        allowed_roles: Liste des rôles autorisés
    """
    async def check_role(payload: Dict[str, Any] = Depends(get_current_user_payload)):
        user_roles = payload.get("roles", [])
        
        if not any(role in user_roles for role in allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Accès refusé. Rôles requis: {', '.join(allowed_roles)}",
            )
        
        return payload
    
    return check_role


# ============================================
# API Key Validation (optionnel)
# ============================================

def validate_api_key(api_key: str) -> bool:
    """
    Valide une API key
    
    Args:
        api_key: Clé API à valider
        
    Returns:
        True si valide
    """
    # TODO: Implémenter validation via database
    # Pour l'instant, comparaison simple
    return api_key == settings.SECRET_KEY[:32]


# ============================================
# Utilities
# ============================================

def generate_password_reset_token(user_id: int, email: str) -> str:
    """
    Génère un token de réinitialisation mot de passe
    
    Args:
        user_id: ID utilisateur
        email: Email utilisateur
        
    Returns:
        Token temporaire (15 min)
    """
    data = {
        "sub": email,
        "user_id": user_id,
        "type": "password_reset",
    }
    expire = timedelta(minutes=15)
    return create_access_token(data, expire)


def verify_password_reset_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Vérifie un token de réinitialisation
    
    Args:
        token: Token à vérifier
        
    Returns:
        Payload du token si valide, None sinon
    """
    try:
        payload = decode_token(token)
        if payload.get("type") != "password_reset":
            return None
        return payload
    except HTTPException:
        return None


def create_email_verification_token(user_id: int, email: str) -> str:
    """
    Génère un token de vérification email
    
    Args:
        user_id: ID utilisateur
        email: Email à vérifier
        
    Returns:
        Token temporaire (24h)
    """
    data = {
        "sub": email,
        "user_id": user_id,
        "type": "email_verification",
    }
    expire = timedelta(hours=24)
    return create_access_token(data, expire)


# ============================================
# Security Headers
# ============================================

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-XSS-Protection": "1; mode=block",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Content-Security-Policy": "default-src 'self'",
}
