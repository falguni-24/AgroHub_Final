from datetime import datetime, timedelta
import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import User, UserFavorite
from schema import (
    UserRegisterRequest,
    UserLoginRequest,
    UserProfileResponse,
    AuthResponse,
)
from ml.schemas import UserFavoriteRequest, UserFavoriteResponse
from ml.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_active_user,
)

router = APIRouter()
logger = logging.getLogger(__name__)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    """Create a new user account and return an access token."""
    email = _normalize_email(payload.email)
    username = payload.username.strip()

    if not username:
        raise HTTPException(status_code=400, detail="Username is required.")

    existing_email = db.query(User).filter(User.email == email).first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email already exists. Please log in.",
        )

    existing_username = db.query(User).filter(User.username == username).first()
    if existing_username:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This username is already taken. Please choose another.",
        )

    db_user = User(
        email=email,
        username=username,
        full_name=payload.full_name.strip() or username,
        hashed_password=hash_password(payload.password),
        preferred_district=payload.preferred_district,
        is_active=True,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    access_token = create_access_token(
        data={"sub": db_user.email},
        expires_delta=timedelta(minutes=1440),
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "message": f"Account created successfully! Welcome, {db_user.full_name}.",
        "user": db_user,
    }


@router.post("/login", response_model=AuthResponse)
async def login(payload: UserLoginRequest, db: Session = Depends(get_db)):
    """Authenticate user with email and password and return a JWT token."""
    email = _normalize_email(payload.email)
    user = db.query(User).filter(User.email == email).first()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )

    access_token = create_access_token(
        data={"sub": user.email},
        expires_delta=timedelta(minutes=1440),
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "message": f"Logged in successfully! Welcome back, {user.full_name or user.username}.",
        "user": user,
    }


@router.post("/logout")
async def logout():
    """Acknowledge client logout."""
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserProfileResponse)
async def get_current_user_info(current_user: User = Depends(get_current_active_user)):
    """Return the authenticated user's profile."""
    return current_user


@router.put("/me", response_model=UserProfileResponse)
async def update_user(
    latitude: float = None,
    longitude: float = None,
    preferred_district: str = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Update user profile preferences."""
    if latitude is not None:
        current_user.latitude = latitude
    if longitude is not None:
        current_user.longitude = longitude
    if preferred_district is not None:
        current_user.preferred_district = preferred_district

    current_user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/favorites", response_model=UserFavoriteResponse)
async def add_favorite(
    favorite: UserFavoriteRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Add crop/district to user favorites."""
    existing = (
        db.query(UserFavorite)
        .filter(
            UserFavorite.user_id == current_user.id,
            UserFavorite.crop == favorite.crop,
            UserFavorite.district == favorite.district,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Already in favorites")

    fav = UserFavorite(
        user_id=current_user.id,
        crop=favorite.crop,
        district=favorite.district,
    )
    db.add(fav)
    db.commit()
    db.refresh(fav)
    return fav


@router.get("/favorites", response_model=list[UserFavoriteResponse])
async def get_favorites(current_user: User = Depends(get_current_active_user)):
    """Get user's favorite crops/districts."""
    return current_user.favorites
