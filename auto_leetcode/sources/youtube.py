"""YouTube Data API v3 signal fetcher (optional)."""

from __future__ import annotations

from datetime import datetime

from rich.console import Console

from auto_leetcode.config import get_youtube_key
from auto_leetcode.db import Database
from auto_leetcode.models import YoutubeSignal
from auto_leetcode.sources.base import DataSource

console = Console()


class YouTubeSource(DataSource):
    name = "youtube"

    def is_available(self, config: dict) -> bool:
        return get_youtube_key() is not None

    def fetch(self, db: Database, config: dict) -> int:
        api_key = get_youtube_key()
        if not api_key:
            console.print("[yellow]YouTube API key not configured, skipping.[/yellow]")
            return 0

        try:
            from googleapiclient.discovery import build
        except ImportError:
            console.print("[yellow]google-api-python-client not installed. Install with: pip install google-api-python-client[/yellow]")
            return 0

        youtube = build("youtube", "v3", developerKey=api_key)

        # Get top scored medium problems to search for
        rows = db.conn.execute(
            """SELECT p.id, p.title FROM problems p
               JOIN trending_scores t ON p.id = t.problem_id
               WHERE p.difficulty = 'Medium'
               ORDER BY t.total_score DESC LIMIT 50"""
        ).fetchall()

        count = 0
        for row in rows:
            pid, title = row["id"], row["title"]
            query = f"{title} leetcode"

            try:
                search_resp = youtube.search().list(
                    q=query, part="snippet", maxResults=5,
                    type="video", order="date",
                    publishedAfter="2024-01-01T00:00:00Z",
                ).execute()

                video_ids = [item["id"]["videoId"] for item in search_resp.get("items", [])]
                if not video_ids:
                    continue

                stats_resp = youtube.videos().list(
                    id=",".join(video_ids), part="statistics",
                ).execute()

                for item, search_item in zip(stats_resp.get("items", []), search_resp.get("items", [])):
                    signal = YoutubeSignal(
                        problem_id=pid,
                        video_id=item["id"],
                        view_count=int(item["statistics"].get("viewCount", 0)),
                        published_at=search_item["snippet"]["publishedAt"],
                        fetched_at=datetime.now(),
                    )
                    db.upsert_youtube_signal(signal)
                    count += 1

            except Exception as e:
                console.print(f"[yellow]YouTube search failed for '{title}': {e}[/yellow]")

        console.print(f"  [green]Fetched {count} YouTube signals[/green]")
        return count
