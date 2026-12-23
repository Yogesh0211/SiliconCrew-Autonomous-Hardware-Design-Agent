# Oracle plumbing check

## Headline

- **rtllm**: 4 of 4 problems passed the benchmark's hidden testbench on the first attempt (pass@1 = 100%).
- Model driving SiliconCrew: oracle.
- 4 of 4 passing designs needed no fix cycle at all; the rest were repaired by the agent's own lint/sim loop.
- Synthesis (sky130hd, Yosys via SiliconCrew) worked for 4 of 4 final designs; the agent itself completed synthesis in 0 runs.
- Area vs the benchmark's reference design (passing designs): median ratio 1.00x, geometric mean 1.00x (1.00 = same size, below 1 = smaller).
- Max clock speed vs reference (sequential designs): median ratio 1.00x.
- Cost: median $0.00 per problem, total $0.00 (API-equivalent, as reported by an LLM coding-agent CLI). Time: median 0.0 min per problem.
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
| arithmetic/pipelined | 4 | 4 | 100% | 0 | 0.0 |

## Results by size

![pass by size](charts/pass_by_size.png)

| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |
|---|---|---|---|---|---|
| small | 2 | 2 | 100% | 0 | 0.0 |
| medium | 2 | 2 | 100% | 0 | 0.0 |

- Size bucket = cell count of the synthesized reference design: small < 50 cells, medium 50-399, large 400+.

- Multi-module reference designs: 1 of 1 passed.

- Clocked (sequential) designs: 2/2 passed; purely combinational: 2/2.

## Debug loop

![debug iterations](charts/debug_iterations.png)

- Median debug iterations: 0 (passing: 0, failing: n/a).
- Simulations per problem: median 0; waveform inspections used in 0 problems; skills loaded in 0.

![self check](charts/self_check.png)

## PPA vs reference

![area](charts/area_vs_reference.png)

- Largest overhead: `rtllm:accu` is 1.00x the reference area (102 vs 102 cells).
- Largest overhead: `rtllm:adder_8bit` is 1.00x the reference area (16 vs 16 cells).
- Largest overhead: `rtllm:comparator_4bit` is 1.00x the reference area (21 vs 21 cells).
- Largest overhead: `rtllm:radix2_div` is 1.00x the reference area (297 vs 297 cells).
- Smallest: `rtllm:radix2_div` is 1.00x the reference (297 vs 297 cells).
- Smallest: `rtllm:comparator_4bit` is 1.00x the reference (21 vs 21 cells).
- Smallest: `rtllm:adder_8bit` is 1.00x the reference (16 vs 16 cells).

## Runtime and cost

![time and cost](charts/time_cost.png)

| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |
|---|---|---|---|---|---|
| rtllm | 4 | 4 | 100% | 0 | 0.0 |

- Slowest: `rtllm:accu` took 0.0 min, $0.00, 0 debug iterations, pass=True.
- Slowest: `rtllm:adder_8bit` took 0.0 min, $0.00, 0 debug iterations, pass=True.
- Slowest: `rtllm:comparator_4bit` took 0.0 min, $0.00, 0 debug iterations, pass=True.

## Analysis

<!-- ANALYSIS -->

## Files

- `summary.csv`: one row per problem with every metric.
- Per problem: `<run>/<pid>/result.json`, `prompt.txt`, `agent_events.jsonl` (full agent trace), `final_rtl/`, `grade_sim.log`.
