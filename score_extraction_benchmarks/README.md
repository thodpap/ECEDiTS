# 🧠 Hardware Score Extraction: Research & Benchmarking Suite

This directory contains the core research and validation suite for the **ECEDiTS** orchestration framework. Our goal was to solve the "Messy Hardware Problem"—how to reliably map informal, human-typed hardware names (e.g., `14900k`, `rtx4090 lptp`) to canonical benchmark scores without spending a fortune on API calls.

## 🔬 Research Overview

We conducted a multi-phase study comparing **String Matching**, **Vector Embeddings**, and **Large Language Models (LLMs)**. The research focused on balancing three competing priorities: **Intelligence** (repairing typos), **Latency** (real-time performance), and **Cost** (avoiding per-token API fees).

### Key Research Milestones:
1.  **Model Evolution**: Successfully migrated from `ministral-3:3b` to **qwen2.5:7b**, yielding a **+16% accuracy boost** by leveraging superior hardware nomenclature knowledge.
2.  **Dataset Toughening**: Developed the **"Extreme Commoner"** logic to generate 450+ high-entropy test samples.
3.  **Side-by-Side Comparison**: Implemented parallel testing for multiple Local LLMs to quantify the intelligence-to-speed ratio.

## 📊 Data Methodology: The "Extreme Commoner" Dataset

To ensure our results weren't "cheating" with clean data, we fed our models a dataset designed to fail simple algorithms.

| Feature | Logic | Example |
| :--- | :--- | :--- |
| **Brand Stripping** | Total removal of "Intel", "NVIDIA", etc. | `rtx 4080` |
| **Fragmenting** | Removing series identifiers | `5090 lptp` |
| **Character Noise** | Fat-finger typos (swaps, vowel drops) | `suepr`, `ryyzen` |
| **Spacing Chaos** | Squishing or irregular padding | `coreultra7270kplus` |

**Volume**: 200 CPU entries + 250 GPU entries (Total 450) sourced from NanoReview canonical lists.

## 🧪 Benchmarking Methods

1.  **Local LLM (Ollama)**: 
    *   **Models**: `qwen2.5:7b` (Leader) and `ministral-3:3b`.
    *   **The "Semantic Repair" Advantage**: Unlike math-based methods, the LLM understands that `9070xxt` is a typo for `RX 9070 XT` because it has "read" hardware specs during training.
2.  **Embeddings (BERT, TF-IDF, Word2Vec)**: 
    *   Lightning-fast (<3ms) but brittle. They "cheat" on clean data but fail when character sequences are mangled.
3.  **API LLM (Gemini 1.5 Flash)**:
    *   The "Gold Standard" for accuracy, but costs a fortune at scale.

## 🏆 Conclusion: Why Ollama is the Winner

Our research definitively shows that **Local LLMs via Ollama** (specifically `qwen2.5:7b`) are the most strategic choice for the ECEDiTS framework:

*   **Cost-Zero Scalability**: Unlike Gemini or GPT-4, which charge per query, Ollama runs entirely on the node's local resources. For high-frequency task orchestration, this saves thousands of dollars in operating costs.
*   **Superior Robustness**: While simple embeddings dropped to **~65% accuracy** under extreme noise, the Local LLM maintained nearly **90% accuracy**.
*   **Privacy & Speed**: By keeping the intelligence local, we avoid network latency and ensure that hardware configurations never leave the secure cluster environment.

---
**Status**: Finalized for Diploma Research  
**Primary Model**: `qwen2.5:7b` via Ollama  
**Dataset Strength**: Extreme Entropy (450 Samples)
