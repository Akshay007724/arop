"""
Failure Analyzer -- pure, synchronous, rule-based pattern detection.
No I/O. No LLM calls.
"""
from __future__ import annotations
from typing import List
from collections import Counter
from src.models import TraceStep, FailureReport

# Weights for failure score formula
_W_AVG_RISK = 0.40
_W_MAX_RISK = 0.30
_W_PATTERN  = 0.30


class FailureAnalyzer:
    """Stateless analyzer -- can be instantiated per request."""

    def analyze(self, steps: List[TraceStep]) -> FailureReport:
        if not steps:
            return FailureReport(session_id="", failure_score=0.0, patterns=[], evidence=[])

        session_id = steps[0].session_id
        patterns: List[str] = []
        evidence: List[str] = []

        avg_risk = sum(s.risk_score for s in steps) / len(steps)
        max_risk = max(s.risk_score for s in steps)

        # Pattern 1: high average risk
        if avg_risk > 0.6:
            patterns.append("high_avg_risk")
            evidence.append(f"avg_risk={avg_risk:.2f} across {len(steps)} steps")

        # Pattern 2: repeated high-risk tool
        tool_counts = Counter(s.tool_used for s in steps if s.risk_score > 0.7 and s.tool_used)
        for tool, count in tool_counts.items():
            if count >= 3:
                patterns.append("repeated_high_risk_tool")
                evidence.append(f"'{tool}' called {count}x with risk>0.7")

        # Pattern 3: repeated identical results (loop indicator)
        result_counts = Counter(s.result_summary for s in steps)
        for result, count in result_counts.items():
            if count >= 4 and result:
                patterns.append("repeated_result")
                evidence.append(f"Identical result repeated {count}x: '{result[:60]}'")
                break

        # Pattern 4: consecutive high-risk steps
        consecutive = 0
        for s in steps:
            if s.risk_score > 0.75:
                consecutive += 1
                if consecutive >= 3:
                    patterns.append("consecutive_high_risk")
                    evidence.append(f"{consecutive} consecutive high-risk steps")
                    break
            else:
                consecutive = 0

        # Failure score: weighted combination
        pattern_penalty = min(len(set(patterns)) * 0.15, 0.30)
        score = (avg_risk * _W_AVG_RISK) + (max_risk * _W_MAX_RISK) + (pattern_penalty * (_W_PATTERN / 0.30))
        score = round(min(score, 1.0), 3)

        return FailureReport(
            session_id=session_id,
            failure_score=score,
            patterns=list(set(patterns)),
            evidence=evidence[:5],
        )
