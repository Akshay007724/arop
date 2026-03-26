"""
Trace Collector -- async SQLite-backed step store.
One table: trace_steps. Queries always scoped to session_id.
"""
from __future__ import annotations
from typing import List, Dict, Any
import aiosqlite
from src.models import TraceStep


class TraceCollector:
    def __init__(self, db_path: str = "/data/arop.db"):
        self._db_path = db_path

    async def _ensure_table(self, db: aiosqlite.Connection) -> None:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS trace_steps (
                step_id     TEXT NOT NULL,
                session_id  TEXT NOT NULL,
                action      TEXT,
                reasoning   TEXT,
                tool_used   TEXT,
                result_summary TEXT,
                risk_score  REAL,
                created_at  REAL DEFAULT (unixepoch('now'))
            )
        """)
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_session ON trace_steps(session_id, created_at)"
        )
        await db.commit()

    async def record_step(self, step: TraceStep) -> None:
        async with aiosqlite.connect(self._db_path) as db:
            await self._ensure_table(db)
            await db.execute(
                "INSERT INTO trace_steps VALUES (?,?,?,?,?,?,?,unixepoch('now'))",
                (step.step_id, step.session_id, step.action, step.reasoning,
                 step.tool_used, step.result_summary, step.risk_score),
            )
            await db.commit()

    async def get_recent_steps(self, session_id: str, n: int = 10) -> List[TraceStep]:
        async with aiosqlite.connect(self._db_path) as db:
            await self._ensure_table(db)
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """SELECT * FROM trace_steps WHERE session_id=?
                   ORDER BY created_at DESC LIMIT ?""",
                (session_id, n),
            ) as cur:
                rows = await cur.fetchall()
        return [
            TraceStep(
                step_id=r["step_id"], session_id=r["session_id"],
                action=r["action"] or "", reasoning=r["reasoning"] or "",
                tool_used=r["tool_used"], result_summary=r["result_summary"] or "",
                risk_score=r["risk_score"] or 0.0,
            )
            for r in reversed(rows)
        ]

    async def get_session_summary(self, session_id: str) -> Dict[str, Any]:
        """Returns compressed summary (not raw rows)."""
        async with aiosqlite.connect(self._db_path) as db:
            await self._ensure_table(db)
            async with db.execute(
                """SELECT COUNT(*) as cnt, MAX(risk_score) as max_risk,
                          AVG(risk_score) as avg_risk
                   FROM trace_steps WHERE session_id=?""",
                (session_id,),
            ) as cur:
                row = await cur.fetchone()
        return {
            "steps": row[0],
            "max_risk": round(row[1] or 0.0, 3),
            "avg_risk": round(row[2] or 0.0, 3),
        }
