# SiliconCrew on VerilogEval (pilot)

## Headline

- **verilogeval**: 8 of 8 problems passed the benchmark's hidden testbench on the first attempt (pass@1 = 100%).
- Model driving SiliconCrew: frontier-llm
- 8 of 8 passing designs needed no fix cycle at all; the rest were repaired by the agent's own lint/sim loop.
- Synthesis (sky130hd, Yosys via SiliconCrew) worked for 8 of 8 final designs; the agent itself completed synthesis in 8 runs.
- Area vs the benchmark's reference design (passing designs): median ratio 1.00x, geometric mean 1.07x (1.00 = same size, below 1 = smaller).
- Max clock speed vs reference (sequential designs): median ratio 0.94x.
- Cost: median $0.09 per problem, total $0.77 (API-equivalent, as reported by an LLM coding-agent CLI). Time: median 0.8 min per problem.
- Self-check honesty: in 0 problems the agent's own testbench said PASS but the hidden testbench failed it.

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
| combinational | 4 | 4 | 100% | 0 | 0.7 |
| fsm | 2 | 2 | 100% | 0 | 0.8 |
| sequential/control | 2 | 2 | 100% | 0 | 0.9 |

## Results by size

![pass by size](charts/pass_by_size.png)

| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |
|---|---|---|---|---|---|
| small | 7 | 7 | 100% | 0 | 0.8 |
| large | 1 | 1 | 100% | 0 | 0.9 |

- Size bucket = cell count of the synthesized reference design: small < 50 cells, medium 50-399, large 400+.

- Clocked (sequential) designs: 4/4 passed; purely combinational: 4/4.

## Debug loop

![debug iterations](charts/debug_iterations.png)

- Median debug iterations: 0 (passing: 0, failing: n/a).
- Simulations per problem: median 1; waveform inspections used in 0 problems; skills loaded in 0.
- Testbench edits after a result (agent changed its own test rather than the RTL): in 1 problems; 0 of those failed the hidden test.

![self check](charts/self_check.png)

## PPA vs reference

![area](charts/area_vs_reference.png)

- Largest overhead: `verilogeval:Prob134_2014_q3c` is 1.74x the reference area (6 vs 3 cells).
- Largest overhead: `verilogeval:Prob144_conwaylife` is 1.25x the reference area (3976 vs 2872 cells).
- Largest overhead: `verilogeval:Prob025_reduction` is 1.00x the reference area (7 vs 7 cells).
- Largest overhead: `verilogeval:Prob032_vector0` is 1.00x the reference area (6 vs 6 cells).
- Largest overhead: `verilogeval:Prob043_vector5` is 1.00x the reference area (31 vs 31 cells).
- Smallest: `verilogeval:Prob145_circuit8` is 0.77x the reference (2 vs 3 cells).
- Smallest: `verilogeval:Prob111_fsm2s` is 1.00x the reference (3 vs 3 cells).
- Smallest: `verilogeval:Prob107_fsm1s` is 1.00x the reference (3 vs 3 cells).

## Runtime and cost

![time and cost](charts/time_cost.png)

| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |
|---|---|---|---|---|---|
| verilogeval | 8 | 8 | 100% | 0 | 0.8 |

- Slowest: `verilogeval:Prob145_circuit8` took 1.0 min, $0.12, 0 debug iterations, pass=True.
- Slowest: `verilogeval:Prob144_conwaylife` took 0.9 min, $0.10, 0 debug iterations, pass=True.
- Slowest: `verilogeval:Prob134_2014_q3c` took 0.9 min, $0.11, 0 debug iterations, pass=True.

## Analysis

<!-- ANALYSIS -->

## Files

- `summary.csv`: one row per problem with every metric.
- Per problem: `<run>/<pid>/result.json`, `prompt.txt`, `agent_events.jsonl` (full agent trace), `final_rtl/`, `grade_sim.log`.
