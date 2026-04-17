"""
Gestion du cache Redis
- Cache API responses
- Sessions utilisateur
- Rate limiting
- Real-time data (GPS positions)
"""

import json
from typing import Optional, Any, Union
from redis import Redis
from redis.asyncio import Redis as AsyncRedis
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# ============================================
# Redis Clients
# ============================================

# Client synchrone
redis_client: Optional[Redis] = None

# Client asynchrone
async_redis_client: Optional[AsyncRedis] = None


def get_redis() -> Redis:
    """
    Retourne le client Redis synchrone
    
    Returns:
        Instance Redis
    """
    global redis_client
    if redis_client is None:
        redis_client = Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            encoding="utf-8",
        )
    return redis_client


async def get_async_redis() -> AsyncRedis:
    """
    Retourne le client Redis asynchrone
    
    Returns:
        Instance AsyncRedis
    """
    global async_redis_client
    if async_redis_client is None:
        async_redis_client = AsyncRedis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            encoding="utf-8",
        )
    return async_redis_client


# ============================================
# Cache Operations
# ============================================

def cache_set(key: str, value: Any, ttl: int = 300) -> bool:
    """
    Stocke une valeur dans le cache
    
    Args:
        key: Clé cache
        value: Valeur à stocker (sera sérialisée en JSON)
        ttl: Durée de vie en secondes (défaut: 5 min)
        
    Returns:
        True si succès
        
    Example:
        cache_set("user:123", {"name": "John", "email": "john@example.com"}, ttl=3600)
    """
    try:
        redis = get_redis()
        serialized = json.dumps(value)
        redis.setex(key, ttl, serialized)
        logger.debug(f"✅ Cache SET: {key} (TTL: {ttl}s)")
        return True
    except Exception as e:
        logger.error(f"❌ Cache SET error: {e}")
        return False


def cache_get(key: str) -> Optional[Any]:
    """
    Récupère une valeur du cache
    
    Args:
        key: Clé cache
        
    Returns:
        Valeur désérialisée ou None si non trouvé
        
    Example:
        user = cache_get("user:123")
        if user:
            print(user["name"])
    """
    try:
        redis = get_redis()
        value = redis.get(key)
        if value:
            logger.debug(f"✅ Cache HIT: {key}")
            return json.loads(value)
        logger.debug(f"❌ Cache MISS: {key}")
        return None
    except Exception as e:
        logger.error(f"❌ Cache GET error: {e}")
        return None


def cache_delete(key: str) -> bool:
    """
    Supprime une clé du cache
    
    Args:
        key: Clé à supprimer
        
    Returns:
        True si supprimé
    """
    try:
        redis = get_redis()
        deleted = redis.delete(key)
        logger.debug(f"✅ Cache DELETE: {key} ({deleted} keys)")
        return deleted > 0
    except Exception as e:
        logger.error(f"❌ Cache DELETE error: {e}")
        return False


def cache_delete_pattern(pattern: str) -> int:
    """
    Supprime toutes les clés matchant un pattern
    
    Args:
        pattern: Pattern Redis (ex: "user:*")
        
    Returns:
        Nombre de clés supprimées
        
    Example:
        cache_delete_pattern("user:*")  # Supprime tous les users en cache
    """
    try:
        redis = get_redis()
        keys = redis.keys(pattern)
        if keys:
            deleted = redis.delete(*keys)
            logger.info(f"✅ Cache DELETE PATTERN: {pattern} ({deleted} keys)")
            return deleted
        return 0
    except Exception as e:
        logger.error(f"❌ Cache DELETE PATTERN error: {e}")
        return 0


# ============================================
# Async Cache Operations
# ============================================

async def async_cache_set(key: str, value: Any, ttl: int = 300) -> bool:
    """Version asynchrone de cache_set"""
    try:
        redis = await get_async_redis()
        serialized = json.dumps(value)
        await redis.setex(key, ttl, serialized)
        logger.debug(f"✅ Async Cache SET: {key} (TTL: {ttl}s)")
        return True
    except Exception as e:
        logger.error(f"❌ Async Cache SET error: {e}")
        return False


async def async_cache_get(key: str) -> Optional[Any]:
    """Version asynchrone de cache_get"""
    try:
        redis = await get_async_redis()
        value = await redis.get(key)
        if value:
            logger.debug(f"✅ Async Cache HIT: {key}")
            return json.loads(value)
        logger.debug(f"❌ Async Cache MISS: {key}")
        return None
    except Exception as e:
        logger.error(f"❌ Async Cache GET error: {e}")
        return None


async def async_cache_delete(key: str) -> bool:
    """Version asynchrone de cache_delete"""
    try:
        redis = await get_async_redis()
        deleted = await redis.delete(key)
        logger.debug(f"✅ Async Cache DELETE: {key} ({deleted} keys)")
        return deleted > 0
    except Exception as e:
        logger.error(f"❌ Async Cache DELETE error: {e}")
        return False


