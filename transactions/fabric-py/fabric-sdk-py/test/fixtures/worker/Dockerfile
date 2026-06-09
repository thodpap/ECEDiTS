FROM python:3.11-slim

WORKDIR /app

# Install system dependencies and Ollama runtime prerequisites
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    ca-certificates \
    zstd \
    && rm -rf /var/lib/apt/lists/*

# Install Ollama CLI/runtime
RUN curl -fsSL https://ollama.com/install.sh | sh

# Install all required Python dependencies
RUN pip install --no-cache-dir \
    requests \
    psutil \
    ortools \
    python-dotenv \
    openai \
    beautifulsoup4 \
    torch \
    torch_geometric \
    numpy \
    pandas \
        docker \
        ollama

# Preload model at build time so runtime scoring has no first-run download penalty
ENV OLLAMA_HOST=http://127.0.0.1:11434
RUN set -eux; \
        ollama serve >/tmp/ollama-build.log 2>&1 & \
        OLLAMA_PID=$!; \
        for i in $(seq 1 60); do \
            if ollama list >/dev/null 2>&1; then break; fi; \
            sleep 1; \
        done; \
        ollama pull nikosvolos2003/hardware-extractor-tuned-ministral:latest \
    && ollama pull nikosvolos2003/p-and-ram-tuned-ministral:latest; \
        kill "$OLLAMA_PID"; \
        wait "$OLLAMA_PID" || true

# Copy worker script into container
COPY . /app/

# CMD ["tail", "-f", "/dev/null"]
