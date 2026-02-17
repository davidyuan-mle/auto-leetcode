"""Reddit r/leetcode signal fetcher via PRAW (optional)."""

from __future__ import annotations

import re
from datetime import datetime

from rich.console import Console

from auto_leetcode.config import get_reddit_credentials
from auto_leetcode.db import Database
from auto_leetcode.models import RedditSignal
from auto_leetcode.sources.base import DataSource

console = Console()


class RedditSource(DataSource):
    name = "reddit"

    def is_available(self, config: dict) -> bool:
        return get_reddit_credentials() is not None

    def fetch(self, db: Database, config: dict) -> int:
        creds = get_reddit_credentials()
        if not creds:
            console.print("[yellow]Reddit credentials not configured, skipping.[/yellow]")
            return 0

        try:
            import praw
        except ImportError:
            console.print("[yellow]praw not installed. Install with: pip install praw[/yellow]")
            return 0

        reddit = praw.Reddit(**creds)
        subreddit = reddit.subreddit("leetcode")

        # Get all problem IDs and titles from DB
        rows = db.conn.execute("SELECT id, title FROM problems WHERE difficulty = 'Medium'").fetchall()
        problem_map: dict[int, str] = {r["id"]: r["title"] for r in rows}

        count = 0
        # Search for recent posts mentioning problem numbers
        for submission in subreddit.search("leetcode", sort="new", time_filter="month", limit=500):
            text = f"{submission.title} {submission.selftext}".lower()

            # Try to match problem IDs like "#123" or "problem 123" or "LC 123"
            id_matches = re.findall(r"(?:#|problem\s*|lc\s*|leetcode\s*)(\d+)", text, re.IGNORECASE)

            for id_str in id_matches:
                pid = int(id_str)
                if pid in problem_map:
                    signal = RedditSignal(
                        problem_id=pid,
                        post_id=submission.id,
                        score=submission.score,
                        num_comments=submission.num_comments,
                        created_utc=submission.created_utc,
                        fetched_at=datetime.now(),
                    )
                    db.upsert_reddit_signal(signal)
                    count += 1

        console.print(f"  [green]Fetched {count} Reddit signals[/green]")
        return count
