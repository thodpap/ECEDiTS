FROM python:3.11-slim

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir requests psutil

# Copy worker script into container
COPY worker.py /app/worker.py

CMD ["tail", "-f", "/dev/null"]
