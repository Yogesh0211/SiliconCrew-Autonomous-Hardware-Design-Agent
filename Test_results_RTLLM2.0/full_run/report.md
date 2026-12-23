# SiliconCrew on RTLLM 2.0: full run (50 problems, frontier LLM)

## Headline

- **rtllm**: 44 of 50 problems passed the benchmark's hidden testbench on the first attempt (pass@1 = 88%).
- Model driving SiliconCrew: frontier-llm
- 41 of 44 passing designs needed no RTL fix cycle at all; the rest were repaired by the agent's own lint/sim loop.
- Synthesis (sky130hd, Yosys via SiliconCrew) worked for 49 of 50 final designs; the agent itself completed synthesis in 50 runs.
- Area vs the benchmark's reference design (passing designs): median ratio 1.00x, geometric mean 0.99x (1.00 = same size, below 1 = smaller).
- Max clock speed vs reference (sequential designs): median ratio 1.00x.
- Cost: median $0.11 per problem, total $6.04 (API-equivalent, as reported by an LLM coding-agent CLI). Time: median 0.9 min per problem.
- Self-check honesty: in 6 problems the agent's own testbench said PASS but the hidden testbench failed it.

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
| arithmetic/pipelined | 21 | 20 | 95% | 0 | 0.9 |
| fsm | 5 | 4 | 80% | 0 | 0.9 |
| memory/fifo | 4 | 3 | 75% | 0 | 1.0 |
| sequential/control | 19 | 16 | 84% | 0 | 0.8 |

## Results by size

![pass by size](charts/pass_by_size.png)

| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |
|---|---|---|---|---|---|
| small | 22 | 18 | 82% | 0 | 0.8 |
| medium | 17 | 16 | 94% | 0 | 1.0 |
| large | 11 | 10 | 91% | 0 | 1.0 |

- Size bucket = cell count of the synthesized reference design: small < 50 cells, medium 50-399, large 400+.

- Multi-module reference designs: 4 of 5 passed.

- Clocked (sequential) designs: 29/35 passed; purely combinational: 15/15.

## Debug loop

![debug iterations](charts/debug_iterations.png)

- Median debug iterations: 0 (passing: 0, failing: 0).
- Simulations per problem: median 1; waveform inspections used in 0 problems; skills loaded in 0.
- Testbench edits after a result (agent changed its own test rather than the RTL): in 11 problems; 2 of those failed the hidden test.

![self check](charts/self_check.png)

## Where it fails

![failure reasons](charts/failure_reasons.png)

- `rtllm:adder_pipe_64bit` (arithmetic/pipelined, large): doesn't compile with hidden testbench (port/name/syntax mismatch).
- `rtllm:pulse_detect` (fsm, small): wrong behaviour the agent's own test did not catch.
- `rtllm:asyn_fifo` (memory/fifo, medium): wrong behaviour the agent's own test did not catch.
- `rtllm:freq_divbyfrac` (sequential/control, small): wrong behaviour the agent's own test did not catch.
- `rtllm:freq_divbyodd` (sequential/control, small): wrong behaviour the agent's own test did not catch.
- `rtllm:ring_counter` (sequential/control, small): wrong behaviour the agent's own test did not catch.

## PPA vs reference

![area](charts/area_vs_reference.png)

- Largest overhead: `rtllm:RAM` is 5.11x the reference area (1401 vs 274 cells).
- Largest overhead: `rtllm:adder_16bit` is 1.48x the reference area (80 vs 32 cells).
- Largest overhead: `rtllm:ROM` is 1.28x the reference area (20 vs 18 cells).
- Largest overhead: `rtllm:accu` is 1.28x the reference area (112 vs 102 cells).
- Largest overhead: `rtllm:radix2_div` is 1.04x the reference area (330 vs 297 cells).
- Smallest: `rtllm:div_16bit` is 0.32x the reference (1581 vs 5108 cells).
- Smallest: `rtllm:fixed_point_substractor` is 0.58x the reference (380 vs 656 cells).
- Smallest: `rtllm:signal_generator` is 0.75x the reference (31 vs 46 cells).

## Runtime and cost

![time and cost](charts/time_cost.png)

| Group | Problems | Passed | pass@1 | Median debug iters | Median time (min) |
|---|---|---|---|---|---|
| rtllm | 50 | 44 | 88% | 0 | 0.9 |

- Slowest: `rtllm:radix2_div` took 13.5 min, $0.21, 2 debug iterations, pass=True.
- Slowest: `rtllm:multi_16bit` took 12.8 min, $0.11, 0 debug iterations, pass=True.
- Slowest: `rtllm:traffic_light` took 4.5 min, $0.18, 0 debug iterations, pass=True.

## Analysis

### In one line
- SiliconCrew + a frontier LLMpasses **44 of 50 (88%)** RTLLM 2.0 problems on the first try. That costs about **$6 in total**, roughly **1 minute per problem**. Its designs are about the **same size and speed** as the reference designs.

