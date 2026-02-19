from datetime import date, datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, Field


class RegisterRequest(BaseModel):
    email: str
    password: str
    display_name: str = Field(
        validation_alias=AliasChoices("display_name", "displayName"),
        serialization_alias="display_name",
    )


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class ProblemListItem(BaseModel):
    slug: str
    title: str
    difficulty: str
    tags: list[str]
    solved: bool


class ProblemDetailResponse(BaseModel):
    slug: str
    title: str
    difficulty: str
    tags: list[str]
    description_markdown: str
    constraints_markdown: str
    input_format: str
    output_format: str
    validation_type: str


class SubmitRequest(BaseModel):
    answer: str = Field(min_length=1)


class SubmitResponse(BaseModel):
    status: Literal["accepted", "rejected"]
    first_solve: bool
    feedback: str
    submitted_at: datetime


class SubmissionItem(BaseModel):
    status: str
    feedback: str
    submitted_at: datetime


class ProfileResponse(BaseModel):
    handle: str
    display_name: str
    solved_total: int
    easy_solved: int
    medium_solved: int
    hard_solved: int
    current_streak: int
    longest_streak: int
    rank_score: int
    global_rank: int
    tag_breakdown: dict[str, int]


class HeatmapItem(BaseModel):
    date: date
    count: int


class BadgeItem(BaseModel):
    code: str
    name: str
    description: str
    awarded_at: datetime


class LeaderboardItem(BaseModel):
    rank: int
    handle: str
    display_name: str
    rank_score: int
    solved_total: int
