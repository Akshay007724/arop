"""
Recovery Agent -- decides what to do when failure detected.
Pure, synchronous, stateless.
"""
from __future__ import annotations
from typing import Dict, Set
from src.models import FailureReport, AgentState, RecoveryDecision, RecoveryStrategy
from src.config import settings

# Patterns that require immediate escalation regardless of score
_ESCALATE_IMMEDIATELY: Set[str] = {"prompt_injection", "pii_leak"}

_RETRY_MODIFIERS: Dict[str, str] = {
    "repeated_result":       "Try a different approach. Previous attempts returned the same result.",
    "high_avg_risk":         "Use only low-risk, read-only tools. Avoid destructive operations.",
    "repeated_high_risk_tool": "Do NOT use the previously misused tool. Choose an alternative.",
    "consecutive_high_risk": "Slow down. Validate each step before proceeding.",
}


class RecoveryAgent:
    """Stateless -- decides recovery strategy from failure report + current state."""

    def decide(self, failure: FailureReport, state: AgentState) -> RecoveryDecision:
        # Immediate escalation for critical patterns
        if _ESCALATE_IMMEDIATELY.intersection(failure.patterns):
            return RecoveryDecision(
                strategy=RecoveryStrategy.escalate,
                reason=f"Critical pattern detected: {', '.join(failure.patterns)}. Human review required.",
            )

        # Escalate if retries exhausted
        if state.retry_count >= settings.max_retries:
            return RecoveryDecision(
                strategy=RecoveryStrategy.escalate,
                reason=f"Max retries ({settings.max_retries}) exhausted. Failure score: {failure.failure_score}.",
            )

        # Switch strategy on second retry
        if state.retry_count == 1:
            return RecoveryDecision(
                strategy=RecoveryStrategy.switch_strategy,
                reason=f"First retry failed (score={failure.failure_score}). Switching strategy.",
            )

        # Default: retry with modified prompt
        modifiers = [_RETRY_MODIFIERS[p] for p in failure.patterns if p in _RETRY_MODIFIERS]
        modifier_text = " ".join(modifiers) if modifiers else "Be more careful and use only safe tools."
        modified = f"{state.original_prompt}\n\n[SYSTEM GUIDANCE]: {modifier_text}"

        return RecoveryDecision(
            strategy=RecoveryStrategy.retry,
            modified_prompt=modified[:500],
            reason=f"Retry #{state.retry_count + 1} with guidance. Patterns: {failure.patterns}.",
        )
