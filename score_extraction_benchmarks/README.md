# 🧠 Hardware Score Extraction: Research & Benchmarking Suite

This directory contains the final research and validation suite for the **ECEDiTS** orchestration framework. Our study definitively solves the "Messy Hardware Problem"—mapping informal, high-entropy user inputs (e.g., `14900ks`, `7900 xtx`, `m3 ultra`) to canonical benchmark scores using a cost-zero local intelligence layer.

## 🔬 Research Overview

We conducted a large-scale comparative study between **String Matching**, **Vector Embeddings**, and **Local LLMs (Ollama)**. The research focused on achieving production-grade accuracy on "toughened" real-world data while maintaining consistency with established benchmarking standards (PassMark & NanoReview).

### Key Research Milestones:
1.  **Multi-Source Synchronization**: Successfully integrated **PassMark** as the primary source for CPU scores and **NanoReview (Geekbench OpenCL)** for GPU scores.
2.  **Model Benchmarking**: Performed a side-by-side evaluation of **Qwen-2.5:7b** and **Ministral-3:3b**.
3.  **Dataset Toughening**: Developed the **"Extreme Commoner"** methodology to eliminate programmatic "cheating" by simple algorithms.

## 📁 Repository Structure

To keep the workspace clean and easy to navigate, the codebase is organized as follows:

*   **[run_all_benchmarks.py](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/run_all_benchmarks.py)**: The main entry point to run the complete benchmarking suite (all matching strategies).
*   **[run_non_api_benchmarks.py](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/run_non_api_benchmarks.py)**: Entry point to run offline/local extraction strategies only, excluding external cloud API dependencies.
*   **[scripts/](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/scripts/)**: Contains convenience shell scripts for executing specific benchmark configurations:
    *   [run_all.sh](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/scripts/run_all.sh)
    *   [run_local_llm_only.sh](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/scripts/run_local_llm_only.sh)
    *   [run_api_llm_only.sh](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/scripts/run_api_llm_only.sh)
    *   [run_embeddings_only.sh](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/scripts/run_embeddings_only.sh)
    *   [generate_results_only.sh](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/scripts/generate_results_only.sh)
*   **[utils/](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/utils/)**: Houses helper scripts for setup, testing, and visualizing:
    *   [normalize_hardware.py](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/utils/normalize_hardware.py): Generates the extreme-commoner test data from source lists.
    *   [perfect_prompts.py](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/utils/perfect_prompts.py): Programmatically updates prompt formatting across files.
    *   [generate_plots.py](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/utils/generate_plots.py): Compiles Seaborn and Matplotlib visualization charts.
    *   [update_study_prompts.py](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/utils/update_study_prompts.py): Synchronizes prompts across related study tasks.
*   **[fuzzy_matching/](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/fuzzy_matching/)**, **[embeddings/](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/embeddings/)**, **[local_llm/](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/local_llm/)**, **[api_llm/](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/api_llm/)**: Folder-isolated benchmark code modules and cached evaluation outputs.
*   **[benchmarks_source/](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/benchmarks_source/)**: Reference databases containing CPU (PassMark) and GPU (NanoReview) canonical names and scores.
*   **[test_data/](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/test_data/)**: The evaluation datasets and ground truth mappings (with older files stored under `backups/`).
*   **[results/](file:///home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks/results/)**: Generated plots, compiled accuracy reports, and global benchmarks output CSV files.

## 📊 Visualized Comparisons

### 1. Accuracy (Intelligence)
Our results show that **Qwen-2.5:7b** is the definitive leader in "repairing" messy user input. While mathematical embeddings (TF-IDF, Word2Vec) struggle with character noise and brand stripping, the LLM uses its internal knowledge to recover the correct hardware.

![Accuracy Comparison](results/accuracy_comparison.png)

### 2. Latency (Performance)
There is a clear trade-off between intelligence and speed. While embeddings are lightning-fast (<5ms), the Local LLMs require ~1s to perform a deep semantic analysis. 

![Latency Comparison](results/latency_comparison.png)

## 🏆 Definitive Results (300 Entries, High Entropy)

| Extraction Method | CPU Source | GPU Source | Accuracy | Latency |
| :--- | :--- | :--- | :--- | :--- |
| **Local LLM (Ministral-3:3b)** | **PassMark** | **NanoReview** | **79.3%** | **848ms** |
| **Local LLM (Qwen-2.5:7b)** | PassMark | NanoReview | 85.0% | 940ms |
| **Embeddings (BERT)** | PassMark | NanoReview | 62.7% | 4.3ms |
| **Fuzzy Matching** | PassMark | NanoReview | 62.3% | 0.4ms |
| **Embeddings (TF-IDF)** | PassMark | NanoReview | 60.0% | 0.5ms |

## 💡 Strategic Conclusion: Why Ollama Wins

Our research concludes that **Local LLMs via Ollama** are the only viable solution for high-accuracy score extraction in a production environment. While **Qwen-2.5:7b** offers the highest raw accuracy (85%), **Ministral-3:3b** serves as the repository default due to its superior balance of performance (lower latency) and strong reliability (80% accuracy) on resource-constrained nodes.

1.  **The "Semantic Repair" Edge**: Mathematical methods drop to **~60% accuracy** under extreme noise. LLMs maintain high reliability by "repairing" noisy identifiers.
2.  **Cost-Zero Scalability**: Ollama provides near-API intelligence at **zero per-query cost**, saving significant operating expenses compared to paid APIs.
3.  **Cross-Database Robustness**: The repair logic is universal across both **PassMark** and **NanoReview** databases.

---
**Status**: Finalized & Pushed  
**Primary Configuration**: `nikosvolos2003/hardware-extractor-tuned-ministral:latest` via Ollama  
**Dataset**: 300 Samples (150 PassMark CPU / 150 NanoReview GPU)
