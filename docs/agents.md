# Agents and adapters

An agent is anything with `async def run(task_input: AgentInput) -> AgentResult`.
Adapters wrap three common ways of reaching one; each is selected by an agent config
file passed with `--agent`.

`AgentInput` carries `task_id`, `messages`, `context`, `seed` and `attempt` (the repeat
index); `AgentInput.text` is the last user message. `AgentResult` carries `output`,
`tool_calls` (`[{name, arguments}]`), `usage` (`input_tokens`, `output_tokens`,
`cost_usd`), `latency_ms`, `raw` and `error`.

Adapters never raise for agent-side problems. They return a result with `error` set,
which the runner records as an `error` attempt and may retry (`--retries`). A failed
*check* is never retried.

## python

```yaml
name: my-agent
type: python
target: my_package.agent:run
```

`target` is a function taking an `AgentInput` and returning an `AgentResult`, a string
(the output) or a mapping with `AgentResult` fields. It may be sync or async. The module
must be importable (installed, or on `PYTHONPATH`).

## http

```yaml
name: my-service
type: http
url: https://agent.internal/chat
headers:
  Authorization: Bearer ${AGENT_TOKEN}     # ${VAR} is read from the environment
request:                                   # JSON body; "$name" leaves are substituted
  prompt: $input
  history: $messages
  seed: $seed
response:                                  # dotted paths into the JSON reply
  output: choices.0.message.content
  tool_calls: tool_calls                   # list of {name, arguments}
  input_tokens: usage.prompt_tokens
  output_tokens: usage.completion_tokens
  cost_usd: usage.cost
timeout_s: 30
```

A string that is exactly `$input`, `$messages`, `$context`, `$task_id`, `$seed` or
`$attempt` is replaced by the value itself, keeping its type. Other strings are sent
as written. A missing environment variable, a non-2xx status or a non-JSON body becomes
an error result.

## command

```yaml
name: my-cli-agent
type: command
command: python agent.py
timeout_s: 60
cwd: .            # optional; relative to this file, which is also the default
```

The `AgentInput` is written to stdin as JSON; the agent prints one JSON object with
`AgentResult` fields to stdout. A non-zero exit, invalid JSON or a timeout is an error;
on timeout the process is killed. This is the easiest way to evaluate an agent written
in another language.

## Seeds

`--seed N` gives attempt `n` of every task the seed `N + n`, passed in
`AgentInput.seed`. The harness cannot make a remote model deterministic; it only
hands you the number. Adapters that can use it (your function, your HTTP template, your
command) decide how.

## Recording the agent version

Set `repo_path` in the agent config to the directory of the agent's git repository and
the run will record its `HEAD` commit (via `git rev-parse HEAD`). Without it the commit
is looked up in the current directory, and omitted if there is no repository.
