"""Drive one SiliconCrew design run with headless Claude Code.

Sandbox: the agent gets ONLY the siliconcrew-local MCP tools (no shell, no
file tools, no web), runs from an empty directory, and loads no user/project
settings. The MCP file tools are confined to the session workspace, so the
hidden testbench and reference RTL are unreachable.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_REPO = Path(__file__).resolve().parents[2]


def _mcp_cfg() -> Path:
    """Write an MCP config that points at this checkout's venv and server."""
    import json, tempfile
    py = _REPO / ".venv" / "bin" / "python"
    cfg = {"mcpServers": {"siliconcrew-local": {
        "type": "stdio",
        "command": str(py if py.exists() else Path(sys.executable)),
        "args": [str(_REPO / "mcp_server.py")], "env": {}}}}
    out = Path(tempfile.gettempdir()) / "sc_benchmark_mcp.json"
    out.write_text(json.dumps(cfg, indent=2))
    return out


MCP_CFG = _mcp_cfg()
WORKSPACE = REPO / "workspace"

sys.path.insert(0, str(REPO))


def architect_prompt() -> str:
    try:
        from src.utils.architect_prompt import load_with_provenance
        return load_with_provenance()[0]
    except Exception:
        return (REPO / "prompts" / "architect" / "architect_prompt_v3.md").read_text()


PROMPT_TEMPLATE = """You are being evaluated on a hardware-design benchmark problem. Work fully autonomously;
nobody will answer questions. Use ONLY the siliconcrew-local MCP tools.

SiliconCrew session to use: `{session_id}` (already created). Pass session_id="{session_id}" on every call.

## Problem specification
-----8<-----
{spec}
-----8<-----

## Hard requirements
- The top module MUST be named `{top}` with exactly the ports the specification gives
  (same names, directions and widths). An external hidden testbench will instantiate it.
- {lang_rule}
- Put all design RTL (including any submodules) in `{top}.{ext}`. Keep testbenches in separate files
  whose names end in `_tb.v` / `_tb.sv`.

## Flow to follow (SiliconCrew full flow)
1. write_spec for `{top}` (ports, behaviour, clock if any).
2. write_file the RTL.
3. linter_tool on the RTL; fix every error.
4. Write a self-checking testbench that prints a clear PASS/FAIL, run_simulation, and debug
   (waveform_tool / read logs) until it passes. Test the corner cases the spec calls out.
5. start_synthesis on the RTL only with platform="sky130hd", max_stage="synth",
   top_module="{top}" (constraints_mode="bypass" is fine if the design has no clock),
   then poll get_synthesis_status until completed or failed and read get_synthesis_metrics.
   If synthesis fails because of the RTL, fix it and re-verify.
6. Finish with a short summary: final RTL file, self-test verdict, synthesis verdict, area and cell count.
"""

VERILOGEVAL_LANG = ("Write synthesizable SystemVerilog-2012 that Icarus Verilog (iverilog -g2012) accepts. "
                    "Do not add a clock or reset the interface does not list.")
RTLLM_LANG = "Write synthesizable Verilog-2001/2005 that Icarus Verilog accepts."


def build_prompt(problem, session_id: str) -> str:
    vev = problem.suite == "verilogeval"
    return PROMPT_TEMPLATE.format(
        session_id=session_id, spec=problem.spec_text, top=problem.top_module,
        lang_rule=VERILOGEVAL_LANG if vev else RTLLM_LANG, ext="sv" if vev else "v",
    )


def claude_cmd(model: str) -> list[str]:
    claude = shutil.which("claude")
    if not claude:
        raise RuntimeError("claude CLI not found on PATH")
    return [
        claude, "-p",
        "--output-format", "stream-json", "--verbose",
        "--model", model,
        "--strict-mcp-config", "--mcp-config", str(MCP_CFG),
        "--tools", "",
        "--allowedTools", "mcp__siliconcrew-local",
        "--setting-sources", "",
        "--append-system-prompt", architect_prompt(),
    ]


def auth_ok() -> tuple[bool, str]:
    """Cheap check that headless claude is signed in (no model call)."""
    claude = shutil.which("claude")
    if not claude:
        return False, "claude CLI not found"
    try:
        r = subprocess.run([claude, "auth", "status"], capture_output=True, text=True, timeout=30)
        out = (r.stdout + r.stderr).strip()
        try:
            return bool(json.loads(out).get("loggedIn")), out
        except Exception:
            return r.returncode == 0 and "not logged in" not in out.lower(), out
    except Exception as e:
        return False, str(e)


