"""Tiny synchronous wrapper around the siliconcrew-local MCP server (stdio).

The harness uses the SAME tools the agent uses, so reference synthesis and
grading-side synthesis go through SiliconCrew's own backend.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import threading
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

REPO = Path(__file__).resolve().parents[2]
PY = REPO / ".venv" / "bin" / "python"
SERVER = REPO / "mcp_server.py"


class SCClient:
    """Run one MCP session on a background event loop; call tools synchronously."""

    def __init__(self):
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()
        self._ready = asyncio.run_coroutine_threadsafe(self._open(), self._loop).result(120)

    async def _open(self):
        params = StdioServerParameters(command=str(PY), args=[str(SERVER)], cwd=str(REPO), env=dict(os.environ))
        self._cm = stdio_client(params)
        read, write = await self._cm.__aenter__()
        self._scm = ClientSession(read, write)
        self.session = await self._scm.__aenter__()
        await self.session.initialize()
        return True

    def call(self, name: str, args: dict | None = None, timeout: float = 900) -> str:
        async def _c():
            res = await self.session.call_tool(name, args or {})
            return "\n".join(getattr(c, "text", "") for c in res.content)
        return asyncio.run_coroutine_threadsafe(_c(), self._loop).result(timeout)

    def close(self):
        async def _x():
            try:
                await self._scm.__aexit__(None, None, None)
                await self._cm.__aexit__(None, None, None)
            except Exception:
                pass
        try:
            asyncio.run_coroutine_threadsafe(_x(), self._loop).result(30)
        except Exception:
            pass
        self._loop.call_soon_threadsafe(self._loop.stop)


def parse_run_id(text: str) -> str | None:
    m = re.search(r"run_id[\"'`:\s=]+([A-Za-z0-9_\-]+)", text)
    if m:
        return m.group(1)
    m = re.search(r"(synth_\d+)", text)
    return m.group(1) if m else None


def try_json(text: str):
    try:
        return json.loads(text)
    except Exception:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                return None
    return None
