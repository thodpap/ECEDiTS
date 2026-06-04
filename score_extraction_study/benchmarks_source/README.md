# Benchmarks Source Data

This directory contains the automation scripts and raw datasets used to populate the canonical hardware benchmark databases. These databases provide the "Ground Truth" scores for the extraction logic.

## Data Sources

### 1. CPU Benchmarks (PassMark)
Located in [`passmark/`](./passmark/):
- **Source**: [cpubenchmark.net](https://www.cpubenchmark.net/cpu-list/all)
- **Database**: `cpu_benchmark_list.csv`
- **Primary Metric**: `CPU Mark` (A composite score of multi-threaded performance).
- **Automation**: `extract_cpu_list.py` downloads the latest alphabetical CPU list from PassMark, parses the HTML table, and generates a clean CSV.

### 2. GPU Benchmarks (NanoReview)
Located in [`nanoreview/`](./nanoreview/):
- **Source**: [nanoreview.net](https://nanoreview.net/en/gpu-list/)
- **Databases**: 
    - `desktop_gpu_nanoreview.csv` (Dedicated graphics cards).
    - `laptop_gpu_nanoreview.csv` (Mobile and integrated graphics).
- **Primary Metric**: `geekbench_opencl` (A standardized cross-platform compute benchmark).
- **Automation**: `extract_gpu_list.py` processes the NanoReview hierarchy, distinguishing between desktop and mobile rankings to ensure accurate power-to-performance modeling.

## Updating the Databases
To refresh the data, navigate to the respective subdirectories and run the extraction scripts:
```bash
python3 extract_cpu_list.py
python3 extract_gpu_list.py
```
These scripts are designed to be idempotent and will overwrite the existing CSV files with the latest data from the web.

## Usage
The resulting CSV files are used by the `implementation/` scripts to perform fuzzy matching. The extraction scripts prioritize high-speed loading of these files into memory-resident dictionaries for rapid querying.
