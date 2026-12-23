#!/usr/bin/env python3
"""Charts for the Conway case study, from collected.json + attempt_events.jsonl."""
import json
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO = Path(__file__).resolve().parents[2]
REF_C, SC_C, BAD = "#8a8f98", "#2a78d6", "#d9534f"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def m(c, who, k, default=None):
    return c[who]["orfs"].get(k, default)


METRICS = [  # label, key, unit, scale, higher_is_better
    ("Cells after synthesis", "synth__design__instance__count__stdcell", "", 1, False),
    ("Logic area after synthesis", "synth__design__instance__area__stdcell", "µm²", 1, False),
    ("Placed std-cell area", "finish__design__instance__area__stdcell", "µm²", 1, False),
    ("Die area", "finish__design__die__area", "µm²", 1, False),
    ("Routed wirelength", "detailedroute__route__wirelength", "µm", 1, False),
    ("Total power", "finish__power__total", "mW", 1e3, False),
    ("Max clock frequency", "finish__timing__fmax", "MHz", 1e-6, True),
]


def ratio_chart(c, png, title):
    rows = []
    for lab, k, u, s, hib in METRICS:
        r, a = m(c, "reference", k), m(c, "siliconcrew", k)
        if r and a:
            rows.append((lab, a / r, r * s, a * s, u, hib))
    fig, ax = plt.subplots(figsize=(7.2, 0.48 * len(rows) + 0.9), dpi=200)
    for i, (lab, rt, rv, av, u, hib) in enumerate(rows):
        y = len(rows) - 1 - i
        worse = (rt < 1) if hib else (rt > 1)
        ax.barh(y, rt, color=BAD if worse and abs(rt - 1) > 0.02 else SC_C, height=0.55)
        fmt = (lambda v: f"{v:,.0f}") if rv > 100 else (lambda v: f"{v:,.1f}")
        ax.text(rt + 0.02, y, f"{rt:.2f}×   ({fmt(av)} vs {fmt(rv)} {u})".replace(" )", ")"), va="center", fontsize=7.5)
    ax.axvline(1, color="#333", lw=1, ls="--")
    ax.text(1.01, -0.75, "reference = 1.00", ha="left", fontsize=7, color="#333")
    ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0] for r in rows][::-1]); ax.set_ylim(-1, len(rows) - 0.4)
    ax.set_xlim(0, max(r[1] for r in rows) * 1.75); ax.set_xlabel("SiliconCrew ÷ reference")
    ax.set_title(title, fontsize=10, loc="left")
    fig.tight_layout(); fig.savefig(png, facecolor="white"); plt.close(fig)


def cell_mix(c, png):
    cls = [("Flip-flops", "sequential_cell"), ("Logic gates", "multi_input_combinational_cell"),
           ("Timing-repair buffers", "timing_repair_buffer"), ("Clock tree", "clock_buffer"), ("Clock inverters", "clock_inverter")]
    cols = ["#1f3a5f", SC_C, "#e08a1e", "#1f9e89", "#9fd8cf"]
    fig, ax = plt.subplots(figsize=(7.2, 2.0), dpi=200)
    for j, who in enumerate(("siliconcrew", "reference")):
        left = 0
        for (lab, k), col in zip(cls, cols):
            v = m(c, who, f"finish__design__instance__area__class:{k}", 0) or 0
            ax.barh(j, v, left=left, color=col, height=0.55, label=lab if j == 0 else None)
            if v > 2500:
                ax.text(left + v / 2, j, f"{v/1000:.1f}k", ha="center", va="center", color="white", fontsize=7)
            left += v
        ax.text(left + 300, j, f"{left:,.0f} µm²", va="center", fontsize=7.5)
    ax.set_yticks([0, 1]); ax.set_yticklabels(["SiliconCrew", "Reference"]); ax.set_xlabel("placed area by cell type (µm²)")
    ax.legend(ncol=5, fontsize=6.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.35))
    ax.set_xlim(0, ax.get_xlim()[1] * 1.12)
    fig.tight_layout(); fig.savefig(png, facecolor="white"); plt.close(fig)


def drc_iters(c, png):
    fig, ax = plt.subplots(figsize=(7.2, 2.4), dpi=200)
    for who, col, lab in (("reference", REF_C, "Reference"), ("siliconcrew", SC_C, "SiliconCrew")):
        it = []
        i = 0
        while m(c, who, f"detailedroute__route__drc_errors__iter:{i}") is not None:
            it.append(m(c, who, f"detailedroute__route__drc_errors__iter:{i}")); i += 1
        ax.plot(range(len(it)), it, "-o", color=col, lw=2, ms=4, label=lab)
        ax.annotate(f"{it[-1]} left", (len(it) - 1, it[-1]), xytext=(4, 6), textcoords="offset points", fontsize=7, color=col)
    ax.set_xlabel("detailed-routing repair iteration"); ax.set_ylabel("DRC violations"); ax.legend(frameon=False)
    ax.set_title("Router fixing its own spacing/short violations until zero remain", fontsize=9, loc="left")
    fig.tight_layout(); fig.savefig(png, facecolor="white"); plt.close(fig)


