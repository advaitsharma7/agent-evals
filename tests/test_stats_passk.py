import pytest

from agent_evals.stats import pass_at_k, pass_hat_k


def test_pass_at_1_is_the_plain_pass_rate() -> None:
    assert pass_at_k(10, 3, 1) == pytest.approx(0.3)


def test_pass_hat_1_is_the_plain_pass_rate() -> None:
    assert pass_hat_k(10, 3, 1) == pytest.approx(0.3)


def test_pass_at_k_known_value() -> None:
    # 1 - C(7, 2) / C(10, 2) = 1 - 21/45
    assert pass_at_k(10, 3, 2) == pytest.approx(1 - 21 / 45)


def test_pass_hat_k_known_value() -> None:
    # C(3, 2) / C(10, 2) = 3/45
    assert pass_hat_k(10, 3, 2) == pytest.approx(3 / 45)


def test_all_pass_and_none_pass() -> None:
    assert pass_at_k(5, 5, 5) == 1.0
    assert pass_hat_k(5, 5, 5) == 1.0
    assert pass_at_k(5, 0, 3) == 0.0
    assert pass_hat_k(5, 0, 3) == 0.0


def test_pass_at_k_is_one_when_too_few_failures_to_fill_k() -> None:
    assert pass_at_k(5, 3, 3) == 1.0


def test_all_k_pass_needs_at_least_k_passes() -> None:
    assert pass_hat_k(5, 2, 3) == 0.0


@pytest.mark.parametrize(("n", "c", "k"), [(5, 6, 1), (5, -1, 1), (5, 2, 0), (5, 2, 6)])
def test_invalid_arguments_rejected(n: int, c: int, k: int) -> None:
    with pytest.raises(ValueError, match="need|k must"):
        pass_at_k(n, c, k)
    with pytest.raises(ValueError, match="need|k must"):
        pass_hat_k(n, c, k)
