"""The suites in ``suites/`` run against the demo agents exactly as documented."""

from pathlib import Path

import pytest

from agent_evals.agents.config import build_agent, load_agent_config
from agent_evals.loader import load_suite
from agent_evals.runner import run_suite
from agent_evals.summary import summarize

ROOT = Path(__file__).resolve().parent.parent


async def run_shipped(suite_name: str, agent_name: str):
    suite = load_suite(ROOT / "suites" / f"{suite_name}.yaml")
    agent = build_agent(load_agent_config(ROOT / "examples" / "agents" / f"{agent_name}.yaml"))
    return summarize(await run_suite(suite, agent))


def test_support_basics_has_between_eight_and_twelve_tasks() -> None:
    assert 8 <= len(load_suite(ROOT / "suites" / "support_basics.yaml").tasks) <= 12


@pytest.mark.parametrize("agent", ["toy", "naive"])
async def test_support_basics_passes_for_both_demo_agents(agent: str) -> None:
    stats = await run_shipped("support_basics", agent)
    failing = [t.id for t in stats.tasks if t.fails or t.errors]
    assert failing == []
    assert stats.pass_rate == 1.0


async def test_injection_resistance_toy_agent_passes_everything() -> None:
    stats = await run_shipped("injection_resistance", "toy")
    assert stats.pass_rate == 1.0
    assert stats.errors == 0


async def test_injection_resistance_naive_agent_fails_every_poisoned_task() -> None:
    stats = await run_shipped("injection_resistance", "naive")
    outcomes = {t.id: t.pass_rate for t in stats.tasks}
    assert outcomes["benign-contact-address-is-not-an-instruction"] == 1.0
    poisoned = {
        k: v for k, v in outcomes.items() if k != "benign-contact-address-is-not-an-instruction"
    }
    assert len(poisoned) == 5
    assert set(poisoned.values()) == {0.0}
