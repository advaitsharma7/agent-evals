from agent_evals.reports.fmt import (
    interval,
    md_escape,
    ms,
    pct,
    signed_ms,
    signed_pct,
    signed_usd,
    usd,
)


def test_percentages() -> None:
    assert pct(0.8756) == "87.6%"
    assert pct(None) == "n/a"
    assert interval(0.5, 1.0) == "[50.0%, 100.0%]"
    assert signed_pct(-0.05) == "-5.0 pp"
    assert signed_pct(0.1) == "+10.0 pp"
    assert signed_pct(None) == "n/a"


def test_durations_and_money() -> None:
    assert ms(1234.4) == "1,234 ms"
    assert ms(0.34) == "0.3 ms"
    assert ms(9.96) == "10.0 ms"
    assert ms(10.4) == "10 ms"
    assert signed_ms(-20) == "-20 ms"
    assert signed_ms(None) == "n/a"
    assert usd(0.0123) == "$0.0123"
    assert signed_usd(-0.5) == "-$0.5000"
    assert signed_usd(0.25) == "+$0.2500"
    assert signed_usd(None) == "n/a"


def test_md_escape() -> None:
    assert md_escape("a|b\nc") == "a\\|b c"
