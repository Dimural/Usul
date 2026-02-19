import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.schemas import AuthResponse, LoginRequest, RegisterRequest
from app.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def _base_handle(name: str) -> str:
    handle = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return handle[:30] or "user"


def _validate_email(email: str) -> bool:
    email = email.strip()
    if "@" not in email:
        return False
    local, _, domain = email.rpartition("@")
    return bool(local and domain and "." in domain and len(domain.split(".")[-1]) >= 2)


def _make_unique_handle(db: Session, display_name: str) -> str:
    base = _base_handle(display_name)
    candidate = base
    suffix = 0

    while db.query(User).filter(User.handle == candidate).first():
        suffix += 1
        candidate = f"{base}-{suffix}"
    return candidate


@router.post("/register", response_model=AuthResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    email = payload.email.strip().lower()
    display_name = payload.display_name.strip()
    password = payload.password

    if not _validate_email(email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email format")
    if len(password) < 8:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must be at least 8 characters")
    if len(display_name) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Display name must be at least 2 characters")
    if len(display_name) > 80:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Display name must be at most 80 characters")

    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists")

    handle = _make_unique_handle(db, display_name)
    user = User(
        email=email,
        handle=handle,
        password_hash=hash_password(password),
        display_name=display_name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)
    return AuthResponse(access_token=token, user={"id": user.id, "handle": user.handle, "display_name": user.display_name})


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_access_token(user.id)
    return AuthResponse(access_token=token, user={"id": user.id, "handle": user.handle, "display_name": user.display_name})


@router.get("/me")
def me(current_user: User = Depends(get_current_user)) -> dict:
    return {
        "id": current_user.id,
        "email": current_user.email,
        "handle": current_user.handle,
        "display_name": current_user.display_name,
    }
