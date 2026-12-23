"""Problem loading, category/size tagging, and hidden-testbench grading for
RTLLM 2.0 and VerilogEval (spec-to-rtl).

The agent never sees anything from this module except `Problem.spec_text`.
Reference RTL and testbenches stay on the harness side and are used only for
grading and for the reference PPA baseline.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field, asdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RTLLM_ROOT = REPO / "Test_RTLLM2.0" / "dataset"
VEVAL_ROOT = REPO / "Test_VerilogEval" / "dataset" / "dataset_spec-to-rtl"

SIM_TIMEOUT_SEC = 60


@dataclass
class Problem:
    suite: str                 # "rtllm" | "verilogeval"
    pid: str                   # stable id, e.g. "adder_8bit" or "Prob050_kmap1"
    top_module: str            # module name the hidden testbench instantiates
    spec_text: str             # the ONLY thing the agent is shown
    ref_files: list[str]       # reference RTL (harness only)
    tb_files: list[str]        # hidden testbench (harness only)
    group: str = ""            # dataset's own grouping (RTLLM folder path)
    category: str = ""         # primary category (see categorize())
    multi_module: bool = False # reference uses more than one module
    is_sequential: bool = False
    spec_words: int = 0
    ref_loc: int = 0
    size: str = ""             # small | medium | large (by ref LOC, refined later by cell count)
    tags: list[str] = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def _strip_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def _loc(src: str) -> int:
    return sum(1 for ln in _strip_comments(src).splitlines() if ln.strip())


def _modules(src: str) -> list[str]:
    return re.findall(r"^\s*module\s+([A-Za-z_][A-Za-z0-9_$]*)", _strip_comments(src), flags=re.M)


def _sequential(src: str) -> bool:
    s = _strip_comments(src)
    return bool(re.search(r"posedge|negedge|always_ff", s))


CATEGORY_ORDER = ["combinational", "fsm", "arithmetic/pipelined", "memory/fifo", "sequential/control"]

_MEM_WORDS = r"fifo|lifo|\bram\b|\brom\b|memory|stack|register file|regfile|\bmem\b|dual.port|buffer"
_FSM_WORDS = r"state machine|\bfsm\b|moore|mealy|sequence detect|traffic|next state|state transition|states?\s*[:(]|one-hot|state diagram|state table"
_ARITH_WORDS = (r"add|adder|subtract|substract|multipl|divid|division|\balu\b|accumulat|booth|"
                r"fixed.point|floating|float|comparator|compare|pipelin|\bsum\b|carry|popcount|"
                r"arithmetic|product|quotient|remainder|signed|overflow|\bmac\b|kmap|karnaugh")


def categorize(name: str, spec: str, ref_src: str, is_seq: bool) -> str:
    text = f"{name} {spec}".lower()
    ref = _strip_comments(ref_src).lower()
    if re.search(_MEM_WORDS, name.lower()) or (re.search(_MEM_WORDS, text) and is_seq and re.search(r"\[\s*[^\]]+\]\s*\w+\s*\[", ref)):
        return "memory/fifo"
    has_state_reg = bool(re.search(r"\b(state|next_state|cur_state|current_state|ns|cs)\b", ref)) and "case" in ref
    if is_seq and (re.search(_FSM_WORDS, text) or has_state_reg):
        return "fsm"
    if re.search(r"pipe", text) or re.search(_ARITH_WORDS, name.lower()):
        return "arithmetic/pipelined"
    if not is_seq:
        if re.search(_ARITH_WORDS, text):
            return "arithmetic/pipelined"
        return "combinational"
    if re.search(_ARITH_WORDS, text):
        return "arithmetic/pipelined"
    return "sequential/control"


def size_from_loc(loc: int) -> str:
    if loc <= 25:
        return "small"
    if loc <= 80:
        return "medium"
    return "large"


def size_from_cells(cells: int | None) -> str | None:
    if cells is None:
        return None
    if cells < 50:
        return "small"
    if cells < 400:
        return "medium"
    return "large"


# --------------------------------------------------------------------------
# RTLLM 2.0
# --------------------------------------------------------------------------

def load_rtllm() -> list[Problem]:
    probs = []
    for desc in sorted(RTLLM_ROOT.rglob("design_description.txt")):
        d = desc.parent
        if d.name.startswith("_"):
            continue
        spec = desc.read_text(errors="replace")
        m = re.search(r"Module name:\s*\n?\s*([A-Za-z_][A-Za-z0-9_]*)", spec)
        top = m.group(1) if m else d.name
        refs = sorted(d.glob("verified_*.v"))
        tbs = [d / "testbench.v"] if (d / "testbench.v").exists() else []
        extra_tb = [p for p in d.glob("*.v") if p not in refs and p.name != "testbench.v"]
        ref_src = "\n".join(p.read_text(errors="replace") for p in refs)
        seq = _sequential(ref_src)
        mods = _modules(ref_src)
        group = str(d.parent.relative_to(RTLLM_ROOT))
        p = Problem(
            suite="rtllm", pid=d.name, top_module=top, spec_text=spec.strip(),
            ref_files=[str(x) for x in refs], tb_files=[str(x) for x in tbs + extra_tb],
            group=group, is_sequential=seq, multi_module=len(mods) > 1,
            spec_words=len(spec.split()), ref_loc=_loc(ref_src),
        )
        cat = categorize(d.name + " " + group, spec, ref_src, seq)
        # The RTLLM folder grouping is authoritative where it is unambiguous.
        g = group.lower()
        if d.name in RTLLM_CATEGORY_OVERRIDES:
            cat = RTLLM_CATEGORY_OVERRIDES[d.name]
        elif "finite state machine" in g or d.name in ("traffic_light", "sequence_detector"):
            cat = "fsm"
        elif g.startswith("memory"):
            cat = "memory/fifo" if d.name in ("asyn_fifo", "LIFObuffer") else ("combinational" if not seq else "sequential/control")
        elif d.name in ("RAM", "ROM"):
            cat = "memory/fifo"
        elif g.startswith("arithmetic") or d.name in ("alu", "pe"):
            cat = "arithmetic/pipelined"
        p.category = cat
        p.size = size_from_loc(p.ref_loc)
        p.tags = [cat, p.size] + (["multi-module"] if p.multi_module else []) + (["sequential"] if seq else ["comb"])
        probs.append(p)
    return probs


# Hand-checked where keyword tagging is misleading (e.g. "frequency divider"
# is a counter, not arithmetic).
RTLLM_CATEGORY_OVERRIDES = {
    "freq_div": "sequential/control", "freq_divbyeven": "sequential/control",
    "freq_divbyfrac": "sequential/control", "freq_divbyodd": "sequential/control",
    "synchronizer": "sequential/control", "parallel2serial": "sequential/control",
    "serial2parallel": "sequential/control", "square_wave": "sequential/control",
    "instr_reg": "sequential/control", "ring_counter": "sequential/control",
    "clkgenerator": "sequential/control", "pulse_detect": "fsm", "signal_generator": "fsm",
    "barrel_shifter": "combinational", "LFSR": "sequential/control",
    "edge_detect": "sequential/control", "width_8to16": "sequential/control",
}


def _rtllm_ref_copy(p: Problem, out_dir: Path) -> list[Path]:
    """Reference files with `verified_<x>` renamed to the expected top name."""
    out = []
    for f in p.ref_files:
        src = Path(f).read_text(errors="replace")
        mods = _modules(src)
        for mname in mods:
            if mname.startswith("verified_") or mname.lower().replace("_", "") == p.top_module.lower().replace("_", ""):
                src = re.sub(rf"\bmodule\s+{re.escape(mname)}\b", f"module {p.top_module}", src)
        dst = out_dir / f"ref_{Path(f).name}"
        dst.write_text(src)
        out.append(dst)
    return out


# --------------------------------------------------------------------------
# VerilogEval v2 spec-to-rtl
# --------------------------------------------------------------------------

def load_verilogeval() -> list[Problem]:
    probs = []
    for prompt in sorted(VEVAL_ROOT.glob("Prob*_prompt.txt")):
        pid = prompt.name[: -len("_prompt.txt")]
        ref = VEVAL_ROOT / f"{pid}_ref.sv"
        tb = VEVAL_ROOT / f"{pid}_test.sv"
        spec = prompt.read_text(errors="replace")
        ref_src = ref.read_text(errors="replace")
        seq = _sequential(ref_src)
        mods = [m for m in _modules(ref_src) if m != "RefModule"]
        name = pid.split("_", 1)[1] if "_" in pid else pid
        p = Problem(
            suite="verilogeval", pid=pid, top_module="TopModule", spec_text=spec.strip(),
            ref_files=[str(ref)], tb_files=[str(tb)], group=name,
            is_sequential=seq, multi_module=len(mods) > 0,
            spec_words=len(spec.split()), ref_loc=_loc(ref_src),
        )
        # VerilogEval prose often mentions "sum"/"compare" for plain gate logic, so
        # only the problem name decides "arithmetic" for combinational problems.
        p.category = categorize(name, "" if not seq else spec, ref_src, seq)
        p.size = size_from_loc(p.ref_loc)
        p.tags = [p.category, p.size] + (["multi-module"] if p.multi_module else []) + (["sequential"] if seq else ["comb"])
        probs.append(p)
    return probs


# --------------------------------------------------------------------------
# grading
# --------------------------------------------------------------------------

def _run(cmd, cwd, timeout):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, errors="replace")
        return r.returncode, r.stdout + r.stderr, False
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "") + (e.stderr or "") if isinstance(e.stdout, str) else ""
        return 124, out + "\nTIMEOUT", True


GRADER_MODES = ["iverilog-2012", "iverilog-2005", "verilator"]


def _tb_top(tb_path: Path) -> str | None:
    mods = _modules(tb_path.read_text(errors="replace"))
    return mods[0] if mods else None


def _compile_and_sim(mode: str, files: list[str], work: Path, tb_top: str | None):
    if mode.startswith("iverilog"):
        gen = "-g2012" if mode.endswith("2012") else "-g2005"
        rc, comp, _ = _run(["iverilog", gen, "-Wno-timescale", "-o", "sim.vvp", *files], work, 60)
        if rc != 0:
            return False, comp, "", False
        rc, sim, to = _run(["vvp", "-n", "sim.vvp"], work, SIM_TIMEOUT_SEC)
        return True, comp, sim, to
    cmd = ["verilator", "--binary", "--timing", "-Wno-fatal", "-Wno-lint", "-Wno-style",
           "-j", "4", "-o", "simx", "--Mdir", "obj_dir", *files]
    if tb_top:
        cmd[1:1] = ["--top-module", tb_top]
    rc, comp, _ = _run(cmd, work, 300)
    if rc != 0:
        return False, comp, "", False
    rc, sim, to = _run(["./obj_dir/simx"], work, SIM_TIMEOUT_SEC)
    return True, comp, sim, to


def grade(p: Problem, dut_files: list[Path], mode: str = "iverilog-2012", keep_dir: Path | None = None) -> dict:
    """Compile the DUT against the hidden testbench and decide pass/fail."""
    work = Path(tempfile.mkdtemp(prefix=f"grade_{p.pid}_"))
    try:
        local = []
        for f in dut_files:
            dst = work / f"dut_{Path(f).name}"
            shutil.copy(f, dst)
            local.append(dst.name)
        if p.suite == "rtllm":
            tbs = []
            for f in p.tb_files:
                shutil.copy(f, work / Path(f).name)
                tbs.append(Path(f).name)
            files = tbs + local
            tb_top = _tb_top(Path(p.tb_files[0]))
            for extra in Path(p.tb_files[0]).parent.iterdir():
                if extra.suffix in (".txt", ".dat", ".mem", ".hex") and extra.name != "design_description.txt":
                    shutil.copy(extra, work / extra.name)
        else:
            shutil.copy(p.tb_files[0], work / "test.sv")
            shutil.copy(p.ref_files[0], work / "ref.sv")
            files = ["test.sv", "ref.sv"] + local
            tb_top = "tb"
        ok, comp, sim, to = _compile_and_sim(mode, files, work, tb_top)
        result = {"grader_mode": mode, "compile_ok": ok, "compile_log": comp[-4000:], "sim_log": sim[-6000:],
                  "passed": False, "timeout": bool(to), "mismatches": None, "fail_reason": ""}
        if not ok:
            result["fail_reason"] = "compile_error"
            return result
        if p.suite == "rtllm":
            passed = bool(re.search(r"Your\s+Design\s+Passed", sim, re.I))
            result["passed"] = passed and not re.search(r"Failed|failures", sim)
            if not result["passed"]:
                result["fail_reason"] = "timeout" if to else ("functional_mismatch" if sim.strip() else "no_output")
        else:
            m = re.search(r"Mismatches:\s*(\d+)\s+in\s+(\d+)\s+samples", sim)
            if m:
                result["mismatches"] = int(m.group(1))
                result["samples"] = int(m.group(2))
            # VerilogEval testbenches print their own "TIMEOUT" watchdog line on long
            # runs; like the official flow, only a real wall-clock timeout counts.
            result["passed"] = bool(m) and int(m.group(1)) == 0 and not to
            if not result["passed"]:
                result["fail_reason"] = "timeout" if to else ("functional_mismatch" if m else "no_result_line")
        return result
    finally:
        if keep_dir:
            keep_dir.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(work, ignore_errors=True)


def calibrate_grader(p: Problem, scratch: Path) -> dict:
    """Find the first simulator mode under which the REFERENCE passes its own
    testbench. A problem with no such mode is unusable (benchmark/tool issue)."""
    refs = reference_rtl(p, scratch / "ref")
    tried = {}
    for mode in GRADER_MODES:
        r = grade(p, refs, mode)
        tried[mode] = r["fail_reason"] or "pass"
        if r["passed"]:
            return {"valid": True, "mode": mode, "tried": tried}
    return {"valid": False, "mode": None, "tried": tried}


def reference_rtl(p: Problem, out_dir: Path) -> list[Path]:
    """Reference RTL in a form whose top module is `p.top_module`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if p.suite == "rtllm":
        return _rtllm_ref_copy(p, out_dir)
    src = Path(p.ref_files[0]).read_text(errors="replace")
    src = re.sub(r"\bmodule\s+RefModule\b", "module TopModule", src)
    dst = out_dir / "ref_TopModule.sv"
    dst.write_text(src)
    return [dst]


def load_suite(name: str) -> list[Problem]:
    return load_rtllm() if name == "rtllm" else load_verilogeval()
