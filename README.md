# Auto-LeetCode

CLI tool and web UI that automatically pulls trending medium-level LeetCode questions and generates AI-powered solutions using Claude.

## How It Works

1. **Aggregates signals** from multiple sources — company interview frequency (Meta, Google, Amazon, etc.), Reddit discussions, and YouTube coverage
2. **Scores and ranks** medium-difficulty problems by a weighted trending formula
3. **Randomly selects** unseen problems weighted by trending score, so you always practice what's most relevant
4. **Generates solutions** via Claude API with 3 approaches per problem: Brute Force, Optimal, and Alternative — each with intuition, complexity analysis, and working Python code

## Quick Start

```bash
# Install
pip install -e "."

# Set your API key
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY

# Initialize the database (fetches problem data + company signals)
autolc init

# Pull trending medium questions with AI solutions
autolc pull

# Pull more questions at once
autolc pull -n 5

# Skip solution generation
autolc pull --no-solutions
```

## Web UI (Streamlit)

```bash
streamlit run app.py
```

Opens a browser with three pages:

- **Pull** — Select and display trending problems with expandable solutions
- **History** — Browse all previously seen problems
- **Solve** — Look up any problem by ID and generate solutions on demand

## CLI Commands

| Command | Description |
|---------|-------------|
| `autolc init` | First-time setup: download problem data, compute scores |
| `autolc pull` | Pull random trending medium questions with solutions |
| `autolc refresh` | Re-fetch data from sources and recompute scores |
| `autolc status` | Show database stats (total, seen, unseen counts) |
| `autolc history` | Show previously seen questions |
| `autolc solve <id>` | Generate solutions for a specific problem |

## Configuration

Edit `config.yaml` to customize:

- **Target companies** — which companies to track interview frequency for
- **Scoring weights** — balance between company, Reddit, YouTube, and baseline signals
- **Pull settings** — number of questions, pool size, difficulty filter
- **Solver settings** — Claude model and max tokens

## Optional Data Sources

Add keys to `.env` for richer signal data:

- **Reddit** (`REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`) — trending posts from r/leetcode
- **YouTube** (`YOUTUBE_API_KEY`) — popular solution videos
