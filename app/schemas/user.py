"""
User Schemas - Validation données utilisateurs
"""

from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    """Base utilisateur (champs communs)"""
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    company_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=20)


class UserCreate(UserBase):
    """Création utilisateur"""
    password: str = Field(..., min_length=8, max_length=100)
    
    @validator('password')
    def validate_password(cls, v):
        """Valide force mot de passe"""
        if len(v) < 8:
            raise ValueError('Le mot de passe doit contenir au moins 8 caractères')
        if not any(c.isupper() for c in v):
            raise ValueError('Le mot de passe doit contenir au moins une majuscule')
        if not any(c.islower() for c in v):
            raise ValueError('Le mot de passe doit contenir au moins une minuscule')
        if not any(c.isdigit() for c in v):
            raise ValueError('Le mot de passe doit contenir au moins un chiffre')
        return v


class UserUpdate(BaseModel):
    """Mise à jour utilisateur (tous champs optionnels)"""
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    company_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=20)
    is_active: Optional[bool] = None


class UserResponse(UserBase):
    """Réponse utilisateur (sans mot de passe)"""
    id: int
    is_active: bool
    is_verified: bool
    role: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class UserSQLServerConfig(BaseModel):
    """Configuration SQL Server par utilisateur"""
    sqlserver_host: str = Field(..., min_length=1, max_length=255)
    sqlserver_database: str = Field(..., min_length=1, max_length=255)
    sqlserver_user: str = Field(..., min_length=1, max_length=255)
    sqlserver_password: str = Field(..., min_length=1)


class UserSQLServerConfigResponse(BaseModel):
    """Réponse config SQL Server (password masqué)"""
    sqlserver_host: str
    sqlserver_database: str
    sqlserver_user: str
    has_password: bool
    
    class Config:
        from_attributes = True


class PasswordChange(BaseModel):
    """Changement mot de passe"""
    old_password: str
    new_password: str = Field(..., min_length=8, max_length=100)
    
    @validator('new_password')
    def validate_new_password(cls, v):
        """Valide force mot de passe"""
        if len(v) < 8:
            raise ValueError('Le mot de passe doit contenir au moins 8 caractères')
        if not any(c.isupper() for c in v):
            raise ValueError('Le mot de passe doit contenir au moins une majuscule')
        if not any(c.islower() for c in v):
            raise ValueError('Le mot de passe doit contenir au moins une minuscule')
        if not any(c.isdigit() for c in v):
            raise ValueError('Le mot de passe doit contenir au moins un chiffre')
        return v


class PasswordReset(BaseModel):
    """Réinitialisation mot de passe"""
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Confirmation reset mot de passe"""
    token: str
    new_password: str = Field(..., min_length=8, max_length=100)
