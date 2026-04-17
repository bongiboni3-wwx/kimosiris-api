"""
Auth Schemas - Authentification JWT
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional


class LoginRequest(BaseModel):
    """Requête login"""
    email: EmailStr
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    """Réponse token JWT"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # secondes
    user_id: int
    email: str
    full_name: str
    role: str


class TokenRefresh(BaseModel):
    """Rafraîchissement token"""
    refresh_token: str


class RegisterRequest(BaseModel):
    """Requête inscription"""
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=100)
    full_name: str = Field(..., min_length=2, max_length=255)
    company_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=20)


class VerifyEmailRequest(BaseModel):
    """Vérification email"""
    token: str


class VerifyEmailResponse(BaseModel):
    """Réponse vérification email"""
    success: bool
    message: str
