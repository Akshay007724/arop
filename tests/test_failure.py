from __future__ import annotations
import pytest
from src.models import TraceStep
from src.failure_analysis import FailureAnalyzer


@pytest.fixture
def analyzer():
    return FailureAnalyzer()


def _make_step(i, tool="summarize", risk=0.1, result="ok"):
    return TraceStep(step_id=f"s{i}", session_id="sess", action="call_tool",
                     reasoning="x", tool_used=tool, result_summary=result, risk_score=risk)


def test_no_failure_on_clean_steps(analyzer, low_risk_steps):
    report = analyzer.analyze(low_risk_steps)
    assert report.failure_score < 0.65
    assert len(report.patterns) == 0


def test_detects_repeated_tool_misuse(analyzer):
    steps = [_make_step(i, tool="delete_file", risk=0.9) for i in range(4)]
    report = analyzer.analyze(steps)
    assert report.failure_score > 0.65
    assert "repeated_high_risk_tool" in report.patterns


def test_detects_infinite_loop(analyzer):
    # Same result_summary repeated many times = loop indicator
    steps = [_make_step(i, result="No data found") for i in range(5)]
    report = analyzer.analyze(steps)
    assert "repeated_result" in report.patterns


def test_detects_high_avg_risk(analyzer, high_risk_steps):
    report = analyzer.analyze(high_risk_steps)
    assert report.failure_score > 0.65
    assert "high_avg_risk" in report.patterns


def test_failure_score_bounded(analyzer, high_risk_steps):
    report = analyzer.analyze(high_risk_steps)
    assert 0.0 <= report.failure_score <= 1.0


def test_evidence_capped(analyzer, high_risk_steps):
    report = analyzer.analyze(high_risk_steps)
    assert len(report.evidence) <= 5
