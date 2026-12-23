#!/usr/bin/env python3
"""Word report: VerilogEval Prob144 (Conway's Game of Life) — reference vs SiliconCrew, RTL to GDS."""
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

REPO = Path(__file__).resolve().parents[2]
A = REPO / "Test_results_VerilogEval/case_conwaylife"
B = REPO / "Test_results_VerilogEval/case_conwaylife_3p5ns"
FA, FB = A / "figs", B / "figs"
OUT = A / "SiliconCrew_vs_Reference_ConwayLife_RTL_to_GDS.docx"
NAVY = RGBColor(0x1F, 0x3A, 0x5F)
WS = REPO / "workspace"

ca = json.load(open(A / "collected.json")); cb = json.load(open(B / "collected.json")); runs = json.load(open(B / "runs_3p5.json"))
sa = json.load(open(A / "agent_summary.json")); sb = json.load(open(B / "agent_summary.json"))


def g(c, who, k, s=1.0):
    v = c[who]["orfs"].get(k)
    return None if v is None else v * s


doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.5), Inches(11)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Inches(0.8))
st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
for lvl, size in (("Heading 1", 15), ("Heading 2", 12)):
    s = doc.styles[lvl]; s.font.name = "Calibri"; s.font.size = Pt(size); s.font.bold = True; s.font.color.rgb = NAVY
    s.paragraph_format.space_before = Pt(12); s.paragraph_format.space_after = Pt(5); s.paragraph_format.keep_with_next = True


def para(t, italic=False, size=None, bold=False, align=None):
    p = doc.add_paragraph(); r = p.add_run(t); r.italic = italic; r.bold = bold
    if size: r.font.size = Pt(size)
    if align: p.alignment = align
    return p


def b(lead, text="", style="List Bullet"):
    p = doc.add_paragraph(style=style)
    if lead: p.add_run(lead).bold = True
    p.add_run(text); p.paragraph_format.space_after = Pt(2)


def shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hex_); tcPr.append(sh)


def table(header, rows, widths, font=9, hl=None):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(font); shade(c, "E8EEF5")
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""; r = cells[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(font)
            if hl and (ri, i) in hl:
                shade(cells[i], hl[(ri, i)])
    for i, w in enumerate(widths): t.columns[i].width = Inches(w)
    for row in t.rows:
        for i, w in enumerate(widths): row.cells[i].width = Inches(w)
    doc.add_paragraph()


def fig(png, caption, width=6.8):
    doc.add_picture(str(small(png)), width=Inches(width)); doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    para(caption, italic=True, size=8.5, align=WD_ALIGN_PARAGRAPH.CENTER)


def side(left, right, lcap, rcap, width=3.35, head=("Reference (VerilogEval's own RTL)", "SiliconCrew (designed from the spec alone)")):
    t = doc.add_table(rows=3 if head else 2, cols=2); t.alignment = WD_TABLE_ALIGNMENT.CENTER
    off = 0
    if head:
        for i, h in enumerate(head):
            c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(9)
            c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER; shade(c, "E8EEF5")
        off = 1
    for i, (img, cap) in enumerate(((left, lcap), (right, rcap))):
        c = t.rows[off].cells[i]; c.text = ""; p = c.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(small(img, 700)), width=Inches(width))
        c2 = t.rows[off + 1].cells[i]; c2.text = ""; r = c2.paragraphs[0].add_run(cap); r.italic = True; r.font.size = Pt(8)
        c2.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()


def code_side(lsrc, rsrc, lh, rh, size=6.5):
    t = doc.add_table(rows=2, cols=2); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, (h, src) in enumerate(((lh, lsrc), (rh, rsrc))):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(9); shade(c, "E8EEF5")
        c = t.rows[1].cells[i]; c.text = ""
        for k, line in enumerate(src.rstrip().splitlines()):
            p = c.paragraphs[0] if k == 0 else c.add_paragraph()
            p.paragraph_format.space_after = Pt(0); p.paragraph_format.space_before = Pt(0)
            r = p.add_run(line); r.font.name = "Courier New"; r.font.size = Pt(size)
    for row in t.rows:
        for i in range(2): row.cells[i].width = Inches(3.45)
    doc.add_paragraph()


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


