"""Structured JSONL execution-trace logger.

Every tool call the agent makes lands in logs/run-<timestamp>.jsonl as one
line per event. This file IS the "execution logs" deliverable (#3) —
judges can grep it to verify the agent actually hit each API.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"


@dataclass
class RunLogger:
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    started_at: float = field(default_factory=time.time)
    path: Path = field(init=False)
    _step: int = 0

    def __post_init__(self) -> None:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y%m%d-%H%M%S", time.localtime(self.started_at))
        self.path = LOG_DIR / f"run-{ts}-{self.run_id}.jsonl"
        self._write({"event": "run_start", "run_id": self.run_id})

    def _write(self, payload: dict[str, Any]) -> None:
        payload = {"ts": time.time(), "step": self._step, **payload}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, default=str) + "\n")

    def llm_turn(self, role: str, content: Any) -> None:
        self._step += 1
        self._write({"event": "llm_turn", "role": role, "content": content})

    def tool_call(self, tool: str, args: dict[str, Any]) -> int:
        self._step += 1
        step = self._step
        self._write({"event": "tool_call", "tool": tool, "args": args})
        return step

    def tool_result(
        self,
        tool: str,
        ok: bool,
        result: Any,
        latency_ms: float,
        call_step: int,
    ) -> None:
        self._step += 1
        self._write(
            {
                "event": "tool_result",
                "tool": tool,
                "ok": ok,
                "latency_ms": round(latency_ms, 2),
                "call_step": call_step,
                "result": result,
            }
        )

    def finish(self, summary: str) -> None:
        self._step += 1
        elapsed = time.time() - self.started_at
        self._write(
            {
                "event": "run_end",
                "elapsed_s": round(elapsed, 2),
                "summary": summary,
            }
        )
