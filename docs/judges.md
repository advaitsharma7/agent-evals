# LLM judges

Use `llm_judge` for qualities a string check cannot capture (tone, completeness,
whether an answer is supported by the retrieved documents). Prefer deterministic checks
wherever they can express the requirement; a judge is another model with its own
variance and biases.

```yaml
checks:
  - llm_judge:
      rubric: >
        The answer states the refund window and does not promise anything the
        policy does not say.
      threshold: 0.8
```

## Running with a judge

```bash
export ANTHROPIC_API_KEY=...
agent-evals run suite.yaml --agent agent.yaml --judge anthropic --judge-model <model>
# or: --judge openai (OPENAI_API_KEY), or set AGENT_EVALS_JUDGE_MODEL
```

There is deliberately no default model: model names change, and a silently chosen one
would make two runs incomparable. The judge name and model are stored in the run.
`--judge mock` always passes and exists only to exercise the wiring offline.

## What the judge sees and returns

The prompt contains the rubric, the task input, the tools the agent called and the
agent's final output. The judge is asked for only a JSON object:

```json
{"score": 0.85, "pass": true, "reason": "States 30 days; no extra promises."}
```

The check passes when `score >= threshold`; the judge's own `pass` flag is kept in the
reason but does not override the threshold.

## Parsing and failure handling

Replies are parsed defensively: surrounding prose and Markdown fences are tolerated,
the first JSON object that decodes is used, scores are clamped to 0-1 and string values
such as `"0.8"` or `"true"` are coerced. If only `score` or only `pass` is present the
other is derived. If the reply has no usable verdict, the judge is asked once more with
a reminder to reply with JSON only.

If the judge still cannot answer (no judge configured, an HTTP error, an unparseable
second reply) the check is an `error`, not a `fail`: the agent has not been shown to be
wrong. The default gate fails on errored attempts so an outage cannot pass for a clean
run.

## Writing a judge

Anything with `async def judge(rubric, task, result) -> JudgeVerdict` works. To wrap
another provider, subclass `agent_evals.judges.LLMJudge` and implement
`async def complete(self, system, prompt) -> str`; prompt building, parsing and the
retry come for free. `MockJudge` takes scripted raw replies and is what the test suite
uses.
