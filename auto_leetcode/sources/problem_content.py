"""Fetch problem descriptions from neenza/leetcode-problems GitHub repo."""

from __future__ import annotations

import requests
from rich.console import Console

from auto_leetcode.db import Database
from auto_leetcode.models import Problem
from auto_leetcode.sources.base import DataSource

console = Console()

MERGED_URL = "https://raw.githubusercontent.com/neenza/leetcode-problems/master/merged_problems.json"


class ProblemContentSource(DataSource):
    name = "problem_content"

    def fetch(self, db: Database, config: dict) -> int:
        console.print("  Downloading merged_problems.json...")
        try:
            resp = requests.get(MERGED_URL, timeout=120)
            resp.raise_for_status()
        except Exception as e:
            console.print(f"[red]Failed to fetch problem content: {e}[/red]")
            return 0

        data = resp.json()

        # Extract the questions list — format is {"questions": [...]}
        if isinstance(data, dict) and "questions" in data:
            items = data["questions"]
        elif isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            items = list(data.values())
        else:
            console.print("[red]Unexpected format for merged_problems.json[/red]")
            return 0

        problems = []
        for item in items:
            if not isinstance(item, dict):
                continue
            pid = item.get("frontend_id") or item.get("id")
            if pid is None:
                continue
            try:
                pid = int(pid)
            except (ValueError, TypeError):
                continue

            title = item.get("title", "")
            slug = item.get("problem_slug") or item.get("title_slug", "")
            difficulty = item.get("difficulty", "")
            description = item.get("description", "")

            # Extract examples — may be list of dicts with "example_text" or list of strings
            raw_examples = item.get("examples", [])
            examples = []
            if isinstance(raw_examples, list):
                for ex in raw_examples:
                    if isinstance(ex, dict):
                        examples.append(ex.get("example_text", str(ex)))
                    elif isinstance(ex, str):
                        examples.append(ex)
            elif isinstance(raw_examples, str):
                examples = [raw_examples]

            # Extract constraints
            constraints = item.get("constraints", [])
            if isinstance(constraints, str):
                constraints = [constraints]

            # Extract Python code snippet
            code_snippet = ""
            snippets = item.get("code_snippets", {})
            if isinstance(snippets, dict):
                # Dict keyed by language name (e.g. "python3", "python")
                code_snippet = snippets.get("python3", snippets.get("python", ""))
                if isinstance(code_snippet, dict):
                    code_snippet = code_snippet.get("code", "")
            elif isinstance(snippets, list):
                for s in snippets:
                    if isinstance(s, dict) and s.get("lang") == "Python3":
                        code_snippet = s.get("code", "")
                        break
                    elif isinstance(s, dict) and s.get("lang") == "Python":
                        code_snippet = s.get("code", "")

            topics = item.get("topics", [])
            if isinstance(topics, str):
                topics = [t.strip() for t in topics.split(",") if t.strip()]

            problems.append(Problem(
                id=pid,
                title=title,
                title_slug=slug,
                difficulty=difficulty,
                description=description,
                examples=examples if isinstance(examples, list) else [],
                constraints=constraints if isinstance(constraints, list) else [],
                code_snippet_python=code_snippet,
                topics=topics if isinstance(topics, list) else [],
            ))

        if problems:
            db.upsert_problems_batch(problems)

        console.print(f"  [green]Loaded {len(problems)} problem descriptions[/green]")
        return len(problems)
