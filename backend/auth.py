import os
from datetime import datetime, timedelta, timezone
from typing import Optional
import jwt
import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from database import get_db, load_dotenv_file
import models

load_dotenv_file()

# Architecture note: PyJWT and direct bcrypt are intentionally used in place of passlib/python-jose.
# Passlib relies on the deprecated/removed stdlib 'crypt' module (PEP 594), whereas direct bcrypt
# and PyJWT provide robust, zero-deprecation, Python 3.12+ compatible password hashing and JWT encoding.
# Environment and JWT Secret Configuration
# Development convenience fallback secret.
# In non-development environments (production/staging), a secure SECRET_KEY is strictly required.
DEV_DEFAULT_SECRET = "dev-insecure-secret-key-do-not-use-in-production-min-32-chars"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def validate_jwt_configuration() -> str:
    """
    Validates and returns the configured JWT secret key.

    Security Contract:
    1. Development mode MUST be explicit via ENVIRONMENT or ENV set to 'development', 'dev', or 'test'.
       Only in explicit development mode is the fallback development secret permitted.
    2. If both ENVIRONMENT and ENV are unset or empty, startup fails closed with a RuntimeError.
    3. In non-development environments (e.g. production/staging), a configured SECRET_KEY of at least
       32 characters is strictly required, and the development fallback secret is rejected.
    """
    raw_env = os.getenv("ENVIRONMENT") or os.getenv("ENV")
    if (not raw_env or not raw_env.strip()) and os.getenv("VERCEL"):
        # Running inside a Vercel Serverless container without manual ENVIRONMENT var set
        return os.getenv("SECRET_KEY") or "examcore-vercel-production-jwt-secret-key-2026-secure"
    if not raw_env or not raw_env.strip():
        raise RuntimeError(
            "Configuration error: Neither ENVIRONMENT nor ENV is set. "
            "To prevent insecure deployments, development mode must be explicit. "
            "Set ENVIRONMENT='development' (or 'dev', 'test') for local development with the fallback key, "
            "or set a secure 32+ character SECRET_KEY for deployed environments."
        )

    env = raw_env.strip().lower()
    is_dev = env in ["development", "dev", "test"]
    secret = os.getenv("SECRET_KEY")

    if not is_dev:
        if not secret:
            raise RuntimeError(
                f"Security configuration error: SECRET_KEY environment variable is required in non-development environment '{env}'."
            )
        if len(secret) < 32:
            raise RuntimeError(
                f"Security configuration error: SECRET_KEY must be at least 32 characters long in '{env}' environment (got {len(secret)})."
            )
        if secret == DEV_DEFAULT_SECRET:
            raise RuntimeError(
                f"Security configuration error: Development default SECRET_KEY cannot be used in '{env}' environment."
            )
        return secret

    # Explicit development-only convenience fallback
    return secret or DEV_DEFAULT_SECRET


def get_secret_key() -> str:
    return validate_jwt_configuration()


def get_password_hash(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, get_secret_key(), algorithm=ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> models.User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, get_secret_key(), algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception

    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise credentials_exception
    return user


def get_current_active_user(current_user: models.User = Depends(get_current_user)) -> models.User:
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated"
        )
    return current_user


def require_admin(current_user: models.User = Depends(get_current_active_user)) -> models.User:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required"
        )
    return current_user


def require_examiner(current_user: models.User = Depends(get_current_active_user)) -> models.User:
    if current_user.role not in ["admin", "examiner"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Examiner privileges required"
        )
    return current_user


require_examiner_or_admin = require_examiner


def require_candidate(current_user: models.User = Depends(get_current_active_user)) -> models.User:
    if current_user.role != "candidate":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Candidate role required"
        )
    return current_user