def run_agent(problem, session_id: str, out_dir: Path, model: str, timeout_sec: int) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    cwd = out_dir / "agent_cwd"
    cwd.mkdir(exist_ok=True)
    prompt = build_prompt(problem, session_id)
    (out_dir / "prompt.txt").write_text(prompt)
    events_path = out_dir / "agent_events.jsonl"
    stderr_path = out_dir / "agent_stderr.log"
    started = time.time()
    timed_out = False
    with open(events_path, "w") as ev, open(stderr_path, "w") as er:
        proc = subprocess.Popen(claude_cmd(model), cwd=cwd, stdin=subprocess.PIPE, stdout=ev, stderr=er,
                                text=True, start_new_session=True, env=dict(os.environ))
        proc.stdin.write(prompt)
        proc.stdin.close()
        try:
            proc.wait(timeout=timeout_sec)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(20)
            except Exception:
                os.killpg(proc.pid, signal.SIGKILL)
    wall = time.time() - started
    summary = parse_stream(events_path)
    summary.update({"exit_code": proc.returncode, "agent_timeout": timed_out, "wall_sec": round(wall, 1)})
    return summary


def parse_stream(events_path: Path) -> dict:
    s = {"num_turns": None, "cost_usd": None, "input_tokens": 0, "output_tokens": 0,
         "cache_read_tokens": 0, "cache_write_tokens": 0, "result_text": "", "is_error": None,
         "tool_calls": {}, "model_used": None, "auth_error": False}
    if not events_path.exists():
        return s
    for line in events_path.read_text(errors="replace").splitlines():
        try:
            o = json.loads(line)
        except Exception:
            continue
        t = o.get("type")
        if t == "assistant":
            msg = o.get("message") or {}
            s["model_used"] = s["model_used"] or msg.get("model")
            for c in msg.get("content") or []:
                if c.get("type") == "tool_use":
                    n = c.get("name", "").replace("mcp__siliconcrew-local__", "")
                    s["tool_calls"][n] = s["tool_calls"].get(n, 0) + 1
        elif t == "result":
            s["num_turns"] = o.get("num_turns")
            s["cost_usd"] = o.get("total_cost_usd")
            s["is_error"] = o.get("is_error")
            s["result_text"] = (o.get("result") or "")[-4000:]
            u = o.get("usage") or {}
            s["input_tokens"] = u.get("input_tokens", 0)
            s["output_tokens"] = u.get("output_tokens", 0)
            s["cache_read_tokens"] = u.get("cache_read_input_tokens", 0)
            s["cache_write_tokens"] = u.get("cache_creation_input_tokens", 0)
            if re.search(r"not logged in|/login", s["result_text"], re.I):
                s["auth_error"] = True
    return s


# --------------------------------------------------------------------------
# reading the SiliconCrew workspace after a run
# --------------------------------------------------------------------------

def workspace_dir(session_id: str) -> Path:
    return WORKSPACE / session_id


def _defines(path: Path) -> list[str]:
    src = re.sub(r"/\*.*?\*/", "", path.read_text(errors="replace"), flags=re.S)
    src = re.sub(r"//[^\n]*", "", src)
    return re.findall(r"^\s*module\s+([A-Za-z_][A-Za-z0-9_$]*)", src, flags=re.M)


def design_files(session_id: str, top: str) -> list[Path]:
    """The RTL the agent produced: manifest 'rtl' role first, else heuristics."""
    ws = workspace_dir(session_id)
    if not ws.exists():
        return []
    cands = []
    man = ws / "manifest.json"
    if man.exists():
        try:
            m = json.loads(man.read_text())
            cands = [ws / f["path"] for f in m.get("files", []) if f.get("role") == "rtl" and (ws / f["path"]).exists()]
        except Exception:
            cands = []
    if not cands:
        cands = [p for p in ws.glob("*.*v") if p.suffix in (".v", ".sv")]
    rtl = []
    for p in cands:
        n = p.name.lower()
        if re.search(r"(_tb|tb_|test|bench)", n):
            continue
        mods = _defines(p)
        if not mods:
            continue
        rtl.append(p)
    # Keep only files contributing modules, and make sure the top is in there.
    if not any(top in _defines(p) for p in rtl):
        extra = [p for p in ws.glob("*.*v") if top in _defines(p)]
        rtl += [p for p in extra if p not in rtl]
    # Drop duplicate definitions of the top (stale copies): keep the newest.
    tops = [p for p in rtl if top in _defines(p)]
    if len(tops) > 1:
        newest = max(tops, key=lambda p: p.stat().st_mtime)
        rtl = [p for p in rtl if p not in tops or p == newest]
    return rtl


