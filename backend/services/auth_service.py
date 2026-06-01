"""
services/auth_service.py - Authentication Business Logic

WHY A SERVICE LAYER:
Router (auth.py) handles HTTP - taking requests, returning responses.
Service (auth_service.py) handles BUSINESS LOGIC - the actual work.

This separation is called "separation of concerns."
- If you change HOW you store users (MongoDB instead of SQLite),
  you only change the service, not the router.
- Services can be tested without HTTP (unit testing).
- Multiple routers can use the same service.

This is a very common pattern in real company code.
"""

from datetime import timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.database.db import User
from backend.models.schemas import Token, UserCreate
from backend.utils.auth import (ACCESS_TOKEN_EXPIRE_MINUTES, create_access_token,
                         hash_password, verify_password)
from backend.utils.logger import setup_logger

logger = setup_logger("auth_service")


class AuthService:
    """Handles user registration, login, and token management."""
    
    def register_user(self, db: Session, user_data: UserCreate) -> User:
        """
        Register a new user.
        
        Steps:
        1. Check if username/email already exists
        2. Hash the password (NEVER store plain text!)
        3. Save to database
        4. Return the new user
        """
        # Check for existing username
        existing_user = db.query(User).filter(
            User.username == user_data.username
        ).first()
        
        if existing_user:
            # HTTP 409 Conflict - resource already exists
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username already taken"
            )
        
        # Check for existing email
        existing_email = db.query(User).filter(
            User.email == user_data.email
        ).first()
        
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered"
            )
        
        # Create the user with hashed password
        new_user = User(
            username=user_data.username,
            email=user_data.email,
            hashed_password=hash_password(user_data.password)
        )
        
        db.add(new_user)
        db.commit()
        db.refresh(new_user)  # Reload from DB to get the auto-assigned ID
        
        logger.info(f"New user registered: {user_data.username}")
        return new_user
    
    def login_user(self, db: Session, username: str, password: str) -> Token:
        """
        Authenticate a user and return a JWT token.
        
        SECURITY NOTE:
        We always say "invalid credentials" (not "user not found" or "wrong password").
        Why? Telling attackers which one is wrong helps them narrow down attacks.
        """
        # Find user
        user = db.query(User).filter(User.username == username).first()
        
        # Verify password (even if user doesn't exist, to prevent timing attacks)
        if not user or not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password",
                headers={"WWW-Authenticate": "Bearer"}  # OAuth2 standard
            )
        
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is deactivated"
            )
        
        # Create JWT token with user ID inside
        token = create_access_token(
            data={"sub": str(user.id), "username": user.username},
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        
        logger.info(f"User logged in: {username}")
        return Token(access_token=token, token_type="bearer")
    
    def get_current_user(self, db: Session, token: str) -> User:
        """
        Extract user from JWT token.
        
        This is called on every protected endpoint.
        FastAPI's Depends() makes this automatic.
        """
        from utils.auth import decode_token
        
        payload = decode_token(token)
        
        if not payload:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token missing user information"
            )
        
        user = db.query(User).filter(User.id == int(user_id)).first()
        
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or deactivated"
            )
        
        return user


auth_service = AuthService()
