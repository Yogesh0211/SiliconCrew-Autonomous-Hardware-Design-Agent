#!/usr/bin/env python3
"""Case study: one VerilogEval design taken to GDS by the reference RTL and by SiliconCrew.

  python case_study.py ref     # reference RTL -> full ORFS flow (GDS), STA, gate-level hidden test
  python case_study.py agent   # SiliconCrew (headless LLM agent) from the spec alone -> GDS
  python case_study.py grade   # hidden testbench on both RTL and both gate netlists, collect metrics

Same physical targets for both: sky130hd, 10 ns clock, ORFS defaults (utilization 40%).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mcp_client import SCClient, try_json  # noqa: E402
from problems import Problem, grade  # noqa: E402
import agent as ag  # noqa: E402

REPO = HERE.parents[1]
VE = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(os.environ.get("VERILOG_EVAL_DATASET", str(REPO / "Test_VerilogEval" / "dataset_spec-to-rtl")))
PID = "Prob144_conwaylife"
CLOCK_NS = float(os.environ.get("CASE_CLOCK_NS", "10"))
_SUF = "" if CLOCK_NS == 10.0 else f"_{str(CLOCK_NS).replace('.', 'p')}ns"
REF_SESSION = "case_conwaylife_reference" + _SUF
AGENT_SESSION = "case_conwaylife_siliconcrew" + _SUF

PROBLEM = Problem(
    suite="verilogeval", pid=PID, top_module="TopModule",
    spec_text=(VE / f"{PID}_prompt.txt").read_text().strip() if VE.exists() else "",
    ref_files=[str(VE / f"{PID}_ref.sv")], tb_files=[str(VE / f"{PID}_test.sv")],
    is_sequential=True,
)

OUT = REPO / "Test_results_VerilogEval" / ("case_conwaylife" + _SUF)

AGENT_PROMPT = """You are designing a chip block end to end. Work fully autonomously; nobody will answer
questions. Use ONLY the siliconcrew-local MCP tools.

SiliconCrew session to use: `{session}` (already created). Pass session_id="{session}" on every call.

## Specification
-----8<-----
{spec}
-----8<-----

## Physical targets (same as the reference implementation you are compared against)
- Platform sky130hd (SkyWater 130 nm), clock port `clk`, target clock period {clock} ns.
- Take the design all the way to a routed GDSII layout (start_synthesis with max_stage="finish").

## Hard requirements
- The top module MUST be named `TopModule` with exactly the ports the specification gives.
  An external hidden testbench will instantiate it.
- Write synthesizable SystemVerilog-2012 that Icarus Verilog (iverilog -g2012) accepts.
- Put all design RTL in `TopModule.sv`; testbenches in separate files ending in `_tb.sv`.

## Flow to follow (SiliconCrew full flow)
1. write_spec for TopModule (ports, behaviour, clock target).
2. write_file the RTL; linter_tool; fix every error.
3. Self-checking testbench with a clear PASS/FAIL; run_simulation; debug with waveform_tool until it passes.
   Check the corner cases the spec calls out (the wrap-around neighbours, load).
4. start_synthesis(platform="sky130hd", clock_period_ns={clock}, max_stage="finish", top_module="TopModule"),
   poll get_synthesis_status until completed or failed. If a physical stage fails or timing is not met,
   diagnose (read_stage_report, run_sta, search_logs_tool) and fix (retry_pd or RTL change), then re-run.
5. Sign-off: run_sta on the final run, and a gate-level simulation of the final netlist
   (run_simulation mode="post_synth") with your testbench.
6. get_design_report, then write_report_note (kind="summary") with what was built, what is proven, what is not.
7. Finish with a short summary: final RTL file, self-test verdict, final run id, area, cell count, WNS.
"""


def sc() -> SCClient:
    return SCClient()


def ensure_session(c: SCClient, sid: str):
    c.call("delete_session_tool", {"session_id": sid}) if False else None
    r = c.call("create_session_tool", {"session_name": sid})
    return r


def wait_run(c: SCClient, sid: str, rid: str, timeout=5400) -> dict:
    t0 = time.time(); met = {}
    while time.time() - t0 < timeout:
        met = try_json(c.call("get_synthesis_metrics", {"session_id": sid, "run_id": rid})) or {}
        if met.get("run_status") in ("completed", "failed"):
            break
        time.sleep(15)
    met["_wall_sec"] = round(time.time() - t0, 1)
    return met


def cmd_ref():
    OUT.mkdir(parents=True, exist_ok=True)
    c = sc()
    print(ensure_session(c, REF_SESSION)[:300])
    src = Path(PROBLEM.ref_files[0]).read_text()
    src = re.sub(r"\bmodule\s+RefModule\b", "module TopModule", src)
    print(c.call("write_file", {"session_id": REF_SESSION, "filename": "TopModule.sv", "content": src})[:200])
    start = try_json(c.call("start_synthesis", {
        "session_id": REF_SESSION, "verilog_files": ["TopModule.sv"], "top_module": "TopModule",
        "platform": "sky130hd", "clock_period_ns": CLOCK_NS, "max_stage": "finish"})) or {}
    print("start:", json.dumps(start)[:500])
    rid = start.get("run_id")
    met = wait_run(c, REF_SESSION, rid)
    (OUT / "reference_metrics.json").write_text(json.dumps(met, indent=1))
    print("status", met.get("run_status"), "wall", met.get("_wall_sec"))
    sta = c.call("run_sta", {"session_id": REF_SESSION, "run_id": rid})
    (OUT / "reference_sta.txt").write_text(sta)
    rep = c.call("get_design_report", {"session_id": REF_SESSION})
    (OUT / "reference_design_report.txt").write_text(rep)
    c.close()


def cmd_agent():
    OUT.mkdir(parents=True, exist_ok=True)
    c = sc()
    print(ensure_session(c, AGENT_SESSION)[:300])
    c.close()
    prompt = AGENT_PROMPT.format(session=AGENT_SESSION, spec=PROBLEM.spec_text, clock=CLOCK_NS)
    ag.build_prompt = lambda p, s: prompt  # reuse the sandboxed runner with this prompt
    summ = ag.run_agent(PROBLEM, AGENT_SESSION, OUT / "agent", "sonnet", timeout_sec=5400)
    (OUT / "agent_summary.json").write_text(json.dumps(summ, indent=1, default=str))
    print(json.dumps({k: summ.get(k) for k in ("cost_usd", "num_turns", "wall_sec", "agent_timeout", "exit_code")}, default=str))


def cmd_grade():
    res = {}
    ws = REPO / "workspace"
    # RTL-level hidden test
    ref_rtl = ws / REF_SESSION / "TopModule.sv"
    ag_rtl = ws / AGENT_SESSION / "TopModule.sv"
    for name, f in (("reference_rtl", ref_rtl), ("siliconcrew_rtl", ag_rtl)):
        g = grade(PROBLEM, [f], "iverilog-2012", keep_dir=OUT / f"grade_{name}")
        res[name] = {k: g.get(k) for k in ("pass", "fail_reason", "mismatches", "samples")} | {"tail": (g.get("sim_out") or "")[-600:]}
    (OUT / "grades.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str)[:3000])


if __name__ == "__main__":
    {"ref": cmd_ref, "agent": cmd_agent, "grade": cmd_grade}[sys.argv[1]]()
