# LLM Model Finder

This directory contains programs that use LLM (Ollama) to normalize hardware model names and extract benchmark scores from provided databases.

## 🏗️ Structure
- **`cpu/`**: Tools for CPU model guessing and PassMark score extraction.
  - `cpu_terminal_passmark.py`: Interactive CLI to normalize CPU names and find their PassMark scores.
  - `extract_cpu_list.py`: Fetches and extracts the latest CPU benchmark list from PassMark.
- **`gpu/`**: Tools for GPU model guessing and Nanoreview (Geekbench) score extraction.
  - `gpu_terminal_nanoreview.py`: Interactive CLI to normalize GPU names and find their OpenCL scores.
  - `extract_gpu_list.py`: Fetches and extracts the latest GPU benchmark lists from Nanoreview.

## ⚙️ Requirements
- **Ollama**: Must be running locally.
- **Model**: Default model is `nikosvolos2003/hardware-extractor-tuned-ministral:latest`.
- **Data**: These tools reference CSV files in `score_extraction_benchmarks/benchmarks_source/`.

## 🚀 Usage
### CPU Guessing & Extraction
```bash
# Normalize and find score
python3 llm_model_finder/cpu/cpu_terminal_passmark.py

# Update the CPU database
python3 llm_model_finder/cpu/extract_cpu_list.py
```

### GPU Guessing & Extraction
```bash
# Normalize and find score
python3 llm_model_finder/gpu/gpu_terminal_nanoreview.py --source=both

# Update the GPU database
python3 llm_model_finder/gpu/extract_gpu_list.py
```
