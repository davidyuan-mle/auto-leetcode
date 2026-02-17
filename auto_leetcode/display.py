"""Rich terminal output for problems and solutions."""

from __future__ import annotations

import json
import re

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from auto_leetcode.models import Problem, Solution

console = Console()


def _clean_html(text: str) -> str:
    """Strip HTML tags and convert common entities to plain text."""
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&nbsp;", " ")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    text = text.replace("&amp;", "&")
    text = text.replace("&quot;", '"')
    text = text.replace("&#39;", "'")
    text = text.replace("\t", "    ")
    return text.strip()


def display_problem(problem: Problem, score: float | None = None):
    """Display a problem with its description."""
    # Header info
    topics = problem.topics
    if isinstance(topics, str):
        topics = json.loads(topics)
    topic_str = ", ".join(topics) if topics else "N/A"

    header = f"[bold cyan]#{problem.id}[/bold cyan] [bold]{problem.title}[/bold]"
    if score is not None:
        header += f"  [dim](score: {score:.1f})[/dim]"

    meta = (
        f"[yellow]Difficulty:[/yellow] {problem.difficulty}  "
        f"[yellow]Acceptance:[/yellow] {problem.acceptance_rate or 'N/A'}%  "
        f"[yellow]Topics:[/yellow] {topic_str}"
    )

    console.print()
    console.print(Panel(f"{header}\n{meta}", border_style="cyan"))

    # Description
    desc = problem.description
    if desc:
        desc = _clean_html(desc)
        console.print()
        console.print(Markdown(desc))

    # Examples
    examples = problem.examples
    if isinstance(examples, str):
        try:
            examples = json.loads(examples)
        except json.JSONDecodeError:
            examples = [examples]

    if examples and any(examples):
        console.print()
        for i, ex in enumerate(examples, 1):
            if ex:
                console.print(f"[bold]Example {i}:[/bold]")
                console.print(f"  {_clean_html(str(ex))}")

    # Constraints
    constraints = problem.constraints
    if isinstance(constraints, str):
        try:
            constraints = json.loads(constraints)
        except json.JSONDecodeError:
            constraints = [constraints]

    if constraints and any(constraints):
        console.print()
        console.print("[bold]Constraints:[/bold]")
        for c in constraints:
            if c:
                console.print(f"  - {_clean_html(str(c))}")

    console.print()


def display_solutions(main_intuition: str, solutions: list[Solution]):
    """Display the main intuition and all solutions."""
    console.print(Panel(
        f"[bold green]Core Intuition[/bold green]\n\n{main_intuition}",
        border_style="green",
    ))

    for sol in solutions:
        console.print()

        # Solution header
        label = f"[bold magenta]Approach {sol.approach_number}: {sol.approach_name}[/bold magenta]"
        complexity = (
            f"[yellow]Time:[/yellow] {sol.time_complexity}  "
            f"[yellow]Space:[/yellow] {sol.space_complexity}"
        )

        console.print(Panel(f"{label}\n{complexity}", border_style="magenta"))

        # Intuition
        console.print(f"\n{sol.intuition}\n")

        # Code
        console.print(Syntax(sol.code, "python", theme="monokai", line_numbers=True))


def display_history(records: list[dict]):
    """Display seen problem history as a table."""
    if not records:
        console.print("[dim]No problems seen yet. Run [bold]autolc pull[/bold] to get started![/dim]")
        return

    table = Table(title="Problem History", show_lines=True)
    table.add_column("ID", style="cyan", width=6)
    table.add_column("Title", style="bold")
    table.add_column("Topics", style="dim")
    table.add_column("Seen At", style="green")
    table.add_column("Solutions", style="yellow")

    for r in records:
        topics = r.get("topics", "[]")
        if isinstance(topics, str):
            try:
                topics = json.loads(topics)
            except json.JSONDecodeError:
                topics = []
        topic_str = ", ".join(topics[:3]) if topics else ""

        table.add_row(
            str(r["problem_id"]),
            r.get("title", ""),
            topic_str,
            r.get("seen_at", "")[:16],
            "Yes" if r.get("solutions_generated") else "No",
        )

    console.print(table)


def display_stats(stats: dict):
    """Display database statistics."""
    table = Table(title="Auto-LeetCode Status", show_lines=True)
    table.add_column("Metric", style="bold")
    table.add_column("Value", style="cyan")

    table.add_row("Total Problems", str(stats["total_problems"]))
    table.add_row("Medium Problems", str(stats["medium_problems"]))
    table.add_row("Scored Problems", str(stats["scored_problems"]))
    table.add_row("Seen", str(stats["seen_count"]))
    table.add_row("Unseen Medium", str(stats["unseen_medium"]))
    table.add_row("Last Refresh", stats.get("last_refresh", "Never") or "Never")

    console.print(table)
