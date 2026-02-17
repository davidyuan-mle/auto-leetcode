"""Fetch company-wise LeetCode frequency data from liquidslr/leetcode-company-wise-problems."""

from __future__ import annotations

import io
import re
from urllib.parse import quote

import pandas as pd
import requests
from rich.console import Console

from auto_leetcode.db import Database
from auto_leetcode.models import CompanySignal, Problem
from auto_leetcode.sources.base import DataSource

console = Console()

REPO_BASE = "https://raw.githubusercontent.com/liquidslr/leetcode-company-wise-problems/main"

TIME_PERIOD_FILES = {
    "thirty_days": "1. Thirty Days.csv",
    "three_months": "2. Three Months.csv",
    "six_months": "3. Six Months.csv",
    "more_than_six_months": "4. More Than Six Months.csv",
}


def _slug_from_url(url: str) -> str:
    """Extract title slug from a LeetCode URL."""
    if not isinstance(url, str):
        return ""
    match = re.search(r"leetcode\.com/problems/([^/]+)", url)
    return match.group(1) if match else ""


def _build_slug_to_id_map(db: Database) -> dict[str, int]:
    """Build a mapping from title_slug to problem ID from existing DB data."""
    rows = db.conn.execute("SELECT id, title_slug FROM problems WHERE title_slug != ''").fetchall()
    return {r["title_slug"]: r["id"] for r in rows}


class GithubCompanySource(DataSource):
    name = "github_company"

    def fetch(self, db: Database, config: dict) -> int:
        companies = config.get("target_companies", [])

        # Build slug→id lookup from existing problems (requires LeetCode API to run first)
        slug_map = _build_slug_to_id_map(db)
        if not slug_map:
            console.print("[yellow]  Warning: No slug→ID mapping available. Run LeetCode API fetch first.[/yellow]")

        total = 0
        for company in companies:
            count = self._fetch_company(db, company, slug_map)
            total += count

        return total

    def _fetch_company(self, db: Database, company: str, slug_map: dict[str, int]) -> int:
        count = 0
        for period_key, filename in TIME_PERIOD_FILES.items():
            url = f"{REPO_BASE}/{quote(company)}/{quote(filename)}"
            try:
                resp = requests.get(url, timeout=30)
                if resp.status_code != 200:
                    continue

                df = pd.read_csv(io.StringIO(resp.text))
                if df.empty:
                    continue

                # Normalize column names
                df.columns = [c.strip() for c in df.columns]

                problems = []
                signals = []

                for _, row in df.iterrows():
                    title = str(row.get("Title", "")).strip()
                    if not title:
                        continue

                    link = str(row.get("Link", ""))
                    slug = _slug_from_url(link)

                    # Look up problem ID from slug
                    pid = slug_map.get(slug) if slug else None
                    if pid is None:
                        continue

                    difficulty_raw = str(row.get("Difficulty", "")).strip()
                    # Normalize difficulty: CSV uses "MEDIUM", DB expects "Medium"
                    difficulty = difficulty_raw.capitalize() if difficulty_raw else ""

                    # Parse acceptance rate (CSV has raw ratio like 0.707, convert to %)
                    acc = row.get("Acceptance Rate", None)
                    if pd.notna(acc):
                        try:
                            acc_val = float(str(acc).replace("%", "").strip())
                            # If value < 1, it's a ratio — convert to percentage
                            if acc_val < 1:
                                acc_val = round(acc_val * 100, 1)
                            acc = acc_val
                        except ValueError:
                            acc = None
                    else:
                        acc = None

                    # Parse frequency
                    freq = row.get("Frequency", 0)
                    try:
                        freq = float(freq)
                    except (ValueError, TypeError):
                        freq = 0.0

                    # Parse topics
                    topics_raw = row.get("Topics", "")
                    if pd.notna(topics_raw) and topics_raw:
                        topics = [t.strip().strip('"') for t in str(topics_raw).split(",") if t.strip()]
                    else:
                        topics = []

                    problems.append(Problem(
                        id=pid,
                        title=title,
                        title_slug=slug,
                        difficulty=difficulty,
                        acceptance_rate=acc,
                        topics=topics,
                    ))

                    signals.append(CompanySignal(
                        problem_id=pid,
                        company=company,
                        time_period=period_key,
                        frequency=freq,
                    ))

                if problems:
                    db.upsert_problems_batch(problems)
                if signals:
                    db.upsert_company_signals_batch(signals)

                count += len(signals)

            except Exception as e:
                console.print(f"[yellow]Warning: Failed to fetch {company}/{filename}: {e}[/yellow]")

        if count > 0:
            console.print(f"  [green]{company}[/green]: {count} signals")
        else:
            console.print(f"  [yellow]{company}[/yellow]: no data found")

        return count
