#!/usr/bin/env python3
"""Final Word report for the RTLLM 2.0 full run."""
import json, glob, statistics as st
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

RUN = Path("Test_results_RTLLM2.0/full_run")
CH = RUN / "charts"
OUT = RUN / "SiliconCrew_RTLLM2.0_Final_Report.docx"
rows = sorted([json.load(open(f)) for f in glob.glob(str(RUN / "*/result.json"))], key=lambda r: r["pid"])
n = len(rows); passed = [r for r in rows if r["pass"]]
med = lambda xs: st.median([x for x in xs if isinstance(x, (int, float))])
cost = sum(r["agent_cost_usd"] for r in rows)

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.5), Inches(11)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Inches(0.9))
st_ = doc.styles["Normal"]; st_.font.name = "Calibri"; st_.font.size = Pt(11)
st_.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
for lvl, size in (("Heading 1", 16), ("Heading 2", 13)):
    s = doc.styles[lvl]; s.font.name = "Calibri"; s.font.size = Pt(size); s.font.bold = True
    s.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
    s.paragraph_format.space_before = Pt(14); s.paragraph_format.space_after = Pt(6); s.paragraph_format.keep_with_next = True


def bullet(text, bold_lead=None, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    if bold_lead:
        p.add_run(bold_lead).bold = True
    p.add_run(text)
    p.paragraph_format.space_after = Pt(3)
    return p


def para(text, italic=False, size=None):
    p = doc.add_paragraph(); r = p.add_run(text); r.italic = italic
    if size: r.font.size = Pt(size)
    return p


def figure(png, caption, width=6.4):
    doc.add_picture(str(CH / png), width=Inches(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    c = para(caption, italic=True, size=9); c.alignment = WD_ALIGN_PARAGRAPH.CENTER


def shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hex_); tcPr.append(sh)


def table(header, data, widths, font=9):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(font); shade(c, "E8EEF5")
    for row in data:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""; r = cells[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(font)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Inches(w)
    doc.add_paragraph()
    return t


# ---------------- title
t = doc.add_paragraph(); r = t.add_run("SiliconCrew on RTLLM 2.0"); r.bold = True; r.font.size = Pt(24); r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
para("Final benchmark report: autonomous spec → RTL → verify/debug → synthesis", size=13)
para(f"Run: 20 December 2026 · Agent model: a frontier LLM · {n} problems · one attempt each", italic=True, size=10)

doc.add_heading("1. Summary", level=1)
bullet(f" {len(passed)} of {n} problems passed the benchmark's hidden testbench on the first try (pass@1 = {100*len(passed)/n:.0f}%).", "Result:")
bullet(f" {sum(1 for r in passed if not r['debug_iterations'])} of {len(passed)} passing designs were correct on the first RTL draft, with no fix cycle needed.", "Quality:")
bullet(f" median area {med([r.get('area_ratio') for r in passed]):.2f}x and median max clock speed {med([r.get('fmax_ratio') for r in passed]):.2f}x of the reference design (1.00 = identical).", "PPA:")
bullet(f" ${cost:.2f} in total (API-equivalent), median {med([r['agent_wall_sec']/60 for r in rows]):.1f} minutes per problem.", "Cost and time:")
bullet(" all 6 failures are clocked designs. 5 are about which clock cycle an output appears on or how reset behaves; 1 is a benchmark quirk.", "Where it fails:")
bullet(" in every failure, the agent's own testbench said PASS. It made the same misreading of the spec in both the design and its test.", "Biggest weakness:")

# ---------------- method
doc.add_heading("2. How the test was run", level=1)
bullet(" RTLLM 2.0 (HKUST): 50 design problems, each with a text specification, a reference design and a hidden testbench.", "Benchmark:")
bullet(" the agent saw only the text spec. It could use only SiliconCrew's tools (no shell, no web, no access to the reference or the hidden testbench).", "Isolation:")
bullet(" write spec → write RTL → lint (Verilator) → write own testbench → simulate (Icarus) → debug → synthesize (Yosys/ORFS, SkyWater 130nm sky130hd).", "Flow:")
bullet(" the final RTL was run against the benchmark's own testbench. Before the run, every reference design was checked to pass its own testbench; 5 testbenches needed Verilator or Verilog-2005 mode instead of Icarus' default, and that mode was then used for grading.", "Grading:")
bullet(" agent and reference designs were synthesized with identical settings (synthesis stage, 10 ns clock, the reference's parameter values) and timed with OpenSTA. Power needs full place-and-route and was not compared.", "PPA:")
bullet(" each problem tagged by category (combinational, arithmetic/pipelined, FSM, memory/FIFO, sequential/control) and by size (reference cell count: small under 50, medium 50–399, large 400+).", "Tags:")

# ---------------- results
doc.add_heading("3. Results by category and size", level=1)
figure("pass_by_category.png", "Figure 1. Pass rate by design category.")
cats = ["combinational", "arithmetic/pipelined", "fsm", "memory/fifo", "sequential/control"]
table(["Category", "Problems", "Passed", "pass@1"],
      [[c, sum(r["category"] == c for r in rows), sum(r["category"] == c and r["pass"] for r in rows),
        f"{100*sum(r['category']==c and r['pass'] for r in rows)/max(1,sum(r['category']==c for r in rows)):.0f}%"] for c in cats],
      [2.4, 1.1, 1.1, 1.1], font=10)
figure("pass_by_size.png", "Figure 2. Pass rate by design size.")
bullet(" arithmetic designs passed 20 of 21: adders, multipliers (Booth, pipelined), dividers, ALU, fixed and floating point.", "Strongest:")
bullet(f" all {sum(not r['sequential'] for r in rows)} designs with no clock passed. Clocked designs passed {sum(r['sequential'] and r['pass'] for r in rows)} of {sum(r['sequential'] for r in rows)}.", "No clock, no failures:")
bullet(" large designs passed 10 of 11 and medium 16 of 17. All 4 size-related misses are small clocked designs, where a one-cycle detail decides the result.", "Bigger is not harder:")

# ---------------- failures
doc.add_heading("4. Where it fails, and why", level=1)
figure("failure_reasons.png", "Figure 3. Failure types.", width=5.8)
why = {
    "ring_counter": "Spec doesn't say whether reset is synchronous or asynchronous. The agent used synchronous reset; the hidden testbench checks the output on the first clock edge while reset is high, which only an asynchronous reset passes.",
    "pulse_detect": "Spec example (\"01010 gives 00101\") puts the output on the cycle the pulse ends. The agent registered the output, so it arrives one cycle late. Failed in both the pilot and the full run.",
    "freq_divbyodd": "Odd clock divider needs logic on both clock edges for the right duty cycle. Output edges land half a cycle off (7 of 20 checks wrong).",
    "freq_divbyfrac": "Fractional clock divider: output edge timing doesn't match the expected waveform (12 of 20 checks wrong).",
    "asyn_fifo": "Spec contradicts itself (DEPTH = 16, then '4-bit Gray code for a FIFO with depth 8'). Hidden testbench reports an error. Clock-domain-crossing FIFO is the hardest design in the set.",
    "adder_pipe_64bit": "Benchmark quirk: the hidden testbench sets two parameters (DATA_WIDTH, STG_WIDTH) that the spec never mentions, so the design cannot compile against it.",
}
fails = [r for r in rows if not r["pass"]]
table(["Problem", "Category", "Own test said", "Why it failed"],
      [[r["pid"], r["category"], "PASS" if r["self_test_passed"] else "FAIL", why.get(r["pid"], r["fail_reason"])] for r in fails],
      [1.3, 1.3, 0.9, 3.4])
doc.add_heading("The agent's tests share its blind spots", level=2)
figure("self_check.png", "Figure 4. The agent's own test verdict vs the hidden test verdict.", width=5.8)
bullet(" in all 6 failures the agent's own testbench passed. It writes the design and the test from the same reading of the spec, so a misread spec goes undetected.", "Self-check:")
bullet(f" in {sum(1 for r in rows if (r.get('tb_writes_after_verify') or 0) > 0)} problems the agent edited its own testbench after a simulation result. Often that is a genuine testbench fix, but it is also how a misreading survives.", "Test edits:")
bullet(" 0 waveform inspections and 0 skill loads in 50 runs. SiliconCrew's independent-oracle skill exists for exactly this problem and was never used.", "Debug tools unused:")

# ---------------- PPA
doc.add_heading("5. Power, performance and area vs the reference", level=1)
figure("area_vs_reference.png", "Figure 5. Area of the agent's design vs the reference (passing designs, log scale).", width=5.2)
bullet(f" median {med([r.get('area_ratio') for r in passed]):.2f}x of the reference. Most designs sit on the 'same as reference' line.", "Area:")
bullet(f" median {med([r.get('fmax_ratio') for r in passed]):.2f}x on clocked designs. No systematic speed penalty.", "Max clock speed:")
bullet(" not compared (needs full place-and-route).", "Power:")
doc.add_heading("Outliers", level=2)
bullet(" 5.1x bigger. Not waste: the reference builds only 12 memory words even though the address is 8 bits; the agent built all 256 the interface implies.", "RAM:")
bullet(" 0.32x and 0.58x (much smaller), and both still pass the hidden testbench. The exact reason was not investigated.", "div_16bit and fixed_point_substractor:")
bullet(" 1.3x–1.5x bigger: small overhead from less hand-optimized structure.", "adder_16bit and accu:")
bullet(" two references (multi_booth_8bit, synchronizer) do not synthesize on their own, so they have no area ratio.", "Missing:")

# ---------------- runtime
doc.add_heading("6. Runtime and cost", level=1)
figure("time_cost.png", "Figure 6. Agent time and API-equivalent cost per problem.", width=5.8)
bullet(f" about 1 minute and ${med([r['agent_cost_usd'] for r in rows]):.2f} per problem; ${cost:.2f} for all 50.", "Typical:")
bullet(" radix2_div (13.5 min) and multi_16bit (12.8 min) ran while the machine was busy; their cost was normal, so the time was spent waiting, not working.", "Slow outliers:")
bullet(" one run (ROM) lost its connection to SiliconCrew's tools under load. It was rerun and passed; the harness now retries this automatically.", "Infrastructure:")
bullet(" serial2parallel failed in the pilot but passed in the full run, while pulse_detect failed both times. Expect ±1–3 problems between runs.", "Run-to-run variation:")

# ---------------- recommendations
doc.add_heading("7. Recommendations", level=1)
bullet(" for clocked designs, require an independent check before 'done', such as SiliconCrew's independent-oracle skill or a cycle-by-cycle table of expected outputs written from the spec's examples.", "Force a second opinion:")
bullet(" when the spec doesn't say synchronous or asynchronous reset, or which cycle an output appears on, make the agent state its assumption and test both readings.", "Make assumptions explicit:")
bullet(" rerun the 6 failed problems with the independent check switched on, to measure how many it recovers.", "Next experiment:")
bullet(" run each problem 3 times to separate real weaknesses from run-to-run variation.", "Measure variance:")

# ---------------- appendix
doc.add_heading("Appendix A. All 50 problems", level=1)
f2 = lambda v, d=2: "" if v is None else f"{v:.{d}f}"
table(["Problem", "Category", "Size", "Pass", "Fixes", "Cells", "Ref", "Area x", "Fmax x", "Min", "$"],
      [[r["pid"], r["category"], r["size"], "yes" if r["pass"] else "NO", r.get("debug_iterations") or 0,
        r.get("cells") if r.get("cells") is not None else "", r.get("ref_cells") if r.get("ref_cells") is not None else "",
        f2(r.get("area_ratio")), f2(r.get("fmax_ratio")), f2(r["agent_wall_sec"]/60, 1), f2(r["agent_cost_usd"])] for r in rows],
      [1.35, 1.25, 0.6, 0.4, 0.45, 0.5, 0.45, 0.5, 0.5, 0.4, 0.4], font=8)
doc.add_heading("Appendix B. Files", level=1)
bullet(" Test_RTLLM2.0/run_tests.sh (runs the benchmark and builds the report).", "Run script:")
bullet(" scripts/sc_benchmark/ (grader, agent runner, PPA, report).", "Harness:")
bullet(" Test_results_RTLLM2.0/full_run/ (per-problem result.json, agent trace, final RTL, grading logs, summary.csv, charts).", "Results:")

doc.save(OUT)
print(OUT)
