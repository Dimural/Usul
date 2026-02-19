from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Problem, Solve, Submission, SubmissionStatus, User
from app.schemas import (
    ProblemDetailResponse,
    ProblemListItem,
    SubmissionItem,
    SubmitRequest,
    SubmitResponse,
)
from app.security import get_current_user, get_optional_user
from app.services import evaluate_badges, update_activity_log
from app.validators import validate_answer

router = APIRouter(prefix="/problems", tags=["problems"])


@router.get("", response_model=list[ProblemListItem])
def list_problems(
    difficulty: str | None = Query(default=None, pattern="^(easy|medium|hard)$"),
    tag: str | None = None,
    status_filter: str | None = Query(default=None, alias="status", pattern="^(solved|unsolved)$"),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> list[ProblemListItem]:
    query = db.query(Problem).filter(Problem.is_published.is_(True))

    if difficulty:
        query = query.filter(Problem.difficulty == difficulty)

    if tag:
        query = query.filter(Problem.tags.any(name=tag))

    problems = query.order_by(Problem.created_at.desc()).all()

    solved_ids: set[str] = set()
    if current_user:
        solved_ids = {
            row.problem_id
            for row in db.query(Solve.problem_id).filter(Solve.user_id == current_user.id).all()
        }

    if status_filter == "solved":
        if not current_user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Login required for status filter")
        problems = [problem for problem in problems if problem.id in solved_ids]
    elif status_filter == "unsolved":
        if not current_user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Login required for status filter")
        problems = [problem for problem in problems if problem.id not in solved_ids]

    return [
        ProblemListItem(
            slug=problem.slug,
            title=problem.title,
            difficulty=problem.difficulty,
            tags=[tag_row.name for tag_row in problem.tags],
            solved=problem.id in solved_ids,
        )
        for problem in problems
    ]


@router.get("/{slug}", response_model=ProblemDetailResponse)
def get_problem(slug: str, db: Session = Depends(get_db)) -> ProblemDetailResponse:
    problem = db.query(Problem).filter(and_(Problem.slug == slug, Problem.is_published.is_(True))).first()
    if not problem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found")

    return ProblemDetailResponse(
        slug=problem.slug,
        title=problem.title,
        difficulty=problem.difficulty,
        tags=[tag.name for tag in problem.tags],
        description_markdown=problem.description_markdown,
        constraints_markdown=problem.constraints_markdown,
        input_format=problem.input_format,
        output_format=problem.output_format,
        validation_type=problem.validation_type,
    )


@router.get("/{slug}/editorial")
def get_editorial(
    slug: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    problem = db.query(Problem).filter(and_(Problem.slug == slug, Problem.is_published.is_(True))).first()
    if not problem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found")

    solved = (
        db.query(Solve)
        .filter(and_(Solve.user_id == current_user.id, Solve.problem_id == problem.id))
        .first()
    )
    if not solved:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solve required before editorial access")

    return {"editorial_markdown": problem.editorial_markdown}


@router.post("/{slug}/submit", response_model=SubmitResponse)
def submit_problem(
    slug: str,
    payload: SubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubmitResponse:
    problem = db.query(Problem).filter(and_(Problem.slug == slug, Problem.is_published.is_(True))).first()
    if not problem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found")

    validation = validate_answer(problem.validation_type, problem.validator_config, payload.answer)
    submitted_at = datetime.now(timezone.utc)

    submission = Submission(
        user_id=current_user.id,
        problem_id=problem.id,
        raw_answer=payload.answer,
        normalized_answer=validation.normalized_answer,
        status=SubmissionStatus.accepted.value if validation.accepted else SubmissionStatus.rejected.value,
        feedback=validation.feedback,
        submitted_at=submitted_at,
    )
    db.add(submission)
    db.flush()

    first_solve = False
    if validation.accepted:
        existing_solve = (
            db.query(Solve)
            .filter(and_(Solve.user_id == current_user.id, Solve.problem_id == problem.id))
            .first()
        )
        if not existing_solve:
            first_solve = True
            solve = Solve(
                user_id=current_user.id,
                problem_id=problem.id,
                first_accepted_submission_id=submission.id,
                solved_at=submitted_at,
            )
            db.add(solve)
            update_activity_log(db, current_user.id, submitted_at)
            evaluate_badges(db, current_user.id)

    db.commit()

    return SubmitResponse(
        status=SubmissionStatus.accepted.value if validation.accepted else SubmissionStatus.rejected.value,
        first_solve=first_solve,
        feedback=validation.feedback,
        submitted_at=submitted_at,
    )


@router.get("/{slug}/submissions", response_model=list[SubmissionItem])
def list_submissions(
    slug: str,
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SubmissionItem]:
    problem = db.query(Problem).filter(and_(Problem.slug == slug, Problem.is_published.is_(True))).first()
    if not problem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found")

    rows = (
        db.query(Submission)
        .filter(and_(Submission.user_id == current_user.id, Submission.problem_id == problem.id))
        .order_by(Submission.submitted_at.desc())
        .limit(limit)
        .all()
    )

    return [
        SubmissionItem(status=row.status, feedback=row.feedback, submitted_at=row.submitted_at)
        for row in rows
    ]
