# Hardware Score Extraction Study: Detailed Research & Implementation

This directory serves as the primary research hub for the ECEDiTS project's hardware normalization and performance benchmarking subsystem. It documents the evolution from simple string-based matching to a sophisticated, multi-stage extraction pipeline powered by local Large Language Models (LLMs).

## Research Objective
The goal of this study was to develop a high-accuracy, low-latency system capable of mapping heterogeneous hardware descriptions (often containing noise, brand clutter, and varying nomenclature) to canonical benchmark scores. This is critical for the energy-aware task scheduling logic of ECEDiTS, which requires precise CPU and GPU performance metrics to calculate energy efficiency and bid effectively in auctions.

## Methodology & Evolution

### Phase 1: Baseline String Matching
Initial attempts used basic fuzzy string matching (Levenshtein distance). While functional for clean inputs, this phase struggled with:
- Brand noise (e.g., "Intel(R) Core(TM)") masking the core model.
- Subtle variant distinctions (K vs. KF, Ti vs. SUPER).
- Descriptive queries (e.g., "14th gen i7").

### Phase 2: Hybrid LLM Logic (The breakthrough)
We introduced a multi-stage pipeline that combines the analytical power of LLMs with the speed of traditional token-based scoring.

1.  **Two-Step Prompting**:
    -   **Normalization**: A small LLM (e.g., `nikosvolos2003/hardware-extractor-tuned-ministral:latest`) is used to strip noise and isolate the "core model identifier."
    -   **Final Selection**: The LLM picks the single best match from a pre-filtered list of candidates.
2.  **50/20 Point Scoring System**:
    -   To maintain low latency, we don't send the entire 5,000+ entry database to the LLM.
    -   We implement a custom ranking algorithm:
        -   **+50 points**: Exact token match.
        -   **+20 points**: Partial token match (substring).
        -   **+30 points**: Exact prefix bonus.
    -   Only the top **40 candidates** are sent to the LLM for the final decision.

### Phase 3: Expert Personas & Precision Tuning
We developed specialized system prompts for the LLM to act as specific experts:
- **CPU**: "Expert Hardware Nomenclature Specialist" and "Elite Hardware Benchmark Matching Engine."
- **GPU**: "Expert GPU Nomenclature Specialist" and "Elite GPU Benchmark Analyst."

These personas are instructed to prioritize suffixes (K, KF, XT) and core counts, and to distinguish between desktop and mobile variants with high precision.

## Final Results: The "Gold Standard"
The research finalized on the following standards, now synchronized across the repository:
- **Default Model**: `nikosvolos2003/hardware-extractor-tuned-ministral:latest` (Balanced for low latency and high accuracy on local nodes).
- **Candidate Limit**: 40 entries.
- **Accuracy**: Achieved ~85% accuracy on complex, commoner-entropy queries, a +16% improvement over the baseline.

## Directory Layout

### [implementation/](./implementation/)
Contains the finalized "Gold Standard" Python scripts. These are the reference implementations for the entire project.
- `cpu_terminal_passmark.py`: PassMark-based CPU extraction.
- `gpu_terminal_nanoreview.py`: NanoReview-based GPU extraction (distinguishes Desktop vs. Laptop).

### [benchmarks_source/](./benchmarks_source/)
The raw data layer. Contains the scrapers and the canonical CSV databases derived from PassMark and NanoReview.

## Usage in ECEDiTS
These research findings are directly integrated into the production orchestration layer (`transactions/fabric-py/`). When a local orchestrator or global worker needs to report its hardware performance, it invokes these logic components to ensure the reported scores are canonical and comparable across the entire distributed cluster.