_CACHE = A / "figs" / "_docx"


def small(png, maxw=1100):
    """JPEG copy, at most maxw px wide, so the .docx stays a sensible size."""
    from PIL import Image
    _CACHE.mkdir(parents=True, exist_ok=True)
    png = Path(png); out = _CACHE / (png.parent.parent.name + "_" + png.stem + ".jpg")
    im = Image.open(png).convert("RGB")
    if im.width > maxw:
        im = im.resize((maxw, round(im.height * maxw / im.width)), Image.LANCZOS)
    im.save(out, "JPEG", quality=72, optimize=True)
    return out


fmt = lambda v, d=0: "—" if v is None else f"{v:,.{d}f}"

# ======================================================================= title
t = doc.add_paragraph(); r = t.add_run("SiliconCrew vs the reference design, RTL to GDS"); r.bold = True; r.font.size = Pt(22); r.font.color.rgb = NAVY
para("Case study: VerilogEval Prob144, Conway's Game of Life on a 16×16 wrap-around grid (the largest design in VerilogEval)", size=12)
para(f"Runs: 21 December 2026 · SkyWater 130 nm (sky130hd) · OpenROAD flow · agent model: frontier LLM · same physical targets for both designs", italic=True, size=9)

doc.add_heading("Summary", level=1)
b("Both designs are correct, down to the routed gates. ", "The benchmark's hidden testbench (5,023 checks) passes with 0 mismatches on both RTLs and on both final routed netlists (gate-level simulation).")
b("At the 10 ns clock SiliconCrew worked first time, but its chip is bigger. ", f"Spec to finished layout took {sa['wall_sec']/60:.1f} minutes and ${sa['cost_usd']:.2f} with no fixes. Its layout is 25% larger in area, uses 15% more power and runs 11% slower than the reference. The cause is a less efficient way of counting neighbours (section 6).")
b("At a tight 3.5 ns clock SiliconCrew found and fixed its own timing failure. ", "Its first layout missed timing by 0.10 ns. The agent read the critical path, saw a chain of adders, rewrote the RTL to share row sums and re-ran the flow, all without help.")
b("After the fix it beat the reference. ", "The final design runs at 360 MHz vs 308 MHz (+17%) in 11% less placed area, with the same power and 3% less wiring. It took 7.1 minutes and $0.28.")
b("Where it lacked: ", "its first-draft RTL is not area-optimal. It only optimizes when a constraint forces it to, and at the relaxed 10 ns clock nothing did. It also didn't run a formal equivalence check or measure coverage, and it said so in its own report.")

table(["", "Reference @10 ns", "SiliconCrew @10 ns", "Reference @3.5 ns", "SiliconCrew @3.5 ns (after its fix)"], [
    ["Hidden test, RTL", "PASS 0/5023", "PASS 0/5023", "PASS 0/5023", "PASS 0/5023"],
    ["Hidden test, routed gates", "PASS 0/5023", "PASS 0/5023", "PASS 0/5023", "PASS 0/5023"],
    ["Timing met", "yes (+6.54 ns)", "yes (+6.12 ns)", "yes (+0.25 ns)", "yes (+0.72 ns)"],
    ["Max clock", f"{g(ca,'reference','finish__timing__fmax',1e-6):.0f} MHz", f"{g(ca,'siliconcrew','finish__timing__fmax',1e-6):.0f} MHz", f"{g(cb,'reference','finish__timing__fmax',1e-6):.0f} MHz", f"{g(cb,'siliconcrew','finish__timing__fmax',1e-6):.0f} MHz"],
    ["Placed std-cell area (µm²)", fmt(g(ca,'reference','finish__design__instance__area__stdcell')), fmt(g(ca,'siliconcrew','finish__design__instance__area__stdcell')), fmt(g(cb,'reference','finish__design__instance__area__stdcell')), fmt(g(cb,'siliconcrew','finish__design__instance__area__stdcell'))],
    ["Die area (µm²)", fmt(g(ca,'reference','finish__design__die__area')), fmt(g(ca,'siliconcrew','finish__design__die__area')), fmt(g(cb,'reference','finish__design__die__area')), fmt(g(cb,'siliconcrew','finish__design__die__area'))],
    ["Total power (mW)", fmt(g(ca,'reference','finish__power__total',1e3),2), fmt(g(ca,'siliconcrew','finish__power__total',1e3),2), fmt(g(cb,'reference','finish__power__total',1e3),2), fmt(g(cb,'siliconcrew','finish__power__total',1e3),2)],
    ["Routed wirelength (µm)", fmt(g(ca,'reference','detailedroute__route__wirelength')), fmt(g(ca,'siliconcrew','detailedroute__route__wirelength')), fmt(g(cb,'reference','detailedroute__route__wirelength')), fmt(g(cb,'siliconcrew','detailedroute__route__wirelength'))],
    ["Final route DRC errors", "0", "0", "0", "0"],
    ["Agent time / cost", "—", f"{sa['wall_sec']/60:.1f} min / ${sa['cost_usd']:.2f}", "—", f"{sb['wall_sec']/60:.1f} min / ${sb['cost_usd']:.2f}"],
], [1.55, 1.25, 1.3, 1.25, 1.55], font=8.5,
    hl={(3, 2): "FBE3E3", (4, 2): "FBE3E3", (5, 2): "FBE3E3", (6, 2): "FBE3E3", (7, 2): "FBE3E3", (3, 4): "E3F4E8", (4, 4): "E3F4E8", (5, 4): "E3F4E8", (7, 4): "E3F4E8"})
