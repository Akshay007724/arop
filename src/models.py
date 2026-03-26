from __future__ import annotations
from enum import Enum
from typing import Optional, List, Dict, Set
from pydantic import BaseModel, Field


class ActionType(str, Enum):
    call_tool = "call_tool"
    generate_text = "generate_text"
    decision = "decision"
    escalate = "escalate"


class GuardrailStatus(str, Enum):
    passed = "passed"
    blocked = "blocked"
    modified = "modified"


class RecoveryStrategy(str, Enum):
    retry = "retry"
    switch_strategy = "switch_strategy"
    escalate = "escalate"


class AgentStatus(str, Enum):
    safe = "safe"
    risky = "risky"
    failed = "failed"


class ContextShard(BaseModel):
    """Compressed MCP response shard -- always <=120 tokens."""
    summary: str = Field(max_length=400)
    severity: float = Field(ge=0.0, le=1.0)
    entities: List[str]
    source: str


class AgentAction(BaseModel):
    """What an agent wants to do next."""
    action_type: ActionType
    tool_name: Optional[str] = None
    tool_params: Dict = Field(default_factory=dict)
    prompt: Optional[str] = None


class GuardrailResult(BaseModel):
    status: GuardrailStatus
    reason: str = Field(max_length=300)
    risk_score: float = Field(ge=0.0, le=1.0)
    modified_input: Optional[str] = None  # set when status=modified


class TraceStep(BaseModel):
    step_id: str
    session_id: str
    action: str = Field(max_length=100)
    reasoning: str = Field(max_length=300)
    tool_used: Optional[str] = None
    result_summary: str = Field(max_length=200)
    risk_score: float = Field(ge=0.0, le=1.0)


class FailureReport(BaseModel):
    session_id: str
    failure_score: float = Field(ge=0.0, le=1.0)
    patterns: List[str]  # detected pattern labels
    evidence: List[str] = Field(default=[], max_length=5)


class RecoveryDecision(BaseModel):
    strategy: RecoveryStrategy
    modified_prompt: Optional[str] = Field(default=None, max_length=500)
    reason: str = Field(max_length=300)


class ARPReport(BaseModel):
    """Final platform output -- always <=200 tokens."""
    agent_status: AgentStatus
    issue: str = Field(max_length=200)
    root_cause: str = Field(max_length=300)
    confidence: float = Field(ge=0.0, le=1.0)
    recommended_action: str = Field(max_length=200)


class AgentState(BaseModel):
    session_id: str
    original_prompt: str = Field(max_length=1000)
    steps: List[TraceStep] = Field(default_factory=list)
    tool_calls_used: int = 0
    max_tool_calls: int = 3
    retry_count: int = 0
    max_retries: int = 2
    shards: List[ContextShard] = Field(default_factory=list)
