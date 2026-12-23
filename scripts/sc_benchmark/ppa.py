"""PPA through SiliconCrew's own synthesis backend (ORFS / Yosys + OpenSTA, sky130hd).

Both the agent's final RTL and the benchmark reference are synthesized the
same way (synth stage only, 10 ns target) so the numbers are comparable:
area (um^2), standard-cell count, and OpenSTA minimum clock period on the
synthesized netlist (sequential designs only; no wire parasitics at this stage).
"""
from __future__ import annotations

import time
from pathlib import Path

from mcp_client import SCClient, try_json

CLOCK_NS = 10.0
PLATFORM = "sky130hd"


def synth_and_time(client: SCClient, session_id: str, files: list[Path], top: str,
                   is_sequential: bool, timeout_sec: int = 900) -> dict:
    names = []
    for f in files:
        name = Path(f).name
        r = client.call("write_file", {"session_id": session_id, "filename": name, "content": Path(f).read_text(errors="replace")})
        names.append(name)
    out = {"ok": False, "area_um2": None, "cell_count": None, "min_period_ns": None,
           "fmax_mhz": None, "wns_ns": None, "error": None, "synth_sec": None}
    t0 = time.time()
    start = try_json(client.call("start_synthesis", {
        "session_id": session_id, "verilog_files": names, "top_module": top, "platform": PLATFORM,
        "max_stage": "synth", "constraints_mode": "bypass", "clock_period_ns": CLOCK_NS,
    })) or {}
    rid = start.get("run_id")
    if not rid:
        out["error"] = f"start_synthesis refused: {str(start)[:300]}"
        return out
    met = {}
    while time.time() - t0 < timeout_sec:
        met = try_json(client.call("get_synthesis_metrics", {"session_id": session_id, "run_id": rid})) or {}
        if met.get("run_status") in ("completed", "failed"):
            break
        time.sleep(3)
    out["synth_sec"] = round(time.time() - t0, 1)
    out["run_id"] = rid
    if met.get("run_status") != "completed":
        out["error"] = "synthesis " + str(met.get("run_status") or "timeout")
        st = try_json(client.call("get_synthesis_status", {"session_id": session_id, "run_id": rid})) or {}
        out["error_detail"] = str(st.get("error") or st.get("failure") or st.get("summary") or "")[:500]
        return out
    m = met.get("metrics") or {}
    out.update(ok=True, area_um2=m.get("area_um2"), cell_count=m.get("cell_count"))
    if is_sequential:
        sta = try_json(client.call("run_sta", {"session_id": session_id, "run_id": rid, "stage": "synth"})) or {}
        mp = sta.get("min_period_ns")
        if isinstance(mp, dict):
            vals = [v for v in mp.values() if isinstance(v, (int, float))]
            mp = min(vals) if vals else None
        if isinstance(mp, (int, float)) and mp > 0:
            out["min_period_ns"] = round(mp, 3)
            out["fmax_mhz"] = round(1000.0 / mp, 1)
        out["wns_ns"] = sta.get("wns_setup_ns")
        if sta.get("status") != "ok":
            out["sta_note"] = str(sta.get("message") or "")[:300]
    return out


import re as _re


def _param_defaults(src: str) -> dict:
    src = _re.sub(r"//[^\n]*", "", src)
    return {m.group(1): m.group(2).strip() for m in
            _re.finditer(r"\bparameter\s+(?:integer\s+|\[[^\]]*\]\s*)?([A-Za-z_]\w*)\s*=\s*([^,;)\n]+)", src)}


def align_parameters(dut_files: list[Path], ref_files: list[Path], out_dir: Path) -> tuple[list[Path], dict]:
    """Copy the DUT with parameter defaults set to the reference's, so a design
    that defaults to 16 bits is not compared against a 32-bit reference."""
    ref = {}
    for f in ref_files:
        ref.update(_param_defaults(Path(f).read_text(errors="replace")))
    out_dir.mkdir(parents=True, exist_ok=True)
    changed, out = {}, []
    for f in dut_files:
        src = Path(f).read_text(errors="replace")
        for name, val in _param_defaults(src).items():
            if name in ref and ref[name] != val:
                src2 = _re.sub(rf"(\bparameter\s+(?:integer\s+|\[[^\]]*\]\s*)?{name}\s*=\s*)([^,;)\n]+)",
                               lambda m: m.group(1) + ref[name], src, count=1)
                if src2 != src:
                    changed[name] = f"{val.strip()} -> {ref[name]}"
                    src = src2
        dst = out_dir / Path(f).name
        dst.write_text(src)
        out.append(dst)
    return out, changed
