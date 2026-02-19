from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import LeaderboardItem
from app.services import compute_global_ranks

router = APIRouter(prefix="/leaderboard", tags=["leaderboard"])


@router.get("", response_model=list[LeaderboardItem])
def get_leaderboard(
    period: str = Query(default="all", pattern="^(all|monthly)$"),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[LeaderboardItem]:
    rows = compute_global_ranks(db, period=period)[:limit]
    return [
        LeaderboardItem(
            rank=row["rank"],
            handle=row["handle"],
            display_name=row["display_name"],
            rank_score=row["rank_score"],
            solved_total=row["solved_total"],
        )
        for row in rows
    ]
