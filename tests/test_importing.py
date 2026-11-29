import pytest

from agent_evals.importing import ImportPathError, import_object


def test_colon_form() -> None:
    from os.path import join

    assert import_object("os.path:join") is join


def test_dotted_form() -> None:
    from os.path import join

    assert import_object("os.path.join") is join


def test_nested_attribute_after_colon() -> None:
    assert import_object("collections:OrderedDict.fromkeys") is not None


def test_bare_name_is_rejected() -> None:
    with pytest.raises(ImportPathError, match="not a 'module:attribute'"):
        import_object("join")


def test_missing_module() -> None:
    with pytest.raises(ImportPathError, match="cannot import module 'nope_mod'"):
        import_object("nope_mod:thing")


def test_missing_attribute() -> None:
    with pytest.raises(ImportPathError, match="no attribute 'nothing'"):
        import_object("os.path:nothing")