def power(c, png):
    parts = [("Internal", "finish__power__internal__total", "#1f3a5f"), ("Switching", "finish__power__switching__total", SC_C), ("Leakage", "finish__power__leakage__total", "#e08a1e")]
    fig, ax = plt.subplots(figsize=(7.2, 1.7), dpi=200)
    for j, who in enumerate(("siliconcrew", "reference")):
        left = 0
        for lab, k, col in parts:
            v = (m(c, who, k, 0) or 0) * 1e3
            ax.barh(j, v, left=left, color=col, height=0.55, label=lab if j == 0 else None)
            if v > 0.4:
                ax.text(left + v / 2, j, f"{v:.2f}", ha="center", va="center", color="white", fontsize=7)
            left += v
        ax.text(left + 0.05, j, f"{left:.2f} mW", va="center", fontsize=7.5)
    ax.set_yticks([0, 1]); ax.set_yticklabels(["SiliconCrew", "Reference"]); ax.set_xlabel("power at the target clock (mW, typical corner)")
    ax.legend(ncol=3, fontsize=7, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.45)); ax.set_xlim(0, ax.get_xlim()[1] * 1.15)
    fig.tight_layout(); fig.savefig(png, facecolor="white"); plt.close(fig)


GROUP = {"write_spec": "Spec", "write_file": "Write RTL/TB", "edit_file": "Write RTL/TB", "linter_tool": "Lint",
         "run_simulation": "Simulate", "waveform_tool": "Debug", "start_synthesis": "Physical design",
         "get_synthesis_status": "Physical design", "get_synthesis_metrics": "Physical design", "read_stage_report": "Sign-off / diagnose",
         "run_sta": "Sign-off / diagnose", "search_logs_tool": "Sign-off / diagnose", "retry_pd": "Physical design",
         "get_design_report": "Report", "write_report_note": "Report", "update_manifest": "Spec"}
LANES = ["Spec", "Write RTL/TB", "Lint", "Simulate", "Debug", "Physical design", "Sign-off / diagnose", "Report"]


def events(sid):
    calls, res = {}, {}
    for l in open(REPO / "workspace" / sid / "attempt_events.jsonl"):
        e = json.loads(l)
        t = datetime.fromisoformat(e["ts"])
        if e["event_type"] == "tool_call":
            calls[e["tool_call_id"]] = (t, e["tool"], e.get("arguments") or {})
        elif e["event_type"] == "tool_result":
            res[e["tool_call_id"]] = (t, e)
    out = []
    for cid, (t0, tool, args) in sorted(calls.items(), key=lambda kv: kv[1][0]):
        t1, r = res.get(cid, (t0, {}))
        out.append({"t0": t0, "t1": t1, "tool": tool, "args": args, "res": r})
    return out


def timeline(sid, png, title, marks=()):
    ev = events(sid)
    t0 = ev[0]["t0"]
    fig, ax = plt.subplots(figsize=(7.2, 2.6), dpi=200)
    for e in ev:
        lane = GROUP.get(e["tool"], "Report")
        y = len(LANES) - 1 - LANES.index(lane)
        a = (e["t0"] - t0).total_seconds() / 60; b = max(a + 0.05, (e["t1"] - t0).total_seconds() / 60)
        ax.barh(y, b - a, left=a, color=SC_C if lane != "Sign-off / diagnose" else "#e08a1e", height=0.6)
    for x, txt in marks:
        ax.axvline(x, color=BAD, lw=1, ls=":"); ax.text(x + 0.05, 5.3, txt, fontsize=6.5, color=BAD, ha="left")
    ax.set_yticks(range(len(LANES))); ax.set_yticklabels(LANES[::-1]); ax.set_xlabel("minutes since the agent started")
    ax.set_title(title, fontsize=9, loc="left")
    fig.tight_layout(); fig.savefig(png, facecolor="white"); plt.close(fig)
    return ev


if __name__ == "__main__":
    case = Path(sys.argv[1]); title = sys.argv[2] if len(sys.argv) > 2 else ""
    c = json.load(open(case / "collected.json")); f = case / "figs"
    ratio_chart(c, f / "chart_ratio.png", f"SiliconCrew vs reference after full place and route{title}")
    cell_mix(c, f / "chart_cellmix.png"); drc_iters(c, f / "chart_drc.png"); power(c, f / "chart_power.png")
    print("ok")


def fix_chart(ref, t1, t2, png):
    """Three-way comparison at the tight clock: reference vs SiliconCrew try 1 vs SiliconCrew final."""
    items = [("Max clock (MHz)", "finish__timing__fmax", 1e-6, "{:.0f}"), ("Placed std-cell area (k µm²)", "finish__design__instance__area__stdcell", 1e-3, "{:.1f}"),
             ("Total power (mW)", "finish__power__total", 1e3, "{:.1f}"), ("Routed wirelength (mm)", "detailedroute__route__wirelength", 1e-3, "{:.0f}")]
    fig, axs = plt.subplots(1, 4, figsize=(7.4, 2.4), dpi=200)
    for ax, (lab, k, s, f) in zip(axs, items):
        vals = [ref.get(k, 0) * s, t1.get(k, 0) * s, t2.get(k, 0) * s]
        b = ax.bar(range(3), vals, color=[REF_C, BAD, SC_C], width=0.65)
        for i, v in enumerate(vals):
            ax.text(i, v, f.format(v), ha="center", va="bottom", fontsize=7)
        ax.set_xticks(range(3)); ax.set_xticklabels(["Ref", "SC try 1", "SC final"], fontsize=6.5, rotation=0)
        ax.set_title(lab, fontsize=7.5); ax.set_yticks([]); ax.spines["left"].set_visible(False)
        ax.set_ylim(0, max(vals) * 1.2)
    axs[0].axhline(1000 / 3.5, color="#333", ls="--", lw=0.8); axs[0].text(2.4, 1000 / 3.5, "target\n286", fontsize=6, va="center")
    fig.tight_layout(); fig.savefig(png, facecolor="white"); plt.close(fig)
