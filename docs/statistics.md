# Statistics

A single run of a nondeterministic agent is one sample. agent-evals reports what the
samples can and cannot show.

## What is counted

Each attempt ends `pass`, `fail` or `error`. Pass rates use **scored attempts** (pass +
fail). Errors (adapter failures, timeouts, unevaluable checks) are reported next to the
rate and are never silently dropped; a run where everything errored has no rate at all.

## Suite pass rate and the Wilson interval

The suite pass rate pools every scored attempt and carries a 95% **Wilson score
interval**. For `p = passes / n` and `z = 1.96`:

```
centre = (p + z^2 / 2n) / (1 + z^2 / n)
margin = z * sqrt(p(1-p)/n + z^2 / 4n^2) / (1 + z^2 / n)
interval = [centre - margin, centre + margin]
```

Unlike the textbook normal interval it stays inside [0, 1] and is sensible at small `n`
and at 0% or 100%: 10 of 10 passing gives about [72%, 100%], not "100%, certain". A
sample of 8 passes in 10 gives roughly [49%, 94%], which is why a ten-task suite cannot
reliably detect a five-point drop.

**Caveat.** Repeats of one task are not independent draws of "the agent": a task the
agent cannot do fails every time. The pooled interval therefore understates the true
uncertainty, most of all when you use many repeats of few tasks. `task_mean_pass_rate`
(each task weighted equally) is reported alongside as a check on that. More distinct
tasks narrow the interval more usefully than more repeats do.

## pass@k and pass^k

For a task with `n` scored attempts of which `c` passed:

- **pass@k**, the chance that at least one of `k` attempts passes:
  `1 - C(n-c, k) / C(n, k)` (the unbiased estimator from the HumanEval paper). Relevant
  when a retry or best-of-k is acceptable.
- **pass^k**, the chance that all `k` attempts pass: `C(c, k) / C(n, k)`. Relevant when
  the agent must work every time. It falls quickly as `k` grows: an agent that passes
  90% of single attempts may pass all 5 attempts well under 60% of the time.

Both are stored per task in `summary.json` for every `k` from 1 to `n`; the Markdown
report shows pass^n (all repeats passed).

## Comparing two runs

`agent-evals compare` classifies each task as `regressed` / `fixed` when it crosses the
pass threshold (a task counts as passing at a pass rate of at least 50%, adjustable with
`--pass-threshold`), `degraded` / `improved` when its rate moves without crossing it,
and `added`, `removed` or `unscored` otherwise.

At suite level it reports the change in pass rate and whether the two Wilson intervals
overlap. Non-overlapping intervals are good evidence of a real change. Overlap is **not**
evidence of no change: with small samples most real regressions overlap. The Markdown
output says so in plain words. There is no significance test beyond this; if you need
one, the per-attempt results in `results.jsonl` are the raw material.

## Latency, tokens and cost

Latency p50 and p95 use linear interpolation over every attempt with a measurement.
Token and cost totals sum only attempts whose adapter reported usage, and the report
states how many did. Nothing is estimated.
