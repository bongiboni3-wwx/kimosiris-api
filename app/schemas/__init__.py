"""
Schemas Pydantic - Validation données API
"""

# Auth
from .auth import (
    LoginRequest,
    TokenResponse,
    TokenRefresh,
    RegisterRequest,
    VerifyEmailRequest,
    VerifyEmailResponse,
)

# User
from .user import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserSQLServerConfig,
    UserSQLServerConfigResponse,
    PasswordChange,
    PasswordReset,
    PasswordResetConfirm,
)

# Vehicule
from .vehicule import (
    VehiculeCreate,
    VehiculeUpdate,
    VehiculeResponse,
    VehiculeWithTracker,
    VehiculeStats,
)

# Conducteur
from .conducteur import (
    ConducteurCreate,
    ConducteurUpdate,
    ConducteurResponse,
    ConducteurWithStats,
)

# Mission
from .mission import (
    MissionCreate,
    MissionUpdate,
    MissionResponse,
    MissionWithDetails,
    MissionStart,
    MissionEnd,
)

# GPS
from .gps import (
    GPSTrackerCreate,
    GPSTrackerUpdate,
    GPSTrackerResponse,
    GPSPositionCreate,
    GPSPositionResponse,
    GPSPositionGeoJSON,
    GPSTrackingLive,
    GPSHistoryRequest,
    GPSHistoryResponse,
)

__all__ = [
    # Auth
    "LoginRequest",
    "TokenResponse",
    "TokenRefresh",
    "RegisterRequest",
    "VerifyEmailRequest",
    "VerifyEmailResponse",
    # User
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "UserSQLServerConfig",
    "UserSQLServerConfigResponse",
    "PasswordChange",
    "PasswordReset",
    "PasswordResetConfirm",
    # Vehicule
    "VehiculeCreate",
    "VehiculeUpdate",
    "VehiculeResponse",
    "VehiculeWithTracker",
    "VehiculeStats",
    # Conducteur
    "ConducteurCreate",
    "ConducteurUpdate",
    "ConducteurResponse",
    "ConducteurWithStats",
    # Mission
    "MissionCreate",
    "MissionUpdate",
    "MissionResponse",
    "MissionWithDetails",
    "MissionStart",
    "MissionEnd",
    # GPS
    "GPSTrackerCreate",
    "GPSTrackerUpdate",
    "GPSTrackerResponse",
    "GPSPositionCreate",
    "GPSPositionResponse",
    "GPSPositionGeoJSON",
    "GPSTrackingLive",
    "GPSHistoryRequest",
    "GPSHistoryResponse",
]
