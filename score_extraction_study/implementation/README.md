# Score Extraction Implementation: The Gold Standard

This directory contains the production-ready Python implementations of the hardware score extraction logic derived from our research. These files serve as the "Source of Truth" for any hardware matching required within the ECEDiTS ecosystem.

## Core Implementations

### [cpu_terminal_passmark.py](./cpu_terminal_passmark.py)
This script is the primary entry point for CPU score extraction.
-   **Database**: `cpu_benchmark_list.csv` (PassMark data).
-   **Primary Metric**: `CPU Mark`.
-   **LLM Persona**: "Expert Hardware Nomenclature Specialist".
-   **Key feature**: It expertly handles Intel vs. AMD generation logic and preserves suffixes like 'X3D' and 'KF' which signify major performance differences.

### [gpu_terminal_nanoreview.py](./gpu_terminal_nanoreview.py)
The primary entry point for GPU score extraction.
-   **Database**: `desktop_gpu_nanoreview.csv` and `laptop_gpu_nanoreview.csv`.
-   **Primary Metric**: `geekbench_opencl`.
-   **LLM Persona**: "Elite GPU Benchmark Analyst".
-   **Key feature**: Implements strict logic to distinguish between Desktop and Laptop variants, which are often named similarly but have vastly different performance profiles.

## Detailed Logic Breakdown

### 1. Multi-Stage Pipeline
The extraction process follows three distinct steps to maximize accuracy while minimizing token costs:
1.  **Normalization**: The user query is cleaned via regex and then refined by an LLM to isolate the core model ID (e.g., "i9-14900KS").
2.  **Fuzzy Candidate Selection**: The canonical database is scanned using a token-based weighted algorithm (+50 keyword, +20 partial, +30 prefix). The top 40 candidates are selected.
3.  **LLM Final Decision**: The user query, normalized key, and the 40 candidates are sent to the LLM. The LLM returns a JSON object containing the exact match name, its score, and a technical justification.

### 2. The 50/20 Scoring Algorithm
```python
# Pseudo-code logic for scoring
score = 0
for token in query_tokens:
    if token in database_name_tokens:
        score += 50  # High confidence match
    elif any(token in dt for dt in database_name_tokens):
        score += 20  # Partial/Substring match
if database_name.startswith(query_text):
    score += 30      # Prefix bonus
```
This algorithm ensures that relevant candidates (like those matching the generation or performance tier) are prioritized, even if the user query is extremely noisy.

### 3. JSON Enforcement
All scripts are designed to output a standardized JSON schema, ensuring compatibility with the project's orchestration layer:
```json
{
  "comment": "technical rationale",
  "name": "Exact Database Name",
  "score": 12345
}
```

## Maintenance
When benchmark databases in `benchmarks_source/` are updated, these scripts automatically pick up the new data. No logic changes are required unless the source CSV headers change.
