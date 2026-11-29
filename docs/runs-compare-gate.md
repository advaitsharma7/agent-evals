# Runs, comparison and the CI gate

## What a run stores

`agent-evals run` writes `runs/<run_id>/`:

- `results.jsonl`, one line per attempt: task id, repeat, tags, status, every check's
  status/reason/score, the agent's output, tool calls, usage, latency, any error, the
  number of tries and the seed.
- `summary.json`: run metadata (suite name and hash, agent name and config, the agent
  repository's git commit if known, judge) and the full statistics, including per-task
  and per-tag results. This is all `compare` and `gate` need.

It also adds a row to `runs/index.sqlite`, which `agent-evals list` queries. The index
can be rebuilt from the `summary.json` files; the files are the source of truth.

The run id is `YYYYmmddTHHMMSSZ-<hash>`: sortable by time, with a short hash of the
suite plus the agent config, so runs of different configurations are distinguishable at
a glance.

## Referring to a run

Anywhere a run is expected you can give a run id, any unique prefix, `latest`,
`latest~1` (the one before), a run directory, or the path of any summary JSON file such
as a committed baseline.

## Comparing

```bash
agent-evals compare latest~1 latest                    # terminal table
agent-evals compare base.json latest --format markdown # for a PR comment or job summary
```

Per-task changes are listed with regressions first. See [statistics](statistics.md) for
how changes and interval overlap are decided.

## Gating

```bash
agent-evals gate --baseline evals/baseline.json --max-drop 0.05 --fail-on-regressed-task
```

Exit codes: `0` the run is acceptable, `1` it regressed, `2` the command could not run
(bad reference, unreadable file). The gate fails when:

- the suite pass rate fell by more than `--max-drop` (absolute, so `0.05` is five
  percentage points), or the run has no scored attempts at all;
- with `--fail-on-regressed-task`, any task flipped from passing to failing;
- any attempt ended in `error`, unless `--allow-errors`. Errors are not counted in pass
  rates, so without this rule a broken agent endpoint could look like a clean run.

`--max-drop` is a point comparison and ignores the interval. On a small suite pick a
tolerance that matches the noise you measured (run the baseline twice and look at the
spread) rather than a round number.

## Baselines

Commit a known-good `summary.json` (for example as `evals/baseline.json`) and gate pull
requests against it. Refresh it deliberately, in its own commit, when you accept a
change in behaviour. [`examples/ci/agent-evals.yml`](../examples/ci/agent-evals.yml) is a
complete GitHub Actions workflow that runs the suite, writes the Markdown comparison to
`$GITHUB_STEP_SUMMARY` and applies the gate.
