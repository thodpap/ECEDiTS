#!/bin/bash

# setup_benchmarks.sh
# Automates the installation of dependencies for the ECEDiTS benchmark suite.

echo "=== ECEDiTS Benchmark Suite Setup ==="

# 1. Check for Python 3
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed."
    exit 1
fi

# 2. Identify the environment
if [ -d ".venv" ]; then
    echo "Detected existing virtual environment (.venv)."
    PYTHON_BIN=".venv/bin/python3"
    PIP_BIN=".venv/bin/pip"
else
    echo "No virtual environment detected. It is recommended to use one."
    read -p "Create a new virtual environment in .venv? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        python3 -m venv .venv
        PYTHON_BIN=".venv/bin/python3"
        PIP_BIN=".venv/bin/pip"
    else
        PYTHON_BIN="python3"
        PIP_BIN="pip3"
    fi
fi

# 3. Install dependencies
echo "Installing dependencies from benchmarks_extractors/requirements.txt..."
$PIP_BIN install --upgrade pip
$PIP_BIN install -r benchmarks_extractors/requirements.txt

# 4. Check for torch acceleration
echo "Verifying hardware acceleration support..."
$PYTHON_BIN -c "import torch; print(f'PyTorch version: {torch.__version__}'); print(f'CUDA available: {torch.cuda.is_available()}'); print(f'MPS available: {getattr(torch.backends, \"mps\", \"N/A\") and torch.backends.mps.is_available()}')"

echo "=== Setup Complete ==="
echo "You can now run benchmarks using: $PYTHON_BIN benchmarks_extractors/cpu/matrix_mul.py"
