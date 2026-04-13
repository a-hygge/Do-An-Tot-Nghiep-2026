#!/usr/bin/env bash
# Regenerate every table and figure of the paper from the released outputs
# (no API keys, no GPU), then run the regression tests.
# Usage: bash scripts/reproduce_paper.sh
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs
python -m vietcue.analysis.run_all 2>&1 | tee logs/reproduce_paper.log
python -m pytest tests -q
