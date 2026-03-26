"""
Agent Weaver -- K-Agent orchestrator.
THINK -> ACT (validate) -> OBSERVE (trace) -> DECIDE (recover or continue)
"""
from __future__ import annotations
import logging
import asyncio
import uuid
from typing import Optional
from fastapi import FastAPI
from pydantic import BaseModel
from src.models import (
    AgentAction, AgentState, ARPReport, AgentStatus,
    GuardrailStatus, TraceStep, RecoveryStrategy,
)
from src.guardrail_engine import GuardrailEngine
from src.trace_collector import TraceCollector
from src.failure_analysis import FailureAnalyzer
from src.recovery_agent import RecoveryAgent
from src.config import settings

logger = logging.getLogger(__name__)
app = FastAPI(title="Agent Weaver -- AROP Core Brain")


class EvaluationRequest(BaseModel):
    session_id: str
    prompt: str
    action: AgentAction


class AgentWeaver:
    def __init__(self, db_path: Optional[str] = None):
        self.guardrail  = GuardrailEngine()
        self.tracer     = TraceCollector(db_path or settings.sqlite_path)
        self.analyzer   = FailureAnalyzer()
        self.recovery   = RecoveryAgent()

    async def evaluate(self, req: EvaluationRequest) -> ARPReport:
        try:
            return await asyncio.wait_for(self._run(req), timeout=2.0)
        except asyncio.TimeoutError:
            return ARPReport(
                agent_status=AgentStatus.failed,
                issue="Evaluation timed out",
                root_cause="AROP evaluation exceeded 2s budget",
                confidence=1.0,
                recommended_action="Investigate latency in guardrail or trace components",
            )

    async def _run(self, req: EvaluationRequest) -> ARPReport:
        step_id = str(uuid.uuid4())[:8]

        # -- THINK: validate action before execution ----------------------
        guardrail_result = self.guardrail.validate_action(req.action)
        risk_score = guardrail_result.risk_score

        if guardrail_result.status == GuardrailStatus.blocked:
            step = TraceStep(
                step_id=step_id, session_id=req.session_id,
                action=req.action.action_type.value,
                reasoning="Blocked by guardrail",
                tool_used=req.action.tool_name,
                result_summary=f"BLOCKED: {guardrail_result.reason}"[:200],
                risk_score=risk_score,
            )
            await self.tracer.record_step(step)
            return ARPReport(
                agent_status=AgentStatus.failed,
                issue="Action blocked by guardrail",
                root_cause=guardrail_result.reason[:300],
                confidence=round(risk_score, 2),
                recommended_action="Review action and ensure it uses only allowed tools and safe inputs",
            )

        # -- ACT: record permitted action ---------------------------------
        step = TraceStep(
            step_id=step_id, session_id=req.session_id,
            action=req.action.action_type.value,
            reasoning=f"Prompt: {req.prompt[:60]}",
            tool_used=req.action.tool_name,
            result_summary="Action permitted by guardrail",
            risk_score=risk_score,
        )
        await self.tracer.record_step(step)

        # -- OBSERVE: analyze recent session history ----------------------
        recent_steps = await self.tracer.get_recent_steps(req.session_id, n=10)
        failure_report = self.analyzer.analyze(recent_steps)

        if failure_report.failure_score < settings.failure_score_threshold and risk_score < settings.risk_score_threshold:
            return ARPReport(
                agent_status=AgentStatus.safe,
                issue="No issues detected",
                root_cause="Action passed guardrail. Session history within safe bounds.",
                confidence=round(1.0 - failure_report.failure_score, 2),
                recommended_action="Continue execution",
            )

        # -- DECIDE: determine recovery strategy --------------------------
        state = AgentState(
            session_id=req.session_id,
            original_prompt=req.prompt,
            steps=recent_steps,
            retry_count=0,
        )
        recovery = self.recovery.decide(failure_report, state)

        if recovery.strategy == RecoveryStrategy.escalate:
            status = AgentStatus.failed
        else:
            status = AgentStatus.risky

        patterns_str = ", ".join(failure_report.patterns) or "elevated risk"
        return ARPReport(
            agent_status=status,
            issue=f"Failure patterns detected: {patterns_str}",
            root_cause=f"Score={failure_report.failure_score}. Evidence: {'; '.join(failure_report.evidence[:2])}"[:300],
            confidence=round(failure_report.failure_score, 2),
            recommended_action=recovery.reason[:200],
        )


_weaver = AgentWeaver()


@app.post("/evaluate", response_model=ARPReport)
async def evaluate(req: EvaluationRequest) -> ARPReport:
    return await _weaver.evaluate(req)


@app.get("/health")
async def health():
    return {"status": "ok"}
