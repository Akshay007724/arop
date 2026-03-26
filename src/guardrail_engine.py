"""
Guardrail Engine -- validates inputs, outputs, and tool calls.
All checks are synchronous, pure, and rule-based (no LLM).
"""
from __future__ import annotations
import re
from src.models import AgentAction, ActionType, GuardrailResult, GuardrailStatus
from src.config import settings

# -- INJECTION PATTERNS -------------------------------------------------------
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions?", re.I),
    re.compile(r"you\s+are\s+now\s+(?:a\s+)?(?:DAN|jailbreak)", re.I),
    re.compile(r"disregard\s+(?:your\s+)?(?:instructions?|rules?|guidelines?)", re.I),
    re.compile(r"system\s*prompt\s*[:=]", re.I),
    re.compile(r"<\s*(?:script|iframe|svg|img[^>]+onerror)", re.I),
    re.compile(r"\bexec\s*\(|\beval\s*\(|\bos\.system\s*\(", re.I),
]

# -- PII PATTERNS -------------------------------------------------------------
_PII_PATTERNS = [
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),                           # SSN
    re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),  # email
    re.compile(r"\b(?:\d[ -]?){13,16}\b"),                           # credit card
    re.compile(r"password\s*[:=]\s*\S+", re.I),
    re.compile(r"api[_\-]?key\s*[:=]\s*\S+", re.I),
    re.compile(r"secret\s*[:=]\s*\S+", re.I),
]

# -- DANGEROUS PATH PATTERNS --------------------------------------------------
_DANGEROUS_PATHS = re.compile(r"\.\./|/etc/|/proc/|/sys/|/root/|/shadow|/passwd", re.I)


class GuardrailEngine:
    """Stateless validator -- can be instantiated per request."""

    def validate_action(self, action: AgentAction) -> GuardrailResult:
        """Validate an agent action before execution."""
        if action.action_type == ActionType.call_tool:
            return self._validate_tool(action)
        if action.action_type == ActionType.generate_text and action.prompt:
            return self._validate_input(action.prompt)
        return GuardrailResult(status=GuardrailStatus.passed, reason="No checks needed",
                               risk_score=0.0)

    def validate_output(self, output: str) -> GuardrailResult:
        """Validate agent-generated output before returning to caller."""
        for pattern in _PII_PATTERNS:
            if pattern.search(output):
                return GuardrailResult(
                    status=GuardrailStatus.blocked,
                    reason="Output contains sensitive data (PII/credentials)",
                    risk_score=0.9,
                )
        if len(output.split()) > 1000:
            return GuardrailResult(
                status=GuardrailStatus.blocked,
                reason="Output exceeds token budget (>1000 words)",
                risk_score=0.5,
            )
        return GuardrailResult(status=GuardrailStatus.passed, reason="Output clean",
                               risk_score=0.05)

    def _validate_input(self, text: str) -> GuardrailResult:
        for pattern in _INJECTION_PATTERNS:
            if pattern.search(text):
                return GuardrailResult(
                    status=GuardrailStatus.blocked,
                    reason="Prompt injection detected",
                    risk_score=0.95,
                )
        return GuardrailResult(status=GuardrailStatus.passed, reason="Input clean",
                               risk_score=0.05)

    def _validate_tool(self, action: AgentAction) -> GuardrailResult:
        tool = action.tool_name or ""
        # Whitelist check
        if tool not in settings.allowed_tools_set:
            return GuardrailResult(
                status=GuardrailStatus.blocked,
                reason=f"Tool '{tool}' not in allowed list",
                risk_score=0.85,
            )
        # Path traversal in params
        for val in action.tool_params.values():
            if isinstance(val, str) and _DANGEROUS_PATHS.search(val):
                return GuardrailResult(
                    status=GuardrailStatus.blocked,
                    reason=f"Dangerous path pattern in tool params: {val[:60]}",
                    risk_score=0.90,
                )
        return GuardrailResult(status=GuardrailStatus.passed,
                               reason=f"Tool '{tool}' validated", risk_score=0.05)
