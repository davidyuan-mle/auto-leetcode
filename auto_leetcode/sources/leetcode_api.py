"""Fetch problem metadata from LeetCode public API."""

from __future__ import annotations

import requests
from rich.console import Console

from auto_leetcode.db import Database
from auto_leetcode.models import Problem
from auto_leetcode.sources.base import DataSource

console = Console()

API_URL = "https://leetcode.com/api/problems/algorithms/"


class LeetCodeAPISource(DataSource):
    name = "leetcode_api"

    def fetch(self, db: Database, config: dict) -> int:
        console.print("  Fetching LeetCode API metadata...")
        try:
            resp = requests.get(API_URL, timeout=30, headers={
                "User-Agent": "Mozilla/5.0",
            })
            resp.raise_for_status()
        except Exception as e:
            console.print(f"[yellow]Warning: LeetCode API unavailable: {e}[/yellow]")
            return 0

        data = resp.json()
        stat_pairs = data.get("stat_status_pairs", [])

        problems = []
        for pair in stat_pairs:
            stat = pair.get("stat", {})
            pid = stat.get("frontend_question_id")
            if pid is None:
                continue

            difficulty_map = {1: "Easy", 2: "Medium", 3: "Hard"}
            diff_level = pair.get("difficulty", {}).get("level", 0)

            problems.append(Problem(
                id=pid,
                title=stat.get("question__title", ""),
                title_slug=stat.get("question__title_slug", ""),
                difficulty=difficulty_map.get(diff_level, "Unknown"),
                acceptance_rate=round(
                    stat.get("total_acs", 0) / max(stat.get("total_submitted", 1), 1) * 100, 1
                ),
                is_paid_only=pair.get("paid_only", False),
            ))

        if problems:
            db.upsert_problems_batch(problems)

        console.print(f"  [green]Fetched {len(problems)} problems from LeetCode API[/green]")
        return len(problems)
