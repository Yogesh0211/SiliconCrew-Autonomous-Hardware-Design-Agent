#!/usr/bin/env python3
"""Simulate a Game-of-Life TopModule (RTL or gate netlist) on a glider + blinker and draw the boards.

Usage: conway_viz.py OUT_PREFIX LABEL file1.sv [file2.v ...]
Writes OUT_PREFIX.json (board per cycle), OUT_PREFIX_boards.png and OUT_PREFIX_wave.png.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

STEPS = 12
TB = r"""
`timescale 1ns/1ps
module tb;
  reg clk = 0, load = 0; reg [255:0] data = 0; wire [255:0] q;
  TopModule dut(.clk(clk), .load(load), .data(data), .q(q));
  always #5 clk = ~clk;
  integer i;
  initial begin
    $dumpfile("conway.vcd"); $dumpvars(0, tb);
    // glider near the top-left corner (wraps around the toroid), blinker in the middle
    data[16*0+1] = 1; data[16*1+2] = 1; data[16*2+0] = 1; data[16*2+1] = 1; data[16*2+2] = 1;
    data[16*8+7] = 1; data[16*8+8] = 1; data[16*8+9] = 1;
    // a block on the right/left wrap edge: cells (12,15),(12,0),(13,15),(13,0)
    data[16*12+15] = 1; data[16*12+0] = 1; data[16*13+15] = 1; data[16*13+0] = 1;
    load = 1; @(posedge clk); #1 load = 0;
    for (i = 0; i <= %d; i = i + 1) begin
      $display("STEP %%0d %%h", i, q);
      @(posedge clk); #1;
    end
    $finish;
  end
endmodule
""" % STEPS


def simulate(files, extra=()):
    work = Path(tempfile.mkdtemp(prefix="conway_"))
    (work / "tb.sv").write_text(TB)
    nets = [f for f in files if f.endswith("6_final.v")]
    if nets:
        from gate_sim import gate_sim
        g = gate_sim(work, str(Path(nets[0]).resolve()), "tb", [work / "tb.sv"])
        if not g["compiled"]:
            raise SystemExit(g["stderr"])
        return _parse(g["stdout"]), work / "conway.vcd", g["stdout"]
    cmd = ["iverilog", "-g2012", "-Wno-timescale", "-o", "s.vvp", *extra, "tb.sv", *[str(Path(f).resolve()) for f in files]]
    r = subprocess.run(cmd, cwd=work, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-3000:])
    r = subprocess.run(["vvp", "-n", "s.vvp"], cwd=work, capture_output=True, text=True, timeout=600)
    return _parse(r.stdout), work / "conway.vcd", r.stdout


def _parse(stdout):
    boards = []
    for ln in stdout.splitlines():
        if ln.startswith("STEP"):
            _, s, h = ln.split()
            v = int(h.replace("x", "0").replace("z", "0"), 16)
            boards.append([[(v >> (16 * row + col)) & 1 for col in range(16)] for row in range(16)])
    return boards


def draw_boards(boards, label, png, show=(0, 1, 2, 3, 4, 8, 12)):
    show = [s for s in show if s < len(boards)]
    fig, axs = plt.subplots(1, len(show), figsize=(1.55 * len(show), 2.0), dpi=200)
    for ax, s in zip(axs, show):
        ax.imshow(boards[s], cmap="Greys", vmin=0, vmax=1, interpolation="nearest")
        ax.set_xticks([x - 0.5 for x in range(17)], minor=True); ax.set_yticks([y - 0.5 for y in range(17)], minor=True)
        ax.grid(which="minor", color="#cccccc", lw=0.3); ax.tick_params(which="both", length=0, labelbottom=False, labelleft=False)
        ax.set_title(f"cycle {s}", fontsize=7)
    fig.suptitle(label, fontsize=8)
    fig.tight_layout(); fig.savefig(png, bbox_inches="tight", facecolor="white"); plt.close(fig)


def draw_wave(boards, label, png):
    """Waveform-style view: clk, load, and each row of q as a 16-bit hex bus per cycle."""
    n = len(boards)
    fig, ax = plt.subplots(figsize=(7.5, 3.9), dpi=200)
    names = ["clk", "load"] + [f"q row {r}" for r in (0, 1, 2, 8, 12, 13)]
    for i, nm in enumerate(names):
        y = len(names) - i
        ax.text(-0.8, y, nm, ha="right", va="center", fontsize=7, family="monospace")
        if nm == "clk":
            xs, ys = [], []
            for c in range(n + 1):
                xs += [c - 1, c - 0.5, c - 0.5, c]; ys += [y - 0.3, y - 0.3, y + 0.3, y + 0.3]
            ax.plot(xs, ys, color="#2a78d6", lw=0.9)
        elif nm == "load":
            ax.plot([-1, 0, 0, n], [y + 0.3, y + 0.3, y - 0.3, y - 0.3], color="#2a78d6", lw=0.9)
        else:
            row = int(nm.split()[-1])
            for c in range(n):
                v = sum(boards[c][row][col] << col for col in range(16))
                ax.plot([c - 0.45, c - 0.35, c + 0.35, c + 0.45, c + 0.35, c - 0.35, c - 0.45],
                        [y, y + 0.3, y + 0.3, y, y - 0.3, y - 0.3, y], color="#1f9e89", lw=0.7)
                ax.text(c, y, f"{v:04x}", ha="center", va="center", fontsize=5.2, family="monospace")
    ax.set_xlim(-3.2, n); ax.set_ylim(0.3, len(names) + 0.8)
    ax.set_xticks(range(n)); ax.tick_params(labelsize=6); ax.set_yticks([])
    ax.set_xlabel("clock cycle after load", fontsize=7)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.set_title(label, fontsize=8)
    fig.tight_layout(); fig.savefig(png, bbox_inches="tight", facecolor="white"); plt.close(fig)


if __name__ == "__main__":
    out, label, *files = sys.argv[1:]
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    boards, vcd, log = simulate(files)
    Path(out + ".json").write_text(json.dumps(boards))
    draw_boards(boards, label, out + "_boards.png")
    draw_wave(boards, label, out + "_wave.png")
    print(len(boards), "cycles")
