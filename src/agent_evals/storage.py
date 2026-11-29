"""Persist runs as ``runs/<run_id>/{results.jsonl,summary.json}``."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from agent_evals.results import AttemptRecord
from agent_evals.summary import Stats


class RunSummary(BaseModel):
    """Everything needed to compare a run later, without its per-attempt records."""

    run_id: str
    created_at: str
    suite_name: str
    suite_hash: str
    agent_name: str
    agent_config: dict[str, Any] = Field(default_factory=dict)
    git_commit: str | None = None
    judge: str | None = None
    stats: Stats


class StorageError(Exception):
    """A stored run is missing or unreadable."""


class IndexRow(BaseModel):
    """One line of ``runs/index.sqlite``: enough to list and filter runs."""

    run_id: str
    created_at: str
    suite_name: str
    agent_name: str
    git_commit: str | None
    judge: str | None
    attempts: int
    passes: int
    fails: int
    errors: int
    pass_rate: float | None
    ci_low: float
    ci_high: float


_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    suite_name TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    git_commit TEXT,
    judge TEXT,
    attempts INTEGER NOT NULL,
    passes INTEGER NOT NULL,
    fails INTEGER NOT NULL,
    errors INTEGER NOT NULL,
    pass_rate REAL,
    ci_low REAL NOT NULL,
    ci_high REAL NOT NULL
)
"""

_COLUMNS = list(IndexRow.model_fields)


def _row_for(summary: RunSummary) -> IndexRow:
    stats = summary.stats
    return IndexRow(
        run_id=summary.run_id,
        created_at=summary.created_at,
        suite_name=summary.suite_name,
        agent_name=summary.agent_name,
        git_commit=summary.git_commit,
        judge=summary.judge,
        attempts=stats.attempts,
        passes=stats.passes,
        fails=stats.fails,
        errors=stats.errors,
        pass_rate=stats.pass_rate,
        ci_low=stats.ci_low,
        ci_high=stats.ci_high,
    )


class RunStore:
    """A directory of runs. Each run is a folder holding two files."""

    def __init__(self, root: str | Path = "runs") -> None:
        self.root = Path(root)

    @property
    def index_path(self) -> Path:
        return self.root / "index.sqlite"

    def _connect(self) -> sqlite3.Connection:
        self.root.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.index_path)
        connection.execute(_SCHEMA)
        return connection

    def _index(self, summary: RunSummary) -> None:
        row = _row_for(summary)
        placeholders = ", ".join("?" for _ in _COLUMNS)
        values = [getattr(row, column) for column in _COLUMNS]
        with closing(self._connect()) as connection, connection:
            connection.execute(
                f"INSERT OR REPLACE INTO runs ({', '.join(_COLUMNS)}) VALUES ({placeholders})",
                values,
            )

    def list_runs(
        self, suite: str | None = None, agent: str | None = None, limit: int | None = None
    ) -> list[IndexRow]:
        """Indexed runs, newest first, optionally filtered by suite and/or agent name."""
        if not self.index_path.exists():
            return []
        clauses, args = [], []
        if suite is not None:
            clauses.append("suite_name = ?")
            args.append(suite)
        if agent is not None:
            clauses.append("agent_name = ?")
            args.append(agent)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        limit_sql = f"LIMIT {int(limit)}" if limit is not None else ""
        query = f"SELECT {', '.join(_COLUMNS)} FROM runs {where} ORDER BY run_id DESC {limit_sql}"
        with closing(self._connect()) as connection:
            rows = connection.execute(query, args).fetchall()
        return [IndexRow(**dict(zip(_COLUMNS, row, strict=True))) for row in rows]

    def rebuild_index(self) -> int:
        """Re-create the index from the ``summary.json`` files on disk; returns the count."""
        if self.index_path.exists():
            self.index_path.unlink()
        count = 0
        for summary_path in sorted(self.root.glob("*/summary.json")):
            self._index(read_summary(summary_path))
            count += 1
        return count

    def resolve(self, ref: str) -> Path:
        """Find a run directory from a reference.

        ``ref`` may be a run id, a unique run-id prefix, ``latest`` / ``latest~N`` (the
        N-th most recent run), or a path to a run directory or its ``summary.json``.
        """
        path = Path(ref)
        if path.is_file() and path.name == "summary.json":
            return path.parent
        if path.is_dir() and (path / "summary.json").exists():
            return path
        run_ids = sorted((p.parent.name for p in self.root.glob("*/summary.json")), reverse=True)
        if ref == "latest" or ref.startswith("latest~"):
            try:
                offset = int(ref.partition("~")[2] or 0)
            except ValueError:
                raise StorageError(f"bad run reference {ref!r}; use latest or latest~N") from None
            if offset >= len(run_ids):
                raise StorageError(f"{ref}: only {len(run_ids)} run(s) in {self.root}")
            return self.run_dir(run_ids[offset])
        matches = [run_id for run_id in run_ids if run_id.startswith(ref)]
        if len(matches) == 1:
            return self.run_dir(matches[0])
        if not matches:
            raise StorageError(f"no run matching {ref!r} in {self.root}")
        raise StorageError(f"{ref!r} is ambiguous: {', '.join(matches[:5])}")

    def load(self, ref: str) -> RunSummary:
        """Read the summary ``ref`` points to.

        Besides everything :meth:`resolve` accepts, ``ref`` may be any path to a summary
        JSON file, e.g. a ``baseline.json`` committed to the repository.
        """
        path = Path(ref)
        if path.is_file():
            return read_summary(path)
        return read_summary(self.resolve(ref) / "summary.json")

    def run_dir(self, run_id: str) -> Path:
        return self.root / run_id

    def save(self, summary: RunSummary, attempts: list[AttemptRecord]) -> Path:
        """Write a run and index it. Refuses to overwrite an existing run id."""
        directory = self.run_dir(summary.run_id)
        directory.mkdir(parents=True, exist_ok=False)
        with (directory / "results.jsonl").open("w", encoding="utf-8") as handle:
            for attempt in attempts:
                handle.write(attempt.model_dump_json() + "\n")
        (directory / "summary.json").write_text(
            summary.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
        self._index(summary)
        return directory

    def load_summary(self, run_id: str) -> RunSummary:
        return read_summary(self.run_dir(run_id) / "summary.json")

    def load_attempts(self, run_id: str) -> list[AttemptRecord]:
        path = self.run_dir(run_id) / "results.jsonl"
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            raise StorageError(f"cannot read {path}: {exc.strerror}") from exc
        return [AttemptRecord.model_validate_json(line) for line in lines if line.strip()]


def read_summary(path: str | Path) -> RunSummary:
    """Read a ``summary.json`` file from anywhere."""
    path = Path(path)
    try:
        return RunSummary.model_validate_json(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise StorageError(f"cannot read {path}: {exc.strerror}") from exc
    except ValueError as exc:
        raise StorageError(f"{path} is not a valid run summary: {exc}") from exc