def flow_metrics(session_id: str) -> dict:
    """Debug-loop statistics from SiliconCrew's own activity log."""
    ws = workspace_dir(session_id)
    ev = ws / "attempt_events.jsonl"
    out = {"lint_runs": 0, "lint_fail": 0, "sim_runs": 0, "sim_fail": 0, "sim_pass": 0,
           "rtl_writes": 0, "rtl_writes_after_verify": 0, "tb_writes_after_verify": 0, "waveform_calls": 0, "skill_reads": 0,
           "synth_runs": 0, "synth_completed": 0, "synth_failed": 0, "last_sim_status": None,
           "first_sim_passed": None, "tool_errors": 0}
    if not ev.exists():
        return out
    verify_started = False
    for line in ev.read_text(errors="replace").splitlines():
        try:
            o = json.loads(line)
        except Exception:
            continue
        et, tool = o.get("event_type"), o.get("tool")
        res = str(o.get("result") or "")
        if et == "tool_result" and o.get("status") == "error" and tool != "synthesis_run":
            out["tool_errors"] += 1
        if et != "tool_result":
            continue
        if tool in ("write_file", "edit_file"):
            args = o.get("arguments") or {}
            fn = str(args.get("filename") or args.get("path") or args.get("file_path") or "")
            if fn.endswith((".v", ".sv")) and not re.search(r"(_tb|tb_|test|bench)", fn.lower()):
                out["rtl_writes"] += 1
                if verify_started:
                    out["rtl_writes_after_verify"] += 1
            elif fn.endswith((".v", ".sv")) and verify_started:
                # The agent changed its own testbench after a result: either a real
                # testbench bug, or bending the test to fit the RTL.
                out["tb_writes_after_verify"] += 1
        elif tool == "linter_tool":
            verify_started = True
            out["lint_runs"] += 1
            if not re.search(r"lint clean|lint passed", res, re.I):
                out["lint_fail"] += 1
        elif tool in ("run_simulation", "cocotb_tool"):
            verify_started = True
            out["sim_runs"] += 1
            m = re.search(r'"status":\s*"(\w+)"', res)
            st = m.group(1) if m else ("passed" if re.search(r"pass", res, re.I) and not re.search(r"fail", res, re.I) else "failed")
            if out["first_sim_passed"] is None:
                out["first_sim_passed"] = st == "passed"
            out["last_sim_status"] = st
            if st == "passed":
                out["sim_pass"] += 1
            else:
                out["sim_fail"] += 1
        elif tool == "waveform_tool":
            out["waveform_calls"] += 1
        elif tool == "read_skill":
            out["skill_reads"] += 1
        elif tool == "start_synthesis":
            out["synth_runs"] += 1
        elif tool == "synthesis_run":
            if o.get("status") == "success":
                out["synth_completed"] += 1
            else:
                out["synth_failed"] += 1
    # One "debug iteration" = one RTL rewrite made in response to a verification result.
    out["debug_iterations"] = out["rtl_writes_after_verify"]
    return out


def latest_synth_metrics(session_id: str) -> dict | None:
    """Area / cells of the newest completed synthesis run in the workspace."""
    ws = workspace_dir(session_id) / "synth_runs"
    if not ws.exists():
        return None
    runs = sorted(ws.glob("synth_*"), key=lambda p: p.name, reverse=True)
    for r in runs:
        meta = r / "run_meta.json"
        try:
            m = json.loads(meta.read_text())
        except Exception:
            continue
        if str(m.get("status")) == "completed":
            return {"run_id": r.name, **_area_from_reports(r)}
    return None


def _area_from_reports(run_dir: Path) -> dict:
    area = cells = None
    for rep in run_dir.rglob("synth_stat.txt"):
        txt = rep.read_text(errors="replace")
        m = re.search(r"Chip area for (?:top )?module.*?:\s*([\d.]+)", txt)
        if m:
            area = float(m.group(1))
        m = re.findall(r"Number of cells:\s*(\d+)", txt) or re.findall(r"^\s*(\d+)\s+[\d.]+\s+cells\s*$", txt, re.M)
        if m:
            cells = int(m[-1]) if len(m) == 1 else int(m[0])
        break
    return {"area_um2": area, "cell_count": cells}


def run_oracle(problem, session_id: str, out_dir: Path, client) -> dict:
    """Zero-cost plumbing test: write the REFERENCE RTL into the session as if an
    agent had produced it, then lint + synthesize through the same tools. A
    harness that is wired correctly must grade every oracle run as a pass."""
    from problems import reference_rtl
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = "sv" if problem.suite == "verilogeval" else "v"
    src = "\n".join(f.read_text(errors="replace") for f in reference_rtl(problem, out_dir / "oracle_src"))
    fn = f"{problem.top_module}.{ext}"
    client.call("write_file", {"session_id": session_id, "filename": fn, "content": src})
    client.call("linter_tool", {"session_id": session_id, "verilog_files": [fn]})
    t0 = time.time()
    return {"exit_code": 0, "agent_timeout": False, "wall_sec": round(time.time() - t0, 1), "num_turns": 0,
            "cost_usd": 0.0, "input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0,
            "cache_write_tokens": 0, "result_text": "oracle", "is_error": False, "tool_calls": {},
            "model_used": "oracle", "auth_error": False}
