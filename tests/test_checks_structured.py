from agent_evals.checks.base import CheckContext, CheckResult, run_check
from agent_evals.models import AgentResult, CheckSpec, Task


async def run(check_type: str, output: str, **params: object) -> CheckResult:
    task = Task(id="t", input="x", checks=[CheckSpec(type=check_type)])
    ctx = CheckContext(result=AgentResult(output=output), task=task)
    return await run_check(CheckSpec(type=check_type, params=params), ctx)


async def test_json_valid_accepts_objects_and_scalars() -> None:
    assert (await run("json_valid", '{"a": 1}')).passed
    assert (await run("json_valid", "[1, 2]")).passed
    assert (await run("json_valid", " 3 ")).passed


async def test_json_valid_rejects_prose_with_position() -> None:
    result = await run("json_valid", "Sure! here is the JSON: {}")
    assert result.status == "fail"
    assert "line 1" in result.reason


async def test_json_valid_rejects_empty_output() -> None:
    assert (await run("json_valid", "")).status == "fail"


async def test_json_valid_unwraps_code_fence_by_default() -> None:
    fenced = '```json\n{"ok": true}\n```'
    assert (await run("json_valid", fenced)).passed
    assert not (await run("json_valid", fenced, strip_code_fence=False)).passed


SCHEMA = {
    "type": "object",
    "required": ["order_id", "status"],
    "properties": {"order_id": {"type": "string"}, "status": {"enum": ["shipped", "delivered"]}},
}


async def test_json_schema_pass() -> None:
    out = '{"order_id": "A1", "status": "shipped"}'
    assert (await run("json_schema", out, schema=SCHEMA)).passed


async def test_json_schema_reports_missing_and_wrong_values() -> None:
    result = await run("json_schema", '{"status": "lost"}', schema=SCHEMA)
    assert result.status == "fail"
    assert "order_id" in result.reason
    assert "status" in result.reason


async def test_json_schema_non_json_output_fails() -> None:
    assert (await run("json_schema", "nope", schema=SCHEMA)).status == "fail"


async def test_json_schema_truncates_long_error_lists() -> None:
    schema = {"type": "object", "properties": {c: {"type": "integer"} for c in "abcde"}}
    out = '{"a": "x", "b": "x", "c": "x", "d": "x", "e": "x"}'
    assert "(+2 more)" in (await run("json_schema", out, schema=schema)).reason


async def test_invalid_schema_is_an_error_not_a_crash() -> None:
    result = await run("json_schema", "{}", schema={"type": "not-a-type"})
    assert result.status == "error"
    assert "invalid JSON Schema" in result.reason
