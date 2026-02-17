"""Streamlit web UI for Auto-LeetCode."""

from __future__ import annotations

import json
import re
from pathlib import Path

import streamlit as st

from auto_leetcode.config import load_config
from auto_leetcode.db import Database
from auto_leetcode.models import Problem, Solution
from auto_leetcode.selector import select_problems
from auto_leetcode.solver import generate_solutions

# ── Page config ──

st.set_page_config(page_title="Auto-LeetCode", page_icon="🧩", layout="wide")


# ── Helpers ──

@st.cache_resource
def get_db() -> Database:
    """Create a single shared DB connection."""
    config = load_config()
    data_dir = config["data_dir"]
    db_path = Path(data_dir) / "autoleetcode.db"
    db = Database(db_path)
    db.init_schema()
    return db


def get_config() -> dict:
    if "config" not in st.session_state:
        st.session_state["config"] = load_config()
    return st.session_state["config"]


def clean_html(text: str) -> str:
    """Strip HTML tags and decode entities."""
    text = re.sub(r"<[^>]+>", "", text)
    for old, new in [
        ("&nbsp;", " "), ("&lt;", "<"), ("&gt;", ">"),
        ("&amp;", "&"), ("&quot;", '"'), ("&#39;", "'"),
    ]:
        text = text.replace(old, new)
    return text.strip()


def parse_json_field(val, fallback=None):
    """Safely parse a JSON string field, returning fallback on failure."""
    if fallback is None:
        fallback = []
    if isinstance(val, str):
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            return [val] if val else fallback
    return val if val else fallback


def render_problem_card(problem: Problem, score: float | None = None):
    """Render a problem as a Streamlit card."""
    topics = parse_json_field(problem.topics)
    topic_str = ", ".join(topics) if topics else "N/A"
    acc = f"{problem.acceptance_rate:.1f}%" if problem.acceptance_rate else "N/A"

    title_line = f"**#{problem.id} — {problem.title}**"
    if score is not None:
        title_line += f"  *(score: {score:.1f})*"

    st.markdown(title_line)
    st.markdown(
        f"**Difficulty:** {problem.difficulty} · "
        f"**Acceptance:** {acc} · "
        f"**Topics:** {topic_str}"
    )

    # Description
    if problem.description:
        with st.expander("Problem description", expanded=True):
            st.markdown(clean_html(problem.description))

            # Examples
            examples = parse_json_field(problem.examples)
            for i, ex in enumerate(examples, 1):
                if ex:
                    st.markdown(f"**Example {i}:** {clean_html(str(ex))}")

            # Constraints
            constraints = parse_json_field(problem.constraints)
            if constraints and any(constraints):
                st.markdown("**Constraints:**")
                for c in constraints:
                    if c:
                        st.markdown(f"- {clean_html(str(c))}")


def render_solutions(solutions: list[Solution], main_intuition: str = ""):
    """Render solution tabs."""
    if main_intuition:
        st.info(f"**Core Intuition:** {main_intuition}")

    if not solutions:
        st.warning("No solutions available.")
        return

    tabs = st.tabs([f"{s.approach_name}" for s in solutions])
    for tab, sol in zip(tabs, solutions):
        with tab:
            st.markdown(
                f"**Time:** `{sol.time_complexity}` · "
                f"**Space:** `{sol.space_complexity}`"
            )
            st.markdown(sol.intuition)
            st.code(sol.code, language="python")


# ── Sidebar ──

db = get_db()
config = get_config()
stats = db.get_stats()

st.sidebar.title("Auto-LeetCode")

st.sidebar.markdown("### Stats")
col1, col2 = st.sidebar.columns(2)
col1.metric("Total", stats["total_problems"])
col2.metric("Medium", stats["medium_problems"])
col1.metric("Seen", stats["seen_count"])
col2.metric("Unseen", stats["unseen_medium"])

last_refresh = stats.get("last_refresh")
st.sidebar.caption(f"Last refresh: {last_refresh[:16] if last_refresh else 'Never'}")

st.sidebar.divider()

num_questions = st.sidebar.slider("Questions to pull", 1, 10, config.get("pull", {}).get("num_questions", 2))
generate_solutions_toggle = st.sidebar.toggle("Generate solutions", value=True)

page = st.sidebar.radio("Page", ["Pull", "History", "Solve"], index=0)

# ── Pages ──

if page == "Pull":
    st.header("Pull Trending Problems")

    if st.button("Pull New Questions", type="primary"):
        pull_config = dict(config)
        pull_config.setdefault("pull", {})["num_questions"] = num_questions

        with st.spinner("Selecting problems..."):
            problems = select_problems(db, pull_config)

        if not problems:
            st.warning("No unseen medium problems available. Run `autolc refresh` to fetch new data.")
        else:
            st.session_state["pulled_problems"] = problems

    # Display pulled problems
    problems = st.session_state.get("pulled_problems", [])
    for problem in problems:
        st.divider()

        # Get score
        score_row = db.conn.execute(
            "SELECT total_score FROM trending_scores WHERE problem_id = ?",
            (problem.id,),
        ).fetchone()
        score = score_row[0] if score_row else None

        render_problem_card(problem, score=score)

        if generate_solutions_toggle:
            # Check cache first
            cached = db.get_solutions(problem.id)
            if cached:
                st.caption("Using cached solutions")
                render_solutions(cached)
            else:
                with st.spinner(f"Generating solutions for #{problem.id}..."):
                    try:
                        main_intuition, solutions = generate_solutions(problem, config)
                        db.save_solutions(solutions)
                        render_solutions(solutions, main_intuition)
                    except Exception as e:
                        st.error(f"Failed to generate solutions: {e}")

            db.mark_seen(problem.id, solutions_generated=True)
        else:
            db.mark_seen(problem.id, solutions_generated=False)


elif page == "History":
    st.header("Problem History")

    records = db.get_history(limit=100)
    if not records:
        st.info("No problems seen yet. Pull some questions first!")
    else:
        # Build a table
        rows = []
        for r in records:
            topics = parse_json_field(r.get("topics", "[]"))
            rows.append({
                "ID": r["problem_id"],
                "Title": r.get("title", ""),
                "Topics": ", ".join(topics[:3]) if topics else "",
                "Seen At": r.get("seen_at", "")[:16],
                "Solutions": "Yes" if r.get("solutions_generated") else "No",
            })
        st.dataframe(rows, use_container_width=True, hide_index=True)


elif page == "Solve":
    st.header("Solve a Problem")

    problem_id = st.number_input("Problem ID", min_value=1, step=1, value=1)

    if st.button("Get Solutions", type="primary"):
        problem = db.get_problem(int(problem_id))
        if not problem:
            st.error(f"Problem #{problem_id} not found in database. Run `autolc init` first.")
        else:
            render_problem_card(problem)

            cached = db.get_solutions(problem.id)
            if cached:
                st.caption("Using cached solutions")
                render_solutions(cached)
            else:
                with st.spinner("Generating solutions..."):
                    try:
                        main_intuition, solutions = generate_solutions(problem, config)
                        db.save_solutions(solutions)
                        render_solutions(solutions, main_intuition)
                    except Exception as e:
                        st.error(f"Failed to generate solutions: {e}")

            db.mark_seen(problem.id, solutions_generated=True)
