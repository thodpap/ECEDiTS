#!/bin/bash
set -e
cd "$(dirname "$0")"
export OLLAMA_MODEL="nikosvolos2003/hardware-extractor-tuned-ministral:latest"
../../.venv/bin/python ../run_all_benchmarks.py --mode local_llm
