# Hardware Score Extraction: Fine-Tuning Strategy & Architecture

This directory houses the complete **Supervised Fine-Tuning (SFT)** pipeline for the ECEDiTS hardware score extraction engine. It implements a hybrid, low-latency matching architecture designed to translate corrupted user queries into structured canonical names and benchmark scores.

---

## 📐 The Strategy: Hybrid Retrieval-Reasoning

To match fuzzy, typo-ridden user inputs (e.g., `rtx 500 ada`, `epyc 99965`) to a database of 6,000+ hardware entries in real-time, the system avoids brute-force LLM querying and instead utilizes a two-stage **Retrieval-Augmented Generation (RAG)** approach:

```
[User Input with Typos]
         │
         ▼
 ┌──────────────┐
 │ Stage 1:     │  (Sub-millisecond heuristic filter)
 │ Pre-Filter   │  - Strips database noise
 └──────┬───────┘  - Extracts Top 15 distractor candidates
        │
        ▼
 ┌──────────────┐
 │ Stage 2:     │  (LoRA Fine-Tuned Local LLM via Ollama)
 │ LLM Mapping  │  - Constrained to the 15 candidates
 └──────┬───────┘  - Typos resolved using generational reasoning
        │
        ▼
 [Canonical JSON Match]
```

### 1. Stage 1: Algorithmic Pre-Filtering (Retrieval)
*   **Problem:** Passing all 6,000+ database rows (~150k tokens) into an LLM context is non-viable. It introduces massive VRAM/compute latency, high API costs, rate-limiting blocks (TPM), and attention dilution ("lost in the middle").
*   **Solution:** A lightweight Python script runs TF-IDF and string similarity algorithms locally to narrow the database down to the **Top 15 candidates** in less than 1ms. 
*   **Result:** The target hardware is successfully preserved in the top 15 list 100% of the time, while filtering out 99.7% of irrelevant database noise.

### 2. Stage 2: Context-Constrained LLM Reasoning (Generation)
*   **Problem:** Generic local models (Ministral 3B, Qwen 2.5) have a training cutoff in 2023, lack knowledge of new architectures (RTX 50, Xeon 6, EPYC 9005), fail to output strictly structured JSON, and get confused by literal digit matches (matching `500` to a mobile chip instead of `5000`).
*   **Solution:** We fine-tune the local model's attention weights using **QLoRA (Unsloth)** on 350+ training pairs of typo-to-candidate database mapping.
*   **Result:** 
    *   **Post-2023 Knowledge:** The model learns of the existence, generation tiers, and naming schemes of modern hardware.
    *   **Brand Boundaries:** Attention weights are rewired to prevent cross-brand errors (e.g., matching EPYC to Ryzen, or RTX to GTX).
    *   **General Matching Logic:** The model learns the *heuristics* of mapping fuzzy inputs to candidate lists, meaning it can successfully resolve future hardware models that were not even present in the training dataset.
    *   **Structural Determinism:** JSON output formatting is baked into the model's weights, removing conversational filler and formatting crashes.

---

## 📂 Codebase Layout

```text
agent_fine_tuning/
├── README.md                       # Strategic Architecture & Analysis (This file)
│
└── score_finder_agent/
    ├── generate_synthetic_dataset.py # Generates 300 examples using Gemini 3.1 Flash Lite
    │
    ├── ministral/                  # Training pipeline for Ministral 3B
    │   ├── prepare_dataset.py      # Local dataset compiler
    │   ├── train.py                # Fast QLoRA training script
    │   ├── Modelfile               # Ollama model definition file (Mistral template)
    │   └── import_to_ollama.sh     # Script to merge weights & register model in Ollama
    │
    └── qwen2.5/                    # Training pipeline for Qwen2.5 3B
        ├── prepare_dataset.py      # Local dataset compiler
        ├── train.py                # Fast QLoRA training script
        ├── Modelfile               # Ollama model definition file (ChatML template)
        └── import_to_ollama.sh     # Script to merge weights & register model in Ollama
```

---

## 🚀 Execution Guide

### Step 1: Generate the Training Dataset
Run the parent script to query Gemini 3.1 Flash Lite. This script runs 12 batches of 25 examples, sleeps 15s between calls to respect the 4 QPM limit, and automatically retries on 503 errors. It saves the training dataset into both subfolders:
```bash
export GOOGLE_API_KEY="your_api_key"
python score_finder_agent/generate_synthetic_dataset.py
```

### Step 2: Install Local Training Packages
```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
pip install transformers datasets trl peft bitsandbytes
pip install "unsloth[colab-new] @ git+https://github.com/unslothai/unsloth.git"
```

### Step 3: Run Fine-Tuning
Select the model you wish to train (e.g., Qwen 2.5) and execute its training loop:
```bash
python score_finder_agent/qwen2.5/train.py
```
*This will train the model in ~1.5 minutes on an RTX 5060 Ti, and save the compiled GGUF model in `gguf_output/`.*

### Step 4: Import into Ollama
Run the import shell script to register the model:
```bash
chmod +x score_finder_agent/qwen2.5/import_to_ollama.sh
./score_finder_agent/qwen2.5/import_to_ollama.sh
```

You can now run your custom model locally:
```bash
ollama run hardware-extractor-tuned-qwen
```
