from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from jose import JWTError, jwt
from loguru import logger

from auth.models import UserInDB, TokenData, Role
from config import get_settings

settings = get_settings()


def hash_password(password: str) -> str:
    """Hash a password using bcrypt directly (passlib-free, bcrypt 5.x compatible)."""
    pwd_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a password against its bcrypt hash."""
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def create_access_token(user: UserInDB) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": user.user_id,
        "username": user.username,
        "role": user.role.value,
        "departments": user.departments,
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> Optional[TokenData]:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return TokenData(
            user_id=payload["sub"],
            username=payload["username"],
            role=Role(payload["role"]),
            departments=payload["departments"],
        )
    except JWTError as e:
        logger.warning(f"JWT decode failed: {e}")
        return None
