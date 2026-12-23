# SiliconCrew on RTLLM 2.0 (pilot)

## Headline

- **rtllm**: 7 of 9 problems passed the benchmark's hidden testbench on the first attempt (pass@1 = 78%).
- Model driving SiliconCrew: frontier-llm
- 7 of 7 passing designs needed no fix cycle at all; the rest were repaired by the agent's own lint/sim loop.
- Synthesis (sky130hd, Yosys via SiliconCrew) worked for 9 of 9 final designs; the agent itself completed synthesis in 9 runs.
- Area vs the benchmark's reference design (passing designs): median ratio 1.00x, geometric mean 1.54x (1.00 = same size, below 1 = smaller).
- Max clock speed vs reference (sequential designs): median ratio 0.87x.
- Cost: median $0.11 per problem, total $1.28 (API-equivalent, as reported by an LLM coding-agent CLI). Time: median 0.9 min per problem.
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
| combinational | 1 | 1 | 100% | 0 | 0.8 |
| arithmetic/pipelined | 2 | 2 | 100% | 0 | 1.0 |
| fsm | 2 | 1 | 50% | 1 | 1.0 |
| memory/fifo | 2 | 2 | 100% | 0 | 0.8 |
| sequential/control | 2 | 1 | 50% | 0 | 1.1 |

## Results by size

![pass by size](charts/pass_by_size.png)

| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |
|---|---|---|---|---|---|
| small | 6 | 5 | 83% | 0 | 0.8 |
| medium | 3 | 2 | 67% | 0 | 1.3 |

- Size bucket = cell count of the synthesized reference design: small < 50 cells, medium 50-399, large 400+.

- Multi-module reference designs: 1 of 1 passed.

- Clocked (sequential) designs: 4/6 passed; purely combinational: 3/3.

## Debug loop

![debug iterations](charts/debug_iterations.png)

- Median debug iterations: 0 (passing: 0, failing: 1).
- Simulations per problem: median 1; waveform inspections used in 0 problems; skills loaded in 0.
- Testbench edits after a result (agent changed its own test rather than the RTL): in 2 problems; 1 of those failed the hidden test.

![self check](charts/self_check.png)

## Where it fails

![failure reasons](charts/failure_reasons.png)

- `rtllm:pulse_detect` (fsm, small): wrong behaviour the agent's own test did not catch.
- `rtllm:serial2parallel` (sequential/control, medium): wrong behaviour the agent's own test did not catch.

## PPA vs reference

![area](charts/area_vs_reference.png)

- Largest overhead: `rtllm:RAM` is 19.90x the reference area (5624 vs 274 cells).
- Largest overhead: `rtllm:ROM` is 1.28x the reference area (20 vs 18 cells).
- Largest overhead: `rtllm:comparator_3bit` is 1.00x the reference area (11 vs 11 cells).
- Largest overhead: `rtllm:freq_divbyeven` is 1.00x the reference area (12 vs 12 cells).
- Largest overhead: `rtllm:barrel_shifter` is 0.97x the reference area (38 vs 36 cells).
- Smallest: `rtllm:radix2_div` is 0.90x the reference (295 vs 297 cells).
- Smallest: `rtllm:sequence_detector` is 0.93x the reference (10 vs 14 cells).
- Smallest: `rtllm:barrel_shifter` is 0.97x the reference (38 vs 36 cells).

## Runtime and cost

![time and cost](charts/time_cost.png)

| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |
|---|---|---|---|---|---|
| rtllm | 9 | 7 | 78% | 0 | 0.9 |

- Slowest: `rtllm:serial2parallel` took 1.3 min, $0.17, 0 debug iterations, pass=False.
- Slowest: `rtllm:radix2_div` took 1.3 min, $0.27, 0 debug iterations, pass=True.
- Slowest: `rtllm:pulse_detect` took 1.1 min, $0.14, 2 debug iterations, pass=False.

## Analysis

<!-- ANALYSIS -->

## Files

- `summary.csv`: one row per problem with every metric.
- Per problem: `<run>/<pid>/result.json`, `prompt.txt`, `agent_events.jsonl` (full agent trace), `final_rtl/`, `grade_sim.log`.
