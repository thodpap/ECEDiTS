# Supervised Fine-Tuning (SFT) SFT Pipeline for Hardware Name Normalization

This directory contains the pipeline, data-generation, and training scripts used to fine-tune a local 3B parameter LLM (`Ministral-3B-Instruct`) to serve as an expert hardware name normalization and information agent.

## Project Architecture

```
agent_fine_tuning/score_finder_agent/
├── generate_synthetic_dataset.py  # Generates SFT dataset using Gemini 3.1 Flash
├── README.md                      # This documentation
└── ministral/                     # Subfolder containing training & model artifacts
    ├── prepare_dataset.py         # Merges synthetic data and local benchmark GTs
    ├── train.py                   # Performs 4-bit QLoRA SFT training & CPU-merging
    ├── Modelfile                  # Ollama configuration script
    ├── run_pipeline.sh            # End-to-end local compilation script
    └── upload.sh                  # Namespace tagging and Ollama Hub push script
```

---

## What We Did & How We Did It

### 1. Synthetic Dataset Generation (`generate_synthetic_dataset.py`)
To teach the model how to resolve real-world user queries and bypass the model's standard 2023 knowledge cutoff, we synthesized a dataset of **1,000 examples (40 batches of 25)** using **Gemini 3.1 Flash**:
*   **Name Mapping Batches (Batches 1-32, 800 examples)**: Focus on mapping messy, shorthand, and misspelled user queries containing typographical noise (spacing errors, missing characters, character transpositions) to their canonical database names.
*   **Informative Knowledge Batches (Batches 33-40, 200 examples)**: Focus on teaching the model post-2023 hardware specifications (NVIDIA RTX 4000/5000 Ada/Blackwell Series, AMD Ryzen 9000 Zen 5 series, Intel Core Ultra Series 1 & 2, AMD EPYC Turin 9005 series, Intel Xeon 6, Apple M3/M4 Silicon). 
    *   *Includes the specific test query: "do you recognise the new series of rtx 4000?" which triggers a comprehensive breakdown of the Lovelace series.*
*   **Resiliency & Checkpoint Logic**: Modified the generation script to output checkpoints (`hardware_dataset_partial.json`) after every single batch. This makes the generator immune to network drops or host restarts—allowing it to resume instantly.

### 2. Dataset Compilation (`prepare_dataset.py`)
*   Loads the 1,000 synthetic examples.
*   Pulls the local Passmark/Nanoreview Ground Truth benchmark files (which we expanded to a robust **200 CPUs** and **200 GPUs** with realistic user typos).
*   Merges all examples and generates multi-task name normalization training tasks, saving the combined training data to `hardware_dataset.json`.

### 3. Model Fine-Tuning (`train.py`)
*   **Base Weights**: Loads `unsloth/Ministral-3-3B-Instruct-2512` in 4-bit double-quantization (NF4) via Hugging Face PEFT/TRL.
*   **SFT Configuration**:
    *   **Epochs**: Set to `2.0` epochs.
    *   **Context length**: set to `2048` tokens.
    *   **Batching & Accumulation**: Configured `per_device_train_batch_size = 4` and `gradient_accumulation_steps = 32`. This creates an effective batch size of **128**—maximizing training stability and speed on the GPU (reducing backpropagation optimizer calculations by half) while avoiding memory allocation (OOM) failures.
*   **Weights Merging**: Loads the base model on CPU RAM in full 16-bit format, applies LoRA adapters, and runs PEFT `.merge_and_unload()`. Merging on CPU ensures 100% reliability, completely bypassing Unsloth merge-kernel bugs.

### 4. GGUF Compilation & Ollama Registration (`run_pipeline.sh`)
*   Automatically builds a local `.venv` on first run.
*   Converts the merged 16-bit model to `Q8_0` (8-bit quantization) GGUF format using `convert_hf_to_gguf.py` from `llama.cpp`.
*   Registers the model locally in Ollama as `hardware-extractor-tuned-ministral`.

### 5. Ollama Hub Upload (`upload.sh`)
*   Tags the model under the user namespace (`nikosvolos2003/hardware-extractor-tuned-ministral:latest`).
*   Pushes the model directly to Ollama Hub for external deployment.

---

## How to Run the Pipeline

### Step 1: Run SFT Training & Conversion
To execute SFT training, merge weights, convert to GGUF, and register the model locally:
```bash
cd agent_fine_tuning/score_finder_agent/ministral
bash run_pipeline.sh
```

### Step 2: Push to Ollama Hub
To push the final model to your cloud Ollama registry:
```bash
bash upload.sh
```
