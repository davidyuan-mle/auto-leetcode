"""Typer CLI commands for autolc."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from auto_leetcode.config import get_anthropic_key, load_config
from auto_leetcode.db import Database
from auto_leetcode.display import (
    display_history,
    display_problem,
    display_solutions,
    display_stats,
)
from auto_leetcode.scoring import compute_scores
from auto_leetcode.selector import select_problems
from auto_leetcode.solver import generate_solutions

app = typer.Typer(
    name="autolc",
    help="Auto-LeetCode: Surface trending medium questions with AI solutions.",
    add_completion=False,
)
console = Console()


def _get_db(config: dict) -> Database:
    data_dir = config["data_dir"]
    db_path = Path(data_dir) / "autoleetcode.db"
    return Database(db_path)


def _ensure_initialized(db: Database):
    stats = db.get_stats()
    if stats["total_problems"] == 0:
        console.print("[red]No data found. Run [bold]autolc init[/bold] first.[/red]")
        raise typer.Exit(1)


@app.command()
def init():
    """First-time setup: create DB, download problem data, compute scores."""
    config = load_config()
    db = _get_db(config)
    db.init_schema()

    console.print("[bold]Initializing Auto-LeetCode...[/bold]\n")

    # 1. Fetch LeetCode API metadata first (provides slug→ID mapping for company data)
    console.print("[bold cyan]Step 1/4:[/bold cyan] Fetching LeetCode API metadata...")
    from auto_leetcode.sources.leetcode_api import LeetCodeAPISource
    api_src = LeetCodeAPISource()
    api_src.fetch(db, config)
    console.print()

    # 2. Fetch company frequency data (uses slug→ID mapping from step 1)
    console.print("[bold cyan]Step 2/4:[/bold cyan] Fetching company frequency data...")
    from auto_leetcode.sources.github_company import GithubCompanySource
    github_src = GithubCompanySource()
    github_count = github_src.fetch(db, config)
    console.print(f"  Total company signals: {github_count}\n")

    # 3. Fetch problem content (descriptions, examples, code snippets)
    console.print("[bold cyan]Step 3/4:[/bold cyan] Fetching problem descriptions...")
    from auto_leetcode.sources.problem_content import ProblemContentSource
    content_src = ProblemContentSource()
    content_src.fetch(db, config)
    console.print()

    # 4. Compute scores
    console.print("[bold cyan]Step 4/4:[/bold cyan] Computing trending scores...")
    compute_scores(db, config)
    console.print()

    # Summary
    stats = db.get_stats()
    display_stats(stats)

    db.close()
    console.print("\n[bold green]Initialization complete![/bold green]")


@app.command()
def refresh(
    source: str = typer.Option(
        "all", help="Source to refresh: all, github, content, leetcode, reddit, youtube"
    ),
):
    """Re-fetch data from sources and recompute trending scores."""
    config = load_config()
    db = _get_db(config)
    db.init_schema()

    console.print(f"[bold]Refreshing data (source: {source})...[/bold]\n")

    if source in ("all", "github"):
        console.print("[cyan]Fetching company data...[/cyan]")
        from auto_leetcode.sources.github_company import GithubCompanySource
        GithubCompanySource().fetch(db, config)

    if source in ("all", "content"):
        console.print("[cyan]Fetching problem content...[/cyan]")
        from auto_leetcode.sources.problem_content import ProblemContentSource
        ProblemContentSource().fetch(db, config)

    if source in ("all", "leetcode"):
        console.print("[cyan]Fetching LeetCode API...[/cyan]")
        from auto_leetcode.sources.leetcode_api import LeetCodeAPISource
        LeetCodeAPISource().fetch(db, config)

    if source in ("all", "reddit"):
        from auto_leetcode.config import get_reddit_credentials
        if get_reddit_credentials():
            console.print("[cyan]Fetching Reddit signals...[/cyan]")
            from auto_leetcode.sources.reddit import RedditSource
            RedditSource().fetch(db, config)
        elif source == "reddit":
            console.print("[yellow]Reddit credentials not configured in .env[/yellow]")

    if source in ("all", "youtube"):
        from auto_leetcode.config import get_youtube_key
        if get_youtube_key():
            console.print("[cyan]Fetching YouTube signals...[/cyan]")
            from auto_leetcode.sources.youtube import YouTubeSource
            YouTubeSource().fetch(db, config)
        elif source == "youtube":
            console.print("[yellow]YouTube API key not configured in .env[/yellow]")

    # Always recompute scores
    console.print("\n[cyan]Recomputing scores...[/cyan]")
    compute_scores(db, config)

    db.close()
    console.print("\n[bold green]Refresh complete![/bold green]")


@app.command()
def pull(
    no_solutions: bool = typer.Option(False, "--no-solutions", help="Skip AI solution generation"),
    num: int = typer.Option(0, "--num", "-n", help="Number of questions (0 = use config default)"),
):
    """Pick random trending medium questions and show solutions."""
    config = load_config()
    if num > 0:
        config.setdefault("pull", {})["num_questions"] = num

    db = _get_db(config)
    db.init_schema()
    _ensure_initialized(db)

    problems = select_problems(db, config)

    if not problems:
        console.print("[yellow]No unseen medium problems available. Run [bold]autolc refresh[/bold].[/yellow]")
        db.close()
        return

    for i, problem in enumerate(problems):
        if i > 0:
            console.print("\n" + "=" * 60 + "\n")

        # Get the score for display
        score_row = db.conn.execute(
            "SELECT total_score FROM trending_scores WHERE problem_id = ?",
            (problem.id,),
        ).fetchone()
        score = score_row[0] if score_row else None

        display_problem(problem, score=score)

        if not no_solutions:
            api_key = get_anthropic_key()
            if not api_key:
                console.print("[yellow]No ANTHROPIC_API_KEY set. Use --no-solutions or add key to .env[/yellow]")
                db.mark_seen(problem.id, solutions_generated=False)
                continue

            try:
                # Check cache first
                cached = db.get_solutions(problem.id)
                if cached:
                    console.print("[dim]Using cached solutions[/dim]")
                    display_solutions("", cached)
                    db.mark_seen(problem.id, solutions_generated=True)
                else:
                    main_intuition, solutions = generate_solutions(problem, config)
                    db.save_solutions(solutions)
                    display_solutions(main_intuition, solutions)
                    db.mark_seen(problem.id, solutions_generated=True)
            except Exception as e:
                console.print(f"[red]Failed to generate solutions: {e}[/red]")
                db.mark_seen(problem.id, solutions_generated=False)
        else:
            db.mark_seen(problem.id, solutions_generated=False)

    db.close()


@app.command()
def status():
    """Show database stats: total problems, unseen count, last refresh."""
    config = load_config()
    db = _get_db(config)
    db.init_schema()

    stats = db.get_stats()
    display_stats(stats)

    db.close()


@app.command()
def history(
    limit: int = typer.Option(50, "--limit", "-l", help="Max records to show"),
):
    """Show previously seen questions."""
    config = load_config()
    db = _get_db(config)
    db.init_schema()

    records = db.get_history(limit=limit)
    display_history(records)

    db.close()


@app.command()
def solve(
    problem_id: int = typer.Argument(..., help="LeetCode problem ID"),
):
    """Generate solutions for a specific problem on demand."""
    config = load_config()
    db = _get_db(config)
    db.init_schema()

    problem = db.get_problem(problem_id)
    if not problem:
        console.print(f"[red]Problem #{problem_id} not found in database. Run [bold]autolc init[/bold] first.[/red]")
        db.close()
        raise typer.Exit(1)

    display_problem(problem)

    api_key = get_anthropic_key()
    if not api_key:
        console.print("[red]ANTHROPIC_API_KEY not set. Add it to .env[/red]")
        db.close()
        raise typer.Exit(1)

    # Check cache
    cached = db.get_solutions(problem.id)
    if cached:
        console.print("[dim]Using cached solutions[/dim]")
        display_solutions("", cached)
    else:
        main_intuition, solutions = generate_solutions(problem, config)
        db.save_solutions(solutions)
        display_solutions(main_intuition, solutions)

    db.mark_seen(problem.id, solutions_generated=True)
    db.close()


if __name__ == "__main__":
    app()
