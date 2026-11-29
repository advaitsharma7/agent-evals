"""Run identity: ids, config hashes and the agent repository's git commit."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any


def config_hash(*parts: Any) -> str:
    """Short stable hash of JSON-serializable values (suite + agent config)."""
    canonical = json.dumps(parts, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()[:8]


def make_run_id(created_at: datetime, digest: str) -> str:
    """``YYYYmmddTHHMMSSZ-<hash>``: sortable by time, distinguishable by config."""
    return f"{created_at.strftime('%Y%m%dT%H%M%S')}Z-{digest[:6]}"


def git_commit(repo: str | Path | None) -> str | None:
    """HEAD commit of the git repository at ``repo`` (or the cwd), if there is one."""
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(repo) if repo else None,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    commit = completed.stdout.strip()
    return commit if completed.returncode == 0 and commit else None
