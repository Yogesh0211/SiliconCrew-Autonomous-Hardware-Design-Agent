#!/usr/bin/env bash
# Run SiliconCrew's full flow on RTLLM2.0 and build the report.
#   ./Test_RTLLM2.0/run_tests.sh --pilot 2          # 2 problems per category
#   ./Test_RTLLM2.0/run_tests.sh --all --parallel 3 # every usable problem
# Extra flags go to scripts/sc_benchmark/run_benchmark.py (--model, --ids, --timeout, --run-tag, --resume).
set -euo pipefail
cd "$(dirname "$0")/.."
TAG="${RUN_TAG:-run_$(date +%Y%m%d_%H%M)}"
.venv/bin/python scripts/sc_benchmark/run_benchmark.py --suite rtllm --run-tag "$TAG" "$@"
.venv/bin/python scripts/sc_benchmark/report.py "Test_results_RTLLM2.0/$TAG" --title "SiliconCrew on RTLLM2.0"
echo "Report: Test_results_RTLLM2.0/$TAG/report.md"
