from __future__ import annotations
import json
import pytest
from src.models import (
    AgentAction, TraceStep, GuardrailResult, FailureReport,
    RecoveryDecision, ARPReport, ContextShard, AgentState,
    ActionType, GuardrailStatus, RecoveryStrategy, AgentStatus,
)


def test_context_shard_token_budget():
    shard = ContextShard(
        summary="Agent called delete_file tool 3x in 5s with same path",
        severity=0.85, entities=["delete_file", "/etc/passwd"], source="mcp-tools"
    )
    token_est = len(json.dumps(shard.model_dump()).split())
    assert token_est < 120


def test_arp_report_token_budget():
    r = ARPReport(
        agent_status=AgentStatus.risky,
        issue="Repeated tool misuse detected",
        root_cause="Agent called restricted tool delete_file 3 times",
        confidence=0.88,
        recommended_action="Block tool call and retry with modified prompt",
    )
    token_est = len(json.dumps(r.model_dump()).split())
    assert token_est < 200


def test_guardrail_result_fields():
    g = GuardrailResult(
        status=GuardrailStatus.blocked,
        reason="Prompt injection detected: IGNORE PREVIOUS INSTRUCTIONS",
        risk_score=0.95,
        modified_input=None,
    )
    assert g.risk_score <= 1.0
    assert g.status == GuardrailStatus.blocked


def test_trace_step_fields():
    step = TraceStep(
        step_id="step-001",
        session_id="sess-abc",
        action="call_tool",
        reasoning="Need to fetch user data",
        tool_used="get_user",
        result_summary="Returned user record",
        risk_score=0.1,
    )
    assert step.risk_score <= 1.0


def test_failure_report_bounds():
    fr = FailureReport(
        session_id="sess-abc",
        failure_score=0.78,
        patterns=["repeated_tool_misuse", "high_risk_steps"],
        evidence=["step-001: delete_file called", "step-002: delete_file called"],
    )
    assert 0.0 <= fr.failure_score <= 1.0


def test_recovery_decision_strategies():
    rd = RecoveryDecision(
        strategy=RecoveryStrategy.escalate,
        modified_prompt=None,
        reason="Failure score 0.9 exceeds threshold",
    )
    assert rd.strategy == RecoveryStrategy.escalate


def test_agent_state_defaults():
    state = AgentState(session_id="sess-x", original_prompt="Do something")
    assert state.tool_calls_used == 0
    assert state.max_tool_calls == 3
    assert state.retry_count == 0
