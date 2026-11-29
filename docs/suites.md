# Suites and tasks

A suite is a YAML file: a name, optional defaults, and a list of tasks.

```yaml
name: support_basics
description: Optional free text.
defaults:
  repeats: 3        # attempts per task (default 1)
  timeout_s: 10     # per-attempt timeout in seconds (default 60)
tasks:
  - id: order-status-shipped      # unique within the suite
    tags: [orders]                # used for the per-tag breakdown and --tag filtering
    input: Where is order A1001?  # a prompt string, or a list of chat messages
    context: {}                   # free-form fixtures passed to the agent
    repeats: 5                    # optional per-task override
    timeout_s: 20                 # optional per-task override
    checks:
      - contains: shipped
```

## Input

`input` is either a string (one user message) or a list of `{role, content}`
messages with roles `system`, `user`, `assistant` or `tool`. Agents receive the
messages as `AgentInput.messages`; `AgentInput.text` is the last user message.

## Context

`context` is an arbitrary mapping handed to the agent unchanged. The demo agents use
`context.tool_outputs` to inject attacker-controlled text into a tool's result; your
agent can use it for whatever fixtures it needs (documents, user profiles, mock
service responses).

## Check syntax

Each entry in `checks` can be written four ways:

```yaml
checks:
  - json_valid                               # bare name, no parameters
  - contains: refund                         # scalar: the check's main parameter
  - tool_called: {name: lookup, arguments: {id: 1}}   # mapping: all parameters
  - {type: regex, pattern: "^ok", flags: [i]}         # explicit type
```

A bare scalar maps to the check's main parameter: `value` for most checks,
`pattern` for `regex`, `name` for `tool_called` / `tool_not_called`, `rubric` for
`llm_judge`, `path` for `python`. See [checks](checks.md).

## Validation

Suites are validated when loaded, before anything runs. Errors name the task and
field and are all reported together:

```
suite.yaml: invalid suite (2 problem(s))
  - tasks[1] (id=refund).repeats: Input should be greater than or equal to 1
  - tasks[3] (id=json).checks[0]: unknown check type 'json_vaild'. Did you mean 'json_valid'? Known: ...
```

Unknown fields are rejected rather than ignored, so a typo like `checkz:` cannot
silently disable a task's checks.

## Repeats

Agents are nondeterministic, so one pass proves little. `repeats` runs the same task
several times; results are reported as a pass rate with an interval (see
[statistics](statistics.md)). Override from the command line with `--repeats N`;
`--tag` and `--task` select a subset.
