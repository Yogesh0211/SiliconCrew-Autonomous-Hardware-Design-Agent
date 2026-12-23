#!/usr/bin/env python3
"""Collect figures + metrics for the Conway case study (both sessions of one clock target).

Usage: case_collect.py OUT_DIR REF_SESSION AGENT_SESSION
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
from render_gds import render  # noqa: E402

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
IMGS = ["final_all", "final_placement", "final_routing", "final_clocks", "final_congestion", "final_ir_drop", "final_worst_path", "cts_default_clk"]


def last_run(ws: Path) -> str:
    return (ws / "synth_runs" / "LATEST").read_text().strip() if (ws / "synth_runs" / "LATEST").exists() else "synth_0001"


def collect(out: Path, who: str, sid: str):
    ws = REPO / "workspace" / sid
    rid = last_run(ws)
    base = ws / "synth_runs" / rid
    rep = base / "orfs_reports/sky130hd/TopModule/base"
    logs = base / "orfs_logs/sky130hd/TopModule/base"
    res = base / "orfs_results/sky130hd/TopModule/base"
    figs = out / "figs"; figs.mkdir(parents=True, exist_ok=True)
    for n in IMGS:
        p = rep / f"{n}.webp"
        if p.exists():
            Image.open(p).convert("RGB").save(figs / f"{who}_{n}.png")
    gds = res / "6_final.gds"
    info = {}
    if gds.exists():
        info = render(str(gds), str(figs / f"{who}_gds_full.png"), dpi=200)
        render(str(gds), str(figs / f"{who}_gds_zoom.png"), zoom=(60, 60, 40), dpi=200, size=5)
    m = {}
    for f in sorted(logs.glob("*.json")):
        try:
            m.update(json.load(open(f)))
        except Exception:
            pass
    # Workbench screenshot (SiliconCrew's own Results view)
    shot = figs / f"{who}_workbench.png"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1600,1000",
                    "--virtual-time-budget=15000", f"--screenshot={shot}", f"http://localhost:3000/w/{sid}"],
                   capture_output=True, timeout=120)
    return {"run_id": rid, "gds": info, "orfs": m, "netlist": str(res / "6_final.v")}


if __name__ == "__main__":
    out, ref, agent = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    data = {"reference": collect(out, "reference", ref), "siliconcrew": collect(out, "siliconcrew", agent)}
    (out / "collected.json").write_text(json.dumps(data, indent=1, default=str))
    print({k: (v["run_id"], v["gds"]) for k, v in data.items()})
