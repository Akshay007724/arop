from __future__ import annotations
import pytest
import pytest_asyncio
from src.models import TraceStep
from src.trace_collector import TraceCollector


@pytest.fixture
def collector(tmp_path):
    return TraceCollector(db_path=str(tmp_path / "test.db"))


@pytest.mark.asyncio
async def test_record_and_retrieve_step(collector):
    step = TraceStep(
        step_id="s1", session_id="sess-1", action="call_tool",
        reasoning="fetch report", tool_used="summarize",
        result_summary="Report summarized", risk_score=0.1,
    )
    await collector.record_step(step)
    steps = await collector.get_recent_steps("sess-1", n=10)
    assert len(steps) == 1
    assert steps[0].step_id == "s1"


@pytest.mark.asyncio
async def test_get_recent_steps_limit(collector):
    for i in range(6):
        await collector.record_step(TraceStep(
            step_id=f"s{i}", session_id="sess-2", action="call_tool",
            reasoning="x", tool_used="summarize", result_summary="ok",
            risk_score=0.1,
        ))
    steps = await collector.get_recent_steps("sess-2", n=3)
    assert len(steps) == 3


@pytest.mark.asyncio
async def test_session_summary_compression(collector):
    for i in range(5):
        await collector.record_step(TraceStep(
            step_id=f"s{i}", session_id="sess-3", action="call_tool",
            reasoning="fetch", tool_used="get_user", result_summary="user data",
            risk_score=0.3,
        ))
    summary = await collector.get_session_summary("sess-3")
    assert "steps" in summary
    assert summary["max_risk"] >= 0.3
    assert summary["steps"] == 5


@pytest.mark.asyncio
async def test_empty_session_returns_empty(collector):
    steps = await collector.get_recent_steps("nonexistent", n=5)
    assert steps == []
