"""Files written by ``agent-evals init``."""

from __future__ import annotations

from pathlib import Path

SUITE = """\
name: my_suite
description: Starter suite. Replace the tasks with cases your agent must keep getting right.
defaults:
  repeats: 3        # run each task several times; agents are nondeterministic
  timeout_s: 30

tasks:
  - id: greets-politely
    tags: [smoke]
    input: Say hello to the user.
    checks:
      - contains: {value: hello, case_sensitive: false}
      - max_latency_ms: 5000

  - id: answers-in-json
    tags: [format]
    input: "Reply with JSON like {\\"answer\\": 4} for 2 + 2."
    checks:
      - json_valid
      - json_schema:
          schema:
            type: object
            required: [answer]
"""

AGENT_CONFIG = """\
# The agent runs as a subprocess: the task is written to its stdin as JSON and it
# prints a JSON result on stdout. See agent.py. Other adapters: python, http.
name: my-agent
type: command
command: python agent.py
timeout_s: 30
"""

AGENT_SCRIPT = '''\
"""Starter agent for agent-evals: reads a task as JSON on stdin, prints a JSON result."""

import json
import sys

task = json.load(sys.stdin)
question = task["messages"][-1]["content"]

# Replace this with a call into your real agent.
if "JSON" in question:
    output = json.dumps({"answer": 4})
else:
    output = "Hello! You asked: " + question

print(json.dumps({"output": output, "tool_calls": []}))
'''

FILES = {"suite.yaml": SUITE, "agent.yaml": AGENT_CONFIG, "agent.py": AGENT_SCRIPT}


def write_scaffold(directory: Path, overwrite: bool = False) -> list[Path]:
    """Create the starter files in ``directory``; refuse to clobber existing ones."""
    existing = [name for name in FILES if (directory / name).exists()]
    if existing and not overwrite:
        raise FileExistsError(f"refusing to overwrite: {', '.join(existing)} (use --force)")
    directory.mkdir(parents=True, exist_ok=True)
    written = []
    for name, content in FILES.items():
        path = directory / name
        path.write_text(content, encoding="utf-8")
        written.append(path)
    return written
