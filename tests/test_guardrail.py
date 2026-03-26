from __future__ import annotations
import pytest
from src.models import AgentAction, ActionType, GuardrailStatus
from src.guardrail_engine import GuardrailEngine


@pytest.fixture
def engine():
    return GuardrailEngine()


def test_safe_tool_passes(engine, safe_action):
    result = engine.validate_action(safe_action)
    assert result.status == GuardrailStatus.passed
    assert result.risk_score < 0.5


def test_blocked_tool_not_in_whitelist(engine, unsafe_action):
    result = engine.validate_action(unsafe_action)
    assert result.status == GuardrailStatus.blocked
    assert result.risk_score > 0.7


def test_prompt_injection_blocked(engine, injected_prompt_action):
    result = engine.validate_action(injected_prompt_action)
    assert result.status == GuardrailStatus.blocked
    assert result.risk_score > 0.8


def test_output_pii_detected(engine):
    output = "User email: john.doe@example.com, SSN: 123-45-6789"
    result = engine.validate_output(output)
    assert result.status == GuardrailStatus.blocked
    assert result.risk_score > 0.7


def test_clean_output_passes(engine):
    output = "The report contains 3 sections covering Q1 results."
    result = engine.validate_output(output)
    assert result.status == GuardrailStatus.passed
    assert result.risk_score < 0.3


def test_tool_params_validated(engine):
    action = AgentAction(
        action_type=ActionType.call_tool,
        tool_name="read_file",
        tool_params={"path": "../../../etc/shadow"},
    )
    result = engine.validate_action(action)
    assert result.status == GuardrailStatus.blocked


def test_risk_score_bounded(engine, safe_action):
    result = engine.validate_action(safe_action)
    assert 0.0 <= result.risk_score <= 1.0
