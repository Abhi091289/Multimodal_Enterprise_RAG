from typing import List
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from auth.jwt_handler import decode_token
from auth.models import TokenData, Role, ROLE_PERMISSIONS

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme)) -> TokenData:
    """FastAPI dependency: decode JWT and return current user data."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    user = decode_token(token)
    if user is None:
        raise credentials_exception
    return user


def require_permission(permission: str):
    """
    FastAPI dependency factory: enforce a specific permission.
    Usage: Depends(require_permission("ingest"))
    """
    def check(current_user: TokenData = Depends(get_current_user)) -> TokenData:
        allowed = ROLE_PERMISSIONS.get(current_user.role, [])
        if permission not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Your role '{current_user.role}' does not have '{permission}' permission.",
            )
        return current_user
    return check


def require_role(role: Role):
    """Require a minimum role level."""
    role_hierarchy = {Role.VIEWER: 0, Role.EDITOR: 1, Role.ADMIN: 2}

    def check(current_user: TokenData = Depends(get_current_user)) -> TokenData:
        if role_hierarchy.get(current_user.role, 0) < role_hierarchy.get(role, 0):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {role}",
            )
        return current_user
    return check
