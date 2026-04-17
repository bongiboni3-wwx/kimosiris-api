"""
Service de chiffrement pour données sensibles (passwords SAGE, etc.)
Utilise Fernet (symétrique, AES-128) de la lib cryptography.

La clé de chiffrement est dérivée de SECRET_KEY (deterministic).
"""

import base64
import hashlib
from cryptography.fernet import Fernet, InvalidToken
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _get_fernet_key() -> bytes:
    """
    Dérive une clé Fernet (32 bytes base64) depuis settings.SECRET_KEY.
    Deterministic: même SECRET_KEY -> même clé Fernet.
    """
    # SHA-256 de la SECRET_KEY pour avoir toujours 32 bytes
    digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    # Fernet attend une clé urlsafe-base64 de 32 bytes
    return base64.urlsafe_b64encode(digest)


# Instance Fernet unique (thread-safe)
_fernet = Fernet(_get_fernet_key())


def encrypt(plaintext: str) -> str:
    """
    Chiffre une chaîne en string base64.
    
    Args:
        plaintext: Texte clair à chiffrer
    
    Returns:
        Token chiffré (base64 string)
    """
    if not plaintext:
        return ""
    token = _fernet.encrypt(plaintext.encode("utf-8"))
    return token.decode("utf-8")


def decrypt(ciphertext: str) -> str:
    """
    Déchiffre un token en texte clair.
    
    Args:
        ciphertext: Token chiffré (base64 string)
    
    Returns:
        Texte clair ou "" si invalide
    """
    if not ciphertext:
        return ""
    try:
        plaintext = _fernet.decrypt(ciphertext.encode("utf-8"))
        return plaintext.decode("utf-8")
    except InvalidToken:
        logger.error("❌ Token Fernet invalide - SECRET_KEY différente ?")
        return ""
    except Exception as e:
        logger.error(f"❌ Erreur déchiffrement: {e}")
        return ""


def is_encrypted(value: str) -> bool:
    """Heuristique pour détecter si une chaîne est déjà chiffrée Fernet"""
    if not value or len(value) < 20:
        return False
    # Token Fernet commence par "gAAAAA" après décodage base64
    try:
        decoded = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
        return len(decoded) > 40 and decoded[0] == 0x80
    except Exception:
        return False
