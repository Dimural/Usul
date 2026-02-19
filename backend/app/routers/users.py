from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Badge, User, UserBadge
from app.schemas import BadgeItem, HeatmapItem, ProfileResponse
from app.services import compute_global_ranks, compute_profile_metrics, get_heatmap

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/{handle}", response_model=ProfileResponse)
def get_profile(handle: str, db: Session = Depends(get_db)) -> ProfileResponse:
    user = db.query(User).filter(User.handle == handle).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    metrics = compute_profile_metrics(db, user)
    ranks = compute_global_ranks(db)
    global_rank = next((row["rank"] for row in ranks if row["handle"] == user.handle), len(ranks) + 1)

    return ProfileResponse(**metrics, global_rank=global_rank)


@router.get("/{handle}/heatmap", response_model=list[HeatmapItem])
def get_user_heatmap(handle: str, days: int = Query(default=365, ge=7, le=365), db: Session = Depends(get_db)) -> list[HeatmapItem]:
    user = db.query(User).filter(User.handle == handle).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    return [HeatmapItem(date=item["date"], count=item["count"]) for item in get_heatmap(db, user.id, days)]


@router.get("/{handle}/badges", response_model=list[BadgeItem])
def get_user_badges(handle: str, db: Session = Depends(get_db)) -> list[BadgeItem]:
    user = db.query(User).filter(User.handle == handle).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    rows = (
        db.query(Badge, UserBadge)
        .join(UserBadge, UserBadge.badge_id == Badge.id)
        .filter(UserBadge.user_id == user.id)
        .order_by(UserBadge.awarded_at.desc())
        .all()
    )

    return [
        BadgeItem(code=badge.code, name=badge.name, description=badge.description, awarded_at=user_badge.awarded_at)
        for badge, user_badge in rows
    ]
