#!/bin/bash
set -e
cd "$(dirname "$0")"
../../.venv/bin/python ../run_all_benchmarks.py --mode compile_results
