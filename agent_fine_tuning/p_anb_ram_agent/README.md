# Parallelism (p) and Peak Memory (RAM) SFT Fine-Tuning Pipeline

This directory contains the Supervised Fine-Tuning (SFT) pipeline to train a local 3B model (`Ministral-3B-Instruct`) to act as an expert performance engineer, predicting the Amdahl's Law parallelizable fraction `p` (0.0 to 1.0) and peak memory usage `ram` (in MB) from a Python script's source code.

## Layout

```
agent_fine_tuning/p_anb_ram_agent/
├── generate_synthetic_dataset.py  # Generates synthetic Python script workloads using Gemini 3.1 Flash API
├── README.md                      # This documentation
└── ministral/                     # Subfolder containing training & model artifacts
    ├── prepare_dataset.py         # Standardizes and packages dataset for training
    ├── train.py                   # Performs 4-bit QLoRA SFT training & CPU weight merging
    ├── Modelfile                  # Configures Ollama model instruction layout
    ├── run_pipeline.sh            # End-to-end training and local model registration script
    └── upload.sh                  # Uploads/pushes model to Ollama Hub
```

---

## What We Did

1.  **Transitioned to Ministral-3B**: Replaced the previous `qwen2.5:7b` configuration in the prediction study with `p-and-ram-tuned-ministral` (which is compiled from `Ministral-3B-Instruct`).
2.  **Synthetic Code Workloads**: Structured `generate_synthetic_dataset.py` to prompt Gemini 3.1 Flash to generate **200 realistic Python code scripts** (8 batches of 25) with a diverse range of system tasks (single-threaded math, parallel concurrent tasks, web scrapers, dataframes, machine learning, web servers, etc.).
3.  **JSON Mapping Output**: The dataset maps the Python code directly to Amdahl's parallelization fraction `p` (0.0 to 1.0) and peak memory `ram` (in MB) as a structured JSON output:
    ```json
    {
      "p": 0.85,
      "ram": 512.0
    }
    ```
4.  **4-bit NF4 QLoRA SFT & CPU Merging**: Configured standard HF PEFT (LoRA) training in 4-bit (`train.py`) to run for 3.0 epochs with a sequence length of 2048 (needed for long Python code inputs) and CPU-merging to prevent layer-saving bugs.
5.  **Ollama Local Register & Push**: Registered the final model in Ollama as `p-and-ram-tuned-ministral` and prepared pushing scripts to push it to the registry.

---

## How to Run the Pipeline

### Step 1: Generate the Synthetic Dataset
First, run the generator script to synthesize the Python code workloads and performance predictions:
```bash
python3 generate_synthetic_dataset.py
```

### Step 2: Run SFT Training & Convert to GGUF
Run the local compilation pipeline:
```bash
cd ministral/
bash run_pipeline.sh
```

### Step 3: Push to Ollama Hub
To push the final model to your cloud Ollama registry:
```bash
bash upload.sh
```