# ============================================
# Specialized Cache Functions
# ============================================

def cache_user(user_id: int, user_data: dict, ttl: int = 3600) -> bool:
    """
    Cache les données d'un utilisateur
    
    Args:
        user_id: ID utilisateur
        user_data: Données utilisateur
        ttl: Durée (défaut: 1h)
    """
    return cache_set(f"user:{user_id}", user_data, ttl)


def get_cached_user(user_id: int) -> Optional[dict]:
    """Récupère un utilisateur du cache"""
    return cache_get(f"user:{user_id}")


def invalidate_user_cache(user_id: int) -> bool:
    """Invalide le cache d'un utilisateur"""
    return cache_delete(f"user:{user_id}")


def cache_gps_position(device_id: str, position: dict, ttl: int = 60) -> bool:
    """
    Cache une position GPS
    
    Args:
        device_id: ID du GPS tracker
        position: {"lat": ..., "lon": ..., "speed": ..., ...}
        ttl: Durée (défaut: 1 min)
    """
    return cache_set(f"gps:position:{device_id}", position, ttl)


def get_cached_gps_position(device_id: str) -> Optional[dict]:
    """Récupère la dernière position GPS"""
    return cache_get(f"gps:position:{device_id}")


def cache_api_response(endpoint: str, params: dict, response: Any, ttl: int = 300) -> bool:
    """
    Cache une réponse API
    
    Args:
        endpoint: Chemin API (ex: "/api/v1/camions/list")
        params: Paramètres de requête (pour clé unique)
        response: Réponse à cacher
        ttl: Durée (défaut: 5 min)
    """
    params_str = json.dumps(params, sort_keys=True)
    key = f"api:{endpoint}:{hash(params_str)}"
    return cache_set(key, response, ttl)


def get_cached_api_response(endpoint: str, params: dict) -> Optional[Any]:
    """Récupère une réponse API du cache"""
    params_str = json.dumps(params, sort_keys=True)
    key = f"api:{endpoint}:{hash(params_str)}"
    return cache_get(key)


# ============================================
# Rate Limiting
# ============================================

def check_rate_limit(identifier: str, max_requests: int = 100, window: int = 60) -> bool:
    """
    Vérifie le rate limit
    
    Args:
        identifier: ID unique (user_id, IP, etc.)
        max_requests: Nombre max de requêtes
        window: Fenêtre de temps en secondes
        
    Returns:
        True si limite non atteinte
        
    Example:
        if not check_rate_limit(user_id, max_requests=10, window=60):
            raise HTTPException(429, "Trop de requêtes")
    """
    try:
        redis = get_redis()
        key = f"rate_limit:{identifier}"
        
        # Incrémenter compteur
        current = redis.incr(key)
        
        # Définir expiration à la première requête
        if current == 1:
            redis.expire(key, window)
        
        # Vérifier limite
        if current > max_requests:
            logger.warning(f"⚠️ Rate limit dépassé: {identifier} ({current}/{max_requests})")
            return False
        
        return True
    except Exception as e:
        logger.error(f"❌ Rate limit error: {e}")
        return True  # En cas d'erreur, autoriser la requête


def get_rate_limit_remaining(identifier: str, max_requests: int = 100) -> int:
    """
    Retourne le nombre de requêtes restantes
    
    Returns:
        Nombre de requêtes restantes
    """
    try:
        redis = get_redis()
        key = f"rate_limit:{identifier}"
        current = redis.get(key)
        if current is None:
            return max_requests
        return max(0, max_requests - int(current))
    except Exception as e:
        logger.error(f"❌ Rate limit remaining error: {e}")
        return max_requests


# ============================================
# Health Check
# ============================================

def check_redis_connection() -> bool:
    """
    Vérifie la connexion Redis
    
    Returns:
        True si Redis accessible
    """
    try:
        redis = get_redis()
        redis.ping()
        logger.info("✅ Connexion Redis OK")
        return True
    except Exception as e:
        logger.error(f"❌ Connexion Redis échouée: {e}")
        return False


async def async_check_redis_connection() -> bool:
    """Version asynchrone du health check"""
    try:
        redis = await get_async_redis()
        await redis.ping()
        logger.info("✅ Connexion Redis (async) OK")
        return True
    except Exception as e:
        logger.error(f"❌ Connexion Redis (async) échouée: {e}")
        return False


# ============================================
# Cleanup
# ============================================

def clear_all_cache() -> bool:
    """
    ⚠️ DANGEREUX: Efface TOUT le cache Redis
    Utiliser uniquement en développement !
    """
    if not settings.is_development():
        raise RuntimeError("❌ clear_all_cache() interdit en production !")
    
    try:
        redis = get_redis()
        redis.flushdb()
        logger.warning("⚠️ Tout le cache Redis a été effacé !")
        return True
    except Exception as e:
        logger.error(f"❌ Clear cache error: {e}")
        return False
