from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum
import bcrypt


class Role(str, Enum):
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"


# Permissions per role
ROLE_PERMISSIONS = {
    Role.ADMIN:  ["ingest", "delete", "query", "manage_users", "view_admin"],
    Role.EDITOR: ["ingest", "query"],
    Role.VIEWER: ["query"],
}


class UserInDB(BaseModel):
    user_id: str
    username: str
    email: str
    hashed_password: str
    role: Role = Role.VIEWER
    departments: List[str] = Field(default_factory=lambda: ["public"])
    is_active: bool = True


class UserPublic(BaseModel):
    user_id: str
    username: str
    email: str
    role: Role
    departments: List[str]


class TokenData(BaseModel):
    user_id: str
    username: str
    role: Role
    departments: List[str]


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: str
    password: str = Field(..., min_length=8)
    role: Role = Role.VIEWER
    departments: List[str] = Field(default_factory=lambda: ["public"])


# ── In-memory user store (replace with DB in production) ──
# Passwords are bcrypt hashed. Default: admin/admin123, user/user123
_USERS_DB: dict = {}


def _bcrypt_hash(password: str) -> str:
    """Hash a password using bcrypt 5.x directly (no passlib)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _init_default_users():
    defaults = [
        UserInDB(
            user_id="usr_001",
            username="admin",
            email="admin@company.com",
            hashed_password=_bcrypt_hash("admin123"),
            role=Role.ADMIN,
            departments=["public", "engineering", "finance", "legal", "hr"],
        ),
        UserInDB(
            user_id="usr_002",
            username="alice",
            email="alice@company.com",
            hashed_password=_bcrypt_hash("user123"),
            role=Role.EDITOR,
            departments=["public", "engineering"],
        ),
        UserInDB(
            user_id="usr_003",
            username="bob",
            email="bob@company.com",
            hashed_password=_bcrypt_hash("user123"),
            role=Role.VIEWER,
            departments=["public", "finance"],
        ),
    ]
    for u in defaults:
        _USERS_DB[u.username] = u


_init_default_users()


def get_user(username: str) -> Optional[UserInDB]:
    return _USERS_DB.get(username)


def create_user(user: UserInDB):
    _USERS_DB[user.username] = user


def list_users() -> List[UserPublic]:
    return [
        UserPublic(
            user_id=u.user_id,
            username=u.username,
            email=u.email,
            role=u.role,
            departments=u.departments,
        )
        for u in _USERS_DB.values()
    ]