para("Red cells are worse than the reference; green cells are better. Power is at each run's own target clock, so the 3.5 ns runs use about 3× the power of the 10 ns runs.", italic=True, size=8.5)

# ======================================================================= 1
doc.add_heading("1. The design and why it was chosen", level=1)
b("Largest design in VerilogEval. ", "Its reference synthesizes to 2,872 standard cells, the most of all 156 problems (next is rule110 with 2,670). Only three VerilogEval designs pass 2,000 cells; most are a handful of gates, too small for a meaningful layout.")
b("What it does: ", "256 flip-flops hold a 16×16 board. Every clock, each cell counts its 8 neighbours, with the edges wrapping round like a torus, and lives or dies by Conway's rules. load copies a new board in.")
b("Why it's a good test: ", "it is wide (256 parallel next-state functions), heavy on arithmetic (neighbour counting) and easy to get wrong at the wrap-around edges. Counting is the critical path, so the RTL structure directly sets speed and area.")
para("Specification given to SiliconCrew (word for word, nothing else):", bold=True, size=9.5)
spec = (Path(ca["reference"]["netlist"]).parents[6] / "TopModule.sv")  # placeholder to keep paths explicit
code_side((REPO / "Test_results_VerilogEval/case_conwaylife/agent/prompt.txt").read_text().split("-----8<-----")[1].strip(),
          "Physical targets added for both designs:\n\n- platform: sky130hd (SkyWater 130 nm)\n- clock: 10 ns (main run), 3.5 ns (stress run)\n- flow: synthesis, floorplan, placement,\n  clock tree, global + detailed route, GDSII\n- ORFS defaults otherwise\n  (40% core utilization, aspect ratio 1)",
          "VerilogEval spec (Prob144_conwaylife_prompt.txt)", "Physical targets", size=6.8)
para("The reference has no layout of its own in VerilogEval; the benchmark only gives RTL. To get one, the reference RTL was run "
     "through exactly the same SiliconCrew/OpenROAD flow, with the same settings, giving the reference layout used throughout.", italic=True, size=9)

# ======================================================================= 2
doc.add_heading("2. How the comparison was run", level=1)
table(["Step", "Reference", "SiliconCrew"], [
    ["RTL", "VerilogEval's own reference RTL (RefModule renamed to TopModule)", "Written by the agent from the spec text alone"],
    ["Who drove the flow", "Harness script: one start_synthesis call, max_stage=finish", "Headless frontier LLM agent with only SiliconCrew's MCP tools: no shell, no web, no access to the reference or hidden test"],
    ["Physical flow", "Yosys → floorplan → place → CTS → global route → detailed route → GDSII (ORFS, sky130hd)", "Same tools, same settings, started by the agent itself"],
    ["Verification", "None needed (it is the reference)", "Agent wrote its own testbench, simulated RTL, then ran a gate-level sim of its own final netlist"],
    ["Independent grading", "Hidden testbench, RTL and routed netlist", "Same hidden testbench, RTL and routed netlist"],
], [1.25, 2.6, 3.0], font=8.5)
b("Grading at gate level: ", "the final routed netlist (6_final.v) of each run was simulated with the SkyWater cell models against the benchmark's hidden testbench, so the layouts themselves are proven functional, not only the RTL.")
b("PPA source: ", "every number comes from OpenROAD's own final report (6_report.json): typical corner, parasitics extracted from the real routing.")

