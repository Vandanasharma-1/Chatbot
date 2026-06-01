"""
utils/auth.py - Authentication Utilities

WHY AUTH IN REAL APPS:
Without authentication, your API is wide open.
Anyone could read anyone's medical chat history, which is a serious problem.

HOW JWT (JSON Web Tokens) WORK:
1. User logs in with username/password
2. Server verifies credentials and creates a "token" 
3. Token is sent to the user (stored in browser)
4. User sends token with every future request
5. Server verifies the token (no database lookup needed!)

WHY TOKENS INSTEAD OF SESSIONS:
Old school: Server stores "session_12345 = user John" in memory
Problem: If you have 5 servers, only one knows about the session.

Modern: The TOKEN itself contains the user info (encrypted)
Any server can verify it without talking to a central store.
This is why JWT is used everywhere in modern APIs.

TOKEN ANATOMY:
eyJhbGciOiJIUzI1NiJ9.eyJ1c2VyX2lkIjoxfQ.abc123
[---- header ----].[---- payload ----].[-- signature --]

- Header: algorithm used
- Payload: data (user_id, expiry) - NOT secret, just encoded
- Signature: cryptographic proof it wasn't tampered with
"""

import os
from datetime import datetime, timedelta
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext


# SECURITY CONFIGURATION
# WHY ENV VARIABLES:
# NEVER hardcode secrets in code. If you push to GitHub,
# everyone sees your secret key.
# Use environment variables instead - loaded at runtime.

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production-please")
ALGORITHM = "HS256"  # HMAC SHA-256 - standard JWT algorithm
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("TOKEN_EXPIRE_MINUTES", "60"))

# Password hashing context
# WHY BCRYPT: It's slow by design (makes brute-force attacks take longer)
# Never store plain passwords - if your DB is hacked, passwords are safe
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """
    Hash a password for storage.
    
    "password123" → "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/DP..."
    
    The hash is different every time (because of "salt"), 
    but verify_password still works!
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Check if a password matches its hash.
    Used during login to verify credentials.
    """
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a JWT token containing user data.
    
    WHY EXPIRY:
    If a token is stolen, it should become useless eventually.
    60 minutes is common for web apps.
    For mobile apps, tokens often last 30 days (with refresh tokens).
    """
    to_encode = data.copy()
    
    # Add expiration time to the token
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    
    # Sign the token with our secret key
    # This creates the signature part - proof it came from our server
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    
    return encoded_jwt


def decode_token(token: str) -> Optional[dict]:
    """
    Decode and verify a JWT token.
    
    This:
    1. Checks the signature (was it created by our server?)
    2. Checks the expiry (is it still valid?)
    3. Returns the data inside the token
    
    If anything is wrong, returns None.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None
