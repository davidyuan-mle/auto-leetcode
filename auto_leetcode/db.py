"""SQLite database schema and queries."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from auto_leetcode.models import (
    CompanySignal,
    Problem,
    RedditSignal,
    SeenRecord,
    Solution,
    TrendingScore,
    YoutubeSignal,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS problems (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    title_slug TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    acceptance_rate REAL,
    topics TEXT DEFAULT '[]',
    description TEXT DEFAULT '',
    examples TEXT DEFAULT '[]',
    constraints TEXT DEFAULT '[]',
    code_snippet_python TEXT DEFAULT '',
    is_paid_only INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS company_signals (
    problem_id INTEGER NOT NULL,
    company TEXT NOT NULL,
    time_period TEXT NOT NULL,
    frequency REAL NOT NULL,
    fetched_at TEXT,
    UNIQUE(problem_id, company, time_period),
    FOREIGN KEY (problem_id) REFERENCES problems(id)
);

CREATE TABLE IF NOT EXISTS reddit_signals (
    problem_id INTEGER NOT NULL,
    post_id TEXT UNIQUE NOT NULL,
    score INTEGER,
    num_comments INTEGER,
    created_utc REAL,
    fetched_at TEXT,
    FOREIGN KEY (problem_id) REFERENCES problems(id)
);

CREATE TABLE IF NOT EXISTS youtube_signals (
    problem_id INTEGER NOT NULL,
    video_id TEXT UNIQUE NOT NULL,
    view_count INTEGER,
    published_at TEXT,
    fetched_at TEXT,
    FOREIGN KEY (problem_id) REFERENCES problems(id)
);

CREATE TABLE IF NOT EXISTS trending_scores (
    problem_id INTEGER PRIMARY KEY,
    company_score REAL DEFAULT 0,
    reddit_score REAL DEFAULT 0,
    youtube_score REAL DEFAULT 0,
    baseline_score REAL DEFAULT 0,
    total_score REAL DEFAULT 0,
    computed_at TEXT,
    FOREIGN KEY (problem_id) REFERENCES problems(id)
);

CREATE TABLE IF NOT EXISTS seen_history (
    problem_id INTEGER NOT NULL,
    seen_at TEXT NOT NULL,
    solutions_generated INTEGER DEFAULT 0,
    FOREIGN KEY (problem_id) REFERENCES problems(id)
);

CREATE TABLE IF NOT EXISTS solutions (
    problem_id INTEGER NOT NULL,
    approach_number INTEGER NOT NULL,
    approach_name TEXT,
    intuition TEXT,
    code TEXT,
    time_complexity TEXT,
    space_complexity TEXT,
    generated_at TEXT,
    UNIQUE(problem_id, approach_number),
    FOREIGN KEY (problem_id) REFERENCES problems(id)
);
"""


