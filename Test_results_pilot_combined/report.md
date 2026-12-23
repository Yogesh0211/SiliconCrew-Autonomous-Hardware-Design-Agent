# SiliconCrew pilot: RTLLM 2.0 + VerilogEval (17 problems)

## Headline

- **rtllm**: 7 of 9 problems passed the benchmark's hidden testbench on the first attempt (pass@1 = 78%).
- **verilogeval**: 8 of 8 problems passed the benchmark's hidden testbench on the first attempt (pass@1 = 100%).
- Model driving SiliconCrew: frontier-llm
- 15 of 15 passing designs needed no RTL fix cycle at all.
- Synthesis (sky130hd, Yosys via SiliconCrew) worked for 17 of 17 final designs; the agent itself completed synthesis in 17 runs.
- Area vs the benchmark's reference design (passing designs): median ratio 1.00x, geometric mean 1.27x (1.00 = same size, below 1 = smaller).
- Max clock speed vs reference (sequential designs): median ratio 0.89x.
- Cost: median $0.10 per problem, total $2.05 (API-equivalent, as reported by an LLM coding-agent CLI). Time: median 0.8 min per problem.
- Self-check honesty: in 2 problems the agent's own testbench said PASS but the hidden testbench failed it.

## How the test works

- Each problem's text specification is the only thing the agent sees. It has no shell, no web and no file access outside its SiliconCrew workspace, so it cannot read the reference answer or the hidden testbench.
- The agent runs SiliconCrew's flow through its MCP tools: write spec, write RTL, lint, write its own testbench, simulate, debug, then synthesize.
- Afterwards the harness grades the final RTL with the benchmark's own testbench (Icarus Verilog; Verilator or Verilog-2005 mode for the few testbenches Icarus' default mode can't run, chosen by checking that the reference passes).
- PPA: both the agent's RTL and the reference RTL are synthesized identically (sky130hd, synth stage, 10 ns) and timed with OpenSTA. Power needs full place-and-route and is not compared.
- One attempt per problem (pass@1). LLM output varies run to run, so expect a few problems of swing.

## Results by category

![pass by category](charts/pass_by_category.png)

| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |
|---|---|---|---|---|---|
| combinational | 5 | 5 | 100% | 0 | 0.8 |
| arithmetic/pipelined | 2 | 2 | 100% | 0 | 1.0 |
| fsm | 4 | 3 | 75% | 0 | 0.8 |
| memory/fifo | 2 | 2 | 100% | 0 | 0.8 |
| sequential/control | 4 | 3 | 75% | 0 | 0.9 |

## Results by size

![pass by size](charts/pass_by_size.png)

| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |
|---|---|---|---|---|---|
| small | 13 | 12 | 92% | 0 | 0.8 |
| medium | 3 | 2 | 67% | 0 | 1.3 |
| large | 1 | 1 | 100% | 0 | 0.9 |

- Size bucket = cell count of the synthesized reference design: small < 50 cells, medium 50-399, large 400+.

- Multi-module reference designs: 1 of 1 passed.

- Clocked (sequential) designs: 8/10 passed; purely combinational: 7/7.

## Debug loop

![debug iterations](charts/debug_iterations.png)

- Median debug iterations: 0 (passing: 0, failing: 1).
- Simulations per problem: median 1; waveform inspections used in 0 problems; skills loaded in 0.
- Testbench edits after a result (agent changed its own test rather than the RTL): in 3 problems; 1 of those failed the hidden test.

![self check](charts/self_check.png)

## Where it fails

![failure reasons](charts/failure_reasons.png)

- `rtllm:pulse_detect` (fsm, small): wrong behaviour the agent's own test did not catch.
- `rtllm:serial2parallel` (sequential/control, medium): wrong behaviour the agent's own test did not catch.

## PPA vs reference

![area](charts/area_vs_reference.png)

- Largest overhead: `rtllm:RAM` is 19.90x the reference area (5624 vs 274 cells).
- Largest overhead: `verilogeval:Prob134_2014_q3c` is 1.74x the reference area (6 vs 3 cells).
- Largest overhead: `rtllm:ROM` is 1.28x the reference area (20 vs 18 cells).
- Largest overhead: `verilogeval:Prob144_conwaylife` is 1.25x the reference area (3976 vs 2872 cells).
- Largest overhead: `rtllm:comparator_3bit` is 1.00x the reference area (11 vs 11 cells).
- Smallest: `verilogeval:Prob145_circuit8` is 0.77x the reference (2 vs 3 cells).
- Smallest: `rtllm:radix2_div` is 0.90x the reference (295 vs 297 cells).
- Smallest: `rtllm:sequence_detector` is 0.93x the reference (10 vs 14 cells).

## Runtime and cost

![time and cost](charts/time_cost.png)

| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |
|---|---|---|---|---|---|
| rtllm | 9 | 7 | 78% | 0 | 0.9 |
| verilogeval | 8 | 8 | 100% | 0 | 0.8 |

- Slowest: `rtllm:serial2parallel` took 1.3 min, $0.17, 0 debug iterations, pass=False.
- Slowest: `rtllm:radix2_div` took 1.3 min, $0.27, 0 debug iterations, pass=True.
- Slowest: `rtllm:pulse_detect` took 1.1 min, $0.14, 2 debug iterations, pass=False.

## Analysis

**What the pilot shows (17 problems, frontier LLM, one try each)**

- **Strong on simple, well-specified logic.** Every combinational, arithmetic and memory problem passed, almost all on the first RTL draft with no fixes.
- **Weak spot: cycle timing in clocked designs.** Both failures (RTLLM `pulse_detect`, `serial2parallel`) are clocked designs where the agent got the logic right but the *timing of the output* wrong by a cycle.
  - `pulse_detect`: the spec's example ("01010 gives 00101") puts the output on the same cycle the pulse ends. The agent added a register, so its output arrives one cycle late.
  - `serial2parallel`: the spec says the cycle after 8 bits is an output cycle that is "not counted". The agent's design and the hidden testbench disagree on exactly which cycle that is, so the testbench timed out waiting for `dout_valid`.
- **The agent's own testbench can't catch a misread spec.** In both failures its self-test said PASS, because the same misunderstanding went into the RTL and the test.
  - In `serial2parallel` the agent edited its *testbench* (not the RTL) after the first failed simulation, i.e. it bent the test to fit the design. This is worth watching in the full run.
- **Synthesis is reliable.** 17/17 designs synthesized, and the agent ran synthesis itself in every case.
- **Area is mostly on par with the reference.** Most points sit on the "same as reference" line.
  - Outlier `RAM` (19.9x bigger): not really the agent's fault. The reference only builds 12 memory words despite an 8-bit address; the agent built the full 256 words the interface implies.
  - Small designs (`2014_q3c`, 1.7x) can look worse in ratio terms even when the difference is a few cells.
- **Speed (Fmax) is a bit lower**: median 0.89x of the reference on clocked designs, so the agent writes correct but not timing-optimized logic.
- **Cheap and fast**: about $0.10 and 1 minute per problem (API-equivalent cost; on your LLM plan it uses plan usage instead).

**Caveat:** 17 problems is too few for firm conclusions; categories have 2 to 5 problems each. The full run will settle the per-category picture.


## Files

- `summary.csv`: one row per problem with every metric.
- Per problem: `<run>/<pid>/result.json`, `prompt.txt`, `agent_events.jsonl` (full agent trace), `final_rtl/`, `grade_sim.log`.