# ======================================================================= 3
page_break()
doc.add_heading("3. Results at the 10 ns clock", level=1)
fig(FA / "chart_ratio.png", "Figure 1. SiliconCrew ÷ reference for each metric (10 ns). Above 1.0 is bigger, except max clock where higher is better.", 6.4)
b("Same function, more silicon. ", "Every size metric is about 25% higher: 3,968 vs 2,872 cells after synthesis, and a die 1.25× larger.")
b("Slower but well within target. ", "Max clock is 258 MHz vs 289 MHz. Both have more than 6 ns of slack at the 10 ns (100 MHz) target.")
b("Power follows area. ", "6.4 vs 5.6 mW (+15%). More gates switching means more switching and internal power; leakage is negligible for both.")
fig(FA / "chart_cellmix.png", "Figure 2. Where the area goes. Both have exactly 256 flip-flops, but SiliconCrew's are enable-flops (edfxtp, 1.5× the size of a plain dfxtp).", 6.4)
fig(FA / "chart_power.png", "Figure 3. Power breakdown at 10 ns (typical corner).", 6.2)
fig(FA / "chart_drc.png", "Figure 4. Detailed-routing DRC violations per repair iteration. Both converge to 0. SiliconCrew's larger design needed 7 iterations vs 5.", 6.2)

# ======================================================================= 4
page_break()
doc.add_heading("4. Layouts side by side (10 ns)", level=1)
para("All images except the GDS renders are OpenROAD's own screenshots, saved by the flow. The two chips are drawn at the same scale "
     f"relative to their own die: the reference die is {ca['reference']['gds']['die_um'][0]:.0f} µm square, SiliconCrew's is {ca['siliconcrew']['gds']['die_um'][0]:.0f} µm.", size=9.5)
for n, cap in (("final_all", "Final routed chip (all layers)"), ("final_placement", "Cell placement"), ("final_routing", "Routing"),
               ("final_clocks", "Clock tree (CTS)"), ("final_congestion", "Routing congestion"), ("final_ir_drop", "IR drop on the power grid"),
               ("final_worst_path", "Worst timing path highlighted")):
    side(FA / f"reference_{n}.png", FA / f"siliconcrew_{n}.png", f"Reference: {cap}", f"SiliconCrew: {cap}")
side(FA / "reference_gds_full.png", FA / "siliconcrew_gds_full.png", "Reference GDSII render (metal 1–5, poly, diffusion)", "SiliconCrew GDSII render")
side(FA / "reference_gds_zoom.png", FA / "siliconcrew_gds_zoom.png", "Reference: 40 µm close-up of standard cells and wiring", "SiliconCrew: same 40 µm window")
b("What the images show: ", "both are clean, evenly placed and fully routed, with no hot spots. Congestion and IR drop are low on both (worst VDD drop about 0.12 mV on both).")
b("Clock tree: ", f"{g(ca,'reference','finish__design__instance__count__class:clock_buffer'):.0f} clock buffers on the reference and {g(ca,'siliconcrew','finish__design__instance__count__class:clock_buffer'):.0f} on SiliconCrew's, with skew of 0.017 vs 0.020 ns. Both are excellent.")

