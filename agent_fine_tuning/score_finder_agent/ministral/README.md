# Ministral 3B Score Finder Fine-Tuning Pipeline

This folder contains the complete pipeline for programmatically fine-tuning a local LLM (Ministral-3B-Instruct) on hardware score extraction tasks and importing the resulting model directly into **Ollama**.

---

## 🛠️ Requirements & Installation

Before running the training, you need to install the dependencies. The recommended setup is using **Unsloth** for fast local GPU training (which requires a CUDA-enabled GPU).

```bash
# 1. Install PyTorch (with CUDA support) and packages
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
pip install transformers datasets trl peft bitsandbytes

# 2. Install Unsloth (Optional, but highly recommended for 2x-5x faster training & GGUF export)
pip install "unsloth[colab-new] @ git+https://github.com/unslothai/unsloth.git"
```

> [!NOTE]
> Fine-tuning `mistralai/Ministral-3B-Instruct` requires a Hugging Face account and access token, as it is a gated model. You can accept the terms on the model page and run `huggingface-cli login` in your terminal prior to training.

---

## 🚀 Step-by-Step Execution

### Step 1: Prepare the Dataset
Generate the instruction-response datasets directly from your CSV database and ground truth benchmarks:
```bash
python prepare_dataset.py
```
This generates `hardware_dataset.json` containing matching queries, database candidates, and correct outputs.

### Step 2: Run Fine-Tuning
Start the training loop:
```bash
python train.py
```
*   This trains the model for 60 steps (takes ~5–10 minutes on a decent GPU).
*   Once completed, it will save LoRA adapters in `hardware_adapter/` and automatically compile the merged GGUF model in `gguf_output/`.

### Step 3: Register in Ollama
Import the custom model into your local Ollama:
```bash
chmod +x import_to_ollama.sh
./import_to_ollama.sh
```

---

## 🏎️ Running the Model

Once imported, you can run and prompt the model directly in your terminal:
```bash
ollama run hardware-extractor-tuned-ministral
```

Or target it in your Python script by setting `OLLAMA_MODEL="hardware-extractor-tuned-ministral"`!
