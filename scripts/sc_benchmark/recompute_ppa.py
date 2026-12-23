#!/usr/bin/env python3
"""Re-run the PPA step for finished problems (e.g. after a PPA method fix).
  .venv/bin/python scripts/sc_benchmark/recompute_ppa.py Test_results_RTLLM2.0/full_run [--only-param]
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from problems import load_suite
from mcp_client import SCClient
from ppa import synth_and_time, align_parameters, _param_defaults

run = Path(sys.argv[1]); only_param = "--only-param" in sys.argv
c = SCClient()
for rf in sorted(run.glob("*/result.json")):
    r = json.loads(rf.read_text())
    probs = {p.pid: p for p in load_suite(r["suite"])}
    p = probs[r["pid"]]
    files = sorted((rf.parent / "final_rtl").glob("*.*v"))
    if not files or not r.get("compile_ok"):
        continue
    refs = [Path(x) for x in p.ref_files]
    has_params = any(_param_defaults(f.read_text(errors="replace")) for f in refs)
    if only_param and not has_params:
        continue
    ppa_files, changed = align_parameters(files, refs, rf.parent / "ppa_rtl")
    sid = f"ppa2_{r['suite']}_{r['pid']}_{run.name}".lower().replace("-", "_")
    c.call("create_session_tool", {"session_name": sid})
    dp = synth_and_time(c, sid, ppa_files, p.top_module, p.is_sequential)
    r.update({"ppa_param_alignment": changed, "synth_ok": dp["ok"], "cells": dp["cell_count"],
              "area_um2": dp["area_um2"], "fmax_mhz": dp["fmax_mhz"], "synth_error": dp.get("error")})
    r["area_ratio"] = round(dp["area_um2"] / r["ref_area_um2"], 3) if dp["ok"] and dp["area_um2"] and r.get("ref_area_um2") else None
    r["fmax_ratio"] = round(dp["fmax_mhz"] / r["ref_fmax_mhz"], 3) if dp.get("fmax_mhz") and r.get("ref_fmax_mhz") else None
    rf.write_text(json.dumps(r, indent=1, default=str))
    print(r["pid"], changed, r["cells"], r.get("ref_cells"), r["area_ratio"])
c.close()
