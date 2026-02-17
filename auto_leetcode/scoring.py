"""Multi-source score computation."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime

from rich.console import Console

from auto_leetcode.db import Database
from auto_leetcode.models import TrendingScore
from auto_leetcode.sources.static_lists import StaticListsSource

console = Console()

TIME_DECAY = {
    "thirty_days": 1.0,
    "three_months": 0.85,
    "six_months": 0.6,
    "more_than_six_months": 0.3,
    "all": 0.2,
}


def compute_scores(db: Database, config: dict) -> int:
    """Compute trending scores for all problems. Returns count of scored problems."""
    scoring_cfg = config.get("scoring", {})
    weights = {
        "company": scoring_cfg.get("company_weight", 0.45),
        "reddit": scoring_cfg.get("reddit_weight", 0.25),
        "youtube": scoring_cfg.get("youtube_weight", 0.15),
        "baseline": scoring_cfg.get("baseline_weight", 0.15),
    }

    # Check which sources have data
    has_reddit = db.conn.execute("SELECT COUNT(*) FROM reddit_signals").fetchone()[0] > 0
    has_youtube = db.conn.execute("SELECT COUNT(*) FROM youtube_signals").fetchone()[0] > 0

    # Redistribute weights if sources are unavailable
    available_weight = weights["company"] + weights["baseline"]
    if has_reddit:
        available_weight += weights["reddit"]
    if has_youtube:
        available_weight += weights["youtube"]

    if available_weight > 0:
        scale = 1.0 / available_weight
    else:
        scale = 1.0

    w_company = weights["company"] * scale
    w_reddit = (weights["reddit"] * scale) if has_reddit else 0
    w_youtube = (weights["youtube"] * scale) if has_youtube else 0
    w_baseline = weights["baseline"] * scale

    # Get all problem IDs
    problem_ids = [
        r[0] for r in db.conn.execute("SELECT id FROM problems").fetchall()
    ]

    if not problem_ids:
        return 0

    # ── Company scores ──
    company_raw: dict[int, float] = defaultdict(float)
    time_decay_cfg = config.get("time_decay", TIME_DECAY)

    signals = db.get_all_company_signals()
    for s in signals:
        decay = time_decay_cfg.get(s.time_period, 0.2)
        company_raw[s.problem_id] += s.frequency * decay

    # Normalize company scores to 0-100
    max_company = max(company_raw.values()) if company_raw else 1
    company_scores = {
        pid: (v / max_company) * 100 for pid, v in company_raw.items()
    }

    # ── Reddit scores ──
    reddit_scores: dict[int, float] = {}
    if has_reddit:
        reddit_raw: dict[int, float] = defaultdict(float)
        now = datetime.now().timestamp()
        ninety_days = 90 * 86400

        rows = db.conn.execute("SELECT * FROM reddit_signals").fetchall()
        for r in rows:
            age = now - r["created_utc"]
            if age > ninety_days:
                decay = 0.0
            else:
                decay = 1.0 - (age / ninety_days)
            reddit_raw[r["problem_id"]] += (r["score"] * 0.6 + r["num_comments"] * 0.4) * decay

        max_reddit = max(reddit_raw.values()) if reddit_raw else 1
        reddit_scores = {
            pid: (v / max_reddit) * 100 for pid, v in reddit_raw.items()
        }

    # ── YouTube scores ──
    youtube_scores: dict[int, float] = {}
    if has_youtube:
        youtube_raw: dict[int, float] = defaultdict(float)
        rows = db.conn.execute("SELECT * FROM youtube_signals").fetchall()
        for r in rows:
            views = max(r["view_count"], 1)
            youtube_raw[r["problem_id"]] += math.log10(views)

        max_yt = max(youtube_raw.values()) if youtube_raw else 1
        youtube_scores = {
            pid: (v / max_yt) * 100 for pid, v in youtube_raw.items()
        }

    # ── Compute final scores ──
    trending = []
    for pid in problem_ids:
        cs = company_scores.get(pid, 0)
        rs = reddit_scores.get(pid, 0)
        ys = youtube_scores.get(pid, 0)
        bs = 50.0 if StaticListsSource.is_grind_169(pid) else 0.0

        total = cs * w_company + rs * w_reddit + ys * w_youtube + bs * w_baseline

        trending.append(TrendingScore(
            problem_id=pid,
            company_score=round(cs, 2),
            reddit_score=round(rs, 2),
            youtube_score=round(ys, 2),
            baseline_score=round(bs, 2),
            total_score=round(total, 2),
            computed_at=datetime.now(),
        ))

    db.upsert_trending_scores_batch(trending)
    console.print(f"  [green]Computed scores for {len(trending)} problems[/green]")
    return len(trending)