### Where it performs best
- **Combinational and arithmetic logic: 21 of 22 passed.** This covers adders, multipliers (including Booth and pipelined), dividers, ALU, fixed-point and floating-point. The only miss, `adder_pipe_64bit`, is a benchmark quirk (see below).
- **Pure combinational designs: 15 of 15 passed.** If there is no clock, it doesn't fail.
- **Bigger is not harder.** Large designs passed 10 of 11 and medium 16 of 17. The failures are all *small* clocked designs (4 of 22 small ones failed).
- **First-draft quality is high.** 41 of the 44 passes needed no RTL fix at all. The lint, sim and synthesis loop mostly confirms a correct first draft rather than repairing it.
- **Synthesis is solid.** The agent finished synthesis itself in all 50 runs.

### Where it fails, and why
All 6 failures are **clocked designs**, and 5 of the 6 come down to **"which clock cycle" or "what happens at reset"**, not the logic itself:
- `ring_counter`: the spec doesn't say whether reset is synchronous or asynchronous. The agent picked synchronous, but the hidden testbench checks the output on the very first clock edge while reset is still high, which only an asynchronous reset passes.
- `pulse_detect`: the spec's example ("01010 gives 00101") puts the output on the same cycle the pulse ends. The agent registered the output, so it arrives one cycle late. This failed in both the pilot and the full run, so it's a consistent misreading, not bad luck.
- `freq_divbyodd`, `freq_divbyfrac`: these are odd and fractional clock dividers, which need logic on *both* clock edges to get the duty cycle right. The output edges land half a cycle off from the expected ones (7 of 20 and 12 of 20 checks wrong).
- `asyn_fifo`: the spec contradicts itself (it says DEPTH = 16, then "4-bit Gray code for a FIFO with depth 8"), and the hidden testbench reports an error. Clock-domain-crossing FIFOs are also the hardest design in the set.
- `adder_pipe_64bit`: **not really the agent's fault.** The hidden testbench sets two parameters (`DATA_WIDTH`, `STG_WIDTH`) that the spec never mentions, so the design can't even compile against it.

### The big weakness: its own tests share its blind spots
- **In all 6 failures the agent's own testbench said PASS.** The agent writes both the design and the test from the same reading of the spec, so if it misreads the spec, the test agrees with the mistake.
- **It sometimes changes the test instead of the design.** In 11 problems the agent edited its own testbench after a simulation result (2 of those failed the hidden test). That is often a real testbench fix, but it is also how a misread spec survives.
- **It never used the deeper debug tools.** There were 0 waveform inspections and 0 skill loads in 50 runs, including the `independent-oracle` skill, which exists to catch exactly this "same misunderstanding in RTL and test" problem.
- **Easy improvement to try next:** force a second, independent check for clocked designs. For example, require the `independent-oracle` skill, or ask for a cycle-by-cycle table of expected outputs written *from the spec's examples* before coding. Most of the 6 failures are the kind such a check would catch.

### PPA vs reference (same synthesis settings for both)
- **Area: median 1.00x, geometric mean 0.99x.** Most designs sit right on the "same as reference" line.
- **Speed (Fmax) on clocked designs: median 1.00x.** No systematic speed penalty.
- **Outliers, and why:**
  - `RAM` is **5.1x bigger**. This is not waste: the reference only builds 12 memory words even though the address is 8 bits, while the agent built the full 256 words the interface implies.
  - `div_16bit` is **0.32x** (much smaller) and `fixed_point_substractor` is **0.58x**. Both still pass the hidden test. I didn't dig into exactly why they are smaller.
  - `adder_16bit` and `accu` are **1.3x to 1.5x bigger**, a small overhead from less hand-optimized structure.
- **Method note:** where the reference sets parameter defaults (for example 32-bit fixed-point), the agent's design was synthesized at the *same* parameter values. Otherwise a 16-bit default would look unfairly small. Two references (`multi_booth_8bit`, `synchronizer`) don't synthesize on their own, so those have no area ratio.

### Runtime and cost outliers
- Typical problem: about 1 minute and $0.11. The most expensive was about $0.21 (`radix2_div`, `freq_divbyodd`).
- `radix2_div` (13.5 min) and `multi_16bit` (12.8 min) were slow. That was while the machine was busy: several later problems also took about 4 to 5 minutes, against about 1 minute normally. Agent cost was normal, so the delay was waiting, not extra thinking.
- One run (`ROM`) lost its tool connection under that load. It was rerun, and passed, rather than counted as a failure. The harness now retries this automatically.

### Run-to-run variation
- `serial2parallel` failed in the pilot but passed in the full run, while `pulse_detect` failed both times. Expect plus or minus 1 to 3 problems between runs at one attempt each.

### What the numbers do not cover
- **Power:** it needs full place-and-route, and only synthesis was run here.
- **VerilogEval:** stopped at your request. Its 8-problem pilot (8 of 8 passed) is kept in `Test_results_VerilogEval/pilot_run`.


## Files

- `summary.csv`: one row per problem with every metric.
- Per problem: `<run>/<pid>/result.json`, `prompt.txt`, `agent_events.jsonl` (full agent trace), `final_rtl/`, `grade_sim.log`.
