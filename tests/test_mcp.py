from __future__ import annotations
import pytest
from httpx import AsyncClient, ASGITransport
from src.mcp_servers import agent_tools_app, logs_app, data_app


@pytest.mark.asyncio
async def test_agent_tools_returns_shard():
    async with AsyncClient(transport=ASGITransport(app=agent_tools_app),
                           base_url="http://test") as client:
        resp = await client.post("/get_tool_usage", json={"session_id": "s1", "window_seconds": 60})
    assert resp.status_code == 200
    data = resp.json()
    assert "summary" in data and "severity" in data
    assert len(data["summary"].split()) < 120


@pytest.mark.asyncio
async def test_logs_returns_shard():
    async with AsyncClient(transport=ASGITransport(app=logs_app),
                           base_url="http://test") as client:
        resp = await client.post("/get_log_anomalies", json={"service": "agent-weaver", "tail": 50})
    assert resp.status_code == 200
    data = resp.json()
    assert "summary" in data


@pytest.mark.asyncio
async def test_data_returns_shard():
    async with AsyncClient(transport=ASGITransport(app=data_app),
                           base_url="http://test") as client:
        resp = await client.post("/get_context_data", json={"key": "policy_rules", "namespace": "default"})
    assert resp.status_code == 200
    data = resp.json()
    assert "entities" in data