# ======================================================================= 5
page_break()
doc.add_heading("5. Simulation side by side", level=1)
table(["Test", "Reference", "SiliconCrew"], [
    ["Hidden testbench on RTL (blinker, glider, acorn 2000 steps, random boards)", "0 mismatches / 5,023", "0 mismatches / 5,023"],
    ["Hidden testbench on the final routed gate netlist", "0 mismatches / 5,023", "0 mismatches / 5,023"],
    ["Agent's own testbench, RTL", "—", "TEST PASSED (glider across wrap edges, corner cluster, 20 random boards × 30 steps, load mid-run)"],
    ["Agent's own testbench, gate level", "—", "TEST PASSED on synth_0001's netlist"],
], [3.0, 1.5, 2.35], font=8.5)
para("The board pictures below come from a separate glider + blinker + wrap-edge block run on all four models (RTL and routed gates for each design). "
     "All four produce identical boards on every cycle.", size=9.5)
fig(FA / "sim_reference_rtl_boards.png", "Figure 5a. Reference RTL: glider moving diagonally, blinker oscillating, block across the left/right wrap edge staying still.", 6.8)
fig(FA / "sim_siliconcrew_rtl_boards.png", "Figure 5b. SiliconCrew RTL: identical.", 6.8)
fig(FA / "sim_siliconcrew_gate_boards.png", "Figure 5c. SiliconCrew's routed gate netlist (gate-level simulation with sky130 cell models): identical.", 6.8)
side(FA / "sim_reference_gate_wave.png", FA / "sim_siliconcrew_gate_wave.png", "Reference routed netlist: waveform (rows of q as hex)", "SiliconCrew routed netlist: same waveform")
para("Hidden testbench output on SiliconCrew's routed netlist (last lines):", bold=True, size=9)
code_side("\n".join((A / "hidden_gate_reference.log").read_text().strip().splitlines()[-4:]),
          "\n".join((A / "hidden_gate_siliconcrew.log").read_text().strip().splitlines()[-4:]), "Reference gate-level", "SiliconCrew gate-level", size=7)

# ======================================================================= 6
page_break()
doc.add_heading("6. The RTL side by side, and why SiliconCrew's 10 ns chip is bigger", level=1)
code_side((WS / "case_conwaylife_reference/TopModule.sv").read_text(), (WS / "case_conwaylife_siliconcrew/TopModule.sv").read_text(),
          "Reference RTL (VerilogEval)", "SiliconCrew RTL, 10 ns run (first and final draft)", size=6.2)
b("Reference trick: ", "it adds the 8 neighbours in 3 bits (so 8 wraps to 0, harmless), ORs in the cell itself and checks for 3. That one test covers both 'exactly 3' and 'alive with 2', so each cell needs one small adder tree and one compare.")
b("SiliconCrew's version: ", "a 4-bit running sum of 8 values computed one after another, then a case statement. This is correct and readable, but Yosys builds a longer adder chain per cell, ×256 cells.")
b("Enable flip-flops: ", "the case '2 → keep q' lets synthesis use flops with a built-in enable (edfxtp), which are 1.5× bigger than plain flops. That's +2.6k µm² for the same 256 bits.")
b("Not a bug, a missed optimization. ", "Nothing in the spec or the 10 ns target asked for better; with 6 ns of slack the agent had no failure to react to. Section 7 shows it does optimize when a target forces it.")

# ======================================================================= 7
page_break()
doc.add_heading("7. Stress test at 3.5 ns: how SiliconCrew fixed itself", level=1)
para("To see how the agent handles a real physical-design failure, both designs were rerun at a 3.5 ns clock (286 MHz). That is "
     "faster than SiliconCrew's 10 ns design can go (258 MHz) and close to the reference's limit. Nothing else changed, and the agent started again from the spec.", size=9.5)
