#!/bin/bash
set -e
cd "$(dirname "$0")"
export GOOGLE_API_KEY="AQ.Ab8RN6I1oLPT8ifzfuni4Rhy6BRhvPON76FqpF7ppZcugF-sgQ"
../../.venv/bin/python ../run_all_benchmarks.py --mode api_llm
