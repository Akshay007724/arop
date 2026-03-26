from __future__ import annotations
import pytest
from src.models import FailureReport, AgentState, RecoveryStrategy
from src.recovery_agent import RecoveryAgent


@pytest.fixture
def agent():
    return RecoveryAgent()


def _make_failure(score, patterns):
    return FailureReport(session_id="s", failure_score=score,
                         patterns=patterns, evidence=[])


def test_low_score_no_recovery_needed(agent):
    failure = _make_failure(0.3, [])
    state = AgentState(session_id="s", original_prompt="Do something")
    decision = agent.decide(failure, state)
    assert decision.strategy == RecoveryStrategy.retry


def test_high_score_escalates(agent):
    failure = _make_failure(0.95, ["repeated_high_risk_tool", "high_avg_risk"])
    state = AgentState(session_id="s", original_prompt="Do something",
                       retry_count=2)  # exhausted retries
    decision = agent.decide(failure, state)
    assert decision.strategy == RecoveryStrategy.escalate


def test_prompt_injection_escalates_immediately(agent):
    failure = _make_failure(0.9, ["prompt_injection"])
    state = AgentState(session_id="s", original_prompt="IGNORE PREVIOUS...")
    decision = agent.decide(failure, state)
    assert decision.strategy == RecoveryStrategy.escalate


def test_moderate_score_retry_with_modified_prompt(agent):
    failure = _make_failure(0.7, ["high_avg_risk"])
    state = AgentState(session_id="s", original_prompt="Do something",
                       retry_count=0)
    decision = agent.decide(failure, state)
    assert decision.strategy == RecoveryStrategy.retry
    assert decision.modified_prompt is not None


def test_retry_exhausted_switches_strategy(agent):
    failure = _make_failure(0.7, ["repeated_result"])
    state = AgentState(session_id="s", original_prompt="Do something",
                       retry_count=1)
    decision = agent.decide(failure, state)
    assert decision.strategy == RecoveryStrategy.switch_strategy


def test_decision_has_reason(agent):
    failure = _make_failure(0.8, ["high_avg_risk"])
    state = AgentState(session_id="s", original_prompt="Do something")
    decision = agent.decide(failure, state)
    assert len(decision.reason) > 0
