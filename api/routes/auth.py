import uuid
from fastapi import APIRouter, Depends, HTTPException, status

from auth.models import (
    LoginRequest, TokenResponse, UserPublic, CreateUserRequest,
    UserInDB, get_user, create_user, list_users, Role,
)
from auth.jwt_handler import verify_password, create_access_token, hash_password
from auth.rbac import get_current_user, require_role
from auth.models import TokenData

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest):
    """Authenticate and receive a JWT token."""
    user = get_user(request.username)
    if not user or not verify_password(request.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="User account is disabled")

    token = create_access_token(user)
    return TokenResponse(
        access_token=token,
        user=UserPublic(
            user_id=user.user_id,
            username=user.username,
            email=user.email,
            role=user.role,
            departments=user.departments,
        ),
    )


@router.get("/me", response_model=UserPublic)
async def get_me(current_user: TokenData = Depends(get_current_user)):
    """Get current authenticated user info."""
    user = get_user(current_user.username)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserPublic(
        user_id=user.user_id,
        username=user.username,
        email=user.email,
        role=user.role,
        departments=user.departments,
    )


@router.get("/users", response_model=list[UserPublic])
async def get_users(current_user: TokenData = Depends(require_role(Role.ADMIN))):
    """List all users (Admin only)."""
    return list_users()


@router.post("/users", response_model=UserPublic, status_code=201)
async def create_new_user(
    request: CreateUserRequest,
    current_user: TokenData = Depends(require_role(Role.ADMIN)),
):
    """Create a new user (Admin only)."""
    if get_user(request.username):
        raise HTTPException(status_code=400, detail="Username already exists")

    new_user = UserInDB(
        user_id=f"usr_{uuid.uuid4().hex[:8]}",
        username=request.username,
        email=request.email,
        hashed_password=hash_password(request.password),
        role=request.role,
        departments=request.departments,
    )
    create_user(new_user)
    return UserPublic(
        user_id=new_user.user_id,
        username=new_user.username,
        email=new_user.email,
        role=new_user.role,
        departments=new_user.departments,
    )
