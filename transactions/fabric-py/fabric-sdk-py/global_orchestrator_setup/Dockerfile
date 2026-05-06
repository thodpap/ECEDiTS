FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libssl-dev \
    libffi-dev \
    python3-dev \
    procps \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir --default-timeout=1000 -r requirements.txt

# Copy the hfc package
COPY hfc ./hfc

# Copy all orchestrator files
COPY . .

# Ensure start.sh is executable
RUN chmod +x start.sh

# Expose ports: 50051 (gRPC), 3000 (FastAPI)
EXPOSE 50051 3000

CMD ["./start.sh"]
