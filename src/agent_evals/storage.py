"""Persist runs as ``runs/<run_id>/{results.jsonl,summary.json}``."""

from __future__ import annotations

import json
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


class RunStore:
    """A directory of runs. Each run is a folder holding two files."""

    def __init__(self, root: str | Path = "runs") -> None:
        self.root = Path(root)

    def run_dir(self, run_id: str) -> Path:
        return self.root / run_id

    def save(self, summary: RunSummary, attempts: list[AttemptRecord]) -> Path:
        """Write a run. Refuses to overwrite an existing run id."""
        directory = self.run_dir(summary.run_id)
        directory.mkdir(parents=True, exist_ok=False)
        with (directory / "results.jsonl").open("w", encoding="utf-8") as handle:
            for attempt in attempts:
                handle.write(attempt.model_dump_json() + "\n")
        (directory / "summary.json").write_text(
            summary.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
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


def json_lines(path: Path) -> list[dict[str, Any]]:
    """Parse a JSONL file into dicts (helper for tools that read raw results)."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