table(["Time", "What happened", "Tool / evidence"], [
    ["0:00–0:25", "Wrote spec, RTL (adder-chain form, similar to its 10 ns design) and testbench; lint clean; RTL sim passed", "write_spec, write_file, linter_tool, run_simulation"],
    ["0:25–4:25", "Full flow to GDS, first attempt (synth_0001)", "start_synthesis(max_stage=finish), get_synthesis_status"],
    ["4:27", "Timing missed: worst slack −0.10 ns, total −1.74 ns, 55 failing paths", "run_sta on synth_0001"],
    ["4:27", "Diagnosis in its own words: 'The critical path is a chain of full adders feeding the enable pin'", "run_sta critical-path report"],
    ["4:36", "Rewrote the RTL: 3-cell row sums (2 bits) computed once and shared by the rows above and below, then one small add per cell; next = total==3 | (total==4 & self)", "write_file"],
    ["4:38–4:40", "Re-verified before spending another layout run: RTL sim passed (705 checks), lint clean", "run_simulation, linter_tool"],
    ["4:42–6:44", "Full flow again (synth_0002)", "start_synthesis"],
    ["6:45", "Timing met: +0.72 ns setup, +0.81 ns hold; minimum period 2.78 ns", "run_sta on synth_0002"],
    ["6:48", "Gate-level sim of the new routed netlist passed", "run_simulation(mode=post_synth)"],
    ["6:54–7:00", "Wrote the design-report summary, including the failed first attempt and what was not verified", "write_report_note, get_design_report"],
], [0.85, 3.9, 2.1], font=8)
fig(FB / "chart_timeline.png", "Figure 6. The agent's actions over time at 3.5 ns. Orange is diagnosis/sign-off. The gap at 4.5 min is the timing miss and RTL rewrite.", 6.6)
fig(FB / "chart_fix.png", "Figure 7. Reference vs SiliconCrew's first try vs its final design at 3.5 ns. The dashed line is the 286 MHz target.", 6.6)
b("First try failed timing, then got bloated by the tool's repair. ", f"OpenROAD inserted {runs['try1'].get('finish__design__instance__count__class:timing_repair_buffer',0):.0f} repair buffers trying to save it, so placed area grew to 65.7k µm² and power to 21.6 mW, and it still missed.")
b("The fix was architectural, not a knob. ", "The agent didn't loosen the clock, raise utilization or retry with different flow settings. It changed the logic structure, which is what a designer would do for a cell-delay-limited path.")
b("Result: ", "360 MHz (26% margin over target), placed area 41.6k µm² (−37% vs its first try, −11% vs the reference), with the same 256 plain flip-flops as the reference.")
code_side((WS / "case_conwaylife_siliconcrew_3p5ns/synth_runs/synth_0001/inputs/TopModule.sv").read_text() if (WS / "case_conwaylife_siliconcrew_3p5ns/synth_runs/synth_0001/inputs/TopModule.sv").exists() else "(input snapshot not found)",
          (WS / "case_conwaylife_siliconcrew_3p5ns/TopModule.sv").read_text(), "First try (synth_0001): missed timing by 0.10 ns", "After the agent's fix (synth_0002): met with +0.72 ns", size=5.8)
side(FB / "siliconcrew_try1_final_worst_path.png", FB / "siliconcrew_final_worst_path.png", "First try: worst path, failing (−0.10 ns)", "After the fix: worst path, passing (+0.72 ns)",
     head=("SiliconCrew first try", "SiliconCrew after its fix"))
fig(FB / "chart_ratio.png", "Figure 8. Final comparison at 3.5 ns: SiliconCrew's fixed design ÷ reference.", 6.4)
side(FB / "reference_final_all.png", FB / "siliconcrew_final_all.png", f"Reference at 3.5 ns: die {cb['reference']['gds']['die_um'][0]:.0f} µm", f"SiliconCrew at 3.5 ns: die {cb['siliconcrew']['gds']['die_um'][0]:.0f} µm")
side(FB / "reference_final_placement.png", FB / "siliconcrew_final_placement.png", "Reference placement at 3.5 ns", "SiliconCrew placement at 3.5 ns")
para("Hidden testbench at 3.5 ns: both RTLs and both final routed netlists pass with 0 mismatches in 5,023 samples.", bold=True, size=9.5)

# ======================================================================= 8
page_break()
doc.add_heading("8. SiliconCrew's own view of its work", level=1)
para("Screenshots of the SiliconCrew workbench's Results page for each session. It is computed from the runs themselves, and every check "
     "names the run behind it and whether that run still matches the current files.", size=9.5)
side(FA / "reference_workbench.png", FA / "siliconcrew_workbench.png", "Reference session (flow only, so lint and sim are 'not run')",
     "SiliconCrew session at 10 ns: lint, RTL sim, timing, sign-off, gate sim all current", width=3.4)
