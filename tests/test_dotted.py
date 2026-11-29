from agent_evals.dotted import lookup

DATA = {"choices": [{"message": {"content": "hi"}}, {"message": {"content": "yo"}}], "n": 0}


def test_nested_keys_and_indexes() -> None:
    assert lookup(DATA, "choices.0.message.content") == "hi"
    assert lookup(DATA, "choices.1.message.content") == "yo"


def test_falsy_values_are_returned_not_defaulted() -> None:
    assert lookup(DATA, "n", default="d") == 0


def test_missing_paths_return_default() -> None:
    assert lookup(DATA, "choices.5.message", default="d") == "d"
    assert lookup(DATA, "nope.deeper", default="d") == "d"
    assert lookup(DATA, "choices.x", default="d") == "d"
    assert lookup(DATA, "n.deeper", default="d") == "d"


def test_none_default() -> None:
    assert lookup({}, "a") is None