class Database:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")

    def init_schema(self):
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self):
        self.conn.close()

    # ── Problems ──

    def upsert_problem(self, p: Problem):
        self.conn.execute(
            """INSERT INTO problems (id, title, title_slug, difficulty, acceptance_rate,
               topics, description, examples, constraints, code_snippet_python, is_paid_only)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
               title=excluded.title, title_slug=excluded.title_slug,
               difficulty=excluded.difficulty,
               acceptance_rate=COALESCE(excluded.acceptance_rate, problems.acceptance_rate),
               topics=CASE WHEN excluded.topics != '[]' THEN excluded.topics ELSE problems.topics END,
               description=CASE WHEN excluded.description != '' THEN excluded.description ELSE problems.description END,
               examples=CASE WHEN excluded.examples != '[]' THEN excluded.examples ELSE problems.examples END,
               constraints=CASE WHEN excluded.constraints != '[]' THEN excluded.constraints ELSE problems.constraints END,
               code_snippet_python=CASE WHEN excluded.code_snippet_python != '' THEN excluded.code_snippet_python ELSE problems.code_snippet_python END,
               is_paid_only=excluded.is_paid_only
            """,
            (
                p.id, p.title, p.title_slug, p.difficulty, p.acceptance_rate,
                json.dumps(p.topics), p.description, json.dumps(p.examples),
                json.dumps(p.constraints), p.code_snippet_python, int(p.is_paid_only),
            ),
        )
        self.conn.commit()

    def upsert_problems_batch(self, problems: list[Problem]):
        data = [
            (
                p.id, p.title, p.title_slug, p.difficulty, p.acceptance_rate,
                json.dumps(p.topics), p.description, json.dumps(p.examples),
                json.dumps(p.constraints), p.code_snippet_python, int(p.is_paid_only),
            )
            for p in problems
        ]
        self.conn.executemany(
            """INSERT INTO problems (id, title, title_slug, difficulty, acceptance_rate,
               topics, description, examples, constraints, code_snippet_python, is_paid_only)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
               title=excluded.title, title_slug=excluded.title_slug,
               difficulty=excluded.difficulty,
               acceptance_rate=COALESCE(excluded.acceptance_rate, problems.acceptance_rate),
               topics=CASE WHEN excluded.topics != '[]' THEN excluded.topics ELSE problems.topics END,
               description=CASE WHEN excluded.description != '' THEN excluded.description ELSE problems.description END,
               examples=CASE WHEN excluded.examples != '[]' THEN excluded.examples ELSE problems.examples END,
               constraints=CASE WHEN excluded.constraints != '[]' THEN excluded.constraints ELSE problems.constraints END,
               code_snippet_python=CASE WHEN excluded.code_snippet_python != '' THEN excluded.code_snippet_python ELSE problems.code_snippet_python END,
               is_paid_only=excluded.is_paid_only
            """,
            data,
        )
        self.conn.commit()

    def get_problem(self, problem_id: int) -> Problem | None:
        row = self.conn.execute("SELECT * FROM problems WHERE id = ?", (problem_id,)).fetchone()
        if not row:
            return None
        return Problem(
            id=row["id"], title=row["title"], title_slug=row["title_slug"],
            difficulty=row["difficulty"], acceptance_rate=row["acceptance_rate"],
            topics=json.loads(row["topics"]), description=row["description"],
            examples=json.loads(row["examples"]), constraints=json.loads(row["constraints"]),
            code_snippet_python=row["code_snippet_python"], is_paid_only=bool(row["is_paid_only"]),
        )

    def count_problems(self, difficulty: str | None = None) -> int:
        if difficulty:
            return self.conn.execute(
                "SELECT COUNT(*) FROM problems WHERE difficulty = ?", (difficulty,)
            ).fetchone()[0]
        return self.conn.execute("SELECT COUNT(*) FROM problems").fetchone()[0]

    # ── Company Signals ──

    def upsert_company_signal(self, s: CompanySignal):
        self.conn.execute(
            """INSERT INTO company_signals (problem_id, company, time_period, frequency, fetched_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(problem_id, company, time_period) DO UPDATE SET
               frequency=excluded.frequency, fetched_at=excluded.fetched_at""",
            (s.problem_id, s.company, s.time_period, s.frequency,
             s.fetched_at.isoformat() if s.fetched_at else datetime.now().isoformat()),
        )

    def upsert_company_signals_batch(self, signals: list[CompanySignal]):
        now = datetime.now().isoformat()
        data = [
            (s.problem_id, s.company, s.time_period, s.frequency,
             s.fetched_at.isoformat() if s.fetched_at else now)
            for s in signals
        ]
        self.conn.executemany(
            """INSERT INTO company_signals (problem_id, company, time_period, frequency, fetched_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(problem_id, company, time_period) DO UPDATE SET
               frequency=excluded.frequency, fetched_at=excluded.fetched_at""",
            data,
        )
        self.conn.commit()

    def get_company_signals(self, problem_id: int) -> list[CompanySignal]:
        rows = self.conn.execute(
            "SELECT * FROM company_signals WHERE problem_id = ?", (problem_id,)
        ).fetchall()
        return [
            CompanySignal(
                problem_id=r["problem_id"], company=r["company"],
                time_period=r["time_period"], frequency=r["frequency"],
            )
            for r in rows
        ]

    def get_all_company_signals(self) -> list[CompanySignal]:
        rows = self.conn.execute("SELECT * FROM company_signals").fetchall()
        return [
            CompanySignal(
                problem_id=r["problem_id"], company=r["company"],
                time_period=r["time_period"], frequency=r["frequency"],
            )
            for r in rows
        ]

    # ── Reddit Signals ──

    def upsert_reddit_signal(self, s: RedditSignal):
        self.conn.execute(
            """INSERT INTO reddit_signals (problem_id, post_id, score, num_comments, created_utc, fetched_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(post_id) DO UPDATE SET
               score=excluded.score, num_comments=excluded.num_comments, fetched_at=excluded.fetched_at""",
            (s.problem_id, s.post_id, s.score, s.num_comments, s.created_utc,
             s.fetched_at.isoformat() if s.fetched_at else datetime.now().isoformat()),
        )
        self.conn.commit()

    def get_reddit_signals(self, problem_id: int) -> list[RedditSignal]:
        rows = self.conn.execute(
            "SELECT * FROM reddit_signals WHERE problem_id = ?", (problem_id,)
        ).fetchall()
        return [
            RedditSignal(
                problem_id=r["problem_id"], post_id=r["post_id"],
                score=r["score"], num_comments=r["num_comments"],
                created_utc=r["created_utc"],
            )
            for r in rows
        ]

    # ── YouTube Signals ──

    def upsert_youtube_signal(self, s: YoutubeSignal):
        self.conn.execute(
            """INSERT INTO youtube_signals (problem_id, video_id, view_count, published_at, fetched_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(video_id) DO UPDATE SET
               view_count=excluded.view_count, fetched_at=excluded.fetched_at""",
            (s.problem_id, s.video_id, s.view_count, s.published_at,
             s.fetched_at.isoformat() if s.fetched_at else datetime.now().isoformat()),
        )
        self.conn.commit()

    def get_youtube_signals(self, problem_id: int) -> list[YoutubeSignal]:
        rows = self.conn.execute(
            "SELECT * FROM youtube_signals WHERE problem_id = ?", (problem_id,)
        ).fetchall()
        return [
            YoutubeSignal(
                problem_id=r["problem_id"], video_id=r["video_id"],
                view_count=r["view_count"], published_at=r["published_at"],
            )
            for r in rows
        ]

    # ── Trending Scores ──

    def upsert_trending_score(self, t: TrendingScore):
        self.conn.execute(
            """INSERT INTO trending_scores (problem_id, company_score, reddit_score,
               youtube_score, baseline_score, total_score, computed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(problem_id) DO UPDATE SET
               company_score=excluded.company_score, reddit_score=excluded.reddit_score,
               youtube_score=excluded.youtube_score, baseline_score=excluded.baseline_score,
               total_score=excluded.total_score, computed_at=excluded.computed_at""",
            (t.problem_id, t.company_score, t.reddit_score, t.youtube_score,
             t.baseline_score, t.total_score,
             t.computed_at.isoformat() if t.computed_at else datetime.now().isoformat()),
        )

    def upsert_trending_scores_batch(self, scores: list[TrendingScore]):
        now = datetime.now().isoformat()
        data = [
            (t.problem_id, t.company_score, t.reddit_score, t.youtube_score,
             t.baseline_score, t.total_score,
             t.computed_at.isoformat() if t.computed_at else now)
            for t in scores
        ]
        self.conn.executemany(
            """INSERT INTO trending_scores (problem_id, company_score, reddit_score,
               youtube_score, baseline_score, total_score, computed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(problem_id) DO UPDATE SET
               company_score=excluded.company_score, reddit_score=excluded.reddit_score,
               youtube_score=excluded.youtube_score, baseline_score=excluded.baseline_score,
               total_score=excluded.total_score, computed_at=excluded.computed_at""",
            data,
        )
        self.conn.commit()

    def get_top_medium_problems(self, limit: int = 100, exclude_ids: set[int] | None = None) -> list[dict]:
        """Get top medium problems by trending score, excluding seen ones."""
        query = """
            SELECT p.*, t.total_score
            FROM problems p
            JOIN trending_scores t ON p.id = t.problem_id
            WHERE p.difficulty = 'Medium' AND p.is_paid_only = 0
        """
        params: list = []
        if exclude_ids:
            placeholders = ",".join("?" for _ in exclude_ids)
            query += f" AND p.id NOT IN ({placeholders})"
            params.extend(exclude_ids)
        query += " ORDER BY t.total_score DESC LIMIT ?"
        params.append(limit)

        rows = self.conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    # ── Seen History ──

    def mark_seen(self, problem_id: int, solutions_generated: bool = False):
        self.conn.execute(
            "INSERT INTO seen_history (problem_id, seen_at, solutions_generated) VALUES (?, ?, ?)",
            (problem_id, datetime.now().isoformat(), int(solutions_generated)),
        )
        self.conn.commit()

    def get_seen_ids(self) -> set[int]:
        rows = self.conn.execute("SELECT DISTINCT problem_id FROM seen_history").fetchall()
        return {r[0] for r in rows}

    def get_history(self, limit: int = 50) -> list[dict]:
        rows = self.conn.execute(
            """SELECT sh.problem_id, sh.seen_at, sh.solutions_generated, p.title, p.topics
               FROM seen_history sh JOIN problems p ON sh.problem_id = p.id
               ORDER BY sh.seen_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    # ── Solutions ──

    def get_solutions(self, problem_id: int) -> list[Solution]:
        rows = self.conn.execute(
            "SELECT * FROM solutions WHERE problem_id = ? ORDER BY approach_number",
            (problem_id,),
        ).fetchall()
        return [
            Solution(
                problem_id=r["problem_id"], approach_number=r["approach_number"],
                approach_name=r["approach_name"], intuition=r["intuition"],
                code=r["code"], time_complexity=r["time_complexity"],
                space_complexity=r["space_complexity"],
            )
            for r in rows
        ]

    def save_solutions(self, solutions: list[Solution]):
        now = datetime.now().isoformat()
        data = [
            (s.problem_id, s.approach_number, s.approach_name, s.intuition,
             s.code, s.time_complexity, s.space_complexity, now)
            for s in solutions
        ]
        self.conn.executemany(
            """INSERT INTO solutions (problem_id, approach_number, approach_name,
               intuition, code, time_complexity, space_complexity, generated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(problem_id, approach_number) DO UPDATE SET
               approach_name=excluded.approach_name, intuition=excluded.intuition,
               code=excluded.code, time_complexity=excluded.time_complexity,
               space_complexity=excluded.space_complexity, generated_at=excluded.generated_at""",
            data,
        )
        self.conn.commit()

    # ── Stats ──

    def get_last_refresh(self) -> str | None:
        row = self.conn.execute(
            "SELECT MAX(computed_at) FROM trending_scores"
        ).fetchone()
        return row[0] if row and row[0] else None

    def get_stats(self) -> dict:
        total = self.count_problems()
        medium = self.count_problems("Medium")
        seen = len(self.get_seen_ids())
        last_refresh = self.get_last_refresh()
        scored = self.conn.execute("SELECT COUNT(*) FROM trending_scores").fetchone()[0]
        return {
            "total_problems": total,
            "medium_problems": medium,
            "scored_problems": scored,
            "seen_count": seen,
            "unseen_medium": medium - seen,
            "last_refresh": last_refresh,
        }
