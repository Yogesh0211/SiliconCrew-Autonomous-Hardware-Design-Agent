#!/usr/bin/env python3
"""SiliconCrew overview + teaching guide (RTL to GDS) as a Word document."""
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUT = Path("docs/education/SiliconCrew_Overview_and_Teaching_Guide.docx")
FLOW = Path("docs/education/flow.png")
NAVY = RGBColor(0x1F, 0x3A, 0x5F)

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.5), Inches(11)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Inches(0.9))
n = doc.styles["Normal"]; n.font.name = "Calibri"; n.font.size = Pt(11)
n.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
for lvl, size in (("Heading 1", 16), ("Heading 2", 13)):
    s = doc.styles[lvl]; s.font.name = "Calibri"; s.font.size = Pt(size); s.font.bold = True; s.font.color.rgb = NAVY
    s.paragraph_format.space_before = Pt(14); s.paragraph_format.space_after = Pt(6); s.paragraph_format.keep_with_next = True


def para(text, italic=False, size=None, bold=False):
    p = doc.add_paragraph(); r = p.add_run(text); r.italic = italic; r.bold = bold
    if size: r.font.size = Pt(size)
    return p


def b(lead, text="", level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    if lead: p.add_run(lead).bold = True
    p.add_run(text); p.paragraph_format.space_after = Pt(3)


def num(lead, text=""):
    p = doc.add_paragraph(style="List Number")
    if lead: p.add_run(lead).bold = True
    p.add_run(text); p.paragraph_format.space_after = Pt(3)


def shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hex_); tcPr.append(sh)


