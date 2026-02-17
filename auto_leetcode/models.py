"""Pydantic data models."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class Problem(BaseModel):
    id: int
    title: str
    title_slug: str
    difficulty: str
    acceptance_rate: float | None = None
    topics: list[str] = []
    description: str = ""
    examples: list[str] = []
    constraints: list[str] = []
    code_snippet_python: str = ""
    is_paid_only: bool = False


class CompanySignal(BaseModel):
    problem_id: int
    company: str
    time_period: str  # thirty_days, three_months, six_months, more_than_six_months, all
    frequency: float
    fetched_at: datetime | None = None


class RedditSignal(BaseModel):
    problem_id: int
    post_id: str
    score: int
    num_comments: int
    created_utc: float
    fetched_at: datetime | None = None


class YoutubeSignal(BaseModel):
    problem_id: int
    video_id: str
    view_count: int
    published_at: str
    fetched_at: datetime | None = None


class TrendingScore(BaseModel):
    problem_id: int
    company_score: float = 0.0
    reddit_score: float = 0.0
    youtube_score: float = 0.0
    baseline_score: float = 0.0
    total_score: float = 0.0
    computed_at: datetime | None = None


class Solution(BaseModel):
    problem_id: int
    approach_number: int
    approach_name: str
    intuition: str
    code: str
    time_complexity: str
    space_complexity: str
    generated_at: datetime | None = None


class SolverResult(BaseModel):
    main_intuition: str
    solutions: list[Solution]


class SeenRecord(BaseModel):
    problem_id: int
    seen_at: datetime
    solutions_generated: bool = False