side(FB / "reference_workbench.png", FB / "siliconcrew_workbench.png", "Reference at 3.5 ns", "SiliconCrew at 3.5 ns, with its summary note", width=3.4)
b("It reports its own gaps. ", "Both agent summaries list what wasn't verified: no formal equivalence check, no coverage measurement, no independent-oracle review. The 10 ns run also flagged that q is unknown until the first load.")
b("Its tests were strong. ", "In both runs it wrote an independent 2D-array model inside the testbench and checked every cycle across the wrap edges, random boards and load-during-run. That's a better test than a few fixed patterns, and it agreed with the hidden testbench.")

# ======================================================================= 9
doc.add_heading("9. Where it performed well and where it lacked", level=1)
doc.add_heading("Performed well", level=2)
b("Correct first time, ", "at RTL and at gate level, on the largest VerilogEval design, with no debugging needed in either run.")
b("Complete flow without help: ", "spec, RTL, lint, testbench, RTL sim, full layout, STA, gate-level sim and a written report in 4–7 minutes for about $0.30.")
b("Real self-correction: ", "it detected a timing failure from STA, found the cause in the critical path, made an architectural fix, re-verified before re-running layout, and ended up better than the reference.")
b("Honest reporting: ", "its report notes state the failed first attempt and the checks it skipped.")
doc.add_heading("Lacked", level=2)
b("Area efficiency of the first draft: ", "+25% area and +15% power at 10 ns. It writes the straightforward version first and only optimizes when a constraint fails.")
b("Knew the better structure but didn't use it by default: ", "the row-sum design it wrote at 3.5 ns is 26% smaller after synthesis than its 10 ns design (37.1k vs 50.0k µm²). It wasn't asked to minimize area, so it didn't.")
b("No formal equivalence or coverage: ", "the gate-level sim is its only netlist-vs-RTL evidence. Both checks exist as tools but weren't used.")
b("No use of debug tools needed here, ", "so this case does not exercise waveform debugging. The RTLLM run showed that is where misread specs slip through.")

doc.add_heading("10. Recommendations", level=1)
b("Add an explicit PPA goal to the prompt, ", "for example 'minimize area at the target clock', or run the pareto-sweep skill after timing is met. That would push the agent to the better structure even when there's slack.")
b("Make sign-off include equivalence checking ", "(the flow has run_equiv) so the netlist is proven equal to the RTL, not only simulated.")
b("Use the stress test as a standard check: ", "rerunning at a tighter clock is a cheap way to see whether an agent can close timing. Here it did, in one iteration.")

# ======================================================================= appendix
doc.add_heading("Appendix: every output, where to find it", level=1)
table(["What", "Path (in the repository)"], [
    ["This report and figures", "Test_results_VerilogEval/case_conwaylife/ (figs/), case_conwaylife_3p5ns/ (figs/)"],
    ["Reference sessions (RTL, all ORFS runs, GDS, reports)", "workspace/case_conwaylife_reference/, workspace/case_conwaylife_reference_3p5ns/"],
    ["SiliconCrew sessions (spec, RTL, testbench, sims, runs, notes)", "workspace/case_conwaylife_siliconcrew/, workspace/case_conwaylife_siliconcrew_3p5ns/"],
    ["Final layouts (GDSII)", "<session>/synth_runs/<run>/orfs_results/sky130hd/TopModule/base/6_final.gds"],
    ["Final routed netlists", "…/6_final.v (used for the gate-level hidden tests)"],
    ["OpenROAD metrics", "…/orfs_logs/sky130hd/TopModule/base/6_report.json"],
    ["Agent transcripts (every message and tool call)", "case_conwaylife*/agent/agent_events.jsonl; workspace/<session>/attempt_events.jsonl"],
    ["Hidden-test logs", "case_conwaylife*/hidden_rtl_*.log, hidden_gate_*.log"],
    ["Scripts", "scripts/sc_benchmark/case_study.py, case_collect.py, case_charts.py, gate_sim.py, conway_viz.py, render_gds.py, make_case_docx.py"],
    ["Live workbench", "http://localhost:3000/w/case_conwaylife_siliconcrew (and the other three session names)"],
], [2.4, 4.4], font=8)

doc.save(OUT)
print(OUT)