def table(header, rows, widths, font=9.5):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(font); shade(c, "E8EEF5")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""; r = cells[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(font)
    t.autofit = False
    for i, w in enumerate(widths): t.columns[i].width = Inches(w)
    for row in t.rows:
        for i, w in enumerate(widths): row.cells[i].width = Inches(w)
    doc.add_paragraph()


# ------------------------------------------------------------------ title
t = doc.add_paragraph(); r = t.add_run("SiliconCrew"); r.bold = True; r.font.size = Pt(26); r.font.color.rgb = NAVY
para("What it is, how it works, and how to use it to teach the RTL-to-GDS flow", size=13)
para("Project overview and teaching guide · December 2026", italic=True, size=10)

# ------------------------------------------------------------------ 1
doc.add_heading("1. What SiliconCrew does", level=1)
para("SiliconCrew is an AI agent for digital chip design. You describe a circuit in plain English. "
     "The agent writes a specification, writes the Verilog, tests it, fixes its own bugs, and takes the design "
     "all the way to a physical chip layout (GDSII) on the open-source SkyWater 130 nm process.")
b("It's more than a code generator. ", "The agent runs real EDA tools at every step and reacts to what they report: lint warnings, failing simulations, timing violations, routing errors.")
b("The full flow is in one place. ", "Spec, RTL, testbench, waveforms, schematic, layout and the final design report all live in one session workspace.")
b("It's open source end to end. ", "Icarus Verilog, Verilator, Yosys, OpenROAD (ORFS), OpenSTA, SymbiYosys and the SkyWater PDK. There are no licence costs, which matters for classrooms.")
b("You choose the model. ", "It works with Anthropic, Google (Gemini) or OpenAI models. Gemini has a free tier, useful for students.")
b("It is measured, not just demoed. ", "On NVIDIA's CVDP benchmark it scores 65% (60 of 92), graded in the official container. On RTLLM 2.0 it scored 88% (44 of 50) in our December 2026 run.")

# ------------------------------------------------------------------ 2
doc.add_heading("2. How the pieces fit together", level=1)
para("There are three layers. Every interface reaches the same tools, the same sessions and the same files.")
table(["Layer", "What it is", "Main parts"], [
    ["Interfaces", "Where people (and other AI tools) work",
     "Web workbench (Next.js): chat, file explorer, viewers for spec, code, waveforms, schematics, layout and reports. "
     "MCP server: lets desktop AI assistants, coding-agent CLIs, VS Code or Codex use the same tools."],
    ["Agent", "The 'architect' that plans and acts",
     "LangGraph ReAct loop with a versioned system prompt (prompts/architect/). It calls tools, reads results and decides the next step. "
     "Skills are short expert playbooks it can load on demand."],
    ["Tools and engines", "The real EDA work",
     "About 35 tools: write_spec, write_file, edit_file, linter_tool, run_simulation, waveform_tool, sby_tool (formal), cocotb_tool, "
     "start_synthesis, run_sta, retry_pd, compare_pd_runs, get_design_report. They run Icarus, Verilator, Yosys and OpenROAD (in Docker)."],
], [1.1, 1.6, 4.0])
para("Every action is written to an event log in the session (attempt_events.jsonl). That log is what the web "
     "workbench shows live, and it is how runs can be replayed, audited or graded later.", italic=True, size=10)

# ------------------------------------------------------------------ 3
doc.add_heading("3. How it collaborates", level=1)
para("SiliconCrew is built so people and agents work on the same design, not take turns in separate tools.")
b("Human and agent use the same tools. ", "Anything the agent can do (lint, simulate, synthesize, open a waveform) a person can do by hand in the workbench, on the same event log. You can take over mid-design, or hand back to the agent.")
b("One session, any interface. ", "A design started in a desktop assistant or a coding-agent CLI over MCP can be resumed in the web UI, and the other way round. They share the workspace and session database.")
b("Notes with an author. ", "The design report holds measurements only. Opinions live in notes (summary, analysis, risk, recommendation, question). Each note records who wrote it (the user, the agent with its model, or an MCP client). The agent and the user each keep their own summary.")
b("Notes point at live numbers. ", "A note writes {{synth_0003:metric.area}} instead of typing a number. If the run changes, the note is marked outdated instead of silently going wrong.")
b("Templates you can fork. ", "Finished designs are packaged as templates under examples/ (15 today, for example traffic_light, alu4, sync_fifo, uart_core, aes_invsbox). Anyone can preview one; forking makes a private copy to keep working on.")
b("Works alongside other AI agents. ", "Over MCP, any agent (Codex, Copilot and others) can drive the toolchain. The benchmark harness in this repo uses that to run a headless coding agent on 50 problems.")
b("Plugins add any open-source EDA tool. ", "A tool can be added with a short YAML file (plugins/yosys-stat is about 30 lines). It then appears to the agent, the web UI and MCP clients at once.")

# ------------------------------------------------------------------ 4
doc.add_heading("4. How the flow works: RTL to GDS", level=1)
doc.add_picture(str(FLOW), width=Inches(6.7)); doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
c = para("Figure 1. The SiliconCrew flow. Blue is the logic (front-end) half; green is the physical (back-end) half.", italic=True, size=9)
c.alignment = WD_ALIGN_PARAGRAPH.CENTER
table(["Step", "What happens", "Tool", "What you see"], [
    ["1. Spec", "Ports, widths, behaviour and clock target written as YAML; an SDC timing file is generated", "write_spec", "Spec viewer"],
    ["2. RTL", "Synthesizable Verilog that matches the spec's module signature", "write_file / edit_file", "Code viewer"],
    ["3. Lint", "Static checks for width mismatches, latches, undriven signals", "linter_tool (Verilator)", "Warnings with codes"],
    ["4. Simulate", "Self-checking testbench runs; prints PASS or FAIL and dumps a VCD", "run_simulation (Icarus) or cocotb_tool", "Log + waveform"],
    ["5. Debug", "On failure: look at the signals at the failing time, find the cause, fix, re-run", "waveform_tool", "Waveform viewer"],
    ["6. Formal (optional)", "Prove properties with bounded model checking", "sby_tool (SymbiYosys)", "Proof result / counterexample"],
    ["7. Synthesis", "RTL becomes a gate netlist of sky130 standard cells", "start_synthesis (Yosys in ORFS)", "Cell count, area, schematic"],
    ["8. Floorplan → Place → CTS → Route", "Die size and power grid, cell placement, clock tree, wiring", "start_synthesis (OpenROAD), retry_pd", "Per-stage reports, layout"],
    ["9. Finish", "Final GDSII layout file", "start_synthesis", "Layout viewer"],
    ["10. Sign-off", "Static timing (WNS/TNS), gate-level simulation of the real netlist", "run_sta, run_simulation mode=post_synth", "Timing report, gate-sim result"],
    ["11. Report", "Newest verdict per check, and whether it still matches today's files", "get_design_report, write_report_note", "Report viewer + notes"],
], [1.25, 2.55, 1.6, 1.3], font=8.5)
para("The flow can stop at any stage (for example max_stage='synth' for a 10-second synthesis-only run), and a "
     "failed physical stage can be retried from where it failed with new settings instead of starting over.")

# ------------------------------------------------------------------ 5
doc.add_heading("5. What is new about it", level=1)
b("Spec first, then code. ", "The agent writes and checks a machine-readable spec before any Verilog, so the interface is fixed before implementation.")
b("Debugs from waveforms, not guesses. ", "Its method says to inspect the signals at the failing cycle before changing code, the way an engineer would.")
b("A report that can't go stale quietly. ", "The design report is computed when read, from the runs themselves. Every verdict names the run behind it and flags whether that run still matches the current files. There is deliberately no single 'PASS' badge.")
b("Evidence-backed notes. ", "A risk or recommendation must cite a run, file or anchor. Numbers are referenced, never typed.")
b("Second opinions built in. ", "The independent-oracle skill runs a blind check that reads only the spec and judges the design as a black box. It's aimed at the failure we measured on RTLLM, where the agent's own tests shared its misreading of the spec.")
b("Full physical design in the loop. ", "Most AI hardware projects stop at Verilog. SiliconCrew carries on to placement, routing, timing and GDSII, and has skills for fixing timing and routing failures and for exploring power/performance/area trade-offs (pd-diagnosis, pareto-sweep).")
b("Honest benchmarking. ", "Results are graded in the benchmark's own container, and a leak detector rejects any run that could have read grader files.")
b("One toolchain for chat, IDE and other agents. ", "Tools are defined once and exposed to the web UI and to every MCP client automatically.")

# ------------------------------------------------------------------ 6
doc.add_heading("6. Using SiliconCrew to teach RTL to GDS", level=1)
para("Teaching the complete flow is usually hard. Commercial tools need licences and lab machines, and the open-source tools are "
     "scattered and fiddly to install. Students rarely get past simulation. SiliconCrew puts the whole flow behind one interface, "
     "with every intermediate result visible. Students can spend their time on understanding each step instead of on setup.")

doc.add_heading("Four ways a student can work", level=2)
table(["Mode", "How it works", "Best for"], [
    ["Watch", "The instructor or student gives the agent a spec and watches each tool call, result and fix appear live.", "First lecture on a topic; seeing the whole flow once end to end"],
    ["Drive by hand", "The student does every step themselves in the workbench (write RTL, lint, simulate, synthesize) with no agent.", "Labs where the skill itself is being assessed"],
    ["Pair with the agent", "The student leads; the agent reviews, explains warnings, suggests a fix or reads a timing report with them.", "Debugging practice; back-end stages students find opaque"],
    ["Check the agent", "The agent produces a design; the student must find what is wrong with it or prove it right.", "Verification thinking; advanced students"],
], [1.3, 3.5, 1.9])

doc.add_heading("A suggested 8-week lab sequence", level=2)
table(["Week", "Topic", "Lab using SiliconCrew", "Starter template"], [
    ["1", "Flow overview", "Fork a finished design, open every viewer, trace spec → layout", "traffic_light"],
    ["2", "Combinational RTL + lint", "Write the design, fix every lint warning, explain each code", "alu4, ubcd_decoder"],
    ["3", "Testbenches and simulation", "Write a self-checking testbench; read the waveform", "cla4, array_multiplier"],
    ["4", "FSMs and debugging", "Debug a deliberately broken FSM using waveforms only", "seq_detector_0011, traffic_light"],
    ["5", "Memories and FIFOs", "Build a FIFO; add formal properties for full/empty", "sync_fifo"],
    ["6", "Synthesis", "Compare cell count and area of two architectures", "lfsr8, pwm_generator"],
    ["7", "Place, route, timing", "Tighten the clock until timing fails; read the critical path; fix it", "Student's own design"],
    ["8", "Sign-off + mini project", "Full flow to GDS with gate-level sim; final report with notes", "uart_core or own design"],
], [0.5, 1.5, 3.2, 1.5], font=9)

doc.add_heading("How an instructor sets it up", level=2)
num("Host it once. ", "Run docker-compose up on a lab server (backend, frontend and Docker for OpenROAD), or let each student install it locally. One lab server avoids 30 OpenROAD installs.")
num("Pick the model and keys. ", "Use a free-tier Gemini key for practice, or a class Anthropic/OpenAI key for harder labs. The cost per problem in our benchmark was about $0.10.")
num("Publish lab starters as templates. ", "Put each lab's starting workspace (spec, partial RTL, testbench skeleton) under examples/<lab-id>/ with a template.json. Students fork it and get their own private copy.")
num("Decide how much help the agent gives. ", "For assessed labs, students drive the tools by hand. For learning labs, the agent is on. Versioned system prompts (prompts/architect/) let you make a 'tutor' variant that explains and asks instead of writing the answer.")
num("Grade from evidence. ", "Each student's design report shows the newest lint, simulation, timing, sign-off and gate-sim verdicts, and whether they still match the submitted files. Notes become the lab write-up, with numbers linked to real runs, so they can't be invented.")
num("Review the process, not only the result. ", "The event log shows every run and fix in order. An instructor can see how a student debugged, not just whether the final test passed.")

doc.add_heading("What students learn that is hard to teach otherwise", level=2)
b("Cause and effect across the whole flow. ", "Changing one line of RTL and watching area, timing and the layout change.")
b("Physical design made concrete. ", "Each back-end stage has its own report and a layout to look at, so floorplan, CTS and routing stop being abstract.")
b("Why verification is hard. ", "Our RTLLM results are a ready-made case study: in all 6 failures the agent's own testbench said PASS. Students can explore why a test written from the same misunderstanding as the design can't catch it.")
b("Working with AI critically. ", "Students learn when to trust the agent, how to check it, and how to state assumptions when a spec is vague. These skills now matter in industry.")

doc.add_heading("Things to watch out for", level=2)
b("Over-reliance. ", "If the agent is always on, students may learn to prompt rather than to design. Keep some labs agent-free and assess them by hand.")
b("Compute. ", "OpenROAD runs in Docker; a full flow on a small design takes minutes and uses a few GB of RAM. Size a shared server for the class, or stop most labs at synthesis.")
b("Process node. ", "SkyWater 130 nm is a real, open process, but older than industry nodes. It's ideal for learning the steps; the numbers won't match modern chips.")
b("AI variation. ", "The same prompt can give different designs on different runs. Ask students to save and cite their runs rather than rely on reproducing them.")

# ------------------------------------------------------------------ 7
doc.add_heading("7. Summary", level=1)
b("", "SiliconCrew takes a design from plain-English spec to GDSII with real open-source tools, and the agent fixes its own errors along the way.")
b("", "People, the agent and other AI tools work on the same sessions, tools and evidence-linked report.")
b("", "For teaching, it removes the setup barrier to the full RTL-to-GDS flow. It also lets instructors pick how much the AI helps, and grade from recorded evidence rather than screenshots.")

doc.save(OUT); print(OUT)
