FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04

WORKDIR /app

# Install Python and build essentials for torch and grpc
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    zstd \
    python3 \
    python3-pip \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install Ollama runtime (local model server inside each gpu container).
RUN curl -fsSL https://ollama.com/install.sh | sh

ENV OLLAMA_HOST=http://127.0.0.1:11434
ENV OLLAMA_MODEL=nikosvolos2003/hardware-extractor-tuned-ministral:latest
ENV OLLAMA_MODEL_P_RAM=nikosvolos2003/p-and-ram-tuned-ministral:latest

# Pre-install model in image so each container is immediately ready.
RUN set -eux; \
        ollama serve >/tmp/ollama-build.log 2>&1 & \
        OLLAMA_PID=$!; \
        for _ in $(seq 1 120); do \
            if ollama list >/dev/null 2>&1; then \
                break; \
            fi; \
            sleep 1; \
        done; \
        ollama pull "${OLLAMA_MODEL}"; \
        ollama pull "${OLLAMA_MODEL_P_RAM}"; \
        kill "${OLLAMA_PID}" || true; \
        wait "${OLLAMA_PID}" || true

# Install all required Python dependencies
RUN pip3 install --no-cache-dir \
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

# Copy worker script into container
COPY . /app/

# CMD ["tail", "-f", "/dev/null"]
