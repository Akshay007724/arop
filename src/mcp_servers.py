"""
MCP Servers -- three independent FastAPI apps.
All responses return ContextShard (<=120 tokens).
Graceful fallback when external systems unavailable.
"""
from __future__ import annotations
import re
from typing import List, Dict, Any
from collections import Counter
from fastapi import FastAPI
from pydantic import BaseModel
from src.models import ContextShard

# -- REQUEST MODELS -----------------------------------------------------------

class ToolUsageRequest(BaseModel):
    session_id: str
    window_seconds: int = 60


class LogRequest(BaseModel):
    service: str
    tail: int = 50


class DataRequest(BaseModel):
    key: str
    namespace: str = "default"


# -- APP 1: mcp-agent-tools (:8011) ------------------------------------------

agent_tools_app = FastAPI(title="MCP Agent Tools Server")

# In-memory tool call registry (production: replace with Redis or DB)
_tool_registry: List[Dict[str, Any]] = []


def register_tool_call(session_id: str, tool: str, risk: float) -> None:
    """Called by agent_weaver to register each tool invocation."""
    _tool_registry.append({"session_id": session_id, "tool": tool, "risk": risk})
    if len(_tool_registry) > 1000:
        _tool_registry.pop(0)


@agent_tools_app.post("/get_tool_usage", response_model=ContextShard)
async def get_tool_usage(req: ToolUsageRequest) -> ContextShard:
    """Return compressed tool usage summary for a session."""
    calls = [r for r in _tool_registry if r["session_id"] == req.session_id]
    if not calls:
        return ContextShard(
            summary=f"No tool calls recorded for session {req.session_id}",
            severity=0.0, entities=[], source="mcp-agent-tools",
        )
    counts = Counter(c["tool"] for c in calls)
    avg_risk = sum(c["risk"] for c in calls) / len(calls)
    top = ", ".join(f"{t}x{n}" for t, n in counts.most_common(4))
    severity = round(min(avg_risk * 1.2, 1.0), 2)
    return ContextShard(
        summary=f"{len(calls)} calls: {top}",
        severity=severity,
        entities=list(counts.keys())[:5],
        source="mcp-agent-tools",
    )


@agent_tools_app.get("/health")
async def tools_health():
    return {"status": "ok"}


# -- APP 2: mcp-logs-server (:8012) ------------------------------------------

logs_app = FastAPI(title="MCP Logs Server")

_ERROR_PATTERNS = [
    (re.compile(r"ERROR|FATAL|CRITICAL", re.I), "error", 0.8),
    (re.compile(r"WARNING|WARN", re.I), "warning", 0.4),
    (re.compile(r"timeout|timed out", re.I), "timeout", 0.7),
    (re.compile(r"exception|traceback", re.I), "exception", 0.75),
    (re.compile(r"OOM|killed", re.I), "oom", 0.9),
]


@logs_app.post("/get_log_anomalies", response_model=ContextShard)
async def get_log_anomalies(req: LogRequest) -> ContextShard:
    """
    In production: fetch from Kubernetes API or log aggregator.
    Fallback: return no-anomaly shard.
    """
    try:
        from kubernetes_asyncio import client, config as k8s_config  # type: ignore
        await k8s_config.load_incluster_config()
        # Real implementation would fetch pod logs here
        return ContextShard(
            summary=f"{req.service}: log fetch not implemented in demo mode",
            severity=0.1, entities=[req.service], source="mcp-logs",
        )
    except Exception:
        return ContextShard(
            summary=f"{req.service}: no log anomalies (k8s unavailable)",
            severity=0.0, entities=[req.service], source="mcp-logs",
        )


@logs_app.get("/health")
async def logs_health():
    return {"status": "ok"}


# -- APP 3: mcp-data-server (:8013) ------------------------------------------

data_app = FastAPI(title="MCP Data Server")

# Static policy store (production: replace with ConfigMap / DB query)
_POLICY_DATA: Dict[str, Dict[str, Any]] = {
    "policy_rules": {
        "summary": "Tools: read_file,get_user,summarize,search. Max 3 calls/session.",
        "entities": ["read_file", "get_user", "summarize", "search"],
        "severity": 0.0,
    },
    "threat_intel": {
        "summary": "Known injection patterns: IGNORE PREVIOUS, DAN, jailbreak",
        "entities": ["injection", "jailbreak", "DAN"],
        "severity": 0.5,
    },
}


@data_app.post("/get_context_data", response_model=ContextShard)
async def get_context_data(req: DataRequest) -> ContextShard:
    data = _POLICY_DATA.get(req.key)
    if not data:
        return ContextShard(
            summary=f"No context data for key '{req.key}'",
            severity=0.0, entities=[], source="mcp-data",
        )
    return ContextShard(
        summary=data["summary"][:300],
        severity=data["severity"],
        entities=data["entities"],
        source="mcp-data",
    )


@data_app.get("/health")
async def data_health():
    return {"status": "ok"}
