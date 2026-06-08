#!/bin/bash
set -e

# Go to the directory of this script
cd "$(dirname "$0")"

MODEL_NAME="hardware-extractor-tuned-ministral"

# Set default Ollama username
OLLAMA_USERNAME="${OLLAMA_USERNAME:-nikosvolos2003}"

if [ -z "$OLLAMA_USERNAME" ]; then
    echo "❌ Error: OLLAMA_USERNAME is not set. Run 'export OLLAMA_USERNAME=\"your_username\"' first."
    exit 1
fi

FULL_MODEL_NAME="$OLLAMA_USERNAME/$MODEL_NAME"

echo "📦 Registering Ollama model with username namespace ('$FULL_MODEL_NAME')..."
ollama create "$FULL_MODEL_NAME" -f ./Modelfile

echo "📤 Pushing model to your Ollama Hub cloud registry ($FULL_MODEL_NAME)..."
ollama push "$FULL_MODEL_NAME"

echo "🚀 Success! Your model is now uploaded to Ollama Hub. You can pull and run it using: ollama run $FULL_MODEL_NAME"
