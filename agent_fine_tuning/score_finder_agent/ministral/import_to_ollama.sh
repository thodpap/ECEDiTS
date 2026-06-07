#!/bin/bash
set -e

# Go to the directory of this script
cd "$(dirname "$0")"

echo "🔍 Locating compiled GGUF model..."
GGUF_FILE=$(find gguf_output -name "*.gguf" | head -n 1)

if [ -z "$GGUF_FILE" ]; then
    echo "❌ Error: No .gguf model found in gguf_output/. Please run train.py first."
    exit 1
fi

echo "✅ Found GGUF file: $GGUF_FILE"

# Standardizing filename for the Modelfile
echo "🔗 Aligning filename for Modelfile..."
cp "$GGUF_FILE" gguf_output/model-unsloth.Q4_K_M.gguf

MODEL_NAME="hardware-extractor-tuned-ministral"

# Set default Ollama username
OLLAMA_USERNAME="${OLLAMA_USERNAME:-nikosvolos2003}"

# Check if OLLAMA_USERNAME is set to push to Ollama registry
if [ -n "$OLLAMA_USERNAME" ]; then
    FULL_MODEL_NAME="$OLLAMA_USERNAME/$MODEL_NAME"
    echo "📦 Creating Ollama model '$FULL_MODEL_NAME'..."
    ollama create "$FULL_MODEL_NAME" -f ./Modelfile
    
    echo "📤 Pushing model to your personal Ollama account ($FULL_MODEL_NAME)..."
    ollama push "$FULL_MODEL_NAME"
    echo "🚀 Success! You can now run your model from anywhere using: ollama run $FULL_MODEL_NAME"
else
    echo "📦 Creating Ollama model '$MODEL_NAME' locally..."
    ollama create "$MODEL_NAME" -f ./Modelfile
    echo "🚀 Success! You can now run your model locally using: ollama run $MODEL_NAME"
    echo "💡 Pro-Tip: Run 'export OLLAMA_USERNAME=\"your_username\"' to automatically push to the cloud registry!"
fi
