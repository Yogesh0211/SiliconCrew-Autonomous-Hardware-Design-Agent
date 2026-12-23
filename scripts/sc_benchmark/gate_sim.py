#!/usr/bin/env python3
"""Compile testbench + extra RTL + a sky130 gate netlist with the SiliconCrew stdcell set, run it.

Usage: gate_sim.py WORKDIR NETLIST TOP_TB file1 [file2 ...]  -> prints simulator stdout
Uses the same stdcell selection SiliconCrew's run_simulation(mode="post_synth") uses.
"""
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from src.tools.stdcells import resolve_stdcell_models, stdcell_root  # noqa: E402
from src.tools.run_simulation import _extract_sky130_required_modules  # noqa: E402


def gate_sim(work, netlist, top, files, timeout=1800):
    work = Path(work); work.mkdir(parents=True, exist_ok=True)
    cells, _ = resolve_stdcell_models(stdcell_root(), "sky130hd")
    need = set(_extract_sky130_required_modules(str(netlist)))
    sel = [c for c in cells if os.path.splitext(os.path.basename(c))[0] in need]
    incs = sorted({str(Path(c).parent) for c in cells})
    fl = work / "files.f"
    fl.write_text("\n".join([*map(str, files), str(netlist), *sel]) + "\n")
    cmd = ["iverilog", "-g2012", "-Wno-timescale", "-DFUNCTIONAL", "-DUNIT_DELAY=#0",
           *[f"-I{i}" for i in incs], "-s", top, "-o", str(work / "g.vvp"), "-f", str(fl)]
    c = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=600)
    if c.returncode:
        return {"compiled": False, "stderr": c.stderr[-3000:]}
    r = subprocess.run(["vvp", "-n", str(work / "g.vvp")], cwd=work, capture_output=True, text=True, timeout=timeout)
    return {"compiled": True, "stdout": r.stdout, "cells_linked": len(sel)}


if __name__ == "__main__":
    w, n, t, *f = sys.argv[1:]
    res = gate_sim(w, n, t, f)
    print(res.get("stdout", "")[-2000:] if res["compiled"] else res["stderr"])
