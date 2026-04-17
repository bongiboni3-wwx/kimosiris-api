"""
Tests unitaires - Authentication
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.database import Base, get_db

# Configuration base de données test
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Créer tables
Base.metadata.create_all(bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


class TestHealth:
    """Tests endpoints health"""
    
    def test_health_check(self):
        """Test endpoint health"""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
    
    def test_api_info(self):
        """Test endpoint racine"""
        response = client.get("/")
        assert response.status_code == 200
        assert "Kimosiris API" in response.json()["message"]


class TestAuth:
    """Tests authentication"""
    
    def test_register_user(self):
        """Test création utilisateur"""
        response = client.post("/api/v1/auth/register", json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "Test@123456",
            "full_name": "Test User"
        })
        assert response.status_code == 201
        data = response.json()
        assert data["username"] == "testuser"
        assert data["email"] == "test@example.com"
        assert "id" in data
    
    def test_register_duplicate_username(self):
        """Test création utilisateur duplicate"""
        # Premier utilisateur
        client.post("/api/v1/auth/register", json={
            "username": "duplicate",
            "email": "dup1@example.com",
            "password": "Test@123456",
            "full_name": "Test"
        })
        
        # Duplicate
        response = client.post("/api/v1/auth/register", json={
            "username": "duplicate",
            "email": "dup2@example.com",
            "password": "Test@123456",
            "full_name": "Test 2"
        })
        assert response.status_code == 400
    
    def test_login_success(self):
        """Test login réussi"""
        # Créer utilisateur
        client.post("/api/v1/auth/register", json={
            "username": "logintest",
            "email": "login@test.com",
            "password": "Test@123456",
            "full_name": "Login Test"
        })
        
        # Login
        response = client.post("/api/v1/auth/login", json={
            "username": "logintest",
            "password": "Test@123456"
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
    
    def test_login_invalid_credentials(self):
        """Test login échoué"""
        response = client.post("/api/v1/auth/login", json={
            "username": "nonexistent",
            "password": "wrongpassword"
        })
        assert response.status_code == 401


class TestProtectedEndpoints:
    """Tests endpoints protégés"""
    
    @pytest.fixture
    def auth_token(self):
        """Fixture pour token d'authentification"""
        # Créer utilisateur
        client.post("/api/v1/auth/register", json={
            "username": "protecteduser",
            "email": "protected@test.com",
            "password": "Test@123456",
            "full_name": "Protected User"
        })
        
        # Login
        response = client.post("/api/v1/auth/login", json={
            "username": "protecteduser",
            "password": "Test@123456"
        })
        return response.json()["access_token"]
    
    def test_get_current_user(self, auth_token):
        """Test récupération utilisateur courant"""
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "protecteduser"
    
    def test_get_users_list(self, auth_token):
        """Test liste utilisateurs"""
        response = client.get(
            "/api/v1/users/",
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    def test_no_auth_header(self):
        """Test sans header auth"""
        response = client.get("/api/v1/auth/me")
        assert response.status_code == 403


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
