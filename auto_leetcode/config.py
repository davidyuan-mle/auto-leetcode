"""Configuration loading from config.yaml and .env."""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

# Project root is parent of auto_leetcode package
PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")


def load_config() -> dict:
    config_path = PROJECT_ROOT / "config.yaml"
    with open(config_path) as f:
        cfg = yaml.safe_load(f)

    # Resolve data_dir to absolute path
    cfg["data_dir"] = str(PROJECT_ROOT / cfg.get("data_dir", "data"))
    return cfg


def get_anthropic_key() -> str | None:
    return os.getenv("ANTHROPIC_API_KEY")


def get_reddit_credentials() -> dict | None:
    client_id = os.getenv("REDDIT_CLIENT_ID")
    client_secret = os.getenv("REDDIT_CLIENT_SECRET")
    if client_id and client_secret:
        return {
            "client_id": client_id,
            "client_secret": client_secret,
            "user_agent": os.getenv("REDDIT_USER_AGENT", "autolc/0.1"),
        }
    return None


def get_youtube_key() -> str | None:
    return os.getenv("YOUTUBE_API_KEY")
