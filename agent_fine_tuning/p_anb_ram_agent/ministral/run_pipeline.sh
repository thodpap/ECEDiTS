#!/bin/bash
set -e

# Go to the directory of this script
cd "$(dirname "$0")"

# 1. Detect tool and create/update venv inside this subfolder
if [ ! -d ".venv" ]; then
    echo "Creating clean virtual environment in .venv..."
    if command -v uv &> /dev/null; then
        uv venv .venv --python python3.12
    else
        python3 -m venv .venv
    fi
fi

# Activate the virtual environment
source .venv/bin/activate

# 2. Install dependencies using uv or pip
echo "Installing/checking requirements..."
if command -v uv &> /dev/null; then
    uv pip install -r requirements.txt
else
    pip install -r requirements.txt
fi

echo "📊 Step 1: Preparing dataset..."
python prepare_dataset.py

echo "🏎️ Step 2: Starting training and merging..."
python train.py

# 3. Check if llama.cpp exists, clone if not
if [ ! -d "llama.cpp" ]; then
    echo "📥 Cloning llama.cpp for model conversion..."
    git clone --depth=1 https://github.com/ggerganov/llama.cpp.git
fi

# 4. Compile to GGUF format (Q8_0 quantization)
echo "🧱 Converting merged model to GGUF format..."
mkdir -p gguf_output
python llama.cpp/convert_hf_to_gguf.py merged_model \
    --outfile gguf_output/model-unsloth.Q8_0.gguf \
    --outtype q8_0

# 5. Register the model locally in Ollama
echo "📦 Registering model locally in Ollama..."
ollama create p-and-ram-tuned-qwen -f ./Modelfile
ollama cp p-and-ram-tuned-qwen:latest nikosvolos2003/p-and-ram-tuned-qwen:latest

echo "🎉 Pipeline Completed Successfully! Your model is registered locally. Run 'bash upload.sh' when you want to push it to Ollama Hub."
