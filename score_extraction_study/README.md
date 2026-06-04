# Hardware Score Extraction Study

This directory contains the core research and implementation logic for normalizing hardware names and extracting benchmark scores using local LLMs (Ollama).

## Directory Structure

### [implementation/](./implementation/)
Contains the core Python scripts used for live hardware score extraction. These scripts implement advanced prompt engineering and fuzzy matching logic to ensure high accuracy (+16% improvement over baseline models).
- `cpu_terminal_passmark.py`: Extraction logic for CPUs using the PassMark database.
- `gpu_terminal_nanoreview.py`: Extraction logic for GPUs using the NanoReview database.
- `unused/`: Historical or experimental versions of the extraction logic.

### [benchmarks_source/](./benchmarks_source/)
Contains the raw data and scrapers used to build the hardware databases.
- `passmark/`: Scripts and data for CPU benchmarks.
- `nanoreview/`: Scripts and data for GPU benchmarks.

## Key Features
- **Expert System Prompts**: Utilizes specialized LLM personas ("Expert Hardware Nomenclature Specialist" and "Elite GPU Benchmark Analyst") to isolate model identifiers from complex user queries.
- **Improved Fuzzy Matching**: Implements a weighted scoring system that prioritizes keyword overlap and exact prefix matches, significantly reducing false positives.
- **Standardized Output**: All extraction scripts return a consistent JSON format containing match justifications, canonical names, and precise scores.

## Usage
These scripts are designed to be used by the production orchestration system (located in `transactions/fabric-py/`) to normalize hardware performance across clusters.
