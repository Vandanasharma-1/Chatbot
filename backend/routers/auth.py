"""
routers/auth.py - Authentication API Endpoints

WHY ROUTERS:
Instead of putting all endpoints in main.py, we split them by domain.
This router handles everything auth-related: register, login, me.

In companies with many developers, different teams own different routers.
Frontend team knows "auth is in /api/auth", chat team knows "/api/chat".

FASTAPI DEPENDENCY INJECTION:
FastAPI has a powerful system called "Dependencies."
Common things like "get current user" or "get database session"
are defined once and INJECTED into any route that needs them.

Usage:
@router.get("/protected")
def protected_route(current_user: User = Depends(get_current_user)):
    # current_user is automatically provided!
"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.database.db import get_db
from backend.models.schemas import Token, UserCreate, UserLogin, UserResponse
from backend.services.auth_service import auth_service
from backend.utils.logger import setup_logger

logger = setup_logger("auth_router")

# Create router with prefix /api/auth (set in main.py)
router = APIRouter()

# HTTPBearer extracts the token from "Authorization: Bearer <token>" headers
security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """
    Dependency: Extract and validate the current user from JWT token.
    
    This is used as Depends() in protected routes.
    FastAPI automatically calls this before the route handler.
    
    If token is invalid → automatically returns 401 Unauthorized
    If token is valid → provides the user object to the route
    """
    token = credentials.credentials
    return auth_service.get_current_user(db, token)


@router.post("/register", response_model=UserResponse, status_code=201)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """
    Register a new user.
    
    REQUEST BODY:
    {
        "username": "john_doe",
        "email": "john@example.com",
        "password": "securepassword123"
    }
    
    RESPONSE: User object (without password!)
    
    STATUS 201: "Created" - more specific than 200 "OK"
    In REST APIs, creating a resource returns 201.
    """
    user = auth_service.register_user(db, user_data)
    logger.info(f"User registered: {user_data.username}")
    return user


@router.post("/login", response_model=Token)
def login(user_data: UserLogin, db: Session = Depends(get_db)):
    """
    Login and receive a JWT token.
    
    REQUEST BODY:
    {
        "username": "john_doe",
        "password": "securepassword123"
    }
    
    RESPONSE:
    {
        "access_token": "eyJhbGciOiJIUzI1NiJ9...",
        "token_type": "bearer"
    }
    
    The frontend stores this token and sends it with every future request.
    WHY BEARER TOKEN: It's the standard OAuth2 pattern used everywhere.
    """
    return auth_service.login_user(db, user_data.username, user_data.password)


@router.get("/me", response_model=UserResponse)
def get_me(current_user=Depends(get_current_user)):
    """
    Get the currently logged-in user's profile.
    
    Protected route - requires valid JWT token.
    The frontend calls this on startup to verify the token is still valid.
    
    No database query needed here - user object is provided by dependency!
    """
    return current_user
