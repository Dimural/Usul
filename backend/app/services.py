from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import and_, desc, func
from sqlalchemy.orm import Session

from app.models import ActivityLog, Badge, Problem, ProblemTag, Solve, Tag, User, UserBadge


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def update_activity_log(db: Session, user_id: str, solved_at: datetime) -> None:
    activity_date = solved_at.date()
    row = (
        db.query(ActivityLog)
        .filter(and_(ActivityLog.user_id == user_id, ActivityLog.activity_date == activity_date))
        .first()
    )

    if row:
        row.solve_count += 1
    else:
        db.add(ActivityLog(user_id=user_id, activity_date=activity_date, solve_count=1))


def _solved_count_by_tag(db: Session, user_id: str, tag_name: str) -> int:
    return (
        db.query(func.count(Solve.id))
        .join(Problem, Solve.problem_id == Problem.id)
        .join(ProblemTag, ProblemTag.problem_id == Problem.id)
        .join(Tag, Tag.id == ProblemTag.tag_id)
        .filter(and_(Solve.user_id == user_id, Tag.name == tag_name))
        .scalar()
        or 0
    )


def _solved_count_by_difficulty(db: Session, user_id: str, difficulty: str) -> int:
    return (
        db.query(func.count(Solve.id))
        .join(Problem, Solve.problem_id == Problem.id)
        .filter(and_(Solve.user_id == user_id, Problem.difficulty == difficulty))
        .scalar()
        or 0
    )


def evaluate_badges(db: Session, user_id: str) -> None:
    existing_badge_ids = {
        row.badge_id
        for row in db.query(UserBadge.badge_id).filter(UserBadge.user_id == user_id).all()
    }
    badges_by_code = {badge.code: badge for badge in db.query(Badge).all()}

    def grant(code: str) -> None:
        badge = badges_by_code.get(code)
        if not badge or badge.id in existing_badge_ids:
            return
        db.add(UserBadge(user_id=user_id, badge_id=badge.id))
        existing_badge_ids.add(badge.id)

    if _solved_count_by_tag(db, user_id, "Tafsir") >= 50:
        grant("tafsir_thinker")

    if _solved_count_by_tag(db, user_id, "Quran") >= 100:
        grant("hafiz_mode")

    if _solved_count_by_difficulty(db, user_id, "hard") >= 25:
        grant("hard_solver_25")

    current_streak, _ = calculate_streaks(db, user_id)
    if current_streak >= 30:
        grant("streak_30")


def calculate_streaks(db: Session, user_id: str) -> tuple[int, int]:
    dates = [
        row.activity_date
        for row in db.query(ActivityLog.activity_date)
        .filter(ActivityLog.user_id == user_id)
        .order_by(desc(ActivityLog.activity_date))
        .all()
    ]

    if not dates:
        return 0, 0

    date_set = set(dates)
    today = utc_today()

    current_streak = 0
    cursor = today
    while cursor in date_set:
        current_streak += 1
        cursor -= timedelta(days=1)

    longest_streak = 0
    for day in dates:
        if day + timedelta(days=1) in date_set:
            continue

        length = 1
        cursor = day - timedelta(days=1)
        while cursor in date_set:
            length += 1
            cursor -= timedelta(days=1)
        longest_streak = max(longest_streak, length)

    return current_streak, longest_streak


def compute_rank_score(db: Session, user_id: str, period: str = "all") -> int:
    query = db.query(Problem.difficulty).join(Solve, Solve.problem_id == Problem.id).filter(Solve.user_id == user_id)

    if period == "monthly":
        now = datetime.now(timezone.utc)
        month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
        query = query.filter(Solve.solved_at >= month_start)

    score = 0
    for (difficulty,) in query.all():
        if difficulty == "easy":
            score += 1
        elif difficulty == "medium":
            score += 3
        elif difficulty == "hard":
            score += 6
    return score


def compute_profile_metrics(db: Session, user: User) -> dict:
    easy_solved = _solved_count_by_difficulty(db, user.id, "easy")
    medium_solved = _solved_count_by_difficulty(db, user.id, "medium")
    hard_solved = _solved_count_by_difficulty(db, user.id, "hard")
    solved_total = easy_solved + medium_solved + hard_solved

    tag_rows = (
        db.query(Tag.name, func.count(Solve.id))
        .join(ProblemTag, ProblemTag.tag_id == Tag.id)
        .join(Problem, Problem.id == ProblemTag.problem_id)
        .join(Solve, Solve.problem_id == Problem.id)
        .filter(Solve.user_id == user.id)
        .group_by(Tag.name)
        .all()
    )
    tag_breakdown = {name: count for name, count in tag_rows}

    current_streak, longest_streak = calculate_streaks(db, user.id)
    rank_score = compute_rank_score(db, user.id)

    return {
        "handle": user.handle,
        "display_name": user.display_name,
        "solved_total": solved_total,
        "easy_solved": easy_solved,
        "medium_solved": medium_solved,
        "hard_solved": hard_solved,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "rank_score": rank_score,
        "tag_breakdown": tag_breakdown,
    }


def compute_global_ranks(db: Session, period: str = "all") -> list[dict]:
    users = db.query(User).order_by(User.created_at.asc()).all()
    rows = []
    for user in users:
        solved_query = db.query(func.count(Solve.id)).filter(Solve.user_id == user.id)
        if period == "monthly":
            now = datetime.now(timezone.utc)
            month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
            solved_query = solved_query.filter(Solve.solved_at >= month_start)

        solved_total = solved_query.scalar() or 0
        rows.append(
            {
                "handle": user.handle,
                "display_name": user.display_name,
                "rank_score": compute_rank_score(db, user.id, period=period),
                "solved_total": solved_total,
                "created_at": user.created_at,
            }
        )

    rows.sort(key=lambda item: (-item["rank_score"], item["created_at"]))
    for idx, row in enumerate(rows, start=1):
        row["rank"] = idx
    return rows


def get_heatmap(db: Session, user_id: str, days: int) -> list[dict]:
    start_date = utc_today() - timedelta(days=max(days - 1, 0))
    rows = (
        db.query(ActivityLog)
        .filter(and_(ActivityLog.user_id == user_id, ActivityLog.activity_date >= start_date))
        .order_by(ActivityLog.activity_date.asc())
        .all()
    )
    data = defaultdict(int)
    for row in rows:
        data[row.activity_date] = row.solve_count

    result = []
    cursor = start_date
    end_date = utc_today()
    while cursor <= end_date:
        result.append({"date": cursor, "count": data[cursor]})
        cursor += timedelta(days=1)
    return result
