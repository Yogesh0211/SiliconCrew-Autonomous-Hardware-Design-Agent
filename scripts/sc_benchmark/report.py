#!/usr/bin/env python3
"""Charts + a plain-language Markdown report from one or more benchmark runs.

  .venv/bin/python scripts/sc_benchmark/report.py Test_results_RTLLM2.0/<run_tag>
  .venv/bin/python scripts/sc_benchmark/report.py Test_results_RTLLM2.0/<tag> Test_results_VerilogEval/<tag> --out Test_results_combined

Writes <out>/report.md, <out>/charts/*.png, <out>/summary.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# Validated reference palette (dataviz skill, light mode).
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
CAT_ORDER = ["combinational", "arithmetic/pipelined", "fsm", "memory/fifo", "sequential/control"]
SIZE_ORDER = ["small", "medium", "large"]

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": TEXT2, "xtick.color": TEXT2,
    "ytick.color": TEXT2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.titleweight": "bold", "axes.titlesize": 11, "axes.titlecolor": TEXT, "savefig.dpi": 200,
})


def load_rows(run_dirs):
    rows = []
    for d in run_dirs:
        d = Path(d)
        seen = {}
        for f in sorted(d.glob("*/result.json")):
            try:
                r = json.loads(f.read_text())
                seen[r["pid"]] = r
            except Exception:
                pass
        rows += list(seen.values())
    return [r for r in rows if r.get("status") not in ("auth_error", "infra_no_tools")]


def pct(a, b):
    return 100.0 * a / b if b else 0.0


def med(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return st.median(xs) if xs else None


def gmean(xs):
    xs = [x for x in xs if isinstance(x, (int, float)) and x > 0]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else None


def fmt(x, nd=1, unit=""):
    if x is None:
        return "n/a"
    return f"{x:.{nd}f}{unit}"


def label_of(r):
    return f"{r['suite']}:{r['pid']}"


# --------------------------------------------------------------------------
# charts
# --------------------------------------------------------------------------

def bar_rate(ax, labels, passed, totals, title, color=BLUE):
    rates = [pct(p, t) for p, t in zip(passed, totals)]
    xs = range(len(labels))
    ax.bar(xs, rates, color=color, width=0.6, edgecolor="white", linewidth=2)
    for x, r, p, t in zip(xs, rates, passed, totals):
        ax.text(x, r + 2, f"{r:.0f}%\n({p}/{t})", ha="center", va="bottom", fontsize=8.5, color=TEXT)
    ax.set_xticks(list(xs), labels, rotation=0)
    ax.set_ylim(0, 118)
    ax.set_ylabel("pass@1 (%)")
    ax.set_title(title, loc="left")


def chart_by_group(rows, key, order, title, path, suites):
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    groups = [g for g in order if any(r.get(key) == g for r in rows)]
    groups += sorted({r.get(key) for r in rows} - set(groups) - {None})
    width = 0.8 / max(1, len(suites))
    colors = [BLUE, ORANGE]
    for i, s in enumerate(suites):
        sr = [r for r in rows if r["suite"] == s]
        totals = [sum(1 for r in sr if r.get(key) == g) for g in groups]
        passed = [sum(1 for r in sr if r.get(key) == g and r.get("pass")) for g in groups]
        rates = [pct(p, t) if t else 0 for p, t in zip(passed, totals)]
        xs = [j + (i - (len(suites) - 1) / 2) * width for j in range(len(groups))]
        ax.bar(xs, rates, width=width * 0.92, color=colors[i % 2], label=s, edgecolor="white", linewidth=2)
        for x, r, p, t in zip(xs, rates, passed, totals):
            if t:
                ax.text(x, r + 1.5, f"{r:.0f}%\n{p}/{t}", ha="center", va="bottom", fontsize=7.5, color=TEXT)
    ax.set_xticks(range(len(groups)), [g.replace("/", "/\n") for g in groups])
    ax.set_xlim(-0.6, max(len(groups), 4) - 0.4)
    ax.set_ylim(0, 120)
    ax.set_ylabel("pass@1 (%)")
    ax.set_title(title, loc="left")
    if len(suites) > 1:
        ax.legend(frameon=False, loc="upper right", ncols=len(suites))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_debug_hist(rows, path):
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    mx = max([r.get("debug_iterations") or 0 for r in rows] + [1])
    bins = list(range(0, min(mx, 15) + 2))
    p = [min(r.get("debug_iterations") or 0, 15) for r in rows if r.get("pass")]
    f = [min(r.get("debug_iterations") or 0, 15) for r in rows if not r.get("pass")]
    ax.hist([p, f], bins=[b - 0.5 for b in bins], stacked=True, color=[BLUE, ORANGE],
            label=["passed hidden test", "failed hidden test"], edgecolor="white", linewidth=2)
    ax.set_xlabel("debug iterations (RTL rewrites after a lint/sim result)")
    ax.set_ylabel("problems")
    ax.set_title("How many fix cycles did the agent need?", loc="left")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_area(rows, path):
    pts = [r for r in rows if r.get("pass") and r.get("area_um2") and r.get("ref_area_um2")]
    if not pts:
        return False
    fig, ax = plt.subplots(figsize=(6.2, 5.2))
    xs = [r["ref_area_um2"] for r in pts]
    ys = [r["area_um2"] for r in pts]
    ax.scatter(xs, ys, s=36, color=BLUE, edgecolor="white", linewidth=1.2, zorder=3)
    lo, hi = min(xs + ys) * 0.7, max(xs + ys) * 1.4
    ax.plot([lo, hi], [lo, hi], color=TEXT2, linewidth=1, linestyle="--", zorder=2)
    ax.text(hi / 1.5, hi / 1.25, "same as reference", color=TEXT2, fontsize=8, ha="right")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel("reference area (um², sky130hd, log)")
    ax.set_ylabel("SiliconCrew area (um², log)")
    ax.set_title("Area vs reference (passing designs only)", loc="left")
    worst = sorted(pts, key=lambda r: r["area_um2"] / r["ref_area_um2"], reverse=True)[:4]
    best = sorted(pts, key=lambda r: r["area_um2"] / r["ref_area_um2"])[:2]
    for r in worst + best:
        ax.annotate(r["pid"].split("_", 1)[-1] if r["suite"] == "verilogeval" else r["pid"],
                    (r["ref_area_um2"], r["area_um2"]), fontsize=7.5, color=TEXT,
                    xytext=(4, 4), textcoords="offset points")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return True


def chart_cost_time(rows, path):
    pts = [r for r in rows if isinstance(r.get("agent_wall_sec"), (int, float))]
    if not pts:
        return False
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    for passed, color, lab in [(True, BLUE, "passed"), (False, ORANGE, "failed")]:
        sel = [r for r in pts if bool(r.get("pass")) == passed]
        ax.scatter([r["agent_wall_sec"] / 60 for r in sel], [r.get("agent_cost_usd") or 0 for r in sel],
                   s=34, color=color, label=lab, edgecolor="white", linewidth=1.2, zorder=3)
    ax.set_xlabel("agent wall-clock time (minutes)")
    ax.set_ylabel("API-equivalent cost (USD)")
    ax.set_title("Time and cost per problem", loc="left")
    ax.legend(frameon=False)
    for r in sorted(pts, key=lambda r: r["agent_wall_sec"], reverse=True)[:3]:
        ax.annotate(r["pid"], (r["agent_wall_sec"] / 60, r.get("agent_cost_usd") or 0), fontsize=7.5,
                    xytext=(4, 4), textcoords="offset points", color=TEXT)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return True


def chart_self_check(rows, path):
    cells = Counter()
    for r in rows:
        cells[(bool(r.get("self_test_passed")), bool(r.get("pass")))] += 1
    labels = ["agent's own test PASS\nhidden test PASS", "agent's own test PASS\nhidden test FAIL",
              "agent's own test FAIL\nhidden test PASS", "agent's own test FAIL\nhidden test FAIL"]
    vals = [cells[(True, True)], cells[(True, False)], cells[(False, True)], cells[(False, False)]]
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    ys = range(len(labels))[::-1]
    ax.barh(list(ys), vals, color=[BLUE, ORANGE, AQUA, VIOLET], height=0.6, edgecolor="white", linewidth=2)
    for y, v in zip(ys, vals):
        ax.text(v + 0.2, y, str(v), va="center", fontsize=9, color=TEXT)
    ax.set_yticks(list(ys), labels, fontsize=8.5)
    ax.set_xlabel("problems")
    ax.set_title("Does the agent know when it is right?", loc="left")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def chart_fail_reasons(rows, path):
    fails = Counter(classify_failure(r) for r in rows if not r.get("pass"))
    if not fails:
        return False
    items = fails.most_common()
    fig, ax = plt.subplots(figsize=(7.5, 0.5 * len(items) + 1.4))
    ys = range(len(items))[::-1]
    ax.barh(list(ys), [v for _, v in items], color=ORANGE, height=0.6, edgecolor="white", linewidth=2)
    for y, (_, v) in zip(ys, items):
        ax.text(v + 0.1, y, str(v), va="center", fontsize=9, color=TEXT)
    ax.set_yticks(list(ys), [k for k, _ in items], fontsize=9)
    ax.set_xlabel("failed problems")
    ax.set_title("Why problems failed", loc="left")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return True


def classify_failure(r):
    if r.get("status") == "agent_timeout":
        return "agent ran out of time"
    if r.get("status") == "harness_error":
        return "harness error"
    fr = r.get("fail_reason") or ""
    if fr == "no_rtl_produced":
        return "no RTL produced"
    if fr == "compile_error":
        return "doesn't compile with hidden testbench\n(port/name/syntax mismatch)"
    if fr == "timeout":
        return "simulation hung"
    if r.get("self_test_passed"):
        return "wrong behaviour the agent's own\ntest did not catch"
    return "wrong behaviour, agent's own\ntest also failing"


# --------------------------------------------------------------------------
# report
# --------------------------------------------------------------------------

def group_table(rows, key, order):
    out = ["| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |",
           "|---|---|---|---|---|---|"]
    groups = [g for g in order if any(r.get(key) == g for r in rows)]
    groups += sorted({str(r.get(key)) for r in rows} - set(groups) - {"None"})
    for g in groups:
        sr = [r for r in rows if str(r.get(key)) == g]
        n, p = len(sr), sum(1 for r in sr if r.get("pass"))
        t = med([(r.get("agent_wall_sec") or 0) / 60 for r in sr])
        out.append(f"| {g} | {n} | {p} | {pct(p, n):.0f}% | {fmt(med([r.get('debug_iterations') for r in sr]), 0)} | {fmt(t)} |")
    return "\n".join(out)


def write_report(rows, out: Path, title: str):
    charts = out / "charts"
    charts.mkdir(parents=True, exist_ok=True)
    suites = sorted({r["suite"] for r in rows})
    n = len(rows)
    npass = sum(1 for r in rows if r.get("pass"))
    chart_by_group(rows, "category", CAT_ORDER, "pass@1 by design category", charts / "pass_by_category.png", suites)
    chart_by_group(rows, "size", SIZE_ORDER, "pass@1 by design size (reference cell count)", charts / "pass_by_size.png", suites)
    chart_debug_hist(rows, charts / "debug_iterations.png")
    has_area = chart_area(rows, charts / "area_vs_reference.png")
    has_ct = chart_cost_time(rows, charts / "time_cost.png")
    chart_self_check(rows, charts / "self_check.png")
    has_fail = chart_fail_reasons(rows, charts / "failure_reasons.png")

    synth_ok = [r for r in rows if r.get("synth_ok")]
    agent_synth = [r for r in rows if r.get("agent_synth_success")]
    passed = [r for r in rows if r.get("pass")]
    area_ratios = [r["area_ratio"] for r in passed if r.get("area_ratio")]
    fmax_ratios = [r["fmax_ratio"] for r in passed if r.get("fmax_ratio")]
    costs = [r.get("agent_cost_usd") for r in rows if isinstance(r.get("agent_cost_usd"), (int, float))]
    walls = [r.get("agent_wall_sec") / 60 for r in rows if isinstance(r.get("agent_wall_sec"), (int, float))]
    false_pass = [r for r in rows if r.get("self_test_passed") and not r.get("pass")]
    first_try = [r for r in passed if (r.get("debug_iterations") or 0) == 0]

    L = [f"# {title}", ""]
    L += ["## Headline", ""]
    for s in suites:
        sr = [r for r in rows if r["suite"] == s]
        sp = sum(1 for r in sr if r.get("pass"))
        L.append(f"- **{s}**: {sp} of {len(sr)} problems passed the benchmark's hidden testbench on the first attempt (pass@1 = {pct(sp, len(sr)):.0f}%).")
    L += [
        f"- Model driving SiliconCrew: {', '.join(sorted({str(r.get('agent_model_used') or r.get('model')) for r in rows}))}.",
        f"- {len(first_try)} of {npass} passing designs needed no RTL fix cycle at all"
        + ("." if len(first_try) == npass else "; the rest were repaired by the agent's own lint/sim loop."),
        f"- Synthesis (sky130hd, Yosys via SiliconCrew) worked for {len(synth_ok)} of {n} final designs; the agent itself completed synthesis in {len(agent_synth)} runs.",
        f"- Area vs the benchmark's reference design (passing designs): median ratio {fmt(med(area_ratios), 2)}x, geometric mean {fmt(gmean(area_ratios), 2)}x (1.00 = same size, below 1 = smaller).",
    ]
    if fmax_ratios:
        L.append(f"- Max clock speed vs reference (sequential designs): median ratio {fmt(med(fmax_ratios), 2)}x.")
    if costs:
        L.append(f"- Cost: median ${fmt(med(costs), 2)} per problem, total ${sum(costs):.2f} (API-equivalent, as reported by the agent CLI). Time: median {fmt(med(walls))} min per problem.")
    L.append(f"- Self-check honesty: in {len(false_pass)} problems the agent's own testbench said PASS but the hidden testbench failed it.")
    L += ["", "## How the test works", "",
          "- Each problem's text specification is the only thing the agent sees. It has no shell, no web and no file access outside its SiliconCrew workspace, so it cannot read the reference answer or the hidden testbench.",
          "- The agent runs SiliconCrew's flow through its MCP tools: write spec, write RTL, lint, write its own testbench, simulate, debug, then synthesize.",
          "- Afterwards the harness grades the final RTL with the benchmark's own testbench (Icarus Verilog; Verilator or Verilog-2005 mode for the few testbenches Icarus' default mode can't run, chosen by checking that the reference passes).",
          "- PPA: both the agent's RTL and the reference RTL are synthesized identically (sky130hd, synth stage, 10 ns) and timed with OpenSTA. Power needs full place-and-route and is not compared.",
          "- One attempt per problem (pass@1). LLM output varies run to run, so expect a few problems of swing.",
          ""]
    L += ["## Results by category", "", "![pass by category](charts/pass_by_category.png)", "", group_table(rows, "category", CAT_ORDER), ""]
    L += ["## Results by size", "", "![pass by size](charts/pass_by_size.png)", "", group_table(rows, "size", SIZE_ORDER), "",
          "- Size bucket = cell count of the synthesized reference design: small < 50 cells, medium 50-399, large 400+.", ""]
    mm = [r for r in rows if r.get("multi_module")]
    if mm:
        L += [f"- Multi-module reference designs: {sum(1 for r in mm if r.get('pass'))} of {len(mm)} passed.", ""]
    seq = [r for r in rows if r.get("sequential")]
    comb = [r for r in rows if not r.get("sequential")]
    L += [f"- Clocked (sequential) designs: {sum(1 for r in seq if r.get('pass'))}/{len(seq)} passed; purely combinational: {sum(1 for r in comb if r.get('pass'))}/{len(comb)}.", ""]
    L += ["## Debug loop", "", "![debug iterations](charts/debug_iterations.png)", "",
          f"- Median debug iterations: {fmt(med([r.get('debug_iterations') for r in rows]), 0)} (passing: {fmt(med([r.get('debug_iterations') for r in passed]), 0)}, failing: {fmt(med([r.get('debug_iterations') for r in rows if not r.get('pass')]), 0)}).",
          f"- Simulations per problem: median {fmt(med([r.get('sim_runs') for r in rows]), 0)}; waveform inspections used in {sum(1 for r in rows if (r.get('waveform_calls') or 0) > 0)} problems; skills loaded in {sum(1 for r in rows if (r.get('skill_reads') or 0) > 0)}.",
          f"- Testbench edits after a result (agent changed its own test rather than the RTL): in {sum(1 for r in rows if (r.get('tb_writes_after_verify') or 0) > 0)} problems; "
          f"{sum(1 for r in rows if (r.get('tb_writes_after_verify') or 0) > 0 and not r.get('pass'))} of those failed the hidden test.",
          "", "![self check](charts/self_check.png)", ""]
    if has_fail:
        L += ["## Where it fails", "", "![failure reasons](charts/failure_reasons.png)", ""]
        for r in sorted([r for r in rows if not r.get("pass")], key=lambda r: (r["suite"], r["category"], r["pid"])):
            detail = ""
            if r.get("mismatches") is not None:
                detail = f", {r['mismatches']} of {r.get('samples')} samples wrong"
            L.append(f"- `{label_of(r)}` ({r['category']}, {r.get('size')}): {classify_failure(r).replace(chr(10), ' ')}{detail}.")
        L.append("")
    if has_area:
        L += ["## PPA vs reference", "", "![area](charts/area_vs_reference.png)", ""]
        big = sorted([r for r in passed if r.get("area_ratio")], key=lambda r: r["area_ratio"], reverse=True)
        for r in big[:5]:
            L.append(f"- Largest overhead: `{label_of(r)}` is {r['area_ratio']:.2f}x the reference area ({r.get('cells')} vs {r.get('ref_cells')} cells).")
        for r in big[::-1][:3]:
            L.append(f"- Smallest: `{label_of(r)}` is {r['area_ratio']:.2f}x the reference ({r.get('cells')} vs {r.get('ref_cells')} cells).")
        L.append("")
    if has_ct:
        L += ["## Runtime and cost", "", "![time and cost](charts/time_cost.png)", "",
              group_table(rows, "suite", suites), ""]
        for r in sorted(rows, key=lambda r: r.get("agent_wall_sec") or 0, reverse=True)[:3]:
            L.append(f"- Slowest: `{label_of(r)}` took {fmt((r.get('agent_wall_sec') or 0) / 60)} min, ${fmt(r.get('agent_cost_usd'), 2)}, {r.get('debug_iterations')} debug iterations, pass={r.get('pass')}.")
        L.append("")
    L += ["## Analysis", "", "<!-- ANALYSIS -->", ""]
    L += ["## Files", "", "- `summary.csv`: one row per problem with every metric.",
          "- Per problem: `<run>/<pid>/result.json`, `prompt.txt`, `agent_events.jsonl` (full agent trace), `final_rtl/`, `grade_sim.log`.", ""]
    (out / "report.md").write_text("\n".join(L))

    keys = ["suite", "pid", "category", "size", "multi_module", "sequential", "pass", "fail_reason", "self_test_passed",
            "debug_iterations", "tb_writes_after_verify", "lint_runs", "sim_runs", "sim_fail", "waveform_calls", "agent_synth_success", "synth_ok",
            "cells", "ref_cells", "area_um2", "ref_area_um2", "area_ratio", "fmax_mhz", "ref_fmax_mhz", "fmax_ratio",
            "agent_wall_sec", "agent_cost_usd", "agent_num_turns", "agent_output_tokens", "spec_words", "ref_loc", "rtl_loc", "status"]
    with open(out / "summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in sorted(rows, key=lambda r: (r["suite"], r["pid"])):
            w.writerow(r)
    return out / "report.md"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out", default="")
    ap.add_argument("--title", default="SiliconCrew benchmark report")
    a = ap.parse_args()
    rows = load_rows(a.runs)
    if not rows:
        raise SystemExit("no result.json files found")
    out = Path(a.out) if a.out else Path(a.runs[0])
    print(write_report(rows, out, a.title))


if __name__ == "__main__":
    main()
