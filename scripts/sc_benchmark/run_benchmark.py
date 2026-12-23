#!/usr/bin/env python3
"""Run SiliconCrew's full flow (spec -> RTL -> verify/debug -> synthesis) on a
benchmark and grade every answer against the benchmark's hidden testbench.

Usage (from the repo root, in a terminal where `claude` is signed in):

  .venv/bin/python scripts/sc_benchmark/run_benchmark.py --suite rtllm --pilot 2
  .venv/bin/python scripts/sc_benchmark/run_benchmark.py --suite verilogeval --ids Prob001_zero,Prob050_kmap1
  .venv/bin/python scripts/sc_benchmark/run_benchmark.py --suite rtllm --all --parallel 3

Per problem it writes Test_results_<suite>/<run_tag>/<pid>/result.json (plus the
prompt, the agent's event stream, the final RTL and grading logs), and
appends one row to Test_results_<suite>/<run_tag>/results.jsonl. `--resume`
skips problems that already have a result.json.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
REPO = HERE.parents[1]

from problems import load_suite, calibrate_grader, grade, reference_rtl, size_from_cells  # noqa: E402
from agent import run_agent, run_oracle, design_files, flow_metrics, auth_ok  # noqa: E402
from mcp_client import SCClient  # noqa: E402
from ppa import synth_and_time, align_parameters  # noqa: E402

RESULTS_DIR = {"rtllm": REPO / "Test_results_RTLLM2.0", "verilogeval": REPO / "Test_results_VerilogEval"}
_lock = threading.Lock()


def _sid(*parts) -> str:
    s = "_".join(parts).lower()
    return re.sub(r"[^a-z0-9_]+", "_", s)[:90]


def _load_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def reference_baseline(suite: str, problems, refresh=False) -> dict:
    """Grader calibration + reference PPA, cached per suite (no LLM involved)."""
    cache_path = RESULTS_DIR[suite] / "reference_baseline.json"
    cache = {} if refresh else _load_json(cache_path, {})
    todo = [p for p in problems if p.pid not in cache]
    if not todo:
        return cache
    print(f"[baseline] calibrating grader + reference PPA for {len(todo)} problems ...", flush=True)
    client = SCClient()
    try:
        for i, p in enumerate(todo, 1):
            scratch = Path(tempfile.mkdtemp(prefix="refcal_"))
            cal = calibrate_grader(p, scratch)
            entry = {"grader": cal}
            try:
                sid = _sid("ref", suite, p.pid)
                client.call("create_session_tool", {"session_name": sid})
                refs = reference_rtl(p, scratch / "ppa")
                entry["ppa"] = synth_and_time(client, sid, refs, p.top_module, p.is_sequential)
            except Exception as e:
                entry["ppa"] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
            cache[p.pid] = entry
            print(f"[baseline] {i}/{len(todo)} {p.pid}: grader={cal['mode']} "
                  f"ref_cells={entry['ppa'].get('cell_count')}", flush=True)
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(cache, indent=1))
            shutil.rmtree(scratch, ignore_errors=True)
    finally:
        client.close()
    return cache


def pick(problems, args, baseline):
    usable = [p for p in problems if baseline.get(p.pid, {}).get("grader", {}).get("valid")]
    if args.ids:
        want = {x.strip() for x in args.ids.split(",") if x.strip()}
        return [p for p in problems if p.pid in want]
    if args.pilot:
        rng = random.Random(args.seed)
        by_cat = {}
        for p in usable:
            by_cat.setdefault(p.category, []).append(p)
        chosen = []
        for cat in sorted(by_cat):
            items = sorted(by_cat[cat], key=lambda p: p.pid)
            rng.shuffle(items)
            chosen += items[: args.pilot]
        return chosen
    if args.all:
        return usable[: args.limit] if args.limit else usable
    return usable[: (args.limit or 1)]


def run_one(p, suite, run_dir: Path, args, baseline) -> dict:
    pdir = run_dir / p.pid
    if args.resume and (pdir / "result.json").exists():
        return _load_json(pdir / "result.json", {})
    pdir.mkdir(parents=True, exist_ok=True)
    base = baseline.get(p.pid, {})
    row = {"suite": suite, "pid": p.pid, "category": p.category, "size_loc": p.size,
           "multi_module": p.multi_module, "sequential": p.is_sequential, "spec_words": p.spec_words,
           "ref_loc": p.ref_loc, "group": p.group, "model": args.model, "run_tag": run_dir.name,
           "started": datetime.now().isoformat(timespec="seconds")}
    ref_ppa = base.get("ppa") or {}
    row["ref_cells"] = ref_ppa.get("cell_count")
    row["ref_area_um2"] = ref_ppa.get("area_um2")
    row["ref_fmax_mhz"] = ref_ppa.get("fmax_mhz")
    row["size"] = size_from_cells(row["ref_cells"]) or p.size
    row["grader_mode"] = (base.get("grader") or {}).get("mode") or "iverilog-2012"
    sid = _sid("bench", suite, p.pid, run_dir.name)
    t0 = time.time()
    client = SCClient()
    try:
        client.call("create_session_tool", {"session_name": sid})
        row["session_id"] = sid
        # ---- agent: spec -> RTL -> lint/sim/debug -> synthesis --------------
        if args.agent == "oracle":
            a = run_oracle(p, sid, pdir, client)
        else:
            a = run_agent(p, sid, pdir, args.model, args.timeout)
            # Infra guard: the MCP server sometimes fails to come up under load, and
            # the agent then sees no tools at all. That is not a design failure, so
            # retry (up to twice) instead of scoring it.
            for attempt in range(2):
                if a.get("tool_calls") or a.get("auth_error"):
                    break
                row["infra_retries"] = attempt + 1
                time.sleep(20)
                a = run_agent(p, sid, pdir, args.model, args.timeout)
            if not a.get("tool_calls") and not a.get("auth_error"):
                a["infra_no_tools"] = True
        row.update({f"agent_{k}": v for k, v in a.items() if k not in ("tool_calls", "result_text")})
        row["tool_calls"] = a.get("tool_calls")
        (pdir / "agent_final_message.txt").write_text(a.get("result_text") or "")
        fm = flow_metrics(sid)
        row.update(fm)
        row["agent_synth_success"] = fm["synth_completed"] > 0
        row["self_test_passed"] = fm["last_sim_status"] == "passed"
        # ---- grading against the hidden testbench --------------------------
        files = design_files(sid, p.top_module)
        fdir = pdir / "final_rtl"
        fdir.mkdir(exist_ok=True)
        for f in files:
            shutil.copy(f, fdir / f.name)
        row["rtl_files"] = [f.name for f in files]
        row["rtl_loc"] = sum(len([l for l in f.read_text(errors="replace").splitlines() if l.strip()]) for f in files)
        if not files:
            g = {"passed": False, "compile_ok": False, "fail_reason": "no_rtl_produced"}
        else:
            g = grade(p, files, row["grader_mode"])
        (pdir / "grade_compile.log").write_text(g.get("compile_log", ""))
        (pdir / "grade_sim.log").write_text(g.get("sim_log", ""))
        row.update({"pass": bool(g["passed"]), "compile_ok": g.get("compile_ok"), "fail_reason": g.get("fail_reason") or "",
                    "mismatches": g.get("mismatches"), "samples": g.get("samples")})
        # ---- PPA of the final RTL (same backend + settings as the reference)
        if files and g.get("compile_ok"):
            psid = _sid("ppa", suite, p.pid, run_dir.name)
            client.call("create_session_tool", {"session_name": psid})
            ppa_files, changed = align_parameters(files, [Path(x) for x in p.ref_files], pdir / "ppa_rtl")
            row["ppa_param_alignment"] = changed
            dp = synth_and_time(client, psid, ppa_files, p.top_module, p.is_sequential)
            row.update({"synth_ok": dp["ok"], "cells": dp["cell_count"], "area_um2": dp["area_um2"],
                        "fmax_mhz": dp["fmax_mhz"], "synth_error": dp.get("error")})
            if dp["ok"] and row["ref_area_um2"]:
                row["area_ratio"] = round(dp["area_um2"] / row["ref_area_um2"], 3) if dp["area_um2"] else None
            if dp.get("fmax_mhz") and row["ref_fmax_mhz"]:
                row["fmax_ratio"] = round(dp["fmax_mhz"] / row["ref_fmax_mhz"], 3)
        else:
            row["synth_ok"] = False
        row["status"] = "auth_error" if a.get("auth_error") else "infra_no_tools" if a.get("infra_no_tools") else ("agent_timeout" if a.get("agent_timeout") else "done")
    except Exception as e:
        row["status"] = "harness_error"
        row["error"] = f"{type(e).__name__}: {e}"
        (pdir / "harness_error.txt").write_text(traceback.format_exc())
        row.setdefault("pass", False)
    finally:
        client.close()
    row["total_sec"] = round(time.time() - t0, 1)
    (pdir / "result.json").write_text(json.dumps(row, indent=1, default=str))
    with _lock:
        with open(run_dir / "results.jsonl", "a") as fh:
            fh.write(json.dumps(row, default=str) + "\n")
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--suite", required=True, choices=["rtllm", "verilogeval"])
    ap.add_argument("--agent", default="claude", choices=["claude", "oracle"],
                    help="oracle = write the reference RTL (free plumbing test, must score 100%%)")
    ap.add_argument("--model", default="sonnet", help="claude model alias or id (default: sonnet)")
    ap.add_argument("--pilot", type=int, default=0, help="N problems per category (stratified sample)")
    ap.add_argument("--ids", default="", help="comma-separated problem ids")
    ap.add_argument("--all", action="store_true", help="every usable problem")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--parallel", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=1800, help="agent wall-clock limit per problem (s)")
    ap.add_argument("--run-tag", default="", help="results sub-folder name (default: timestamp)")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--baseline-only", action="store_true", help="only calibrate grader + reference PPA")
    ap.add_argument("--dry-run", action="store_true", help="list the selection and exit")
    args = ap.parse_args()

    problems = load_suite(args.suite)
    out_root = RESULTS_DIR[args.suite]
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "problems.json").write_text(json.dumps([p.to_dict() for p in problems], indent=1))
    if args.ids:
        want = {x.strip() for x in args.ids.split(",") if x.strip()}
        baseline = reference_baseline(args.suite, [p for p in problems if p.pid in want])
    else:
        baseline = reference_baseline(args.suite, problems)
    if args.baseline_only:
        return
    sel = pick(problems, args, baseline)
    print(f"[select] {len(sel)} problems: {', '.join(p.pid for p in sel)}")
    if args.dry_run:
        return
    ok, msg = auth_ok() if args.agent == "claude" else (True, "")
    if not ok:
        sys.exit(f"claude is not signed in for headless use ({msg}).\nRun `claude` once in this terminal and /login, then retry.")
    tag = args.run_tag or datetime.now().strftime("run_%Y%m%d_%H%M")
    run_dir = out_root / tag
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run_config.json").write_text(json.dumps({**vars(args), "selected": [p.pid for p in sel]}, indent=1))
    rows = []
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as ex:
        futs = {ex.submit(run_one, p, args.suite, run_dir, args, baseline): p for p in sel}
        for i, f in enumerate(as_completed(futs), 1):
            p = futs[f]
            r = f.result()
            rows.append(r)
            print(f"[{i}/{len(sel)}] {p.pid:32s} pass={r.get('pass')} dbg={r.get('debug_iterations')} "
                  f"synth={r.get('synth_ok')} cost=${r.get('agent_cost_usd')} t={r.get('total_sec')}s status={r.get('status')}",
                  flush=True)
            if r.get("status") == "auth_error":
                print("Stopping: claude lost its sign-in.")
                ex.shutdown(cancel_futures=True)
                break
    n = len(rows)
    npass = sum(1 for r in rows if r.get("pass"))
    print(f"\nDone: pass@1 {npass}/{n}  -> {run_dir}")


if __name__ == "__main__":
    main()
