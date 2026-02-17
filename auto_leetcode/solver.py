"""Claude API solution generation."""

from __future__ import annotations

import json

import anthropic
from rich.console import Console

from auto_leetcode.config import get_anthropic_key
from auto_leetcode.db import Database
from auto_leetcode.models import Problem, Solution

console = Console()

SOLVE_PROMPT = """\
You are a senior software engineer solving a LeetCode problem. Provide solutions in the exact JSON format specified.

## Problem
**{title}** (#{problem_id})
Difficulty: {difficulty}

{description}

{examples_text}

{constraints_text}

## Instructions
Return ONLY valid JSON (no markdown fences) with this exact structure:
{{
  "main_intuition": "2-3 sentences explaining the core insight needed to solve this problem",
  "solutions": [
    {{
      "approach_name": "Brute Force",
      "intuition": "1-2 sentences on why this approach works",
      "code": "class Solution:\\n    def ...",
      "time_complexity": "O(...)",
      "space_complexity": "O(...)"
    }},
    {{
      "approach_name": "Optimal",
      "intuition": "1-2 sentences on why this approach works",
      "code": "class Solution:\\n    def ...",
      "time_complexity": "O(...)",
      "space_complexity": "O(...)"
    }},
    {{
      "approach_name": "Alternative",
      "intuition": "1-2 sentences on why this approach works",
      "code": "class Solution:\\n    def ...",
      "time_complexity": "O(...)",
      "space_complexity": "O(...)"
    }}
  ]
}}

Requirements:
- All code must be valid Python 3 using the LeetCode Solution class pattern
- Solutions must be correct and handle edge cases
- Provide exactly 3 different approaches
- Make the optimal solution truly optimal in time/space
"""


def generate_solutions(problem: Problem, config: dict) -> tuple[str, list[Solution]]:
    """Generate solutions via Claude API. Returns (main_intuition, solutions)."""
    api_key = get_anthropic_key()
    if not api_key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY not set. Add it to .env or run with --no-solutions."
        )

    solver_cfg = config.get("solver", {})
    model = solver_cfg.get("model", "claude-sonnet-4-5-20250929")
    max_tokens = solver_cfg.get("max_tokens", 4096)

    # Build examples text
    examples = problem.examples
    if isinstance(examples, str):
        try:
            examples = json.loads(examples)
        except json.JSONDecodeError:
            examples = [examples]
    examples_text = ""
    if examples:
        parts = []
        for i, ex in enumerate(examples, 1):
            parts.append(f"Example {i}: {ex}")
        examples_text = "\n".join(parts)

    # Build constraints text
    constraints = problem.constraints
    if isinstance(constraints, str):
        try:
            constraints = json.loads(constraints)
        except json.JSONDecodeError:
            constraints = [constraints]
    constraints_text = ""
    if constraints:
        constraints_text = "Constraints:\n" + "\n".join(f"- {c}" for c in constraints if c)

    prompt = SOLVE_PROMPT.format(
        title=problem.title,
        problem_id=problem.id,
        difficulty=problem.difficulty,
        description=problem.description or "(No description available)",
        examples_text=examples_text or "(No examples available)",
        constraints_text=constraints_text,
    )

    client = anthropic.Anthropic(api_key=api_key)

    with console.status("[bold green]Generating solutions with Claude..."):
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )

    text = response.content[0].text.strip()

    # Extract JSON from response — handle text before/after JSON and code fences
    import re as _re
    # Try to find JSON block in markdown fences first
    fence_match = _re.search(r"```(?:json)?\s*\n(.*?)```", text, _re.DOTALL)
    if fence_match:
        text = fence_match.group(1).strip()
    else:
        # Find the first { and last } to extract JSON object
        first_brace = text.find("{")
        last_brace = text.rfind("}")
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            text = text[first_brace:last_brace + 1]

    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        console.print(f"[red]Failed to parse Claude response as JSON: {e}[/red]")
        console.print(f"[dim]Raw response: {text[:500]}[/dim]")
        raise

    main_intuition = data.get("main_intuition", "")
    solutions = []
    for i, sol in enumerate(data.get("solutions", []), 1):
        solutions.append(Solution(
            problem_id=problem.id,
            approach_number=i,
            approach_name=sol.get("approach_name", f"Approach {i}"),
            intuition=sol.get("intuition", ""),
            code=sol.get("code", ""),
            time_complexity=sol.get("time_complexity", ""),
            space_complexity=sol.get("space_complexity", ""),
        ))

    return main_intuition, solutions


def get_or_generate_solutions(
    problem: Problem, db: Database, config: dict
) -> tuple[str, list[Solution]]:
    """Get cached solutions or generate new ones."""
    cached = db.get_solutions(problem.id)
    if cached:
        # Retrieve main_intuition from the first solution's intuition or generate a placeholder
        return "", cached

    main_intuition, solutions = generate_solutions(problem, config)
    db.save_solutions(solutions)
    return main_intuition, solutions
