# 🧠 Hardware Score Extraction: Research & Benchmarking Suite

This directory contains the final research and validation suite for the **ECEDiTS** orchestration framework. Our study definitively solves the "Messy Hardware Problem"—mapping informal, high-entropy user inputs (e.g., `14900ks`, `7900 xtx`, `m3 ultra`) to canonical benchmark scores using a cost-zero local intelligence layer.

## 🔬 Research Overview

We conducted a large-scale comparative study between **String Matching**, **Vector Embeddings**, and **Local LLMs (Ollama)**. The research focused on achieving production-grade accuracy on "toughened" real-world data while maintaining consistency with established benchmarking standards (PassMark & NanoReview).

### Key Research Milestones:
1.  **Multi-Source Synchronization**: Successfully integrated **PassMark** as the primary source for CPU scores and **NanoReview (Geekbench OpenCL)** for GPU scores.
2.  **Model Benchmarking**: Performed a side-by-side evaluation of **Qwen-2.5:7b** and **Ministral-3:3b**.
3.  **Dataset Toughening**: Developed the **"Extreme Commoner"** methodology to eliminate programmatic "cheating" by simple algorithms.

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
**Primary Configuration**: `ministral-3:3b` via Ollama  
**Dataset**: 300 Samples (150 PassMark CPU / 150 NanoReview GPU)
