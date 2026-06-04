# Benchmarks Source Data

This directory contains the scrapers and raw data files used to populate the hardware benchmark databases for CPU and GPU performance extraction.

## CPU Benchmarks (PassMark)
Located in [`passmark/`](./passmark/):
- `extract_cpu_list.py`: A scraper that downloads and parses the latest CPU benchmarks from PassMark.
- `cpu_benchmark_list.csv`: The resulting canonical database of CPU names and their corresponding `CPU Mark` scores.

## GPU Benchmarks (NanoReview)
Located in [`nanoreview/`](./nanoreview/):
- `extract_gpu_list.py`: A scraper that processes NanoReview rating tables for both Desktop and Laptop GPUs.
- `desktop_gpu_nanoreview.csv`: Database for desktop graphics cards and their `geekbench_opencl` scores.
- `laptop_gpu_nanoreview.csv`: Database for mobile graphics cards and their `geekbench_opencl` scores.

## Usage
Running the `extract_*.py` scripts in their respective directories will automatically update the CSV files with the latest performance data from the source websites.
