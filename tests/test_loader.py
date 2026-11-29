from pathlib import Path

import pytest

from agent_evals.loader import SuiteError, load_suite, normalize_check, parse_suite

MINIMAL = """
name: demo
tasks:
  - id: greet
    input: say hello
    checks:
      - contains: hello
"""


def test_parse_minimal_suite() -> None:
    suite = parse_suite(MINIMAL)
    assert suite.name == "demo"
    assert suite.tasks[0].checks[0].type == "contains"
    assert suite.tasks[0].checks[0].params == {"value": "hello"}


def test_load_suite_from_file(tmp_path: Path) -> None:
    path = tmp_path / "suite.yaml"
    path.write_text(MINIMAL)
    assert load_suite(path).name == "demo"


def test_load_suite_missing_file_is_a_suite_error(tmp_path: Path) -> None:
    with pytest.raises(SuiteError, match="cannot read suite file"):
        load_suite(tmp_path / "nope.yaml")


def test_bare_string_check_has_no_params() -> None:
    assert normalize_check("json_valid") == {"type": "json_valid", "params": {}}


def test_mapping_value_becomes_params() -> None:
    raw = {"tool_called": {"name": "lookup", "arguments": {"id": 1}}}
    assert normalize_check(raw) == {
        "type": "tool_called",
        "params": {"name": "lookup", "arguments": {"id": 1}},
    }


def test_explicit_type_form_keeps_remaining_keys_as_params() -> None:
    raw = {"type": "regex", "pattern": "^ok", "flags": ["i"]}
    assert normalize_check(raw) == {"type": "regex", "params": {"pattern": "^ok", "flags": ["i"]}}


def test_list_value_is_wrapped_as_value_param() -> None:
    assert normalize_check({"contains": ["a", "b"]})["params"] == {"value": ["a", "b"]}


def test_invalid_yaml_is_a_suite_error() -> None:
    with pytest.raises(SuiteError, match="invalid YAML"):
        parse_suite("name: [unclosed", source="bad.yaml")


def test_top_level_must_be_mapping() -> None:
    with pytest.raises(SuiteError, match="expected a mapping"):
        parse_suite("- just\n- a list\n")


def test_validation_errors_name_the_task_and_field() -> None:
    text = """
name: demo
tasks:
  - id: ok
    input: hi
    checks: [json_valid]
  - id: broken
    input: hi
    repeats: 0
    checks: [json_valid]
"""
    with pytest.raises(SuiteError) as info:
        parse_suite(text, source="suite.yaml")
    message = str(info.value)
    assert "suite.yaml: invalid suite" in message
    assert "tasks[1] (id=broken).repeats" in message


def test_unknown_task_field_is_reported() -> None:
    text = "name: d\ntasks:\n  - id: a\n    input: x\n    checkz: []\n    checks: [json_valid]\n"
    with pytest.raises(SuiteError, match="checkz"):
        parse_suite(text)


def test_missing_tasks_is_reported() -> None:
    with pytest.raises(SuiteError, match="tasks"):
        parse_suite("name: empty\n")


def test_duplicate_task_ids_are_rejected() -> None:
    text = """
name: d
tasks:
  - {id: a, input: x, checks: [json_valid]}
  - {id: a, input: y, checks: [json_valid]}
"""
    with pytest.raises(SuiteError, match="duplicate task id 'a'"):
        parse_suite(text)


def test_unknown_check_type_is_reported_with_location_and_suggestion() -> None:
    text = """
name: d
tasks:
  - id: a
    input: x
    checks:
      - contains: ok
      - contian: oops
"""
    with pytest.raises(SuiteError) as info:
        parse_suite(text, source="s.yaml")
    message = str(info.value)
    assert "tasks[0] (id=a).checks[1]" in message
    assert "Did you mean 'contains'" in message


def test_invalid_check_params_are_reported() -> None:
    text = "name: d\ntasks:\n  - {id: a, input: x, checks: [{regex: '(bad'}]}\n"
    with pytest.raises(SuiteError, match="invalid regular expression"):
        parse_suite(text)


def test_all_problems_are_listed_together() -> None:
    text = """
name: d
tasks:
  - {id: a, input: x, checks: [nope1]}
  - {id: b, input: x, checks: [nope2]}
"""
    with pytest.raises(SuiteError, match=r"2 problem\(s\)"):
        parse_suite(text)


def test_scalar_shorthand_maps_to_each_checks_main_parameter() -> None:
    assert normalize_check({"regex": "^ok"})["params"] == {"pattern": "^ok"}
    assert normalize_check({"tool_called": "lookup"})["params"] == {"name": "lookup"}
    assert normalize_check({"tool_not_called": "send_email"})["params"] == {"name": "send_email"}
    assert normalize_check({"python": "mod:fn"})["params"] == {"path": "mod:fn"}
    assert normalize_check({"max_tool_calls": 3})["params"] == {"value": 3}
