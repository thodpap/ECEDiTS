# Score Extraction Implementation

This folder contains the refined implementation of hardware score extraction logic. These files represent the "gold standard" logic used across the repository for matching user-provided hardware descriptions to benchmark database entries.

## Core Scripts

### [cpu_terminal_passmark.py](./cpu_terminal_passmark.py)
- **Database**: PassMark (`cpu_benchmark_list.csv`)
- **Metric**: `CPU Mark`
- **Logic**: Uses the "Expert Hardware Nomenclature Specialist" prompt to extract model IDs and match them against the PassMark list.

### [gpu_terminal_nanoreview.py](./gpu_terminal_nanoreview.py)
- **Database**: NanoReview (`desktop_gpu_nanoreview.csv` & `laptop_gpu_nanoreview.csv`)
- **Metric**: `geekbench_opencl`
- **Logic**: Uses the "Elite GPU Benchmark Analyst" prompt to distinguish between desktop and mobile variants and extract exact OpenCL scores.

## Key Logic Components

1. **LLM Normalization**: The `normalize_*_name_with_llm` functions convert raw, noisy strings (e.g., "Intel(R) Core(TM) i7-12700K @ 3.61GHz") into clean model identifiers (e.g., "i7-12700K").
2. **Fuzzy Scoring**: The `_score_*_match` functions implement a robust 50/20 point scoring system to rank candidates before they are sent to the LLM for final selection.
3. **JSON Extraction**: The `query_ollama_for_score` function ensures the LLM returns a structured JSON response with a matching rationale and the exact score from the provided database snippet.
