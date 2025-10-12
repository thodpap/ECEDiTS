FROM python:3.11-slim

WORKDIR /app

# Install build essentials for torch and grpc
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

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
    docker

# Copy worker script into container
COPY . /app/

# CMD ["tail", "-f", "/dev/null"]
