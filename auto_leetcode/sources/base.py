"""Abstract base class for data sources."""

from __future__ import annotations

from abc import ABC, abstractmethod

from auto_leetcode.db import Database


class DataSource(ABC):
    """Base class for all data sources."""

    name: str = "base"

    @abstractmethod
    def fetch(self, db: Database, config: dict) -> int:
        """Fetch data and insert into DB. Returns count of records processed."""
        ...

    def is_available(self, config: dict) -> bool:
        """Check if this source is available (e.g., has required API keys)."""
        return True
