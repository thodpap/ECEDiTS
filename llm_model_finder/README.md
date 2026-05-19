# LLM Model Finder

This directory contains programs that use LLM (Ollama) to normalize hardware model names and extract benchmark scores from provided databases.

## 🏗️ Structure
- **`cpu/`**: Tools for CPU model guessing and PassMark score extraction.
  - `cpu_terminal_passmark.py`: Interactive CLI to normalize CPU names and find their PassMark scores.
- **`gpu/`**: Tools for GPU model guessing and Nanoreview (Geekbench) score extraction.
  - `gpu_terminal_nanoreview.py`: Interactive CLI to normalize GPU names and find their OpenCL scores. Supports `--source=desktop`, `--source=laptop`, or `--source=both`.

## ⚙️ Requirements
- **Ollama**: Must be running locally.
- **Model**: Default model is `ministral-3:3b`.
- **Data**: These tools reference CSV files in `score_extraction_study/benchmarks_source/`.

## 🚀 Usage
### CPU Guessing
```bash
python3 llm_model_finder/cpu/cpu_terminal_passmark.py
```

### GPU Guessing
```bash
python3 llm_model_finder/gpu/gpu_terminal_nanoreview.py --source=both
```
