"""Weighted random selection of problems."""

from __future__ import annotations

import json
import random

from auto_leetcode.db import Database
from auto_leetcode.models import Problem


def select_problems(db: Database, config: dict) -> list[Problem]:
    """Select N random medium problems weighted by trending score."""
    pull_cfg = config.get("pull", {})
    num = pull_cfg.get("num_questions", 2)
    pool_size = pull_cfg.get("top_pool_size", 100)

    seen_ids = db.get_seen_ids()
    rows = db.get_top_medium_problems(limit=pool_size, exclude_ids=seen_ids if seen_ids else None)

    if not rows:
        return []

    # Weighted random selection without replacement
    weights = [max(r["total_score"], 0.1) for r in rows]
    num = min(num, len(rows))

    selected_indices = []
    available = list(range(len(rows)))
    available_weights = list(weights)

    for _ in range(num):
        if not available:
            break
        chosen = random.choices(available, weights=available_weights, k=1)[0]
        selected_indices.append(chosen)
        idx = available.index(chosen)
        available.pop(idx)
        available_weights.pop(idx)

    problems = []
    for i in selected_indices:
        r = rows[i]
        problems.append(Problem(
            id=r["id"],
            title=r["title"],
            title_slug=r["title_slug"],
            difficulty=r["difficulty"],
            acceptance_rate=r["acceptance_rate"],
            topics=json.loads(r["topics"]) if isinstance(r["topics"], str) else r["topics"],
            description=r["description"],
            examples=json.loads(r["examples"]) if isinstance(r["examples"], str) else r["examples"],
            constraints=json.loads(r["constraints"]) if isinstance(r["constraints"], str) else r["constraints"],
            code_snippet_python=r["code_snippet_python"],
            is_paid_only=bool(r["is_paid_only"]),
        ))

    return problems
